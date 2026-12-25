"""Write $SP_WORK/held_pg.json: Gutenberg number -> [shelf, slug] for every
pipeline/*_shelf.json, so the other tools point a cut at a book a shelf
already holds instead of adding it again."""
import os, json, glob
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SP = os.environ.get('SP_WORK', '/tmp/short-pieces')
os.makedirs(SP, exist_ok=True)
held = {}
for p in sorted(glob.glob(os.path.join(REPO, 'pipeline', '*_shelf.json'))):
    shelf = os.path.basename(p)[:-len('_shelf.json')]
    try:
        d = json.load(open(p, encoding='utf-8'))
    except Exception:
        continue
    for slug, v in (d.get('gutenberg') or {}).items():
        if isinstance(v, list) and v and str(v[0]).isdigit():
            held.setdefault(str(v[0]), [shelf, slug])
json.dump(held, open(os.path.join(SP, 'held_pg.json'), 'w'))
print(len(held), 'Gutenberg books held')
