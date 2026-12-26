import os
REPO=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
import json,re,sys
sys.path.insert(0,os.path.join(REPO,'pipeline')); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from extract_short_pieces import cut_lines
SP=os.environ.get('SP_WORK','/tmp/short-pieces')
import importlib.util
def rx(line):
    words=re.findall(r"[A-Za-z0-9]+",line)
    return r'^[^A-Za-z0-9]*'+r'[^A-Za-z0-9]+'.join(words)+r'(?![A-Za-z0-9])'
# reuse find_end from locate.py without running it
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'locate.py')).read()
ns={}
ns['re']=re; exec(src[src.index('ROMAN='):src.index('def rx')],ns)
find_end=ns['find_end']; style=ns['style']
specs=json.load(open(sys.argv[1]))
out={}
for p,sp in specs.items():
    L=open(f"{SP}/pg/{sp['tid']}.txt",encoding='utf-8',errors='replace').readlines()
    s=sp['start']; e=sp['end']
    if e is None:
        e=find_end(L,s,len(L),style(L[s]),len(L[s])-len(L[s].lstrip()))
    if isinstance(e,str):
        r=re.compile(e[3:]); k=next(k for k in range(s+1,len(L)) if r.search(L[k])); endre=e[3:]
    else:
        k=e; endre=rx(L[k])
        if not re.findall(r"[A-Za-z0-9]+",L[k]): endre='^'+re.escape(L[k].rstrip('\n'))+'$'
        first=next(j for j in range(s+1,len(L)) if re.search(endre,L[j]))
        if first!=k:
            endre=endre+r'\W*$'
            first=next(j for j in range(s+1,len(L)) if re.search(endre,L[j]))
            if first!=k: print('ENDFAIL',p); continue
    st=rx(L[s]); nth=sum(1 for j in range(0,s+1) if re.search(st,L[j]))
    loc='lines:'+st+'|'+endre+('|'+str(nth) if nth>1 else '')
    a,_,rest=loc[6:].partition('|'); b,_,n=rest.partition('|')
    got=cut_lines(L,a,b,int(n or 1))
    assert got['lines']==[s+1,k],(p,got['lines'],s,k)
    out[p]={'tid':sp['tid'],'locator':loc,'lines':k-s}
json.dump(out,open(sys.argv[2],'w'),indent=0)
print(len(out))
