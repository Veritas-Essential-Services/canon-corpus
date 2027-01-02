#!/usr/bin/env python3
"""pipeline/vote_scans.py: the vote, the mends and the shipped texts. Offline; needs no scans.
prov: 2027-01-02 claude-opus-5-6 drafted; fable_review: pending."""
import collections, gzip, hashlib, json, os, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import fetch_sources as fs, vote_scans as v  # noqa: E402

ok = bad = 0
def check(name, good):
    global ok, bad
    ok, bad = ok + bool(good), bad + (not good)
    print(("ok   " if good else "FAIL ") + name)

LEX = set("the old man sat down by a fire and told us of his long life at sea in ships".split())
log = lambda: collections.defaultdict(int, places=[], lost=[])
words = lambda pairs: " ".join(t for t, _ in pairs)
A = "the old rnan sat down by the fire and told us".split()
B = "the old man sat down by the fire and tokl us".split()
C = "the old man sat dovvn by the fire and told us".split()
check("three copies, a different misreading in each: the vote clears all of them",
      words(v.vote_page(A, [B, C], LEX, log())) == "the old man sat down by the fire and told us")
run = "HISTORY his long life at sea in ships".split() + B + "of his long life at sea in ships".split()
got = words(v.vote_page(A, [run], LEX, log(), reset=(1,)))
check("another setting mends a word and never adds the words its own pages run on with",
      got == "the old man sat down by the fire and told us")
U = [{"id": "x:1.1", "ref": "Ch. I, par. 1", "text": "One two."}, {"id": "x:1.2", "ref": "Ch. I, par. 2", "text": "thrce."}]
check("mend puts a word right, joins two paragraphs and numbers them again",
      [(u["id"], u["text"]) for u in v.mend("x", U, [["two.\nthrce.", "two three."]], {})] == [("x:1.1", "One two three.")])
try: v.mend("x", U, [["absent", "y"]], {}); stop = False
except SystemExit: stop = True
check("a mend that is not found exactly once stops the build", stop)

books = json.load(open(v.CONFIG, encoding="utf-8"))["books"]
for slug, row in fs.VOTED_TEXTS.items():
    raw = gzip.open(os.path.join(ROOT, "data", "unscanned", slug + ".unscanned.json.gz")).read()
    d = json.loads(raw); ids = [u["id"] for u in d["units"]]
    text = "\n".join(u["text"] for u in d["units"])
    check(f"{slug}: shipped text is the pinned one, ids unique, rights stated",
          hashlib.sha256(raw).hexdigest() == row["sha256"] and len(set(ids)) == len(ids) and "1931" in d["rights"]["license"] and slug in books)
    w = text.split(); runs = collections.Counter(tuple(w[i:i + 12]) for i in range(len(w) - 11))
    check(f"{slug}: no soft marks or scan dirt left, no passage printed twice",
          not any(c in text for c in v.SOFT + "\\^~_|{}<>") and sum(1 for n in runs.values() if n > 1) < 0.01 * len(w))
    want = sum(len(x) for x in books[slug].get("notes", {}).values())
    check(f"{slug}: every footnote stands on the paragraph that holds its mark",
          sum(len(u.get("notes", [])) for u in d["units"]) == want
          and all(n[0] in u["text"] for u in d["units"] for n in u.get("notes", []) if n[0] in "*†‡¹²³⁴"))
    man = json.load(open(os.path.join(ROOT, "data", "books", "manifest.json"), encoding="utf-8")).get(slug)
    check(f"{slug}: in the manifest with its rights", bool(man) and man["units"] == len(ids) and "rights" in man)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
