#!/usr/bin/env python3
# prov: 2026-12-24 claude-opus-5-6 drafted
"""Public Domain Day (pipeline/pd<year>_shelf.json, fetch_shelf.py's `_opens` lock, pin_se.py), offline.

Run:  python3 tests/pd_day_test.py

What must never happen: a book is asked for before its day, or a printing is taken whose date nobody has
settled. These hold on every day of the year, before the opening and after it."""
import contextlib, datetime, glob, hashlib, io, json, os, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.join(HERE, "..", "pipeline")
sys.path.insert(0, PIPE)
import fetch_shelf as sh  # noqa: E402
import fetch_sources as fs  # noqa: E402
import pin_se  # noqa: E402

fails = passes = 0
def ok(c, m):
    global fails, passes
    if c: passes += 1
    else: fails += 1; print("FAIL  " + m)

def refused(fn, *words):
    """The message fn is refused with, if it holds every word; else None."""
    try:
        fn()
    except (RuntimeError, ValueError) as e:
        return str(e) if all(w in str(e) for w in words) else None

def quiet(fn, *a):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        r = fn(*a)
    return r, out.getvalue()

utc = lambda *a: datetime.datetime(*a, tzinfo=datetime.timezone.utc)
ok(sh.us_today(utc(2027, 1, 1, 9, 59)) == "2026-12-31", "still 31 December in Hawaii at 09:59 UTC")
ok(sh.us_today(utc(2027, 1, 1, 10, 0)) == "2027-01-01", "1 January there at 10:00 UTC")
ok(sh.us_today(utc(2027, 1, 1, 12, 41)) == "2027-01-01", "the daily job (06:41 Central) finds the day come")

S = {"_opens": {"a": "2027-01-01"}, "_read_first": {"r": "which printing?"}, "_sha1": {"a": hashlib.sha1(b"x").hexdigest()}}
ok(sh.waits(S, "a", "2026-12-31") == "2027-01-01" and sh.waits(S, "a", "2027-01-01") is None, "a book waits until its day and not after")
ok(sh.waits(S, "other", "1999-01-01") is None, "a slug with no day does not wait: other shelves behave as before")
ok(all(refused(lambda d=d: sh.waits({"_opens": {"a": d}}, "a", "2026-12-31"), "not a day") for d in ("2027", "", "Jan 1", 2027)),
   "a day that is not a date stops the run; it never reads as open")
ok(sh.free_through(S, "a") == 1931 and sh.free_through(S, "b") == 1929, "2027 frees 1931; without a day the old line holds")
sh.check_sha1(S, "a", b"x")
ok(refused(lambda: sh.check_sha1(S, "a", b"y"), "changed"), "a file that is not the one looked at is refused")

real = sh.get
def record(date, cols=()):
    sh.get = lambda url, tries=3: json.dumps({"result": {"date": date, "collection": list(cols)}}).encode()
try:
    record("1931")
    ok(sh.ia_gate(S, "a", "id")["ia_rights"].startswith("ok"), "a 1931 printing passes for a 2027 book")
    ok(refused(lambda: sh.ia_gate({}, "a", "id"), "RIGHTS"), "and is refused where the shelf gives it no day")
    ok(refused(lambda: sh.ia_gate(S, "r", "id"), "title page"), "a doubtful printing is refused until its title page is read")
    ok(sh.ia_gate({**S, "_rights_checked": {"r": "read"}, "_opens": {"r": "2027-01-01"}}, "r", "id"), "and passes once that is recorded")
    record("1933")
    ok(refused(lambda: sh.ia_gate(S, "a", "id"), "1933"), "a 1933 printing is refused in 2027")
    record("1931", ["inlibrary"])
    ok(refused(lambda: sh.ia_gate(S, "a", "id"), "RIGHTS"), "a lending scan is refused")
    def nothing(url, tries=3):
        raise AssertionError("asked the network for " + url)
    sh.get = nothing
    far = {"_opens": {"p": "2999-01-01", "t": "2999-01-01"}, "_pictures": {"p": ["id", "T", "f.zip", "0"]},
           "internet_archive": {"t": ["id2", "T"]}}
    with tempfile.TemporaryDirectory() as d:
        _, out = quiet(sh.pictures, far, d)
        ok("waits until 2999" in out and not os.listdir(d), "--pictures asks nothing before the day")
    n, _ = quiet(sh.plan, far, "x", "2998-12-31")
    ok(n == {"fetch": 0, "wait": 2, "read": 0}, "--plan the day before: all wait")
    n, _ = quiet(sh.plan, far, "x", "2999-01-01")
    ok(n == {"fetch": 2, "wait": 0, "read": 0}, "--plan on the day: all ready; no network either time")

    # main(): the text run itself, and the pretended day
    argv, sys.argv = sys.argv, ["fetch_shelf.py", "pd2027", "--today", "2027-01-01"]
    try:
        quiet(sh.main); ok(False, "--today without --plan is refused")
    except SystemExit as e:
        ok("--plan" in str(e), "--today without --plan is refused")
    finally:
        sys.argv = argv
finally:
    sh.get = real

# --- pin_se, on a fake repository
OPF = '<item href="text/imprint.xhtml" id="i"/><item href="text/chapter-1.xhtml" id="c"/><item href="text/uncopyright.xhtml" id="u"/><itemref idref="i"/><itemref idref="c"/><itemref idref="u"/>'
FREE = "<p>believed to be in the United States public domain. CC0 1.0 Universal</p>"
files = {"content.opf": OPF, "text/imprint.xhtml": FREE, "text/chapter-1.xhtml": "<p>one</p>", "text/uncopyright.xhtml": FREE}
get = lambda url: files[url.split("/src/epub/", 1)[1]]
P = {"standard_ebooks": {"b": ["an-author/a-book", "A Book (London, 1931)"]}, "_se_authors": {"b": "An Author"}, "_opens": {"b": "2027-01-01"}}
head = lambda repo: "c" * 40
def no_head(repo):
    raise AssertionError("asked for " + repo)
ok(refused(lambda: pin_se.pin(P, "b", "2026-12-31", no_head, get), "waits until 2027-01-01"), "a pin waits, and asks nothing")
ok(refused(lambda: pin_se.pin({**P, "_opens": {}}, "b", "2027-01-01", no_head, get), "refused"), "a row with no day is never pinned")
row = pin_se.pin(P, "b", "2027-01-01", head, get)
ok((row["repo"], row["title"], row["year"], row["author"], row["commit"]) == ("an-author_a-book", "A Book", 1931, "An Author", "c" * 40), "the pin's fields")
with tempfile.TemporaryDirectory() as d:
    ok("sha256 checked" in fs.fetch_se("b", row, corpus=d, get=get), "fetch_se takes exactly what was pinned")
files["text/uncopyright.xhtml"] = files["text/imprint.xhtml"] = "<p>All rights reserved.</p>"
ok(refused(lambda: pin_se.pin(P, "b", "2027-01-01", head, get), "rights gate"), "a book without SE's own rights lines is not pinned")

# --- the committed shelves
books = fs.se_books()
today = sh.us_today()
for path in sorted(glob.glob(os.path.join(PIPE, "pd2???_shelf.json"))):
    name = os.path.basename(path); year = re.search(r"pd(\d{4})", name).group(1)
    s = json.load(open(path, encoding="utf-8"))
    rows = [k for sec in ("standard_ebooks", "internet_archive", "_pictures", "gutenberg") for k in s.get(sec, {})]
    ok(len(rows) == len(set(rows)) and set(rows) == set(s["_opens"]), f"{name}: every row has a day, and every day a row")
    ok(set(s["_opens"].values()) == {f"{year}-01-01"}, f"{name}: the day is the file's year")
    ok(set(s.get("_read_first", {})) <= set(rows) and set(s.get("_rights_checked", {})) <= set(rows), f"{name}: every note is about a row")
    ok(set(s.get("internet_archive", {})) == set(s.get("_sha1", {})) and all(re.fullmatch("[0-9a-f]{40}", x) for x in s.get("_sha1", {}).values())
       and all(re.fullmatch("[0-9a-f]{40}", r[3]) for r in s.get("_pictures", {}).values()), f"{name}: every scan has its checksum")
    ok(set(s["standard_ebooks"]) == set(s["_se_authors"]), f"{name}: every Standard Ebooks row names its author")
    for slug, r in s["_se_pins"].items():
        ok(s["_opens"][slug] <= today and r["year"] == int(year) - 96 and len(r["commit"]) == 40 and len(r["sha256"]) == 64 and books[slug] == r,
           f"{name}: {slug} was pinned on or after its day, whole")
    ok(not set(rows) & set(s.get("_no_open_copy", {})), f"{name}: no book is both found and not found")
    ok(max(len(v) for v in re.findall(r'"((?:[^"\\]|\\.)*)"', open(path, encoding="utf-8").read())) < 900, f"{name}: notes, not text")

print(f"{passes} passed, {fails} failed")
sys.exit(1 if fails else 0)
