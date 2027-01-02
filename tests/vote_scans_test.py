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

n = v.vn
check("notes: a run of numbers is chosen whole, a misread figure mended and a wrapped note kept together",
      [(a, b, " ".join(c)) for a, b, c in n.split_notes([(7, [("1", True, True), ("First", False, False), ("note.", False, False), ("8", True, True), ("Second", False, False),
       ("one,", False, False), ("going", True, False), ("on.", False, False), ("3", True, True), ("Third.", False, False)])])]
      == [(1, 7, "First note."), (2, 7, "Second one, going on."), (3, 7, "Third.")])
check("quotes: one lost mark does not turn the rest of the paragraph about",
      n.quotes('the "virtues and the " Institutes," but of the " Creed " he') == 'the "virtues and the "Institutes," but of the "Creed" he')
check("roman numerals the OCR misspelled", n.roman("ili. 4; Ixxx. 2; xill. 3", {"ill"}) == "iii. 4; lxxx. 2; xiii. 3")
check("two readings: 3 against 8, and a word the book uses against one it does not",
      (n.likelier([["1883."], ["1888."]], {}), n.likelier([["baker"], ["regeneration"]], collections.Counter(regeneration=9))) == (0, 1))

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
    if books[slug].get("feet"):                            # numbered footnotes: most marks stand on their word, and every mark has its note
        sup = lambda k: "".join("⁰¹²³⁴⁵⁶⁷⁸⁹"[int(c)] for c in k)
        rows = [(u["text"], x.split(".")[0]) for u in d["units"] for x in u.get("notes", [])]
        check(f"{slug}: numbered notes hang on their paragraphs, most of them on their word",
              len(rows) > 100 and sum(not k.isdigit() for _, k in rows) <= len(books[slug]["chapters"]) and sum(k.isdigit() and sup(k) in t for t, k in rows) > 0.6 * len(rows))
    want = sum(len(x) for x in books[slug].get("notes", {}).values())
    if not books[slug].get("feet"): check(f"{slug}: every footnote stands on the paragraph that holds its mark",
          sum(len(u.get("notes", [])) for u in d["units"]) == want
          and all(n[0] in u["text"] for u in d["units"] for n in u.get("notes", []) if n[0] in "*†‡¹²³⁴"))
    man = json.load(open(os.path.join(ROOT, "data", "books", "manifest.json"), encoding="utf-8")).get(slug)
    check(f"{slug}: in the manifest with its rights", bool(man) and man["units"] == len(ids) and "rights" in man)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
