#!/usr/bin/env python3
"""
fetch_shelf_test.py -- the two gate fixes of 2026-10-03, offline.

Run:  python3 tests/fetch_shelf_test.py

1. The identity gate collects every miss. An `_identity_checked` override
   covers only the miss it names (a plain string: the first author-or-title
   miss; a dict: its "author"/"title" keys) and never the translator.
3. A surname that is also a common English word ("hall", "ken") is never
   matched bare; a shelf whose only forms are bare common words stops at load.
2. The IA rights gate fails closed: anything but "ok" is refused unless
   `_rights_checked` names the slug, and the latest year on the record decides.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
import fetch_shelf as fs

ok = 0
def check(cond, what):
    global ok
    if not cond:
        sys.exit(f"FAIL: {what}")
    ok += 1

def run(text, override=None, translator=None, key=("sermons", "preached"), surname=("edwards",)):
    r = {}
    try:
        fs.check_identity(r, text.encode(), list(key), set(), "ia", override, list(surname), None, translator)
        return r, None
    except RuntimeError as e:
        return r, str(e)

GOOD = "sermons preached by jonathan edwards, translated by smith"
r, e = run(GOOD, translator="smith")
check(e is None and "identity_override" not in r, "a clean text passes")

r, e = run("sermons preached at the rolls", override=None)
check(e and "surname" in e, "an author miss with no override is refused")

r, e = run("sermons preached at the rolls", override="title page read by eye")
check(e is None and "kept: title page" in r["identity_override"], "a string override covers the author miss")

r, e = run("sermons preached at the rolls", override="title page read by eye", translator="smith")
check(e and "translator" in e and "surname" not in e,
      "an author override no longer hides a translator miss")

r, e = run("an unrelated pamphlet", override="title page read by eye")
check(e and "title words" in e and "surname" not in e,
      "a string override covers only the first miss; the title miss after it still refuses")

r, e = run("an unrelated pamphlet", override={"author": "seen", "title": "seen"})
check(e is None and r["identity_override"].count("kept:") == 2, "a dict override covers the misses it names")

r, e = run("sermons preached by edwards", override={"author": "x", "title": "y", "translator": "z"}, translator="smith")
check(e and "translator" in e, "no override ever covers the translator")

r, e = run("sermons preached at the rolls", override="read by eye", translator="smith")
check(e and "translator" in e, "a string override never covers the translator either")

# rights: fail closed, latest year decides
def rights(date, fail=False, cols=()):
    real = fs.get
    def fake(url, tries=3):
        if fail:
            raise OSError("offline")
        import json
        return json.dumps({"result": {"date": date, "collection": list(cols)}}).encode()
    fs.get = fake
    try:
        return fs.ia_rights("x")["ia_rights"]
    finally:
        fs.get = real

check(rights("1890").startswith("ok"), "an 1890 record is ok")
check(rights("1965 [c1890]").startswith("CHECK: published 1965"), "a 1965 reprint of an 1890 book is a 1965 printing")
check(rights("", fail=True).startswith("unchecked"), "an unreachable catalogue reads unchecked")
check(not rights("", fail=True).startswith("ok"), "and unchecked is not ok, so the gate refuses it")
check(rights("").startswith("CHECK: no date"), "an undated record is CHECK")
check(rights("1890", cols=["inlibrary"]).startswith("CHECK"), "a lending scan is CHECK")

# common-word surnames
for w in ("hall", "ken", "brown", "gale", "lamb", "church", "palmer", "skinner", "fuller", "barrow",
          "herbert", "newman", "lang", "morris"):
    check(w in fs.COMMON_WORD_SURNAMES, f"{w!r} is on the common-word list")
for w in ("edwards", "wesley", "traherne", "lightfoot"):
    check(w not in fs.COMMON_WORD_SURNAMES, f"{w!r} is a usable bare surname")
check(fs.check_surnames({"_surname": ["hall"]}), "a shelf naming only bare 'hall' stops at load")
check(fs.check_surnames({"_surname_by_slug": {"x": ["ken"]}}), "so does a per-item list of bare 'ken'")
check(not fs.check_surnames({"_surname": ["joseph hall", "hall"]}), "a multi-word form beside it loads")
check(not fs.check_surnames({"_surname": ["edwards"]}), "an uncommon bare surname loads")
r, e = run("sermons preached in the hall of the college", surname=("joseph hall", "hall"))
check(e and "surname" in e, "the bare common word never matches: 'the hall' is not Joseph Hall")
r, e = run("sermons preached by joseph hall", surname=("joseph hall", "hall"))
check(e is None and r["author_seen"] == "joseph hall", "the full name does")
r, e = run("sermons preached by the bishop of norwich, joseph\nhall", surname=("joseph hall",))
check(e is None, "a full name broken across an OCR line still matches")

# CCEL print source (recorded, not refused)
hdr = "<ThML><ThML.head><printSourceInfo>\n  <published>Baker Book House, 1956</published>\n</printSourceInfo></ThML.head>"
c = fs.ccel_rights(hdr.encode())
check(c["ccel_print_source"] == "Baker Book House, 1956" and c["ccel_print_source_check"],
      "a CCEL text keyed from a 1956 reprint is recorded and marked for a look")
c = fs.ccel_rights(b"<ThML><printSourceInfo><published>London: Nisbet, 1863</published></printSourceInfo>")
check(c["ccel_print_source_check"] is False, "an 1863 print source is not")
c = fs.ccel_rights(b"<ThML><ThML.head></ThML.head>")
check(c["ccel_print_source"] is None and c["ccel_print_source_check"] is False, "no print source recorded is None, not a flag")

# namesakes: a form two shelves both claim is reported (NOTE at load)
import json, tempfile
with tempfile.TemporaryDirectory() as d:
    json.dump({"_surname": ["charles hodge", "hodge"]}, open(os.path.join(d, "ch_shelf.json"), "w"))
    json.dump({"_surname": ["r. c. trench"]}, open(os.path.join(d, "rct_shelf.json"), "w"))
    check(fs.shared_name_forms("aah", {"_surname": ["a. a. hodge", "hodge"]}, d) == {"hodge": ["ch"]},
          "bare 'hodge' on two shelves is reported as shared")
    check(fs.shared_name_forms("aah", {"_surname": ["a. a. hodge"]}, d) == {},
          "a distinguishing form is not")
    check(fs.shared_name_forms("x", {"_surname_by_slug": {"s": ["charles hodge"]}}, d) == {"charles hodge": ["ch"]},
          "per-item lists count too")
check("trench" in fs.COMMON_WORD_SURNAMES, "'trench' is on the common-word list")

# EEBO-TCP (2026-11-03): CC0 gate, and identity read from the book, not TCP's header
CC0 = ('<TEI><teiHeader><author>Christine, de Pisan</author><date>1521</date><availability><p>Phase I text '
       'under <ref target="https://creativecommons.org/publicdomain/zero/1.0/">Creative Commons 0 1.0 Universal</ref></p>'
       '</availability></teiHeader><text><body><p>the boke of the cyte of ladyes <gap reason="illegible" extent="1 letter"/> '
       'by brian anslay</p></body></text></TEI>')
t = fs.tcp_rights(CC0.encode())
check(t["tcp_rights"].startswith("ok") and t["tcp_gaps_illegible"] == 1, "a CC0 TCP file passes and its gaps are counted")
check(t["tcp_author"] == ["Christine, de Pisan"], "TCP's author is recorded")
check(fs.tcp_rights(CC0.replace("publicdomain/zero", "licenses/by-nc").replace("Creative Commons 0", "CC BY-NC").encode())["tcp_rights"].startswith("CHECK"),
      "a TCP file without the CC0 statement is CHECK")
body = fs.tcp_body(CC0)
check("pisan" not in body and "anslay" in body, "the identity text is the book's own words, header left out")
r, e = {}, None
try:
    fs.check_identity(r, fs.tcp_body(CC0), ["cyte", "ladyes"], set(), "tcp", surname=["pisan"])
except RuntimeError as x:
    e = str(x)
check(e and "surname" in e, "a name found only in TCP's header does not pass the identity check")
jobs = fs.jobs_for({"tcp": {"s": ["A20897", "The Boke"]}}, "x")
check(jobs == [("s", "The Boke", "https://raw.githubusercontent.com/textcreationpartnership/A20897/master/A20897.xml", ".xml", "tcp")],
      "a tcp row fetches the TCP GitHub XML")

# Faded Page (2026-12-25): Canadian public domain only, so the US evidence must be on the shelf
FP = """* A Distributed Proofreaders Canada eBook *

This work is in the Canadian public domain, but may be under
copyright in some countries.

_Title:_ Swamp Cat
_Date of first publication:_ 1957
_Author:_ Jim Kjelgaard (1910-1959)
Faded Page eBook #20110312

This eBook was produced by: Greg Weeks & the online
Distributed Proofreaders Canada team at http://www.pgdpcanada.net



SWAMP CAT

The muskrats were moving.
""" + "x " * 3000
FPB = FP.encode()
shelf = {"fadedpage": {"kj-swamp-cat": ["20110312", "Swamp Cat"]}, "_nonrenewal": {"kj-swamp-cat": "no renewal found"}}
r = fs.fp_rights(FPB, shelf, "kj-swamp-cat", "20110312")
check(r["fp_rights"].startswith("ok") and r["fp_ebook"] == "20110312" and r["fp_first_published"] == "1957",
      "a Faded Page file with US evidence on the shelf passes; its number and first-publication date are read through the label markup")
check(fs.fp_rights(FPB, {"fadedpage": shelf["fadedpage"]}, "kj-swamp-cat", "20110312")["fp_rights"].startswith("CHECK"),
      "without _nonrenewal or _rights_checked a Faded Page file is refused: Faded Page claims only Canada")
check("not the row's" in fs.fp_rights(FPB, shelf, "kj-swamp-cat", "20110313")["fp_rights"],
      "an eBook number that is not the row's is refused")
check(fs.fp_rights(FP.replace("Distributed Proofreaders Canada eBook", "Something Else").encode(), shelf, "kj-swamp-cat", "20110312")["fp_rights"].startswith("CHECK"),
      "a file without the Distributed Proofreaders header is refused")
check(fs.fp_rights(FP.replace("Faded Page eBook #20110312", "Faded Page ebook#20110312").encode(), shelf, "kj-swamp-cat", "20110312")["fp_rights"].startswith("ok"),
      "'ebook#' with no space is read too")
body = fs.fp_body(FPB)
check("Kjelgaard" not in body and "muskrats" in body, "the identity text starts after Faded Page's header")
body = fs.fp_body("This ebook was produced by Al Haines and Mark Akrigg\n\n\nWAR IS A RACKET\n".encode())
check(body.strip().startswith("WAR IS A RACKET"), "a producers' line with no link still ends the header")
jobs = fs.jobs_for({"fadedpage": {"s": ["20110312", "Swamp Cat"]}}, "x")
check(jobs == [("s", "Swamp Cat", "https://www.fadedpage.com/books/20110312/20110312.txt", ".txt", "fp")],
      "a fadedpage row fetches the book's UTF-8 text file")

print(f"fetch_shelf_test: {ok} checks passed")
