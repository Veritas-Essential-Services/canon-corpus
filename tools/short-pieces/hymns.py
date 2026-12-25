import os
REPO=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
import json,re,sys,difflib
sys.path.insert(0,os.path.join(REPO,'pipeline'))
from extract_short_pieces import cut_lines
SP=os.environ.get('SP_WORK','/tmp/short-pieces')
F=json.load(open(SP+'/firstlines.json'))
ORDER=sys.argv[1].split(',')
def norm(s): return re.sub(r'[^a-z]+',' ',s.lower().replace("'",'').replace('\u2019','')).strip()
NUMRE=re.compile(r'^(\d{1,4})(?:\.?\s*$|\.?\s{2,})')
out={}
for tid in ORDER:
    L=open(f'{SP}/ia/{tid[3:]}.txt' if tid.startswith('ia:') else f'{SP}/pg/{tid}.txt',encoding='utf-8',errors='replace').readlines()
    nums=[(i,int(NUMRE.match(l).group(1))) for i,l in enumerate(L) if NUMRE.match(l)]
    for p,fl in F.items():
        if p in out: continue
        key=norm(fl)
        for i,l in enumerate(L):
            t=l.strip()
            if not t or re.search(r'\d+\s*$',t) or '_' in t[-6:]: continue  # index lines end in a number
            nl=norm(re.sub(r'^\d+\s+','',t)).replace('oh ','o ',1)
            k2=key.replace('oh ','o ',1)
            w=nl.split(); kw=k2.split()
            if not w or not (w[0]==kw[0] or (len(w)>1 and len(kw)>1 and w[1]==kw[1])): continue
            if not nl or difflib.SequenceMatcher(None,nl.split()[0],k2.split()[0]).ratio()<0.7: continue
            if difflib.SequenceMatcher(None,nl[:len(k2)],k2).ratio()<0.86: continue
            prev=[x for x in nums if x[0]<i and x[0]>i-15]
            if not prev: continue
            si,n=prev[-1]
            nxt=[x for x in nums if x[0]>i and x[1]==n+1]
            if not nxt or nxt[0][0]-si>200: continue
            ei=nxt[0][0]
            st=r'^'+str(n)+r'\b'; en=r'^'+str(n+1)+r'\b'
            nth=sum(1 for j in range(si+1) if re.search(st,L[j]))
            loc='lines:'+st+'|'+en+('|'+str(nth) if nth>1 else '')
            g=cut_lines(L,st,en,nth)
            if g['lines']!=[si+1,ei]: continue
            out[p]={'tid':tid,'locator':loc,'lines':ei-si,'num':n,'match':t,'author_line':''}
            break
json.dump(out,open(SP+'/locs_hymn.json','w'),indent=0)
print(len(out),'of',len(F)); print('missing:',[p for p in F if p not in out])
from collections import Counter; print(Counter(v['tid'] for v in out.values()))
