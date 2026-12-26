#!/usr/bin/env python3
"""Convert the GUTENBERG items of pipeline/<shelf>_shelf.json with the existing
convert_gutenberg_prose + contents_chapre (structure_texts.py, imported, not
modified) -- the same path the Chesterton shelf takes in structure_texts.main().

    python3 pipeline/convert_shelf_gutenberg.py <shelf>   # after fetch_shelf.py <shelf>

The companion of convert_shelf.py (which does a shelf's CCEL ThML). Reads
data/corpus/<shelf>/<slug>.txt; writes data/books/<slug>.json (gitignored)
atomically (temp + rename), skips books already built (rule 5), and makes unit
ids unique the way structure_texts.main() does (`~2` suffix). Headings come from
each book's own Contents; paragraphs run within a heading. A shelf row may add a
third element {"chapre": "<regex>"} for a book whose chapter lines the Contents
rule misses ("CHAPTER I.--A Tale of Two Clubs."); it is unioned with the
Contents rule. {"contents_only": true} uses only the book's own Contents, read
leniently (lenient_contents_chapre), without the ALL-CAPS fallback (a book whose
caps lines are part numbers or captions, not headings); {"chapre_only": "<regex>"}
replaces the rule outright (Lucas's letters: "LETTER 12" and nothing else);
{"levels": [...]} hands the book to convert_nested.py (Book > Part > Chapter),
with "start" and "front" passed through;
{"sub": "<regex>"} nests a second level (an essay's numbered sections, "III")
under the Contents titles, through convert_nested.py;
{"repeat_continues": true} runs the paragraph count on across a heading printed
twice in a row (continue_repeated_heading). Verse books go
through the same prose path, so a "paragraph" there is a stanza; the scheme's
honesty field already says headings are detected, not known.

Prints and writes stats only (units, headings found, bytes) to
data/corpus/<shelf>/<shelf>_convert_report.json (gitignored). It does NOT write
the committed data/books/manifest.json and does NOT touch data/uids/:
registering and minting are attended, single-writer steps.
Internet Archive items stay raw OCR (the Edwards precedent).

A shelf's FADEDPAGE items (Distributed Proofreaders Canada texts, 2026-12-25)
take the same path: their plain text is laid out like Gutenberg's. Faded Page's
own header (down to the producers' line) and its closing "[The end of ...]"
line, with a Transcriber's Notes block just before it, are not the book, so
they are cut here as Gutenberg's licence is cut by strip_boilerplate. The
book's `source.format` says "fadedpage-txt".
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from structure_texts import convert_gutenberg_prose, contents_chapre, strip_boilerplate
from convert_nested import convert_nested
import structure_texts as _st

_pg_strip = _st.strip_boilerplate

def strip_boilerplate(raw):
    """Gutenberg's licence (structure_texts.strip_boilerplate), and Faded Page's
    header and end line. A text with neither comes back unchanged."""
    raw = _pg_strip(raw)
    if not re.search(r"\* A Distributed Proofread\w* (?:Canada|US) e-?book \*", raw[:3000], re.I):
        return raw
    m = re.search(r"^This e-?book was produced by:?[^\n]*(?:\n[^\n]+){0,3}?(?:pgdpcanada\.net|pgdp\.net|fadedpage\.com)[^\n]*$"
                  r"|^This e-?book was produced by:?[^\n]*$", raw[:20000], re.I | re.M)
    if m:
        raw = raw[m.end():]
    m = re.search(r"^\s*\[(?:The )?end of .*\]\s*$", raw[-3000:], re.M | re.I)
    if m:
        raw = raw[:len(raw) - 3000 + m.start()] if len(raw) > 3000 else raw[:m.start()]
    tail = max(0, len(raw) - 6000)
    m = list(re.finditer(r"^\s*[=_*]*Transcriber[\u2019']?s?\s+Notes?:?[=_*]*\s*$", raw[tail:], re.M | re.I))
    if m:
        raw = raw[:tail + m[-1].start()]
    return raw

# convert_gutenberg_prose and contents_chapre read the name from structure_texts
_st.strip_boilerplate = strip_boilerplate

RE_CONTENTS_HEAD_LOOSE = re.compile(r"^\s*_?(TABLE OF )?CONTENTS\.?_?\s*$", re.I | re.M)
# A Contents line's page number, only when set off from the title by a space or
# leader. structure_texts._contents_key's tail rule takes a lower-case roman page
# number with no separator, so it eats the end of any title ending in c/i/l/v/x
# ("The Mice in Council" -> "The Mice in Coun", "The Cock and the Jewel" -> "...Jewe")
# and that heading is never found in the body. Kept here, not fixed there:
# structure_texts.py is not this lane's to edit (reported for Adam, 2026-10-02).
# Likewise a leading number only when a space or stop follows it: the house rule,
# case-blind, reads the "Li" of "Lion and the Mouse" as a roman numeral.
RE_CONTENTS_NUM_SEP = re.compile(r"^(?:CHAPTER|CHAP\.)?\s*(?:(?:[IVXLC]+|\d+)(?=[\s.:)]))?\s*[.:)]?\s*", re.I)
RE_CONTENTS_TAIL_SEP = re.compile(r"(?:[\s.~_*\u00b7\u2026]+(?:\d+|[ivxlc]+))?[\s.~_*\u00b7\u2026]*$")

def _lenient_key(line):
    t = RE_CONTENTS_NUM_SEP.sub("", line.strip(), count=1)
    return RE_CONTENTS_TAIL_SEP.sub("", t).strip(" .:-\u2014")

def lenient_contents_chapre(path):
    """contents_chapre's idea, made forgiving, for {"contents_only": true} books:
    the Contents may be set in _italics_, and a title's punctuation and hyphens
    may differ between Contents and body ("CINDERELLA; OR," / "CINDERELLA, OR";
    "RIDING-HOOD" / "RIDING HOOD"), so only the letters and digits of each title
    must match, in order. No ALL-CAPS fallback. None if no Contents is found."""
    raw = strip_boilerplate(open(path, encoding="utf-8", errors="replace").read())
    m = RE_CONTENTS_HEAD_LOOSE.search(raw)
    if not m:
        return None
    keys, blank_run = [], 0
    for line in raw[m.end():].splitlines()[:400]:
        if not line.strip():
            blank_run += 1
            if blank_run >= 4 and keys:
                break
            continue
        blank_run = 0
        if len(line.strip()) > 80 and keys and not re.search(r"\d\s*$", line):
            break
        k = _lenient_key(line.replace("_", " "))
        if k.upper() in ("PAGE", "CHAPTER", "CONTENTS") or not re.search(r"[A-Za-z]{3}", k):
            continue
        if 3 <= len(k) <= 80:
            keys.append(k)
    toks = {tuple(re.findall(r"[A-Za-z0-9]+", k)) for k in keys}
    alts = sorted((r"[\W_]*".join(t) for t in toks if t), key=len, reverse=True)
    if not alts:
        return None
    return (r"(?i:[\W_]*(?:CHAPTER\s+)?(?:[IVXLC]+|\d+)?\s*[.:)]?[\W_]*(?:"
            + "|".join(alts) + r")[\W_\d]*)$")

def continue_repeated_heading(book):
    """{"repeat_continues": true}: a heading printed twice in a row (Kipling sets a
    story's title over its verse epigraph and again over the story) is one section,
    not two. The paragraph count runs on across the repeat instead of restarting,
    so the story's paragraphs are `KAA'S HUNTING, par. 8`, not a second par. 1."""
    prev_head, last = None, 0
    for u in book["units"]:
        if ", par. " not in u["ref"]:
            prev_head = None
            continue
        head, n = u["ref"].rsplit(", par. ", 1)
        n = int(n)
        if head == prev_head and n <= last:      # the count restarted under the same heading
            n = last + 1
            u["ref"] = f"{head}, par. {n}"
            u["id"] = u["id"].rsplit(".", 1)[0] + f".{n}"
        prev_head, last = head, n

def main():
    if len(sys.argv) < 2:
        sys.exit("usage: convert_shelf_gutenberg.py <shelf>")
    name = sys.argv[1]
    shelf = json.load(open(os.path.join(HERE, f"{name}_shelf.json"), encoding="utf-8"))
    author = shelf.get("_author", name)
    src = os.path.join(HERE, "..", "data", "corpus", name)
    out = os.path.join(HERE, "..", "data", "books")
    os.makedirs(out, exist_ok=True)
    stats = {}
    rows = [(s, r, "gutenberg") for s, r in shelf.get("gutenberg", {}).items()] + \
           [(s, r, "fadedpage") for s, r in shelf.get("fadedpage", {}).items()]
    for slug, row, kind in rows:
        path, dest = os.path.join(src, slug + ".txt"), os.path.join(out, slug + ".json")
        if not os.path.exists(path):
            stats[slug] = {"status": "not fetched"}; print(slug, "not fetched"); continue
        if os.path.exists(dest):
            book = json.load(open(dest, encoding="utf-8"))
        else:
            chapre = contents_chapre(path)
            opts = row[2] if len(row) > 2 and isinstance(row[2], dict) else {}
            if opts.get("contents_only"):     # the book's own Contents, leniently, no caps fallback
                chapre = lenient_contents_chapre(path) or chapre
            if opts.get("chapre"):     # per-book heading rule, unioned with the Contents one
                chapre = f"(?:{opts['chapre']})|{chapre}"
            if opts.get("chapre_only"):  # per-book heading rule that REPLACES the Contents one
                chapre = opts["chapre_only"]
            # an illustration placeholder is never a heading (a Contents of plates can
            # list them, and illustrated transcriptions put one on every page)
            chapre = rf"(?!\[?Illustration)(?:{chapre})"
            if opts.get("sub"):          # essays from the Contents, each with numbered sections
                # the outer rule is the book's heading rule as built above, minus anything
                # the inner rule claims (a bare "III" is CAPS_HEADING-shaped)
                opts = {**opts, "levels": [{"re": rf"(?!(?:{opts['sub']}))(?:{chapre})"}, {"re": opts["sub"]}]}
            if opts.get("levels"):       # Book > Part > Chapter: convert_nested.py
                book = convert_nested(path, slug, row[1], author, opts["levels"], opts.get("start"),
                                      opts.get("front", False))
            else:
                book = convert_gutenberg_prose(path, slug, row[1], author, chapre)
            if opts.get("repeat_continues"):
                continue_repeated_heading(book)
            if kind == "fadedpage":
                book["source"]["format"] = "fadedpage-txt"
            seen = {}
            for u in book["units"]:
                if u["id"] in seen:
                    seen[u["id"]] += 1
                    u["id"] = f"{u['id']}~{seen[u['id']]}"
                else:
                    seen[u["id"]] = 1
            with open(dest + ".tmp", "w", encoding="utf-8") as f:
                json.dump(book, f, ensure_ascii=False)
            os.replace(dest + ".tmp", dest)
        units = book.get("units", [])
        heads = {u["ref"].rsplit(", par.", 1)[0] for u in units if ", par." in u["ref"]}
        s = {"status": "built", "units": len(units), "headings": len(heads),
             "chars": sum(len(u["text"]) for u in units)}
        stats[slug] = s
        print(slug, s, flush=True)
    rep = os.path.join(src, f"{name}_convert_report.json")
    if os.path.isdir(src):
        json.dump(stats, open(rep + ".tmp", "w"), indent=1)
        os.replace(rep + ".tmp", rep)
    built = [s for s in stats.values() if s["status"] == "built"]
    print(f"{len(built)} built, {sum(s['units'] for s in built)} units, "
          f"{sum(1 for s in built if s['headings'] == 0)} with no heading detected")
    return stats

if __name__ == "__main__":
    main()
