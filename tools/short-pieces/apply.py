import os
REPO=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
import json,csv,sys,shutil,os
SP=os.environ.get('SP_WORK','/tmp/short-pieces'); R=REPO
locs=json.load(open(sys.argv[1])); shelfname=sys.argv[2]; notes=json.load(open(sys.argv[3])) if len(sys.argv)>3 else {}
held=json.load(open(SP+'/held_pg.json')); slugof=json.load(open(SP+f'/slugof_{shelfname}.json'))
path=R+'/docs/short-pieces/SHORT-PIECES.tsv'
rows=list(csv.DictReader(open(path,encoding='utf-8',newline=''),delimiter='\t')); F=list(rows[0].keys())
n=0
for r in rows:
    p=r['piece']
    if p in notes and p not in locs and isinstance(notes[p],list):
        r['status'],r['note']=notes[p]; continue
    if p not in locs or r['status']!='todo': continue
    v=locs[p]; t=v['tid']
    if t in held: shelf,slug=held[t]
    elif t.startswith('ia:'): shelf,slug=shelfname,slugof[t]
    else: shelf,slug=shelfname,slugof[t]
    d=f'{R}/data/corpus/{shelf}'; os.makedirs(d,exist_ok=True)
    dst=f'{d}/{slug}.txt'
    if not os.path.exists(dst): shutil.copy(f'{SP}/ia/{t[3:]}.txt' if t.startswith('ia:') else f'{SP}/pg/{t}.txt',dst)
    r['shelf'],r['source'],r['locator'],r['status']=shelf,slug,v['locator'],'ok'
    r['note']=notes.get(p,'')
    n+=1
w=csv.DictWriter(open(path,'w',encoding='utf-8',newline=''),fieldnames=F,delimiter='\t',lineterminator='\n')
w.writeheader(); w.writerows(rows); print(n,'rows set ok')
