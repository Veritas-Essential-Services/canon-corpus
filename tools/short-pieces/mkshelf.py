import os
REPO=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
import json,csv,re,sys
SP=os.environ.get('SP_WORK','/tmp/short-pieces')
name=sys.argv[1]; locs=json.load(open(sys.argv[2])); about=sys.argv[3]
held=json.load(open(SP+'/held_pg.json'))
cat={r['Text#']:r for r in csv.DictReader(open(SP+'/pg_catalog.csv',encoding='utf-8'))}
STOP={'the','a','an','of','and','for','or','in','to','with','by','book','volume','other','poems','verse','verses'}
gut={};sur={};names=set();slugof={}
try:
    old=json.load(open(f'{REPO}/pipeline/{name}_shelf.json'))
    for s,v in old['gutenberg'].items(): slugof[str(v[0])]=s; gut[s]=v
    sur.update(old.get('_surname_by_slug',{})); names.update(old.get('_name_words',[]))
except FileNotFoundError: old={}
for t in sorted({v['tid'] for v in locs.values() if v['tid'] not in held},key=int):
    if t in slugof: continue
    r=cat[t]; auth=r['Authors']
    first=auth.split(';')[0]
    various= first.strip().lower().startswith(('various','anonymous','unknown'))
    s0=re.sub(r'[^a-z]+','-',first.split(',')[0].lower()).strip('-') if not various else 'anthology'
    tw=[w for w in re.findall(r"[a-z]+",r['Title'].split('\n')[0].lower()) if w not in STOP][:4]
    slug=s0+'-'+'-'.join(tw)
    while slug in gut: slug+='-'+t
    ed=' [Editor]' in first or 'Compiler' in first
    disp=re.sub(r',\s*\d.*$','',first).strip()
    disp=re.sub(r'\s*\[.*?\]','',disp)
    parts=disp.split(', ')
    disp=' '.join(reversed(parts[:2])) if len(parts)>=2 else disp
    title=r['Title'].replace('\n',' ').replace('\r','')
    gut[slug]=[int(t), f"{disp+(' (ed.)' if ed else '')+', ' if not various else ''}{title} (PG {t})"]
    slugof[t]=slug
    if not various:
        sn=parts[0].lower()
        sur[slug]=[sn]+([f"{parts[1].split()[0].lower()} {sn}"] if len(parts)>1 else [])
        if sn.split()[-1] in {'king','wells','rose','lamb','taylor','gray','young','hall','wood','white','brown','love','page'}:
            sur[slug]=[f"{parts[1].split()[0].lower()} {sn}"]
        names.update(w for w in re.findall('[a-z]+',disp.lower()) if len(w)>2)
d={'_about':about,'_author':'various','_name_words':sorted(names),'_surname_by_slug':dict(sorted(sur.items())),
   'gutenberg':dict(sorted(gut.items())),'internet_archive':old.get('internet_archive',{})}
for k in ('_identity_checked','_rights_checked','_checks'):
    if old.get(k): d[k]=old[k]
json.dump(d,open(f'{REPO}/pipeline/{name}_shelf.json','w'),indent=1,ensure_ascii=False)
json.dump(slugof,open(SP+f'/slugof_{name}.json','w'))
print(len(gut))
