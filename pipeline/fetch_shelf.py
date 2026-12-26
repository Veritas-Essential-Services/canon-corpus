#!/usr/bin/env python3
"""Fetch every text named in pipeline/<shelf>_shelf.json (generalised fetch_edwards.py).

    python3 pipeline/fetch_shelf.py <shelf>          # e.g. jowett-plato, from canon-corpus root
    python3 pipeline/fetch_shelf.py <shelf> --verify # re-check files on disk: right book?
Writes data/corpus/<shelf>/<slug>.(xml|txt) and <shelf>_fetch_report.json.
Resumable: a file already on disk is kept. A fetch that fails is REPORTED,
never written as an empty file (a failed measurement stored as a value reads
as data). Internet Archive items are the OCR text layer (<id>_djvu.txt), raw
and unconverted; each is checked for its title words and a plausible size.
Gutenberg items are checked for the COPYRIGHTED marker (rights gate, CLAUDE.md).

Shelf shape (same as edwards_shelf.json): "ccel", "gutenberg", "internet_archive"
dicts of slug -> [id, title, ...extra]. Optional "_ccel_author": "e/edwards"
gives the CCEL author path; an internet_archive row may carry a third element,
the item's text file name, when it is not <id>_djvu.txt; without it, the shelf name is used (first letter /
name). A CCEL entry's id may itself be a full "x/author/work" path. Optional
"_name_words": words to skip in the title check (the author's name).

Optional, added 2026-10-02 after review (all backward compatible; a shelf
without them behaves as before):
  "_surname": ["edwards", ...]   the author's (or translator's) surname, as
      whole words; one must appear in the text. Without it the old test runs:
      any `_name_words` entry as a substring, which "john" or "law" passes.
  "_surname_by_slug": {slug: [...]}  on a shelf holding several authors,
      the names THIS item must show, in place of the shelf-wide `_surname`
      (which any one author's name would pass). Added 2026-10-03.
      A bare surname that is also a common English word ("hall", "ken";
      COMMON_WORD_SURNAMES) is never matched on its own: list a multi-word
      form beside it, or the shelf stops at load (2026-10-03).
  "_translators": {slug: "Constable"}  the translator claimed for an item;
      a Gutenberg header naming someone else, or a text that never names
      them, is refused as a MISMATCH.
  "_rights_checked": {slug: reason}  keeps an archive.org item the rights
      gate would refuse (published 1930 or later, or a lending-library
      scan) after a person has read its title page.
  "standard_ebooks": {slug: ["<author>/<book>", title]}  a Standard Ebooks
      production, fetched as its single-page XHTML (2026-10-10, for books that
      entered the US public domain too recently for Gutenberg, e.g. Ransome's
      Swallows and Amazons). SE releases only what it believes is US public
      domain: a book still in US copyright has no text page (404), so the
      fetch fails rather than writing anything. Its imprint must carry SE's
      CC0 dedication and its "believed to be in the United States public
      domain" line, or the rights gate refuses it (se_rights). The sources SE
      names (transcription, page scans) are recorded with the check. SE
      modernizes spelling: a shelf should say so in its `_about`.
  "tcp": {slug: ["A20897", title]}  an EEBO-TCP transcription (TEI P5),
      hand-keyed twice from the first edition's page images (2026-11-03, for
      black-letter books whose OCR is unusable: Pisan's City of Ladies, San
      Pedro's Castell of Love). The identity check reads the book's own text
      (the <text> element), not TCP's header, so a header that names the
      author cannot pass a text that never does. The rights gate requires
      the file's <availability> to state CC0 (tcp_rights); TCP's author,
      date and keyed-gap counts are recorded with the check.
  "fadedpage": {slug: ["20150220", title]}  a Faded Page (Distributed
      Proofreaders Canada) transcription, fetched as its UTF-8 text file
      (2026-12-25, for 1931-63 US books never renewed: Adam wants digital text,
      not scans). Faded Page posts what is public domain in CANADA and says so
      in every file; it makes no claim for the US. So the rights gate refuses
      an item unless the shelf carries US evidence for it (`_nonrenewal` or
      `_rights_checked`), and records the file's own first-publication date
      and eBook number (fp_rights). The identity check reads the book's text
      after Faded Page's header (fp_body), so the header's "Author:" line
      cannot pass a text that never names its author. Faded Page asks to be
      contacted before the text is changed or used commercially: noted in the
      shelf's `_about`.
  "wikisource": {slug: ["Page title", revid, title]}  an English Wikisource
      page, PINNED to one revision (2026-12-26, for short pieces no Gutenberg
      or TCP text holds: hymns, documents, speeches). Adam wants digital text,
      not scans; Wikisource is volunteers' transcription, most of it proofread
      against a scan. The fetch reads that revision twice: its wikitext (for
      the licence template and the {{header}}'s year) and its rendered HTML
      (the text, with transcluded Page: proofs resolved), and writes plain
      text (ws_text) under a short provenance header. The rights gate (ws_rights)
      requires a {{PD-...}} licence template on the page AND US evidence: a
      header year of 1930 or earlier, a PD-US/PD-USGov/PD-old template, or a
      `_rights_checked` / `_nonrenewal` entry. The page's proofreading level
      is not read; the header names the revision so anyone can look.
  "_opens": {slug: "2027-01-01"}  the day the item enters the US public domain
      (2026-12-24, for the 1931 books). Before that day NOTHING is asked of the
      network for it: the run prints "waits until <day>" and goes on. The day
      is reckoned at UTC-10, so a server on UTC cannot open a book on the
      evening of 31 December, while its copyright still runs. On and after the
      day the rights gate accepts a printing no newer than the year that day
      frees (the day's year - 96); a later or undated printing still needs
      `_rights_checked`.
  "_read_first": {slug: what to look for}  an item whose catalogue record cannot
      be trusted to say which printing it is: refused, day or no day, until a
      person has read its title page and listed it in `_rights_checked`.
  "_sha1": {slug: sha1}  archive.org's own checksum of the file named, copied
      from the item's catalogue record; a file that differs is refused.
  "_pictures": {slug: [ia id, title, file, sha1]}  a scan wanted for its page
      images, not its words (picture books): fetched only with --pictures, under
      the same `_opens`, `_read_first`, rights and sha1 gates.
  --plan  prints what a run would do today, item by item, and asks nothing of
      the network. --plan --today 2027-01-01 pretends the day, for a rehearsal;
      --today is refused without --plan.
  --verify --record writes "_checks" into the shelf (committed): per item,
      what the identity, rights-line and translator checks found, so the
      evidence outlives the gitignored fetch report.
The item's own identifier is removed from the text before any check: Google
and IA scans often print it in the OCR, which let "ryle" pass for a tract
that never names Ryle.
"""
import datetime, gzip, hashlib, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
UA = {"User-Agent": "Canon-Corpus/0.1 (personal library research)"}

def get(url, tries=5):
    headers = UA
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=180) as r:
                data = r.read()
            # Some Gutenberg files exist only gzip-encoded and answer a plain
            # request with HTTP 406 (PG 7825); those are asked for again
            # accepting gzip, and decompressed here.
            return gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data
        except urllib.error.HTTPError as e:
            err = e
            if e.code == 406 and headers is UA:
                headers = {**UA, "Accept-Encoding": "gzip"}
                continue
            time.sleep(2 ** i)
        except Exception as e:
            err = e
            time.sleep(2 ** i)
    raise RuntimeError(f"{url}: {err}")

def _pat(phrase):
    """A surname or phrase as whole words; spaces match any run of spaces or
    hyphens (OCR line breaks), an apostrophe is optional (M'Cheyne)."""
    words = [re.escape(w).replace("'", "['\u2019\u2018`]?") for w in phrase.lower().split()]
    return re.compile(r"(?<![a-z])" + r"[\s\-]+".join(words) + r"(?![a-z])")

def _scrub(data, ident):
    full = data.decode("utf-8", "replace").lower() if isinstance(data, bytes) else data.lower()
    if ident:
        for v in {ident.lower(), ident.lower().replace("_", " ")}:
            full = full.replace(v, " ")
    return full

# Surnames that are also ordinary English words (lane A, 2026-10-03). As a
# bare whole word, "hall" or "ken" is found in nearly every book, so the
# author check would pass on anything and the gate would rest on title words
# alone. A shelf may still list such a word, but only beside a multi-word
# form ("joseph hall", "bishop hall"); the bare word is then never used to
# match, and a shelf whose only forms are bare common words stops at load.
COMMON_WORD_SURNAMES = frozenset("""
    bacon baker barrow bates bishop black bridge bridges brown burns butler
    church cook dean field fuller gale gay gill gray green grant hall henry
    hill hood hooker hope hunt james jay jewel ken king lamb lane law love
    mason more page palmer pope price prior rich rose skinner smith swift
    taylor ward wells white wood young
    barker clay hale herbert lang morris newman porter sidney swan waters way
    trench
""".split())

def _usable(surnames):
    """The surname forms the gate may match on: never a bare common word."""
    return [n for n in surnames or [] if len(n.split()) > 1 or n.lower() not in COMMON_WORD_SURNAMES]

def check_surnames(shelf):
    """Stop at load on a name list the gate could not use: one whose every
    form is a bare common English word. Returns the problems found."""
    lists = {"_surname": shelf.get("_surname")}
    lists.update({f"_surname_by_slug[{k}]": v for k, v in shelf.get("_surname_by_slug", {}).items()})
    bad = []
    for where, names in lists.items():
        if names and not _usable(names):
            bad.append(f"{where} {names}: every form is a bare common English word; "
                       f"add a multi-word form such as \"joseph hall\" or \"bishop hall\"")
    return bad

def shared_name_forms(name, shelf, here=None):
    """Name forms this shelf matches on that another shelf also claims (lane A,
    2026-10-03, after review). Father and son, or two men of one name, cannot
    be told apart by such a form: "hodge" passes Charles Hodge's text on
    A. A. Hodge's shelf and back again. Printed as a NOTE at load, never a
    stop, so no existing shelf breaks; the fix is a distinguishing form."""
    here = here or HERE
    mine = {n.lower() for v in [shelf.get("_surname")] + list(shelf.get("_surname_by_slug", {}).values())
            for n in _usable(v)}
    shared = {}
    for f in sorted(os.listdir(here)):
        if not f.endswith("_shelf.json") or f == f"{name}_shelf.json":
            continue
        try:
            other = json.load(open(os.path.join(here, f), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        theirs = {n.lower() for v in [other.get("_surname")] + list(other.get("_surname_by_slug", {}).values())
                  for n in _usable(v)}
        for n in sorted(mine & theirs):
            shared.setdefault(n, []).append(f[:-len("_shelf.json")])
    return shared

def check_identity(r, data, key, names, kind, override=None, surname=None, ident=None,
                   translator=None):
    """Run every identity check, then refuse on any miss an override does not
    cover (fixed 2026-10-03: it used to raise at the FIRST miss, so an
    `_identity_checked` excuse for the author silently skipped the translator
    and title checks after it). An override covers only the miss it names:
    a dict {"author": reason, "title": reason} names its kinds; a plain string
    (every override written before this fix) covers the first author-or-title
    miss, the one it was written for, since nothing after it was ever checked.
    No override ever covers the translator."""
    misses = _check_identity(r, data, key, names, kind, surname, ident, translator)
    if not misses:
        return
    if isinstance(override, dict):
        covered = {k: v for k, v in override.items() if k in ("author", "title")}
    elif override:
        first = next((k for k, _ in misses if k != "translator"), None)
        covered = {first: override} if first else {}
    else:
        covered = {}
    left = [m for k, m in misses if k not in covered]
    if left:
        raise RuntimeError("; ".join(left))
    r["identity_override"] = "; ".join(f"{m} -- kept: {covered[k]}" for k, m in misses)

def _check_identity(r, data, key, names, kind, surname=None, ident=None, translator=None):
    """Refuse a scan that is not the book the shelf names (lane A, 2026-10-02).
    The title words are looked for in the WHOLE text, not just the head (title
    pages are often lost to OCR); the author's name words (`_name_words`) must
    appear somewhere. None of the title words anywhere, or no author name at
    all, is a miss: the file is not written and the item is reported FAILED as
    a MISMATCH. Some but not all title words found is kept and flagged
    `title_weak` for a human to look at. Shelves without `_name_words`, and
    titles with no checkable word, skip the respective test.
    A title with only ONE checkable word (often an editor's name, as in
    "Works, Dwight ed., vol. 2") is too thin to refuse on: a miss there is
    flagged `title_weak`, not refused. A slug listed in the shelf's
    `_identity_checked` was confirmed another way (content counts, a look by
    eye): the misses it covers (see check_identity) are kept, flagged
    `identity_override`, and the reason recorded.
    Returns every miss as (kind, message), kind in author/translator/title."""
    full = _scrub(data, ident)
    misses = []
    seen = {w: (w in full) for w in key}
    r["title_words_in_text"] = seen
    if surname:
        r["name_check"] = "surname"
        r["author_seen"] = next((n for n in _usable(surname) if _pat(n).search(full)), None)
        if not r["author_seen"]:
            misses.append(("author", f"MISMATCH: surname {surname} never appears as a word in the {kind} text"))
    elif names:
        r["name_check"] = "legacy: any _name_words substring"
        r["author_seen"] = any(n in full for n in names)
        if not r["author_seen"]:
            misses.append(("author", f"MISMATCH: no author name {sorted(names)} anywhere in the {kind} text"))
    if translator:
        r["translator_claimed"] = translator
        r["translator_in_text"] = bool(_pat(translator).search(full))
        if not r["translator_in_text"]:
            misses.append(("translator", f"MISMATCH: claimed translator {translator!r} never named in the {kind} text"))
    if len(key) >= 2 and not any(seen.values()):
        misses.append(("title", f"MISMATCH: none of the title words {key} anywhere in the {kind} text"))
    elif key and not all(seen.values()):
        r["title_weak"] = True
    return misses

LENDING = {"inlibrary", "printdisabled", "lendinglibrary"}  # not "internetarchivebooks": IA's own scans, PD ones included

def us_today(now=None):
    """The date in Hawaii (UTC-10), the last of the fifty states to reach a new
    year: a book is out of US copyright once this says so."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    return now.astimezone(datetime.timezone(datetime.timedelta(hours=-10))).date().isoformat()

def waits(shelf, slug, today=None):
    """The day this item opens, if it has not come; else None."""
    day = shelf.get("_opens", {}).get(slug)
    if day is not None and not re.fullmatch(r"\d{4}-\d\d-\d\d", str(day)):
        raise ValueError(f"_opens[{slug!r}] is not a day: {day!r}")     # a typo must not read as open
    return day if day and day > (today or us_today()) else None

def free_through(shelf, slug):
    """The last year whose books were free on the item's day: 2030-01-01 frees 1934."""
    day = shelf.get("_opens", {}).get(slug)
    return int(day[:4]) - 96 if day else 1929

def check_sha1(shelf, slug, data):
    want = shelf.get("_sha1", {}).get(slug)
    got = hashlib.sha1(data).hexdigest()
    if want and got != want:
        raise RuntimeError(f"sha1 {got[:12]}... is not the shelf's {want[:12]}...; the archive's file changed: look before taking it")

def ia_gate(shelf, slug, ident):
    """Raise unless this archive.org item may be taken; return its rights record."""
    why = shelf.get("_read_first", {}).get(slug)
    if why and slug not in shelf.get("_rights_checked", {}):
        raise RuntimeError(f"RIGHTS: read the title page first ({why}), then list the slug in _rights_checked")
    rec = ia_rights(ident, free_through(shelf, slug))
    if not rec["ia_rights"].startswith("ok") and slug not in shelf.get("_rights_checked", {}):
        raise RuntimeError(f"RIGHTS: {rec['ia_rights']}; read the title page, then list the slug in _rights_checked")
    return rec

def ia_rights(ident, through=1929):
    """The rights gate for an archive.org item, from its catalogue record. A
    published year of 1930 or later, or a lending-library collection (the
    controlled-lending scans of in-copyright books), is flagged CHECK; the
    caller refuses a new fetch on it unless `_rights_checked` names the slug.
    The caller refuses anything that is not "ok" (fixed 2026-10-03: an
    unreachable catalogue used to read "unchecked" and slip past a gate that
    only refused "CHECK"). The latest year on the record decides: "1965
    [c1890]" is a 1965 printing, not an 1890 one (it used min, 2026-10-03).
    `through`: the last year taken as free (1929, the gate's old line, unless
    the shelf's `_opens` gives the item a later one)."""
    rec = {"ia_rights": "unchecked"}
    try:
        m = json.loads(get(f"https://archive.org/metadata/{ident}/metadata", tries=3))["result"]
    except Exception as e:
        rec["ia_rights"] = f"unchecked: catalogue not reachable ({str(e)[:60]})"
        return rec
    date = str(m.get("date") or "")
    cols = m.get("collection") or []
    cols = [cols] if isinstance(cols, str) else cols
    # "186-?" (decade known, year not) counts as its decade's first year
    years = [int(y.replace("-", "0").replace("?", "0"))
             for y in re.findall(r"(?<!\d)(1[4-9]\d[\d\-?]|20\d\d)(?!\d)", date)]
    rec.update({"ia_date": date or None,
                "ia_possible_copyright_status": m.get("possible-copyright-status"),
                "ia_lending": sorted(set(cols) & LENDING) or None})
    why = []
    if years and max(years) > through:
        why.append(f"published {max(years)}")
    if not years:
        why.append("no date on the record")
    if rec["ia_lending"]:
        why.append("lending-library scan")
    rec["ia_rights"] = ("CHECK: " + "; ".join(why)) if why else f"ok: published {max(years)}"
    return rec

CCEL_TERMS = ("CCEL asks that some of its prepared editions not be used commercially "
              "(CLAUDE.md rule 6); republishing waits on Adam's ruling")

def ccel_rights(data):
    t = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
    m = re.findall(r"<DC\.Rights[^>]*>(.*?)</DC\.Rights>", t, re.S)
    # the printed edition CCEL keyed from (2026-10-03): often a later reprint
    # (Lightfoot's 1891 Apostolic Fathers from Baker's 1956), which DC.Rights
    # never mentions. Recorded, not refused: the reprint may add nothing, but
    # a person should look when the year is 1930 or later.
    src = re.search(r"<printSourceInfo>.*?<published>(.*?)</published>", t[:30000], re.S)
    src = re.sub(r"\s+", " ", src.group(1)).strip() if src else None
    years = [int(y) for y in re.findall(r"(?<!\d)(1[5-9]\d\d|20\d\d)(?!\d)", src or "")]
    return {"ccel_dc_rights": " / ".join(x.strip() for x in m if x.strip()) or None,
            "ccel_copyright_comment": "Copyright Christian Classics Ethereal Library" in t[:5000],
            "ccel_print_source": src or None,
            "ccel_print_source_check": bool(years) and max(years) >= 1930,
            "ccel_terms": CCEL_TERMS}

def se_rights(data):
    """The rights gate for a Standard Ebooks production (2026-10-10): its
    imprint and uncopyright pages must state the CC0 dedication and that the
    source text is believed to be US public domain. "ok" or "CHECK: <why>".
    The scan and transcription SE worked from are recorded, so a person can
    see which printing the text was keyed from."""
    t = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
    imp = re.search(r'<section[^>]*id="imprint".*?</section>', t, re.S)
    unc = re.search(r'<section[^>]*id="uncopyright".*?</section>', t, re.S)
    back = (imp.group(0) if imp else "") + (unc.group(0) if unc else "")
    flat = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", back)).lower()
    why = []
    if "cc0" not in flat:
        why.append("no CC0 dedication")
    if "united states public domain" not in flat:
        why.append("no US public-domain statement")
    srcs = sorted(set(re.findall(r'href="(https?://(?:www\.)?(?:archive\.org|fadedpage\.com|gutenberg\.org|hathitrust\.org|books\.google\.[a-z.]+)[^"]*)"',
                                 imp.group(0) if imp else "")))
    return {"se_rights": ("CHECK: " + "; ".join(why)) if why else "ok: CC0 production, source believed US public domain",
            "se_sources": srcs or None}

# Faded Page files vary: "eBook"/"ebook", DP Canada or DP US, markup round the
# header labels ("_Title:_"), pgdpcanada.net or pgdp.net in the producers' line
FP_HEAD = re.compile(r"\* A Distributed Proofread\w* (?:Canada|US) e-?book \*", re.I)
FP_PRODUCED = re.compile(r"^This e-?book was produced by:?[^\n]*(?:\n[^\n]+){0,3}?(?:pgdpcanada\.net|pgdp\.net|fadedpage\.com)[^\n]*$"
                         r"|^This e-?book was produced by:?[^\n]*$", re.I | re.M)

def fp_body(data):
    """A Faded Page text after its header (the block that ends with the
    producers' line naming pgdpcanada.net): the book's own words."""
    t = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
    m = FP_PRODUCED.search(t[:20000])
    return t[m.end():] if m else t

def fp_rights(data, shelf, slug, pid):
    """The rights gate for a Faded Page text (2026-12-25). The file says the
    work is public domain in Canada and may not be elsewhere; the US question
    is answered on the shelf (`_nonrenewal` evidence, or `_rights_checked`),
    never by Faded Page. Records the file's eBook number (must be the row's)
    and its date of first publication."""
    head = (data[:20000].decode("utf-8", "replace") if isinstance(data, bytes) else data[:20000])
    why = []
    if not FP_HEAD.search(head):
        why.append("no Distributed Proofreaders header")
    m = re.search(r"Faded Page e-?book\s*#\s*(\w+)", head, re.I)
    num = m.group(1) if m else None
    if num != str(pid):
        why.append(f"eBook number {num!r} is not the row's {pid!r}")
    m = re.search(r"^[_*=]?Date of first publication:[_*=]?\s*(.+?)\s*$", head, re.M | re.I)
    first = m.group(1) if m else None
    us = shelf.get("_nonrenewal", {}).get(slug) or shelf.get("_rights_checked", {}).get(slug)
    if not us:
        why.append("Faded Page claims only Canadian public domain: give US evidence in _nonrenewal or _rights_checked")
    return {"fp_rights": ("CHECK: " + "; ".join(why)) if why else "ok: US status on the shelf; Faded Page header and number match",
            "fp_ebook": num, "fp_first_published": first}

def pg_rights(data, r, claimed=None):
    head = data[:20000].decode("utf-8", "replace") if isinstance(data, bytes) else data[:20000]
    r["pg_copyrighted"] = "copyrighted project gutenberg" in head.lower()
    # a header naming several translators continues on indented lines
    # (PG 66350: "Translator: George Chapman" / "        Sir Charles Abraham Elton")
    m = re.search(r"^Translators?:[ \t]*(.+(?:\r?\n[ \t]+\S.*)*)", head, re.M)
    r["pg_translator"] = "; ".join(x.strip() for x in m.group(1).splitlines() if x.strip()) if m else None
    if claimed and r["pg_translator"]:
        # whole words, never a substring ("long" must not match "Longfellow")
        r["translator_match"] = bool(_pat(claimed).search(r["pg_translator"].lower()))
    return r

def tcp_rights(data):
    """The rights gate for an EEBO-TCP file: its <availability> must give the
    CC0 dedication. Also records what TCP says the book is (author, date) and
    how many places the keyers marked as unread (<gap>), so nothing is
    mistaken for a complete text."""
    t = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
    av = re.search(r"<availability.*?</availability>", t, re.S)
    av = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", av.group(0))) if av else ""
    head = t[:t.find("<text")] if "<text" in t else t[:20000]
    au = [re.sub(r"\s+", " ", a).strip() for a in re.findall(r"<author>(.*?)</author>", head, re.S)]
    dt = re.findall(r"<date>(.*?)</date>", head, re.S)
    return {"tcp_rights": "ok: CC0 1.0 (TCP availability statement)" if "creativecommons.org/publicdomain/zero" in t[:60000] or "Creative Commons 0" in av
                          else "CHECK: no CC0 statement in <availability>",
            "tcp_author": au[:3] or None, "tcp_dates": [d.strip() for d in dt[:3]] or None,
            "tcp_gaps": len(re.findall(r"<gap\b", t)),
            "tcp_gaps_illegible": len(re.findall(r'<gap\b[^>]*reason="illegible"', t))}

def tcp_body(data):
    """The book's own words: the <text> element with its markup removed."""
    t = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
    i = t.find("<text")
    return re.sub(r"<[^>]+>", " ", t[i:] if i >= 0 else t)

WS_API = "https://en.wikisource.org/w/index.php"

def ws_urls(row):
    """The pinned revision's wikitext and rendered HTML."""
    return (f"{WS_API}?oldid={int(row[1])}&action=raw",
            f"{WS_API}?oldid={int(row[1])}&action=render")

def ws_rights(wikitext, shelf, slug):
    """The rights gate for a Wikisource page (2026-12-26): a PD licence
    template on the page, and a reason it is public domain in the US."""
    w = wikitext.decode("utf-8", "replace") if isinstance(wikitext, bytes) else wikitext
    lic = sorted(set(m.strip() for m in re.findall(r"\{\{\s*(PD-[^|}]+)", w, re.I)))
    m = re.search(r"\|\s*year\s*=\s*(\d{3,4})", w)
    year = int(m.group(1)) if m else None
    why = []
    if not lic:
        why.append("no {{PD-...}} licence template on the page")
    us = (year is not None and year <= 1930) \
        or any(re.match(r"PD-(old|US|USGov|1923|1996|anon-1923|old-\d+)", x, re.I) for x in lic) \
        or shelf.get("_rights_checked", {}).get(slug) or shelf.get("_nonrenewal", {}).get(slug)
    if not us:
        why.append(f"no US evidence (header year {year}, licences {lic}): give it in _rights_checked or _nonrenewal")
    return {"ws_rights": ("CHECK: " + "; ".join(why)) if why else "ok: PD licence template and US evidence",
            "ws_licence": lic or None, "ws_year": year}

def ws_text(html, title, row):
    """Plain text from Wikisource's rendered HTML: lines kept as the page
    breaks them, the editors' notes, page numbers and licence boxes dropped."""
    import html as _h
    t = html.decode("utf-8", "replace") if isinstance(html, bytes) else html
    for pat in (r"<style.*?</style>", r"<script.*?</script>", r"<sup[^>]*reference.*?</sup>",
                r"<span[^>]*(?:pagenum|ws-pagenum)[^>]*>.*?</span>",
                r'<div[^>]*(?:licenseContainer|licenceContainer)[^>]*>.*$',
                r'<[^>]*class="[^"]*(?:ws-noexport|ws-header|mw-editsection|reference|navbox)[^"]*"[^>]*>.*?</(?:div|table|span|ol)>'):
        t = re.sub(pat, " ", t, flags=re.S | re.I)
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"</(?:p|div|h\d|li|tr|dd|dt|blockquote|pre)>", "\n\n", t, flags=re.I)
    t = _h.unescape(re.sub(r"<[^>]+>", "", t)).replace("\u00a0", " ")
    lines = [l.rstrip() for l in t.splitlines()]
    out, blank = [], 0
    for l in lines:
        blank = blank + 1 if not l.strip() else 0
        if blank <= 1:
            out.append(l)
    body = "\n".join(out).strip() + "\n"
    head = (f"Wikisource: {row[0]}\nRevision: {int(row[1])} "
            f"(https://en.wikisource.org/w/index.php?oldid={int(row[1])})\nTitle: {title}\n\n")
    return (head + body).encode("utf-8")

def surname_for(shelf, slug):
    """The names an item must show: its own `_surname_by_slug` entry when the
    shelf gives one, else the shelf-wide `_surname`."""
    return shelf.get("_surname_by_slug", {}).get(slug) or shelf.get("_surname")

def checks_for(slug, kind, data, url, shelf, key, names, ident):
    """Everything --record commits for one item (no body text, only findings)."""
    r = {"kind": kind, "checked": time.strftime("%Y-%m-%d")}
    try:
        check_identity(r, tcp_body(data) if kind == "tcp" else fp_body(data) if kind == "fp" else data, key, names, kind,
                       shelf.get("_identity_checked", {}).get(slug),
                       surname_for(shelf, slug), ident, shelf.get("_translators", {}).get(slug))
        r["identity"] = ("identity_override" if r.get("identity_override")
                         else "title_weak" if r.get("title_weak") else "ok")
    except RuntimeError as e:
        r["identity"] = str(e)
    for k in ("title_words_in_text", "identity_override"):
        r.pop(k, None)
    if kind == "gutenberg":
        pg_rights(data, r, shelf.get("_translators", {}).get(slug))
    elif kind == "ccel":
        r.update(ccel_rights(data))
    elif kind == "tcp":
        r.update(tcp_rights(data))
    elif kind == "fp":
        r.update(fp_rights(data, shelf, slug, shelf["fadedpage"][slug][0]))
    elif kind == "ws":
        r.update(ws_rights(get(ws_urls(shelf["wikisource"][slug])[0]), shelf, slug))
    elif kind == "se":
        r.update(se_rights(data))
        if slug in shelf.get("_rights_checked", {}):
            r["rights_override"] = shelf["_rights_checked"][slug]
    elif kind == "ia":
        r.update(ia_rights(ident, free_through(shelf, slug)))
        if slug in shelf.get("_rights_checked", {}):
            r["rights_override"] = shelf["_rights_checked"][slug]
    return r

def verify(name, shelf, out, skip, names, record=False):
    """--verify: re-run the identity check over files already on disk."""
    bad, flagged, checks = [], [], {}
    for slug, title, url, ext, kind in jobs_for(shelf, name):
        dest = os.path.join(out, slug + ext)
        if not os.path.exists(dest):
            continue
        key = [w for w in re.findall(r"[a-z]{5,}", re.sub(r"\(.*?\)", "", title).lower()) if w not in skip][:2]
        ident = ident_of(shelf, slug, kind)
        data = open(dest, "rb").read()
        if record:
            c = checks_for(slug, kind, data, url, shelf, key, names, ident)
            checks[slug] = c
            flag = c["identity"]
            if flag not in ("ok", "title_weak", "identity_override"):
                bad.append(slug)
            rights = c.get("ia_rights", "") or c.get("se_rights", "") or c.get("tcp_rights", "") or c.get("fp_rights", "") or c.get("ws_rights", "")
            if (c["kind"] in ("ia", "se", "tcp", "fp", "ws") and not rights.startswith("ok") and not c.get("rights_override")) \
                    or c.get("pg_copyrighted") \
                    or c.get("translator_match") is False:
                flagged.append(slug)
                flag += f" | RIGHTS {rights or c.get('pg_translator')}"
            if c.get("ccel_print_source_check"):
                flag += f" | NOTE CCEL keyed from {c['ccel_print_source']!r}: look before republishing"
            print(slug, flag, flush=True)
            continue
        r = {}
        try:
            check_identity(r, tcp_body(data) if kind == "tcp" else fp_body(data) if kind == "fp" else data, key, names, kind, shelf.get("_identity_checked", {}).get(slug),
                           surname_for(shelf, slug), ident, shelf.get("_translators", {}).get(slug))
            flag = ("identity_override" if r.get("identity_override")
                    else "title_weak" if r.get("title_weak") else "ok")
        except RuntimeError as e:
            flag = str(e)
            bad.append(slug)
        print(slug, flag, flush=True)
    if record:
        path = os.path.join(HERE, f"{name}_shelf.json")
        fresh = json.load(open(path, encoding="utf-8"))
        fresh["_checks"] = checks
        json.dump(fresh, open(path + ".tmp", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        open(path + ".tmp", "a", encoding="utf-8").write("\n")
        os.replace(path + ".tmp", path)
        print(f"recorded _checks for {len(checks)} items in {name}_shelf.json; rights flags: {flagged}")
    print(f"verify: {len(bad)} mismatched: {bad}")

def ident_of(shelf, slug, kind):
    if kind == "ia":
        return shelf.get("internet_archive", {})[slug][0]
    return None

def jobs_for(shelf, name):
    ccel_author = shelf.get("_ccel_author") or f"{name[0]}/{name}"
    jobs = []
    for slug, row in shelf.get("ccel", {}).items():
        work = row[0]
        path = work if work.count("/") >= 2 else f"{ccel_author}/{work}"
        jobs.append((slug, row[1], f"https://ccel.org/ccel/{path}.xml", ".xml", "ccel"))
    for slug, row in shelf.get("gutenberg", {}).items():
        pg = row[0]
        jobs.append((slug, row[1], f"https://www.gutenberg.org/cache/epub/{pg}/pg{pg}.txt", ".txt", "gutenberg"))
    for slug, row in shelf.get("internet_archive", {}).items():
        ident = row[0]
        # optional third element: the item's text file when IA did not name it
        # <id>_djvu.txt (some uploads keep the uploader's file name; some
        # Toronto items offer only a plain <id>.txt, 2026-10-03)
        fname = row[2] if len(row) > 2 and str(row[2]).endswith(".txt") else f"{ident}_djvu.txt"
        url = f"https://archive.org/download/{ident}/" + urllib.parse.quote(fname)
        jobs.append((slug, row[1], url, ".txt", "ia"))
    for slug, row in shelf.get("tcp", {}).items():
        jobs.append((slug, row[1], f"https://raw.githubusercontent.com/textcreationpartnership/{row[0]}/master/{row[0]}.xml",
                     ".xml", "tcp"))
    for slug, row in shelf.get("fadedpage", {}).items():
        jobs.append((slug, row[1], f"https://www.fadedpage.com/books/{row[0]}/{row[0]}.txt", ".txt", "fp"))
    for slug, row in shelf.get("wikisource", {}).items():
        jobs.append((slug, row[2], ws_urls(row)[1], ".txt", "ws"))
    for slug, row in shelf.get("standard_ebooks", {}).items():
        jobs.append((slug, row[1], f"https://standardebooks.org/ebooks/{row[0]}/text/single-page",
                     ".xhtml", "se"))
    return jobs

def plan(shelf, name, today=None):
    """--plan: what a run would do, item by item, with no network at all."""
    today = today or us_today()
    n = {"fetch": 0, "wait": 0, "read": 0}
    rows = [(j[0], j[1], j[4], j[2]) for j in jobs_for(shelf, name)] + \
           [(s, r[1], "pictures", f"https://archive.org/details/{r[0]}") for s, r in shelf.get("_pictures", {}).items()]
    for slug, title, kind, url in rows:
        day = waits(shelf, slug, today)
        read = slug in shelf.get("_read_first", {}) and slug not in shelf.get("_rights_checked", {})
        what = f"waits until {day}" if day else "title page to read first" if read else "fetch"
        n["wait" if day else "read" if read else "fetch"] += 1
        print(f"{what:26} {kind:9} {slug}  {url}")
    print(f"on {today}: {n['fetch']} to fetch, {n['read']} to read first, {n['wait']} waiting")
    return n

def pictures(shelf, out):
    """--pictures: the page images of the `_pictures` rows, through the same gates."""
    bad = []
    for slug, (ident, title, fname, sha1) in shelf.get("_pictures", {}).items():
        dest = os.path.join(out, slug + os.path.splitext(fname)[1])
        day = waits(shelf, slug)
        if day:
            print(slug, "waits until", day, flush=True); continue
        if os.path.exists(dest):
            print(slug, "kept", flush=True); continue
        try:
            ia_gate(shelf, slug, ident)
            data = get(f"https://archive.org/download/{ident}/" + urllib.parse.quote(fname))
            check_sha1({"_sha1": {slug: sha1}}, slug, data)
            open(dest + ".tmp", "wb").write(data)
            os.replace(dest + ".tmp", dest)
            print(slug, "fetched", len(data), flush=True)
        except Exception as e:
            bad.append(slug)
            print(slug, "FAILED", e, flush=True)
        time.sleep(1)
    print(f"pictures: {len(bad)} failed: {bad}")

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0 if len(sys.argv) >= 2 else "usage: fetch_shelf.py <shelf>   (reads pipeline/<shelf>_shelf.json)")
    name = sys.argv[1]
    path = os.path.join(HERE, f"{name}_shelf.json")
    if not os.path.exists(path):
        sys.exit(f"no shelf named {name!r}: {path} does not exist (usage: fetch_shelf.py <shelf> [--verify [--record]])")
    shelf = json.load(open(path, encoding="utf-8"))
    bad = check_surnames(shelf)
    if bad:
        sys.exit(f"{name}_shelf.json: " + "; ".join(bad))
    for form, others in shared_name_forms(name, shelf).items():
        print(f"NOTE: name form {form!r} is also claimed by {', '.join(others)}: it cannot tell their texts apart")
    out = os.path.join(ROOT, "data", "corpus", name)
    os.makedirs(out, exist_ok=True)
    skip = set(w.lower() for w in shelf.get("_name_words", [])) | {"works", "volume", "vol"}
    names = set(w.lower() for w in shelf.get("_name_words", []))
    if "--plan" in sys.argv[2:]:
        i = sys.argv.index("--today") if "--today" in sys.argv else 0
        return plan(shelf, name, sys.argv[i + 1] if i else None)
    if "--today" in sys.argv:
        sys.exit("--today only goes with --plan: nothing is fetched on a pretended day")
    if "--pictures" in sys.argv[2:]:
        return pictures(shelf, out)
    if "--verify" in sys.argv[2:]:
        return verify(name, shelf, out, skip, names, record="--record" in sys.argv[2:])
    rep_path = os.path.join(out, f"{name}_fetch_report.json")
    report = json.load(open(rep_path)) if os.path.exists(rep_path) else {}
    waiting = []
    for slug, title, url, ext, kind in jobs_for(shelf, name):
        dest = os.path.join(out, slug + ext)
        day = waits(shelf, slug)
        if day:                                   # still in copyright: ask the network nothing
            report[slug] = {"status": "waits", "opens": day}
            waiting.append(slug)
            print(slug, "waits until", day, flush=True)
            continue
        if os.path.exists(dest) and os.path.getsize(dest) > (300 if kind == "ws" else 5000):
            prev = report.get(slug, {})
            report[slug] = {**prev, "status": "kept", "bytes": os.path.getsize(dest), "url": url}
            continue
        try:
            if kind == "ws":
                row = shelf["wikisource"][slug]
                wr = ws_rights(get(ws_urls(row)[0]), shelf, slug)
                if not wr["ws_rights"].startswith("ok"):
                    raise RuntimeError(f"RIGHTS: {wr['ws_rights']}")
                data = ws_text(get(url), title, row)
                if len(data) < 300:
                    raise RuntimeError(f"only {len(data)} bytes of text")
                r = {"status": "fetched", "bytes": len(data), "url": url, **wr}
                check_identity(r, data, [], names, kind, shelf.get("_identity_checked", {}).get(slug),
                               surname_for(shelf, slug), None, shelf.get("_translators", {}).get(slug))
                open(dest + ".tmp", "wb").write(data)
                os.replace(dest + ".tmp", dest)
                report[slug] = r
                print(slug, "fetched", len(data), flush=True)
                time.sleep(1)
                continue
            data = get(url)
            if len(data) < 5000:
                raise RuntimeError(f"only {len(data)} bytes")
            if ext == ".txt" and data.lstrip()[:15].lower().startswith((b"<!doctype", b"<html")):
                raise RuntimeError("got an HTML page, not text (a 404 or error page served as 200)")
            head = data[:20000].decode("utf-8", "replace")
            low = head.lower()
            r = {"status": "fetched", "bytes": len(data), "url": url}
            key = [w for w in re.findall(r"[a-z]{5,}", re.sub(r"\(.*?\)", "", title).lower()) if w not in skip][:2]
            r["title_words_seen"] = {w: (w in low) for w in key}
            claimed = shelf.get("_translators", {}).get(slug)
            check_identity(r, tcp_body(data) if kind == "tcp" else fp_body(data) if kind == "fp" else data, key, names, kind,
                           shelf.get("_identity_checked", {}).get(slug),
                           surname_for(shelf, slug), ident_of(shelf, slug, kind), claimed)
            if kind == "gutenberg":
                pg_rights(data, r, claimed)
                if r["pg_copyrighted"]:
                    raise RuntimeError("COPYRIGHTED Project Gutenberg eBook: rights gate refuses it")
                if r.get("translator_match") is False:
                    raise RuntimeError(f"MISMATCH: Gutenberg names translator {r['pg_translator']!r}, the shelf claims {claimed!r}")
            if kind == "se":
                r.update(se_rights(data))
                if not r["se_rights"].startswith("ok") and slug not in shelf.get("_rights_checked", {}):
                    raise RuntimeError(f"RIGHTS: {r['se_rights']}; read SE's imprint, then list the slug in _rights_checked")
            if kind == "fp":
                r.update(fp_rights(data, shelf, slug, shelf["fadedpage"][slug][0]))
                if not r["fp_rights"].startswith("ok"):
                    raise RuntimeError(f"RIGHTS: {r['fp_rights']}")
            if kind == "tcp":
                r.update(tcp_rights(data))
                if not r["tcp_rights"].startswith("ok"):
                    raise RuntimeError(f"RIGHTS: {r['tcp_rights']}")
            if kind == "ia":
                r.update(ia_gate(shelf, slug, ident_of(shelf, slug, kind)))
            check_sha1(shelf, slug, data)
            open(dest + ".tmp", "wb").write(data)
            os.replace(dest + ".tmp", dest)
            report[slug] = r
        except Exception as e:
            report[slug] = {"status": "FAILED", "error": str(e), "url": url}
        print(slug, report[slug]["status"], report[slug].get("bytes", ""), flush=True)
        json.dump(report, open(rep_path + ".tmp", "w"), indent=1)
        os.replace(rep_path + ".tmp", rep_path)
        time.sleep(1)
    json.dump(report, open(rep_path + ".tmp", "w"), indent=1)
    os.replace(rep_path + ".tmp", rep_path)
    # count only the shelf's current slugs: a report can keep rows for
    # entries since moved to _pending or _alternates
    current = {j[0] for j in jobs_for(shelf, name)}
    bad = [s for s, r in report.items() if s in current and r["status"] == "FAILED"]
    print(f"{len(current)} items, {len(bad)} failed: {bad}" + (f"; {len(waiting)} wait for their day" if waiting else ""))

if __name__ == "__main__":
    main()
