#!/usr/bin/env python3
"""Perseus files are fetched at pinned commits (2026-12-26).

Offline by default: every PERSEUS book has a pin, and no address names a branch.
With --net, each file is downloaded and its sha256 compared with the one
data/books/manifest.json records, so a wrong pin cannot pass."""
import concurrent.futures, hashlib, json, os, re, sys, urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import fetch_sources as fs

PASS, FAIL = 0, []


def check(label, cond):
    global PASS
    if cond:
        PASS += 1
    else:
        FAIL.append(label)
    print(("ok   " if cond else "FAIL ") + label)


MANIFEST = json.load(open(os.path.join(ROOT, "data", "books", "manifest.json"), encoding="utf-8"))
urls = {slug: fs.perseus_url(slug) for slug in fs.PERSEUS}
pinned = re.compile(r"https://raw\.githubusercontent\.com/PerseusDL/[\w-]+/[0-9a-f]{40}/data/.+\.xml$")

check("every Perseus address names a full commit, never a branch",
      not [s for s, u in urls.items() if not pinned.match(u)])
check("every book with its own pin is in PERSEUS", set(fs.PERSEUS_COMMIT_BOOK) <= set(fs.PERSEUS))
check("every Perseus book is in the committed manifest", not [s for s in urls if s not in MANIFEST])
check("a book's own pin wins over its repository's",
      fs.PERSEUS_COMMIT_BOOK["iliad-butler"] in urls["iliad-butler"])

if "--net" in sys.argv:
    def digest(slug):
        try:
            with urllib.request.urlopen(urllib.request.Request(urls[slug], headers=fs.UA), timeout=60) as r:
                return slug, hashlib.sha256(r.read()).hexdigest()
        except Exception as e:
            return slug, str(e)
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        got = dict(pool.map(digest, urls))
    bad = {s: g for s, g in got.items() if g != MANIFEST[s]["sha256"]}
    check(f"all {len(got)} files have the sha256 the manifest records {bad or ''}", not bad)

print(f"\n{PASS} passed, {len(FAIL)} failed")
sys.exit(1 if FAIL else 0)
