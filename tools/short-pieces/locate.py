import os
REPO=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
import csv,json,re,os,sys,glob
sys.path.insert(0,os.path.join(REPO,'pipeline'))
from extract_short_pieces import cut_lines
SP=os.environ.get('SP_WORK','/tmp/short-pieces')
rows=list(csv.DictReader(open(f'{REPO}/docs/short-pieces/SHORT-PIECES.tsv'),delimiter='\t'))
kinds=set(sys.argv[1].split(',')) if len(sys.argv)>1 else {'poem'}
todo=[r for r in rows if r['status']=='todo' and r['kind'] in kinds]
cat={r['Text#']:r for r in csv.DictReader(open(SP+'/pg_catalog.csv',encoding='utf-8'))}
def norm(s): return re.sub(r'[^a-z0-9]+',' ',s.lower().replace("'",'').replace('\u2019','')).strip()
def tvariants(t):
    v={t}
    v.add(re.sub(r'\s*\(.*?\)\s*',' ',t).strip())
    v.add(re.split(r'--|:',t)[0].strip())
    v.add(re.sub(r'^(The|A|An)\s+','',t))
    return {norm(x) for x in v if len(norm(x))>2}
texts={}
for f in glob.glob(SP+'/pg/*.txt'):
    tid=os.path.basename(f)[:-4]
    L=open(f,encoding='utf-8',errors='replace').readlines()
    # body bounds
    s=next((i for i,l in enumerate(L) if '*** START OF' in l or '***START OF' in l),0)
    e=next((i for i,l in enumerate(L) if '*** END OF' in l or '***END OF' in l),len(L))
    texts[tid]=(L,s,e)
ROMAN=r'(?:[IVXLC]+\.?|\d+\.?)'
def strip_num(l): return re.sub(r'^\s*'+ROMAN+r'\s+(?=[A-Za-z])','',l).strip()
def is_blank(l): return not l.strip()
def standalone(L,i): return (i==0 or is_blank(L[i-1]) or is_blank(L[i-2]) ) and len(L[i].split())<=14
def body_after(L,i,n=12):
    # count lines with >=3 words in next n non-blank
    c=0;k=i+1;seen=0
    while k<len(L) and seen<n:
        if L[k].strip(): seen+=1; c+= len(L[k].split())>=4
        k+=1
    return c
def style(l):
    t=l.strip()
    return 'caps' if t.upper()==t and re.search('[A-Z]',t) else 'mixed'
SKIP=re.compile(r'^\s*(\[?Illustration.*|BY|By|by\b.*|[IVXLC]+\.?|\d+\.?|_?[A-Z][a-z]+ [A-Z]\.? ?[A-Z]?[a-z]*\._?|MORAL\.?|\*.*)\s*$')
NUM=re.compile(r'^\s*([IVXLC]+|\d+)\.?\s*$')
def prev_nb(L,i):
    k=i-1
    while k>=0 and not L[k].strip(): k-=1
    return L[k] if k>=0 else ''
def find_end(L,i,e,st,indent):
    numbered = bool(NUM.match(prev_nb(L,i)))
    for k in range(i+1,min(e,i+3000)):
        l=L[k]
        if not l.strip(): continue
        if not (is_blank(L[k-1])): continue
        if numbered:
            if NUM.match(l) and abs((len(l)-len(l.lstrip()))-len(prev_nb(L,i))+len(prev_nb(L,i).lstrip()))<=4: return k
            if style(l)=='caps' and re.search('[A-Z]{3}',l) and len(l.split())<=10 and is_blank(L[k+1]) and not SKIP.match(l): return k
            continue
        if k<i+2: continue
        if SKIP.match(l): continue
        if style(l)!=st: continue
        if st=='mixed':
            if abs((len(l)-len(l.lstrip()))-indent)>2: continue
            if re.search(r'[,;:!?]$',l.strip()): continue
            if k+1<len(L) and not is_blank(L[k+1]): continue
            if len(l.split())>10: continue
        else:
            if len(l.split())>12: continue
            if not re.search('[A-Z]{2}',l): continue
        return k
    return None
def rx(line):
    words=re.findall(r"[A-Za-z0-9]+",line)
    return r'^\W*'+r'\W+'.join(words)+r'\b'
idx={}
for tid,(L,s,e) in texts.items():
    for i in range(s,e):
        l=L[i]
        if not l.strip() or len(l)>90 or len(l.split())>14: continue
        for n in {norm(strip_num(l)),norm(l)}:
            idx.setdefault(n,[]).append((tid,i))
res={}
for r in todo:
    tv=tvariants(r['title'])
    sur=[w for w in re.findall(r"[A-Z][a-z]+",r['author']) if w not in('Sir','Lord','The','Jr','Mrs','Mr')]
    sur=sur[-1].lower() if sur else None
    hits=[]
    cand=set()
    for t in tv: cand.update(idx.get(t,[]))
    for tid,i in sorted(cand):
        L,s,e=texts[tid]; l=L[i]
        auth=cat.get(tid,{}).get('Authors','').lower()
        if not standalone(L,i): continue
        if body_after(L,i)<3: continue
        byauth= bool(sur and sur in auth)
        near= bool(sur and any(sur in L[k].lower() for k in range(max(s,i-3),min(e,i+4)) if k!=i))
        if not near and sur:
            near=any(sur in L[k].lower() and len(L[k].split())<=6 for k in range(i+1,min(e,i+300)))
        if sur and not(byauth or near): continue
        st=style(l); ind=len(l)-len(l.lstrip())
        k=find_end(L,i,e,st,ind)
        if k is None: continue
        hits.append(dict(tid=tid,line=i,end=k,size=k-i,byauth=byauth,near=near,head=l.strip(),endl=L[k].strip(),title=cat.get(tid,{}).get('Title','')[:50]))
    res[r['piece']]=hits
json.dump(res,open(SP+'/hits_'+'_'.join(sorted(kinds))+'.json','w'),indent=0)
print(sum(1 for v in res.values() if v),'of',len(res),'found')
