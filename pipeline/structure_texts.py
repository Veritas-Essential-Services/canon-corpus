#!/usr/bin/env python3
# prov: 2026-07-22 claude-fable-5 drafted (from git trailer; backfilled 2026-09-30)
# prov: 2026-09-06 claude-opus-5 edited (from git trailer; backfilled 2026-09-30)
# prov: 2026-09-07 claude-opus-5 edited (from git trailer; backfilled 2026-09-30)
# prov: 2026-10-19 claude-opus-5-5 edited
# prov: 2026-10-20 claude-opus-5-5 edited (Aphthonius: three edition converters)
# prov: 2026-11-03 claude-opus-5-5 edited (Easton's, Nave's, Hurlbut's Bible Atlas)
# prov: 2026-11-03 claude-opus-5-5 edited (collated Church Homers preferred in convert_unscanned)
# fable_review: pending
"""structure_texts.py — the structure layer: source texts -> unit-id JSON.

Three converters, one output shape (the Canon Corpus JSON design, vault:
"Canon Corpus JSON layer — design (2026-07-21)"):

  TEI  (Perseus, data/corpus/perseus/*.xml)  — canonical refs born-in
  ThML (CCEL,    data/corpus/ccel/*.xml)     — scripture keylinks born-in
  KJV  (Gutenberg data/corpus/kjv_bible.txt) — book chapter:verse, exact
  LEXICON (data/corpus/lexicons/*)           — reference works keyed by lemma:
                                               Strong's H/G, Brown-Driver-Briggs;
                                               and dictionaries of names keyed by
                                               entry: Smith's classical, Brewer's literary
                                               and Bible dictionaries: Easton's, Nave's,
                                               Hurlbut's atlas (a gazetteer of its indexes)

Output: data/books/<slug>.json (gitignored — rebuildable) and
data/books/manifest.json (committed — checksums, schemes, provenance).

Every unit: {id, ref, text, links[]} — id is the citation hub
(canonical citation <-> unit id <-> any edition's page). The scheme's
`honesty` field states real resolution; we never pretend precision.

Run:  python3 pipeline/structure_texts.py          # build all available
"""
import os, re, json, hashlib, html, html.entities, unicodedata, copy, collections
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.join(HERE, "..", "data", "corpus")
BOOKS = os.environ.get("BOOKS_OUT") or os.path.join(HERE, "..", "data", "books")

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def clean(s):
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()

# ---------------------------------------------------------------- TEI (Perseus)

def tei_meta(root):
    ns = {"t": "http://www.tei-c.org/ns/1.0"}
    title = root.find(".//t:titleStmt/t:title", ns)
    author = root.find(".//t:titleStmt/t:author", ns)
    # Every translator the title names, not just the first: Strabo is
    # Hamilton & Falconer, Tacitus is Church & Brodribb.
    transl = [(t.text or "").strip()
              for t in root.findall(".//t:titleStmt/t:editor[@role='translator']", ns)]
    return (title.text if title is not None else "?",
            (author.text or "?") if author is not None else "?",
            " & ".join(t for t in transl if t))


def tei_load(path):
    """Parse a Perseus TEI file. Most are TEI P5. The older ones are TEI P4
    (<TEI.2>, no namespace, numbered <div1>/<div2>, and HTML entities like
    &aelig; that only their DTD defines). Those are lifted into the P5 shape
    in memory -- namespaced, each numbered div a textpart -- so one set of
    converters reads both. The source file is never touched (rule 2). An
    unnumbered div (Agricola's lone book) stays a wrapper, not a level."""
    parser = ET.XMLParser()
    parser.entity.update({k: chr(v) for k, v in html.entities.name2codepoint.items()})
    root = ET.parse(path, parser=parser).getroot()
    if root.tag != "TEI.2":
        return root
    for e in root.iter():
        if not isinstance(e.tag, str) or e.tag.startswith("{"):
            continue
        if re.fullmatch(r"div\d", e.tag):
            if e.get("n") is not None:
                e.set("subtype", e.get("type") or "")
                e.set("type", "textpart")
            e.tag = TEI_NS + "div"
        else:
            e.tag = TEI_NS + e.tag
    return root

def tei_edition(root):
    """The printed edition a TEI file was made from, as its sourceDesc states
    it (First1KGreek's Greek texts: editor, title, publisher, place, date).
    Only what the file says -- a blank editor stays blank."""
    T = "{http://www.tei-c.org/ns/1.0}"
    m = root.find(f".//{T}sourceDesc//{T}monogr")
    if m is None:
        return {}
    def txt(e):
        return clean("".join(e.itertext())) if e is not None else ""
    # A stray ">" opens one editor's name (Wendland's Hippolytus): a markup
    # slip, dropped by rule.
    eds = [txt(e).lstrip("<> ") for e in m.findall(f"{T}editor")]
    ed = {"author": " & ".join(a for a in (txt(e) for e in m.findall(f"{T}author")) if a),
          "editor": " & ".join(e for e in eds if e),
          "title": txt(m.find(f"{T}title")),
          "publisher": txt(m.find(f".//{T}imprint/{T}publisher")),
          "place": txt(m.find(f".//{T}imprint/{T}pubPlace")),
          "date": txt(m.find(f".//{T}imprint/{T}date"))}
    fix = EDITION_DATE_FIX.get((ed["editor"], ed["date"]))
    if fix:
        ed["date_in_file"], ed["date"] = ed["date"], fix
    return {k: v for k, v in ed.items() if v}


# Translators of OGL translations taken, with the year each died (checked;
# a translation needs its translator dead 70 years for life+70 countries).
TRANSLATOR_DIED = {"James, Montague Rhodes": 1936}   # as the sourceDesc names him


# A sourceDesc date the printed volume contradicts, by (editor, date in the
# file): the volume's own date is used, the file's is kept as date_in_file.
# Both are before 1931, so no rights call moves.
EDITION_DATE_FIX = {
    ("Emil Kroymann", "1900"): "1906",                  # CSEL 47 is 1906
    ("Karl F. Urba & Joseph Zycha", "1904"): "1902",    # CSEL 42 is 1902
}


def csel_part_names(e, is_part):
    """Unnumbered sibling parts that share a subtype (three tables of
    chapters, one before each book) are named by the numbered part they
    stand before, + b, c for a second and third: 2.toc, 2.tocb. A name used
    once keeps the plain subtype, so no other book's ids move."""
    kids = [c for c in e if is_part(c)]
    count = collections.Counter(c.get("subtype", "?").lower() for c in kids if not c.get("n"))
    out, seen = {}, collections.Counter()
    for i, c in enumerate(kids):
        sub = c.get("subtype", "?").lower()
        if c.get("n") or count[sub] < 2:
            continue
        nxt = next((d.get("n") for d in kids[i + 1:] if d.get("n")), "end")
        base = f"{nxt}.{sub}"
        seen[base] += 1
        out[c] = base if seen[base] == 1 else base + "abcdefghijklmnopqrstuvwxyz"[seen[base] - 1]
    return out


def is_translation(body):
    """A First1KGreek file is a translation when its body holds a translation
    div WITH text. Bonnet's Greek Acts of Philip and of Barnabas carry an
    empty <div type="translation"/>: Greek, not a translation."""
    T = "{http://www.tei-c.org/ns/1.0}"
    if body is None:
        return False
    return any("".join(d.itertext()).strip() for d in body.findall(f"{T}div[@type='translation']"))


def printed_by(root):
    """'Otto Stählin, 1905' -- the editor and date a First1KGreek file's
    sourceDesc states (blank parts left out)."""
    ed = tei_edition(root)
    T = "{http://www.tei-c.org/ns/1.0}"
    who = ed.get("editor")
    if not who and is_translation(root.find(f".//{T}body")):
        who = ed.get("author")                  # a translation: its translator
    return ", ".join(x for x in (who, ed.get("date")) if x) or "edition unnamed"


# Open Greek and Latin corpora, one directory each under data/corpus/: the
# text of a printed critical edition (not a translation), in its language.
OGL = {
    "first1k": {"house": "First1KGreek", "repo": "OpenGreekAndLatin/First1KGreek",
                "lang": "grc", "language": "Greek"},
    # CSEL, the Vienna Corpus Scriptorum Ecclesiasticorum Latinorum: the
    # volumes' scans OCR'd and machine-corrected by Leipzig (2014), the
    # Konstanz-proofread files aside -- the text is NOT proofread.
    "csel": {"house": "CSEL (Open Greek and Latin)", "repo": "OpenGreekAndLatin/csel-dev",
             "lang": "lat", "language": "Latin"},
}


def ogl(path):
    """The OGL corpus a file came from (by its directory), or None."""
    return OGL.get(os.path.basename(os.path.dirname(path))) if path else None


# Perseus files that are the Latin or Greek TEXT itself, not a translation
# (Perseus's own labels are not trusted for this: some translations are
# marked type="edition", Smart's English Horace xml:lang="lat").
TEI_ORIGINAL = {
    "tertullian-ad-martyras-lat", "tertullian-ad-scapulam-lat", "tertullian-adversus-iudaeos-lat",
    "tertullian-de-carne-christi-lat", "tertullian-de-corona-lat", "tertullian-de-cultu-feminarum-lat",
    "tertullian-de-exhortatione-castitatis-lat", "tertullian-de-fuga-lat", "tertullian-de-monogamia-lat",
    "tertullian-de-paenitentia-lat", "tertullian-de-pallio-lat", "tertullian-de-praescriptione-lat",
    "tertullian-de-virginibus-velandis-lat", "tertullian-ad-uxorem-lat",
}


# CC BY-SA permits serving a whole book, on condition of credit and
# share-alike; whether the house accepts that condition for what it serves is
# Adam's ruling (pending, with the OSHB/Perseus rights question). Until he
# rules, these books are flagged as the Apostolic Fathers' are: quote, cite
# and link with attribution; do not serve or ship the whole.
SHARE_ALIKE_WHOLE = False


def perseus_rights(root, path=None, original=False):
    """The rights block every Perseus-derived book carries. The translations
    are PD; Perseus's TEI, and any modernizing of the wording it did (the
    title says when), are CC BY-SA 4.0 -- share-alike. The licence is read
    from the file where the file states one; the repository (greekLit or
    latinLit) is read from the file's own CTS urn."""
    T = "{http://www.tei-c.org/ns/1.0}"
    lic = root.find(f".//{T}publicationStmt//{T}licence")
    body = root.find(f".//{T}body")
    base = (body.get("{http://www.w3.org/XML/1998/namespace}base") or "") if body is not None else ""
    if not base:
        d = root.find(f".//{T}body/{T}div")
        base = (d.get("n") or "") if d is not None else ""
    repo = "canonical-latinLit" if ":latinLit:" in base else "canonical-greekLit"
    o = ogl(path)
    if o:
        # First1KGreek / CSEL (Open Greek and Latin): the text of a printed
        # critical edition, not a translation. The edition is public domain
        # (published before 1931; the ancient text has no author's right,
        # and an editor's right in a critical edition -- where a country
        # grants one, e.g. Germany's 25 years, s.70 UrhG -- long expired);
        # the TEI is CC BY-SA.
        ed = tei_edition(root)
        transl = is_translation(body)
        printed = ", ".join(x for x in ((ed.get("author") if transl else None),
                                         ed.get("editor"), ed.get("title"),
                                         ed.get("place"), ed.get("date")) if x)
        # The gate, checked, not assumed: the printed edition is before 1931
        # (US public domain), and a translator's death is looked up, not said.
        years = [int(y) for y in re.findall(r"\b(1[5-9]\d\d|20\d\d)\b", ed.get("date", ""))]
        if not years or max(years) >= 1931:
            raise ValueError(f"{path}: printed edition dated {ed.get('date')!r}: "
                             "not provably before 1931; not taken")
        died = None
        if transl:
            died = TRANSLATOR_DIED.get(ed.get("author", ""))
            if died is None or died > 1955:
                raise ValueError(f"{path}: translator {ed.get('author')!r}: death year "
                                 f"{died!r} not in TRANSLATOR_DIED or too recent for life+70")
        return {"license": "CC BY-SA 4.0",
                "attribution": f"{o['house'].split(' (')[0]}, Open Greek and Latin "
                               f"({o['repo']})",
                "source_url": f"https://github.com/{o['repo']}",
                "redistribute_whole": SHARE_ALIKE_WHOLE,
                "note": ("licence line read from this file: " + clean("".join(lic.itertext()))
                         if lic is not None else
                         "this file states no licence; the repository's licence is CC BY-SA 4.0")
                        + (f". The translation is public domain ({printed}): published "
                           f"before 1931, its translator died in {died}; "
                           if transl else
                           f". The {o['language']} text is a public-domain printed edition "
                           f"({printed}); ")
                        + f"the TEI is share-alike: a derivative must credit "
                          f"{o['house'].split(' (')[0]} and carry the same licence."}
    if original:
        ed = tei_edition(root)
        lang = {"lat": "Latin", "grc": "Greek"}.get(
            body.find(f"{T}div[@type='edition']").get("{http://www.w3.org/XML/1998/namespace}lang"))
        printed = ", ".join(x for x in (ed.get("editor"), ed.get("title"), ed.get("place"),
                                         ed.get("date")) if x)
        return {"license": "CC BY-SA 4.0",
                "attribution": f"Perseus Digital Library, Tufts University (PerseusDL/{repo})",
                "source_url": f"https://github.com/PerseusDL/{repo}",
                "redistribute_whole": SHARE_ALIKE_WHOLE,
                "note": ("licence line read from this file: " + clean("".join(lic.itertext()))
                         if lic is not None else
                         "this file states no licence; the repository's licence is CC BY-SA 4.0")
                        + f". The {lang} text is a public-domain printed edition ({printed}); "
                          "the TEI is share-alike: a derivative must credit Perseus and carry "
                          "the same licence."}
    return {"license": "CC BY-SA 4.0",
            "attribution": f"Perseus Digital Library, Tufts University (PerseusDL/{repo})",
            "source_url": f"https://github.com/PerseusDL/{repo}",
            "redistribute_whole": SHARE_ALIKE_WHOLE,
            "note": ("licence line read from this file: " + clean("".join(lic.itertext()))
                     if lic is not None else
                     "this file states no licence; the repository's licence is CC BY-SA 4.0")
                    + ". The translation itself is public domain; the TEI, and any "
                      "modernizing of the wording Perseus did (the title says when), are "
                      "share-alike: a derivative must credit Perseus and carry the same "
                      "licence."}


def convert_tei(path, slug, abbrev):
    """Books contain either 'card' divs (prose keyed to original lineation)
    or <l> lines (verse). Units: card, or 20-line block."""
    raw = open(path, encoding="utf-8").read()
    root = ET.fromstring(raw)
    title, author, transl = tei_meta(root)
    ns = {"t": "http://www.tei-c.org/ns/1.0"}
    units = []
    mode = None
    for book in root.iter("{http://www.tei-c.org/ns/1.0}div"):
        if book.get("subtype") != "book":
            continue
        bn = book.get("n")
        cards = [d for d in book.iter("{http://www.tei-c.org/ns/1.0}div")
                 if d.get("subtype") == "card"]
        if cards:
            mode = "cards"
            for c in cards:
                cn = c.get("n")
                text = clean(ET.tostring(c, encoding="unicode", method="text"))
                if text:
                    units.append({"id": f"{slug}:{bn}.{cn}",
                                  "ref": f"{abbrev} {bn}.{cn}",
                                  "text": text, "links": []})
        else:
            mode = "lines"
            lines = [(l.get("n"), clean(ET.tostring(l, encoding="unicode", method="text")))
                     for l in book.iter("{http://www.tei-c.org/ns/1.0}l")]
            lines = [(n, t) for n, t in lines if t]
            for i in range(0, len(lines), 20):
                block = lines[i:i + 20]
                lo = block[0][0] or str(i + 1); hi = block[-1][0] or str(i + len(block))
                units.append({"id": f"{slug}:{bn}.{lo}",
                              "ref": f"{abbrev} {bn}.{lo}-{hi}",
                              "text": " ".join(t for _, t in block), "links": []})
    honesty = ("cards anchored to original-language line numbers; prose translation, "
               "so refs are line-block anchors, not exact lines" if mode == "cards"
               else "translator's lineation, 20-line blocks; exact to the block")
    return {"slug": slug, "title": title, "author": author,
            "source": {"path": os.path.relpath(path, CORPUS), "format": "tei",
                       "translator": transl, "sha256": sha256(path)},
            "scheme": {"citation": f"{abbrev} book.line", "resolution": mode,
                       "honesty": honesty},
            "rights": perseus_rights(root),
            "units": units}

TEI_NS = "{http://www.tei-c.org/ns/1.0}"


TEI_BLOCKS = {TEI_NS + t for t in ("l", "lg", "p", "div", "head", "item", "list",
                                   "quote", "sp", "speaker", "ab", "gap")}


# A name or foreign word tagged with no space after it: "Sicily</placeName>
# was" (Yonge's Verrines, 93 times), "βαπουλκός</foreign>In" (Vitruvius). A
# whole word after the tag is a missing space; a lone letter is a suffix the
# markup split off ("Cyru</persName>s", "Alexandria</
# placeName>n") and stays joined. Measured on every Perseus book here.
TEI_NAMES = {TEI_NS + t for t in ("persName", "placeName", "name", "rs", "orgName",
                                   "foreign", "label")}
# A number tagged straight after a word: "slew<date>1500</date>" (Appian).
TEI_NUMBERS = {TEI_NS + t for t in ("date", "num")}
RE_NAME_WELD = re.compile(r"(?:[A-Za-z]{2,}|I)\b")


def tei_pieces(e, _parent=None):
    """itertext(), minus Perseus's gazetteer: inside <name type="place"> a
    <reg> holds "Bodrum [27.466,37.5] (inhabited place), Turkey..." -- the
    modern place it resolves to, not the translator's words."""
    if e.tag == TEI_NS + "reg" and _parent == TEI_NS + "name":
        return
    if e.text:
        yield e.text
    for c in e:
        yield from tei_pieces(c, e.tag)
        if c.tail:
            yield c.tail


def tei_clean(s):
    """clean() for text that came out of an XML parser: it is already plain
    text, so a literal "<Pisidians>" (an editor's angle-bracket supplement in
    Godley) is words, not a tag, and must not be stripped as one."""
    return clean(s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def tei_note(e):
    return {k: v for k, v in (("by", e.get("resp") or ""), ("n", e.get("n") or ""),
                              ("text", tei_clean(" ".join(tei_pieces(e))))) if v}


def tei_split(el):
    """An element's reading text, with what is not reading text lifted out.

    Stage directions and footnotes are not the text: they come back
    separately (stage, notes), keep everything else including <del>, the
    translation's own brackets. A lifted note or stage direction leaves a
    space where it sat when letters touch on both sides: Perseus often has
    "Pluto's<note>..</note>stream", which reads as one word once the note is
    gone. <choice> reads the correction or regularization and keeps what was
    printed (sic / orig) beside it. Returns (text, stage, notes, sic)."""
    T = TEI_NS
    parts, stage, notes, sics = [], [], [], []

    def last():
        for x in reversed(parts):
            if x:
                return x
        return ""

    def lift(e):
        if parts and e.tail and parts[-1][-1:].isalnum() and e.tail[:1].isalnum():
            parts.append(" ")
        if e.tail: parts.append(e.tail)

    def walk(e, parent=None):
        if e.tag == T + "reg" and parent == T + "name":
            if e.tail: parts.append(e.tail)       # gazetteer, not text
            return
        if e.tag == T + "stage" and e is not el:
            t, s2, n2, c2 = tei_split(e)          # a stage direction may carry a footnote
            stage.extend([t] + s2); notes.extend(n2); sics.extend(c2)
            lift(e)
            return
        if e.tag == T + "note":
            notes.append(tei_note(e))
            lift(e)
            return
        if e.tag == T + "choice" and (e.find(T + "corr") is not None
                                      or e.find(T + "reg") is not None):
            # <choice><sic>Bacchus</sic><corr>Dionysus</corr></choice>: the
            # reading text takes the correction (Perseus's modernizing, or a
            # fixed typo); what the edition printed is kept, never thrown away.
            good = e.find(T + "corr") if e.find(T + "corr") is not None else e.find(T + "reg")
            bad = e.find(T + "sic") if e.find(T + "sic") is not None else e.find(T + "orig")
            parts.append("".join(good.itertext()))
            if bad is not None:
                sics.append({"corr": clean("".join(good.itertext())),
                             "sic": clean("".join(bad.itertext()))})
            if e.tail: parts.append(e.tail)
            return
        # A verse line or paragraph is a break even when the TEI runs them
        # together ("virtuous</q></l><l><q>And"): never weld two lines.
        block = e is not el and e.tag in TEI_BLOCKS
        if block: parts.append("\x00")
        if e.text: parts.append(e.text)
        prev = None
        for c in e:
            # Two Greek words tagged back to back with nothing between them
            # (Vitruvius: <foreign>ναὸς</foreign><foreign>ἐν</foreign>) are two words.
            if (prev is not None and c.tag == prev.tag == T + "foreign" and not prev.tail
                    and last()[-1:].isalnum()):
                parts.append(" ")
            # ...and Greek tagged straight after an English letter ("of<foreign>
            # συμπόσια") is a new word: the script changes, the word does too.
            elif (c.tag == T + "foreign" and "\u0370" <= (c.text or " ")[0] <= "\u1fff"
                  and last()[-1:].isascii() and last()[-1:].isalnum()):
                parts.append(" ")
            elif (c.tag in TEI_NUMBERS and (c.text or " ")[0].isdigit()
                  and last()[-1:].isascii() and last()[-1:].isalpha()):
                parts.append(" ")
            walk(c, e.tag)
            prev = c
        if block: parts.append("\x00")
        if (e is not el and e.tag in TEI_NAMES and e.tail and RE_NAME_WELD.match(e.tail)
                and last()[-1:].isalnum()):
            parts.append(" ")
        if e is not el and e.tail: parts.append(e.tail)
    walk(el)
    joined = re.sub(r"\x00+(?=\s*[;:,.!?)\]])", "", "".join(parts)).replace("\x00", " ")
    return (tei_clean(joined), [s for s in stage if s],
            [n for n in notes if n.get("text")], sics)


# Perseus PROSE: histories and treatises in English, nested textpart divs
# (book / chapter / section) carrying the canonical citation born-in. One
# unit per innermost div, so "Hdt. 1.1.1" is exact to the section.
TEI_PROSE = {
    "herodotus-histories-godley": "Hdt.",
    "thucydides-history-crawley": "Thuc.",
    "xenophon-anabasis-brownson": "Xen. Anab.",
    "xenophon-hellenica-brownson": "Xen. Hell.",
    "xenophon-cyropaedia-miller": "Xen. Cyr.",
    "plutarch-theseus-perrin": "Plut. Theseus",
    "plutarch-romulus-perrin": "Plut. Romulus",
    "plutarch-comparison-theseus-romulus-perrin": "Plut. Comparison of Theseus and Romulus",
    "plutarch-lycurgus-perrin": "Plut. Lycurgus",
    "plutarch-numa-perrin": "Plut. Numa",
    "plutarch-comparison-lycurgus-numa-perrin": "Plut. Comparison of Lycurgus and Numa",
    "plutarch-solon-perrin": "Plut. Solon",
    "plutarch-publicola-perrin": "Plut. Publicola",
    "plutarch-comparison-solon-publicola-perrin": "Plut. Comparison of Solon and Publicola",
    "plutarch-themistocles-perrin": "Plut. Themistocles",
    "plutarch-camillus-perrin": "Plut. Camillus",
    "plutarch-pericles-perrin": "Plut. Pericles",
    "plutarch-fabius-maximus-perrin": "Plut. Fabius Maximus",
    "plutarch-comparison-pericles-fabius-maximus-perrin": "Plut. Comparison of Pericles and Fabius Maximus",
    "plutarch-alcibiades-perrin": "Plut. Alcibiades",
    "plutarch-caius-marcius-coriolanus-perrin": "Plut. Caius Marcius Coriolanus",
    "plutarch-comparison-alcibiades-coriolanus-perrin": "Plut. Comparison of Alcibiades and Coriolanus",
    "plutarch-timoleon-perrin": "Plut. Timoleon",
    "plutarch-aemilius-paulus-perrin": "Plut. Aemilius Paulus",
    "plutarch-comparison-timoleon-aemilius-perrin": "Plut. Comparison of Timoleon and Aemilius",
    "plutarch-pelopidas-perrin": "Plut. Pelopidas",
    "plutarch-marcellus-perrin": "Plut. Marcellus",
    "plutarch-comparison-pelopidas-marcellus-perrin": "Plut. Comparison of Pelopidas and Marcellus",
    "plutarch-aristides-perrin": "Plut. Aristides",
    "plutarch-marcus-cato-perrin": "Plut. Marcus Cato",
    "plutarch-comparison-aristides-marcus-cato-perrin": "Plut. Comparison of Aristides and Marcus Cato",
    "plutarch-philopoemen-perrin": "Plut. Philopoemen",
    "plutarch-titus-flamininus-perrin": "Plut. Titus Flamininus",
    "plutarch-comparison-philopoemen-titus-perrin": "Plut. Comparison of Philopoemen and Titus",
    "plutarch-pyrrhus-perrin": "Plut. Pyrrhus",
    "plutarch-caius-marius-perrin": "Plut. Caius Marius",
    "plutarch-lysander-perrin": "Plut. Lysander",
    "plutarch-sulla-perrin": "Plut. Sulla",
    "plutarch-comparison-lysander-sulla-perrin": "Plut. Comparison of Lysander and Sulla",
    "plutarch-cimon-perrin": "Plut. Cimon",
    "plutarch-lucullus-perrin": "Plut. Lucullus",
    "plutarch-comparison-lucullus-cimon-perrin": "Plut. Comparison of Lucullus and Cimon",
    "plutarch-nicias-perrin": "Plut. Nicias",
    "plutarch-crassus-perrin": "Plut. Crassus",
    "plutarch-comparison-nicias-crassus-perrin": "Plut. Comparison of Nicias and Crassus",
    "plutarch-eumenes-perrin": "Plut. Eumenes",
    "plutarch-sertorius-perrin": "Plut. Sertorius",
    "plutarch-comparison-sertorius-eumenes-perrin": "Plut. Comparison of Sertorius and Eumenes",
    "plutarch-agesilaus-perrin": "Plut. Agesilaus",
    "plutarch-pompey-perrin": "Plut. Pompey",
    "plutarch-comparison-agesilaus-pompey-perrin": "Plut. Comparison of Agesilaus and Pompey",
    "plutarch-alexander-perrin": "Plut. Alexander",
    "plutarch-caesar-perrin": "Plut. Caesar",
    "plutarch-phocion-perrin": "Plut. Phocion",
    "plutarch-cato-the-younger-perrin": "Plut. Cato the Younger",
    "plutarch-agis-cleomenes-perrin": "Plut. Agis and Cleomenes",
    "plutarch-tiberius-caius-gracchus-perrin": "Plut. Tiberius and Caius Gracchus",
    "plutarch-comparison-agis-cleomenes-the-gracchi-perrin": "Plut. Comparison of Agis and Cleomenes and the Gracchi",
    "plutarch-demosthenes-perrin": "Plut. Demosthenes",
    "plutarch-cicero-perrin": "Plut. Cicero",
    "plutarch-comparison-demosthenes-cicero-perrin": "Plut. Comparison of Demosthenes and Cicero",
    "plutarch-demetrius-perrin": "Plut. Demetrius",
    "plutarch-antony-perrin": "Plut. Antony",
    "plutarch-comparison-demetrius-antony-perrin": "Plut. Comparison of Demetrius and Antony",
    "plutarch-dion-perrin": "Plut. Dion",
    "plutarch-brutus-perrin": "Plut. Brutus",
    "plutarch-comparison-dion-brutus-perrin": "Plut. Comparison of Dion and Brutus",
    "plutarch-aratus-perrin": "Plut. Aratus",
    "plutarch-artaxerxes-perrin": "Plut. Artaxerxes",
    "plutarch-galba-perrin": "Plut. Galba",
    "plutarch-otho-perrin": "Plut. Otho",
    "polybius-histories-shuckburgh": "Polyb.",
    "strabo-geography-hamilton": "Strab.",
    "apollodorus-library-frazer": "Apollod.",
    "apollodorus-epitome-frazer": "Apollod. Epit.",
    "diogenes-laertius-lives-hicks": "Diog. Laert.",
    "epictetus-discourses-higginson": "Epict. Diss.",
    "epictetus-handbook-higginson": "Epict. Ench.",
    "aeschines-timarchus-adams": "Aeschin. 1",
    "aeschines-embassy-adams": "Aeschin. 2",
    "aeschines-ctesiphon-adams": "Aeschin. 3",
    "caesar-gallic-war-mcdevitte": "Caes. Gal.",
    "caesar-civil-war-peskett": "Caes. Civ.",
    "tacitus-agricola-church": "Tac. Ag.",
    "tacitus-germania-church": "Tac. Ger.",
    "tacitus-dialogus-church": "Tac. Dial.",
    "tacitus-histories-church": "Tac. Hist.",
    "tacitus-annals-church": "Tac. Ann.",
    "suetonius-julius-thomson": "Suet. Jul.",
    "suetonius-augustus-thomson": "Suet. Aug.",
    "suetonius-tiberius-thomson": "Suet. Tib.",
    "suetonius-caligula-thomson": "Suet. Calig.",
    "suetonius-claudius-thomson": "Suet. Claud.",
    "suetonius-nero-thomson": "Suet. Ner.",
    "suetonius-galba-thomson": "Suet. Galb.",
    "suetonius-otho-thomson": "Suet. Otho",
    "suetonius-vitellius-thomson": "Suet. Vit.",
    "suetonius-vespasian-thomson": "Suet. Vesp.",
    "suetonius-titus-thomson": "Suet. Tit.",
    "suetonius-domitian-thomson": "Suet. Dom.",
    "cicero-quinctius-yonge": "Cic. Quinct.",
    "cicero-roscius-amerinus-yonge": "Cic. S. Rosc.",
    "cicero-roscius-comoedus-yonge": "Cic. Q. Rosc.",
    "cicero-divinatio-caecilium-yonge": "Cic. Div. Caec.",
    "cicero-verrines-yonge": "Cic. Ver.",
    "cicero-tullius-yonge": "Cic. Tul.",
    "cicero-fonteius-yonge": "Cic. Font.",
    "cicero-caecina-yonge": "Cic. Caec.",
    "cicero-manilian-law-yonge": "Cic. Man.",
    "cicero-cluentius-yonge": "Cic. Clu.",
    "cicero-agrarian-law-yonge": "Cic. Agr.",
    "cicero-rabirius-yonge": "Cic. Rab. Perd.",
    "cicero-catiline-yonge": "Cic. Catil.",
    "cicero-murena-yonge": "Cic. Mur.",
    "cicero-sulla-yonge": "Cic. Sul.",
    "cicero-archias-yonge": "Cic. Arch.",
    "cicero-flaccus-yonge": "Cic. Flac.",
    "cicero-post-reditum-quirites-yonge": "Cic. Red. Pop.",
    "cicero-post-reditum-senatu-yonge": "Cic. Red. Sen.",
    "cicero-philippics-yonge": "Cic. Phil.",
    "cicero-de-senectute-falconer": "Cic. Sen.",
    "cicero-de-amicitia-falconer": "Cic. Amic.",
    "cicero-de-divinatione-falconer": "Cic. Div.",
    "cicero-de-officiis-miller": "Cic. Off.",
    "sallust-catiline-watson": "Sal. Cat.",
    "sallust-jugurthine-war-watson": "Sal. Jug.",
    "vitruvius-architecture-morgan": "Vitr.",
    "quintilian-institutio-butler": "Quint. Inst.",
    "seneca-apocolocyntosis-rouse": "Sen. Apoc.",
    "lucian-phalaris-fowler": "Lucian Phalaris",
    "lucian-bacchus-fowler": "Lucian Bacchus",
    "lucian-hercules-fowler": "Lucian Hercules",
    "lucian-electrum-fowler": "Lucian Electrum",
    "lucian-muscae-encomium-fowler": "Lucian Muscae Encomium",
    "lucian-nigrinus-fowler": "Lucian Nigrinus",
    "lucian-demonax-fowler": "Lucian Demonax",
    "lucian-de-domo-fowler": "Lucian De Domo",
    "lucian-patriae-encomium-fowler": "Lucian Patriae encomium",
    "lucian-verae-historiae-fowler": "Lucian Verae historiae",
    "lucian-calumniae-non-temere-credundum-fowler": "Lucian Calumniae non temere credundum",
    "lucian-judicium-vocalium-fowler": "Lucian Judicium vocalium",
    "lucian-symposium-fowler": "Lucian Symposium",
    "lucian-cataplus-fowler": "Lucian Cataplus",
    "lucian-juppiter-confutatus-fowler": "Lucian Juppiter Confutatus",
    "lucian-juppiter-tragoedus-fowler": "Lucian Juppiter Tragoedus",
    "lucian-gallus-fowler": "Lucian Gallus",
    "lucian-prometheus-fowler": "Lucian Prometheus",
    "lucian-icaromenippus-fowler": "Lucian Icaromenippus",
    "lucian-timon-fowler": "Lucian Timon",
    "lucian-contemplantes-fowler": "Lucian Contemplantes",
    "lucian-vitarum-auctio-fowler": "Lucian Vitarum auctio",
    "lucian-piscator-fowler": "Lucian Piscator",
    "lucian-bis-accusatus-sive-tribunalia-fowler": "Lucian Bis accusatus sive tribunalia",
    "lucian-de-sacrificiis-fowler": "Lucian De Sacrificiis",
    "lucian-adversus-indoctum-et-libros-multos-ementem-fowler": "Lucian Adversus indoctum et libros multos ementem",
    "lucian-somnium-sive-vita-luciani-fowler": "Lucian Somnium sive vita Luciani",
    "lucian-de-parasito-sive-artem-esse-parasiticam-fowler": "Lucian De parasito sive artem esse parasiticam",
    "lucian-philopseudes-sive-incredulus-fowler": "Lucian Philopseudes sive incredulus",
    "lucian-de-mercede-fowler": "Lucian De mercede",
    "lucian-anacharsis-fowler": "Lucian Anacharsis",
    "lucian-necyomantia-fowler": "Lucian Necyomantia",
    "lucian-de-luctu-fowler": "Lucian De luctu",
    "lucian-rhetorum-praeceptor-fowler": "Lucian Rhetorum praeceptor",
    "lucian-alexander-fowler": "Lucian Alexander",
    "lucian-imagines-fowler": "Lucian Imagines",
    "lucian-pro-imaginibus-fowler": "Lucian Pro imaginibus",
    "lucian-de-morte-peregrini-fowler": "Lucian De Morte Peregrini",
    "lucian-fugitivi-fowler": "Lucian Fugitivi",
    "lucian-toxaris-vel-amicitia-fowler": "Lucian Toxaris vel amicitia",
    "lucian-de-saltatione-fowler": "Lucian De saltatione",
    "lucian-lexiphanes-fowler": "Lucian Lexiphanes",
    "lucian-deorum-concilium-fowler": "Lucian Deorum concilium",
    "lucian-tyrannicida-fowler": "Lucian Tyrannicida",
    "lucian-abdicatus-fowler": "Lucian Abdicatus",
    "lucian-quomodo-historia-conscribenda-sit-fowler": "Lucian Quomodo historia conscribenda sit",
    "lucian-dipsades-fowler": "Lucian Dipsades",
    "lucian-saturnalia-fowler": "Lucian Saturnalia",
    "lucian-herodotus-fowler": "Lucian Herodotus",
    "lucian-zeuxis-fowler": "Lucian Zeuxis",
    "lucian-pro-lapsu-inter-salutandum-fowler": "Lucian Pro lapsu inter salutandum",
    "lucian-apologia-fowler": "Lucian Apologia",
    "lucian-harmonides-fowler": "Lucian Harmonides",
    "lucian-hesiod-fowler": "Lucian Hesiod",
    "lucian-scytha-fowler": "Lucian Scytha",
    "lucian-hermotimus-fowler": "Lucian Hermotimus",
    "lucian-prometheus-es-in-verbis-fowler": "Lucian Prometheus es in verbis",
    "lucian-navigium-fowler": "Lucian Navigium",
    "lucian-dialogi-mortuorum-fowler": "Lucian Dialogi mortuorum",
    "lucian-dialogi-marini-fowler": "Lucian Dialogi Marini",
    "lucian-dialogi-deorum-fowler": "Lucian Dialogi deorum",
    "lucian-dialogi-meretricii-fowler": "Lucian Dialogi meretricii",
    "lucian-soleocista-fowler": "Lucian Soleocista",
    "isocrates-to-demonicus-norlin": "Isoc. 1",
    "isocrates-to-nicocles-norlin": "Isoc. 2",
    "isocrates-nicocles-or-the-cyprians-norlin": "Isoc. 3",
    "isocrates-panegyricus-norlin": "Isoc. 4",
    "isocrates-to-philip-norlin": "Isoc. 5",
    "isocrates-archidamus-norlin": "Isoc. 6",
    "isocrates-areopagiticus-norlin": "Isoc. 7",
    "isocrates-on-the-peace-norlin": "Isoc. 8",
    "isocrates-panathenaicus-norlin": "Isoc. 12",
    "isocrates-against-the-sophists-norlin": "Isoc. 13",
    "isocrates-antidosis-norlin": "Isoc. 15",
    "isaeus-on-the-estate-of-cleonymus-forster": "Isaeus 1",
    "isaeus-on-the-estate-of-menecles-forster": "Isaeus 2",
    "isaeus-on-the-estate-of-pyrrhus-forster": "Isaeus 3",
    "isaeus-on-the-estate-of-nicostratus-forster": "Isaeus 4",
    "isaeus-on-the-estate-of-dicaeogenes-forster": "Isaeus 5",
    "isaeus-on-the-estate-of-philoctemon-forster": "Isaeus 6",
    "isaeus-on-the-estate-of-apollodorus-forster": "Isaeus 7",
    "isaeus-on-the-estate-of-ciron-forster": "Isaeus 8",
    "isaeus-on-the-estate-of-astyphilus-forster": "Isaeus 9",
    "isaeus-on-the-estate-of-aristarchus-forster": "Isaeus 10",
    "isaeus-on-the-estate-of-hagnias-forster": "Isaeus 11",
    "isaeus-on-behalf-of-euphiletus-forster": "Isaeus 12",
    "appian-author-s-preface-white": "App. Praef.",
    "appian-concerning-the-kings-white": "App. Reg.",
    "appian-concerning-italy-white": "App. It.",
    "appian-the-samnite-history-white": "App. Sam.",
    "appian-the-gallic-history-white": "App. Gall.",
    "appian-of-sicily-and-the-other-islands-white": "App. Sic.",
    "appian-the-wars-in-spain-white": "App. Hisp.",
    "appian-the-hannibalic-war-white": "App. Hann.",
    "appian-the-punic-wars-white": "App. Pun.",
    "appian-numidian-affairs-white": "App. Num.",
    "appian-macedonian-affairs-white": "App. Mac.",
    "appian-the-illyrian-wars-white": "App. Ill.",
    "appian-the-syrian-wars-white": "App. Syr.",
    "appian-the-mithridatic-wars-white": "App. Mith.",
    "appian-the-civil-wars-white": "App. BC",
    "athenaeus-deipnosophists-yonge": "Ath.",
    "livy-history-spillan": "Liv.",
    "gellius-attic-nights-rolfe": "Gell. NA",
    "horace-satires-smart": "Hor. S.",
    "horace-ars-poetica-smart": "Hor. Ars",
    "caesar-civil-war-duncan": "Caes. Civ.",
    # The Greek FATHERS, 2026-10-02: the Greek text itself (not a
    # translation), from First1KGreek (OpenGreekAndLatin), each the TEI of
    # a printed critical edition published before 1931. Built from
    # data/corpus/first1k/; rights read from each file (perseus_rights).
    # Wave 1: Clement, Justin, the apologists, Origen, Hippolytus, Methodius.
    "clement-protrepticus-grc": "Clem. Al. Protr.",
    "clement-paedagogus-grc": "Clem. Al. Paed.",
    "clement-eclogae-propheticae-grc": "Clem. Al. Ecl.",
    "clement-quis-dives-grc": "Clem. Al. QDS",
    "clement-excerpta-theodoto-grc": "Clem. Al. Exc.",
    "justin-apology-1-grc": "Just. 1 Apol.",
    "justin-apology-2-grc": "Just. 2 Apol.",
    "justin-dialogue-trypho-grc": "Just. Dial.",
    "tatian-oratio-grc": "Tat. Orat.",
    "athenagoras-legatio-grc": "Athenag. Leg.",
    "athenagoras-de-resurrectione-grc": "Athenag. Res.",
    "theophilus-ad-autolycum-grc": "Theoph. Autol.",
    "origen-contra-celsum-grc": "Orig. Cels.",
    "origen-commentary-john-grc": "Orig. Comm. Jo.",
    "origen-exhortatio-martyrium-grc": "Orig. Mart.",
    "origen-de-oratione-grc": "Orig. Or.",
    "origen-homilies-jeremiah-1-11-grc": "Orig. Hom. Jer.",
    "origen-homilies-jeremiah-12-20-grc": "Orig. Hom. Jer.",
    "origen-de-engastrimytho-grc": "Orig. Engastr.",
    "origen-philocalia-grc": "Orig. Philoc.",
    "origen-epistula-africanum-grc": "Orig. Ep. Afr.",
    "hippolytus-refutatio-grc": "Hippol. Haer.",
    "methodius-symposium-grc": "Meth. Symp.",
    # Wave 2: Eusebius, Athanasius, Gregory Nazianzen, Epiphanius, Cyril.
    "eusebius-praeparatio-evangelica-grc": "Eus. PE",
    "eusebius-historia-ecclesiastica-grc": "Eus. HE",
    "eusebius-martyrs-palestine-grc": "Eus. MP",
    "eusebius-demonstratio-evangelica-grc": "Eus. DE",
    "eusebius-contra-marcellum-grc": "Eus. Marcell.",
    "eusebius-ecclesiastica-theologia-grc": "Eus. ET",
    "eusebius-vita-constantini-grc": "Eus. VC",
    "eusebius-oratio-ad-coetum-grc": "Const. Or. ad coet.",
    "eusebius-laudes-constantini-grc": "Eus. LC",
    "marcellus-fragmenta-grc": "Marcell. fr.",
    "athanasius-de-incarnatione-grc": "Ath. Inc.",
    "athanasius-de-decretis-grc": "Ath. Decr.",
    "athanasius-contra-arianos-1-grc": "Ath. Ar. 1",
    "athanasius-contra-arianos-2-grc": "Ath. Ar. 2",
    "athanasius-contra-arianos-3-grc": "Ath. Ar. 3",
    "athanasius-contra-arianos-4-grc": "[Ath.] Ar. 4",
    "gregory-nazianzen-oration-27-grc": "Greg. Naz. Or. 27",
    "gregory-nazianzen-oration-28-grc": "Greg. Naz. Or. 28",
    "gregory-nazianzen-oration-29-grc": "Greg. Naz. Or. 29",
    "gregory-nazianzen-oration-30-grc": "Greg. Naz. Or. 30",
    "gregory-nazianzen-oration-31-grc": "Greg. Naz. Or. 31",
    "epiphanius-ancoratus-grc": "Epiph. Anc.",
    "cyril-alexandria-xii-prophetas-grc": "Cyr. Al. In XII Proph.",
    # Wave 3: the Greek church historians after Eusebius.
    "socrates-historia-ecclesiastica-grc": "Socr. HE",
    "sozomen-historia-ecclesiastica-grc": "Soz. HE",
    "theodoret-historia-ecclesiastica-grc": "Thdt. HE",
    "theodoret-historia-religiosa-grc": "Thdt. Hist. rel.",
    "evagrius-historia-ecclesiastica-grc": "Evagr. HE",
    "gelasius-historia-ecclesiastica-grc": "Gelas. HE",
    "mark-deacon-vita-porphyrii-grc": "Marc. Diac. V. Porph.",
    "passio-perpetuae-grc": "Pass. Perp.",
    # Wave 4: early Christian apocrypha and pseudepigrapha in Greek, and
    # M. R. James's English (1924) beside two of them, on Bonnet's sections.
    "acts-of-thomas-grc": "Act. Thom.",
    "acts-of-thomas-james": "Act. Thom.",
    "acts-of-philip-grc": "Act. Phil.",
    "acts-of-philip-james": "Act. Phil.",
    "acts-of-barnabas-grc": "Act. Barn.",
    "testament-of-abraham-a-grc": "T. Ab. A",
    "testament-of-abraham-b-grc": "T. Ab. B",
    "lives-of-prophets-dorotheus-grc": "Vit. Proph. (Dor.)",
    "lives-of-prophets-anonymous-grc": "Vit. Proph. (anon.)",
    "enoch-swete-grc": "1 En.",
    # Tertullian's works CSEL lacks: Oehler's Latin (1853-54), from Perseus.
    "tertullian-ad-martyras-lat": "Tert. Mart.",
    "tertullian-ad-scapulam-lat": "Tert. Scap.",
    "tertullian-adversus-iudaeos-lat": "Tert. Adv. Iud.",
    "tertullian-de-carne-christi-lat": "Tert. Carn.",
    "tertullian-de-corona-lat": "Tert. Cor.",
    "tertullian-de-cultu-feminarum-lat": "Tert. Cult. fem.",
    "tertullian-de-exhortatione-castitatis-lat": "Tert. Exh. cast.",
    "tertullian-de-fuga-lat": "Tert. Fug.",
    "tertullian-de-monogamia-lat": "Tert. Mon.",
    "tertullian-de-paenitentia-lat": "Tert. Paen.",
    "tertullian-de-pallio-lat": "Tert. Pall.",
    "tertullian-de-praescriptione-lat": "Tert. Praescr.",
    "tertullian-de-virginibus-velandis-lat": "Tert. Virg.",
    "tertullian-ad-uxorem-lat": "Tert. Ux.",
    # The LATIN fathers, 2026-10-02: CSEL volumes (1867-1922) from
    # OpenGreekAndLatin/csel-dev, built from data/corpus/csel/. Unproofread
    # OCR, machine-corrected; the honesty field says so.
    "ambrose-apologia-david-altera-lat": "Ambr. Apol. alt.",
    "ambrose-apologia-david-lat": "Ambr. Apol. Dav.",
    "ambrose-de-benedictionibus-patriarcharum-lat": "Ambr. Patr.",
    "ambrose-de-cain-et-abel-lat": "Ambr. Cain",
    "ambrose-de-helia-lat": "Ambr. Hel.",
    "ambrose-de-fuga-saeculi-lat": "Ambr. Fug.",
    "ambrose-de-interpellatione-iob-lat": "Ambr. Interp.",
    "ambrose-de-iacob-lat": "Ambr. Iac.",
    "ambrose-de-ioseph-lat": "Ambr. Ioseph",
    "ambrose-de-nabuthae-lat": "Ambr. Nab.",
    "ambrose-de-noe-lat": "Ambr. Noe",
    "ambrose-de-paradiso-lat": "Ambr. Parad.",
    "ambrose-de-tobia-lat": "Ambr. Tob.",
    "ambrose-explanatio-psalmorum-xii-lat": "Ambr. Psal.",
    "ambrose-expositio-lucam-lat": "Ambr. in Luc.",
    "ambrose-expositio-psalmi-118-lat": "Ambr. in Psal. 118",
    "ambrose-exameron-lat": "Ambr. Hex.",
    "arnobius-adversus-nationes-lat": "Arnob. Nat.",
    "augustine-confessiones-lat": "Aug. Conf.",
    "augustine-de-civitate-dei-lat": "Aug. Civ.",
    "augustine-de-fide-et-symbolo-lat": "Aug. Fid. et symb.",
    "augustine-epistulae-lat": "Aug. Ep.",
    "augustine-contra-academicos-lat": "Aug. Acad.",
    "augustine-contra-adimantum-lat": "Aug. Adim.",
    "augustine-contra-cresconium-lat": "Aug. Cresc.",
    "augustine-ad-catholicos-de-secta-donatistarum-lat": "Aug. Cath.",
    "augustine-contra-duas-epistulas-pelagianorum-lat": "Aug. C. du. ep. Pel.",
    "augustine-contra-epistulam-parmeniani-lat": "Aug. C. ep. Parm.",
    "augustine-contra-faustum-lat": "Aug. C. Faust.",
    "augustine-contra-gaudentium-lat": "Aug. C. Gaud.",
    "augustine-contra-litteras-petiliani-lat": "Aug. C. litt. Pet.",
    "augustine-contra-mendacium-lat": "Aug. C. mend.",
    "augustine-contra-secundinum-lat": "Aug. C. Sec.",
    "augustine-de-agone-christiano-lat": "Aug. Agon.",
    "augustine-de-natura-et-origine-animae-lat": "Aug. Nat. et orig. an.",
    "augustine-de-beata-vita-lat": "Aug. Beata v.",
    "augustine-de-bono-coniugali-lat": "Aug. Bon. coniug.",
    "augustine-de-coniugiis-adulterinis-lat": "Aug. Adult. coniug.",
    "augustine-de-consensu-evangelistarum-lat": "Aug. Cons. ev.",
    "augustine-de-duabus-animabus-lat": "Aug. Duab.",
    "augustine-de-fide-et-operibus-lat": "Aug. Fid. et op.",
    "augustine-de-genesi-ad-litteram-imperfectus-lat": "Aug. Gen. imp.",
    "augustine-de-gestis-pelagii-lat": "Aug. Gest. Pel.",
    "augustine-de-gratia-christi-lat": "Aug. Grat. Chr.",
    "augustine-de-mendacio-lat": "Aug. Mend.",
    "augustine-de-natura-boni-lat": "Aug. Nat. b.",
    "augustine-de-natura-et-gratia-lat": "Aug. Nat. et gr.",
    "augustine-de-opere-monachorum-lat": "Aug. Op. mon.",
    "augustine-de-ordine-lat": "Aug. Ord.",
    "augustine-de-peccatorum-meritis-lat": "Aug. Pecc. mer.",
    "augustine-de-sancta-virginitate-lat": "Aug. Virg.",
    "augustine-de-spiritu-et-littera-lat": "Aug. Spir. et litt.",
    "augustine-de-unico-baptismo-lat": "Aug. Bapt. un.",
    "augustine-de-utilitate-credendi-lat": "Aug. Util. cred.",
    "augustine-quaestiones-in-heptateuchum-lat": "Aug. Quaest. Hept.",
    "augustine-retractationes-lat": "Aug. Retract.",
    "augustine-speculum-lat": "Aug. Spec.",
    "jerome-epistulae-lat": "Hier. Ep.",
    "jerome-in-hieremiam-lat": "Hier. in Hier.",
    "lactantius-de-mortibus-persecutorum-lat": "Lact. Mort. pers.",
    "lactantius-de-ira-dei-lat": "Lact. Ira",
    "lactantius-de-opificio-dei-lat": "Lact. Opif.",
    "lactantius-epitome-lat": "Lact. Epit.",
    "lactantius-divinae-institutiones-lat": "Lact. Inst.",
    "lactantius-fragmenta-lat": "Lact. Frag.",
    "minucius-felix-octavius-lat": "Min. Fel. Oct.",
    "adamnan-de-locis-sanctis-lat": "Adamn. Loc. sanct.",
    "egeria-itinerarium-lat": "Itin. Eger.",
    "eucherius-de-laude-heremi-lat": "Eucher. Laud. her.",
    "eucherius-formulae-lat": "Eucher. Form.",
    "eucherius-instructiones-lat": "Eucher. Instr.",
    "eucherius-passio-agaunensium-lat": "Eucher. Pass. Acaun.",
    "eugippius-vita-severini-lat": "Eugipp. Sev.",
    "eugippius-excerpta-augustini-lat": "Eugipp. Exc.",
    "paulinus-nola-epistulae-lat": "Paul. Nol. Ep.",
    "sedulius-opus-paschale-lat": "Sedul. Op. pasch.",
    "sulpicius-chronica-lat": "Sulp. Sev. Chron.",
    "sulpicius-vita-martini-lat": "Sulp. Sev. Mart.",
    "sulpicius-dialogi-lat": "Sulp. Sev. Dial.",
    "sulpicius-epistulae-lat": "Sulp. Sev. Ep.",
    "pseudo-tertullian-adversus-omnes-haereses-lat": "Ps.-Tert. Haer.",
    "itinerarium-burdigalense-lat": "Itin. Burdig.",
    "tertullian-ad-nationes-lat": "Tert. Nat.",
    "tertullian-adversus-hermogenem-lat": "Tert. Herm.",
    "tertullian-adversus-marcionem-lat": "Tert. Marc.",
    "tertullian-adversus-praxean-lat": "Tert. Prax.",
    "tertullian-adversus-valentinianos-lat": "Tert. Val.",
    "tertullian-de-anima-lat": "Tert. An.",
    "tertullian-de-baptismo-lat": "Tert. Bapt.",
    "tertullian-de-idololatria-lat": "Tert. Idol.",
    "tertullian-de-ieiunio-lat": "Tert. Ieiun.",
    "tertullian-de-oratione-lat": "Tert. Or.",
    "tertullian-de-patientia-lat": "Tert. Pat.",
    "tertullian-de-pudicitia-lat": "Tert. Pud.",
    "tertullian-de-resurrectione-carnis-lat": "Tert. Res.",
    "tertullian-de-spectaculis-lat": "Tert. Spect.",
    "tertullian-de-testimonio-animae-lat": "Tert. Test.",
    "tertullian-scorpiace-lat": "Tert. Scorp.",
}

# A per-book line appended to the Perseus rights note, where the edition
# Perseus keyed carries matter whose provenance the file does not settle.
TEI_RIGHTS_NOTE = {s: ("Perseus keyed this text from the Modern Library's 1942 reprint of "
                       "Church & Brodribb (Macmillan, 1864-77). The translation is theirs "
                       "and public domain; whether the marginal headings (apparatus.head "
                       "and apparatus.notes here, never the reading text) are Church & "
                       "Brodribb's or the 1942 reprint's was not checked against the "
                       "Macmillan scan.")
                   for s in ("tacitus-agricola-church", "tacitus-germania-church",
                             "tacitus-dialogus-church", "tacitus-histories-church",
                             "tacitus-annals-church")}
RE_TGN = re.compile(r"tgn,(\d+)")


# Beta code: Perseus's older files write Greek in ASCII ("filo/sofos",
# "*)eumolpidw=n"). Converted to Unicode by the standard TLG table, as a rule
# (rule 2). Only inside a Greek-tagged <foreign>, and only where a beta
# diacritic shows it IS beta code: "marna" in Apollodorus is a modern place
# name in Latin letters, and stays as printed.
BETA_LETTERS = dict(zip("abgdezhqiklmncoprstufxywv", "αβγδεζηθικλμνξοπρστυφχψωϝ"))
BETA_MARKS = {")": "\u0313", "(": "\u0314", "/": "\u0301", "\\": "\u0300",
              "=": "\u0342", "+": "\u0308", "|": "\u0345"}
RE_BETA = re.compile(r"[/\\=()|]")
RE_BETA_TOKEN = re.compile(r"(\*)?([)(/\\=+|]*)([A-Za-z])([123]?)([)(/\\=+|]*)")


def beta_to_unicode(t):
    def tok(m):
        star, pre, ch, num, post = m.groups()
        c = ch.lower()
        if c not in BETA_LETTERS:
            return m.group(0)
        g = BETA_LETTERS[c]
        if c == "s" and num == "2":
            g = "ς"
        if star:
            g = g.upper()
        marks = "".join(BETA_MARKS[x] for x in pre + post)
        return g + marks
    # A capital diphthong's marks are written after the asterisk but sit
    # on the second vowel: *)eu -> Εὐ, not Ἐυ (unless a diaeresis splits them).
    t = re.sub(r"\*([)(/\\=]+)([aeoh])([iu])(?!\+)", r"*\2\3\1", t)
    out = RE_BETA_TOKEN.sub(tok, t)
    out = re.sub(r"σ(?![\w\u0300-\u036f])", "ς", out)   # final sigma
    out = out.replace(":", "\u00b7")
    return unicodedata.normalize("NFC", out)


def tei_beta(body):
    """Convert beta-code Greek in place; returns how many phrases."""
    n = 0
    if body is None:
        return 0
    for e in body.iter(TEI_NS + "foreign"):
        lang = e.get("{http://www.w3.org/XML/1998/namespace}lang") or e.get("lang") or ""
        if not lang.startswith("gr"):
            continue
        t = "".join(e.itertext())
        if not RE_BETA.search(t) or not re.fullmatch(r"[\x00-\x7f]*", t):
            continue
        n += 1
        for d in e.iter():
            if d.text:
                d.text = beta_to_unicode(d.text)
            if d is not e and d.tail:
                d.tail = beta_to_unicode(d.tail)
    return n


# Books whose finest citation is a MILESTONE, not a division: Cicero's
# essays mark sections as <milestone unit="section" n="12"/> inside the
# paragraphs. Opt-in per book (value: the milestone units that are cuts,
# the first naming the level); every other book is untouched. De
# Divinatione spells one of its 280 "seciton".
TEI_PROSE_CUT = {
    "cicero-de-senectute-falconer": ("section",),
    "cicero-de-divinatione-falconer": ("section", "seciton"),
    "cicero-de-officiis-miller": ("section",),
    # Stählin's Clement: sections run on through the work, as milestones
    # inside the chapters (the subsections inside them ride along).
    "clement-protrepticus-grc": ("section",),
    "clement-paedagogus-grc": ("section",),
}


# Books whose editor printed references and manuscript folios INSIDE the
# text in square brackets (Archambault's Justin, 1909: "[cf. Rom., IV, 10]",
# "εὐ[fol. 51]δαιμονίαν"); value: how the scheme note describes them. Lifted out by rule into apparatus.refs /
# apparatus.folio. Only a bracket with a Latin letter or digit and no
# lower-case Greek is lifted (the OCR writes some references with Greek
# capitals, "[ΙS., II, 2]"): a Greek supplement or title in brackets is the
# editor's text and stays, as does "[?]".
TEI_PROSE_BRACKETS = {
    "justin-dialogue-trypho-grc": "([cf. Is., LIII, 8])",
    # Dindorf's Eusebius (Teubner, 1871) opens chapters with the parallel
    # chapter of Nicephorus's Church History.
    "eusebius-historia-ecclesiastica-grc": "(Dindorf's pointers to the parallel "
        "chapter of Nicephorus's Church History, [Nic. H. E. I, 5])",
}
RE_BRACKET = re.compile(r"(\s*)\[([^\[\]\u03ac-\u03ce\u1f00-\u1fff]*[A-Za-z0-9][^\[\]\u03ac-\u03ce\u1f00-\u1fff]*)\](\s*)(?=([·.,;:])?)")


def tei_brackets(text):
    refs, folios = [], []
    def lift(m):
        inner = clean(m.group(2))
        f = re.fullmatch(r"fol\.\s*(\S+)", inner)
        (folios if f else refs).append(f.group(1) if f else inner)
        # Spaces on both sides: one stays. On neither: the bracket split a
        # word, which closes up. Before punctuation: none (ὑψηλῷ [cf. ...]·).
        if m.group(4) and not m.group(3):
            return ""
        return " " if (m.group(1) and m.group(3)) else (m.group(1) or m.group(3))
    text = RE_BRACKET.sub(lift, text)
    return text.strip(), refs, folios


# Books that print each verse's number at the head of its text.
TEI_PROSE_VERSE_NUMERALS = {"enoch-swete-grc"}
RE_VERSE_NUMERAL = re.compile(r"^[0-9\u2070\u00b9\u00b2\u00b3\u2074-\u2079]+\s*")


# Where the source's divisions are exact but are NOT the standard citation,
# the honesty field says so instead of claiming the standard numbering.
_APPIAN = ("exact to the source's innermost division. The last number is the "
           "standard section, which runs on through the book (App. {ab} 6 is "
           "the unit ending .6); the number before it is Horace White's "
           "chapter, which a standard citation does not use.")
TEI_PROSE_HONESTY = {
    "acts-of-philip-james": (
        "on Bonnet's section numbers (1903), as James gives them (1924). James "
        "abridges: measured, 7,062 English words against 16,316 Greek in "
        "Bonnet, so a unit may be his summary of a section, not a "
        "translation of it, and four of Bonnet's sections have no unit."),
    "acts-of-thomas-james": (
        "on Bonnet's section numbers (1903), as James gives them (1924); "
        "a citation of Act. Thom. 12 reaches the same section in the Greek "
        "book. One section James adds (144x) has no Greek counterpart."),
    "enoch-swete-grc": (
        "exact to the verse in the chapter.verse numbering of the Ethiopic "
        "book, as Swete prints it (1905). Only what survives in Greek is "
        "here: chapters 1-32 and a fragment of 89, so most of 1 Enoch has "
        "no unit."),
    "athanasius-de-decretis-grc": (
        "chapters 41-42 only -- the passage Gelasius of Cyzicus quotes in his "
        "Church History, from whose edition (Loeschke & Heinemann, 1918) this "
        "text comes -- in that edition's numbering (chapter.section), not "
        "Athanasius's own chapters."),
    "cyril-alexandria-xii-prophetas-grc": (
        "exact to Pusey's paragraph within each prophet's book (Oxford, 1868): "
        "hosea.2.7 is the commentary on Hosea, book 2, paragraph 7 -- Pusey's "
        "own division, not a scholarly standard; the standard citation is by "
        "Pusey's volume and page, which the file does not carry."),
    "clement-protrepticus-grc": (
        "exact to Stählin's section, which runs on through the work (Protr. 1.5 "
        "is chapter 1, section 5); the subsection a standard citation adds "
        "(Protr. 1.5.1) is inside the unit, not split out."),
    "clement-paedagogus-grc": (
        "exact to Stählin's section, which runs on through each book (Paed. "
        "1.1.1 is book 1, chapter 1, section 1); the subsection a standard "
        "citation adds is inside the unit, not split out."),
    "origen-commentary-john-grc": (
        "exact to Preuschen's section (book.section). Only books 1, 2, 6, 10, "
        "13, 19, 20, 28 and 32 survive whole; books 4 and 5 are fragments, "
        "cited book.fragment."),
    "athenaeus-deipnosophists-yonge": (
        "exact to the source's divisions, which are Yonge's chapters, numbered "
        "per book. The standard citation of Athenaeus is Casaubon's page and "
        "letter (Ath. 1.2a), which this edition does not mark: a Casaubon "
        "reference cannot be resolved here without a concordance."),
    "appian-the-civil-wars-white": (
        "exact to the source's innermost division: book, Horace White's "
        "chapter, then the standard section. The standard citation is book "
        "and section (App. BC 1.7 is the unit 1.<chapter>.7); White's chapter "
        "is not part of it."),
}
for _s, _ab in (("the-wars-in-spain", "Hisp."), ("the-hannibalic-war", "Hann."),
                ("the-punic-wars", "Pun."), ("the-illyrian-wars", "Ill."),
                ("the-syrian-wars", "Syr."), ("the-mithridatic-wars", "Mith.")):
    TEI_PROSE_HONESTY[f"appian-{_s}-white"] = _APPIAN.format(ab=_ab)
# The books Appian left only in fragments are numbered by fragment, as
# White prints them (the Gallic History in Roman numerals).
for _s in ("concerning-the-kings", "concerning-italy", "the-samnite-history",
           "the-gallic-history", "of-sicily-and-the-other-islands",
           "numidian-affairs", "macedonian-affairs"):
    TEI_PROSE_HONESTY[f"appian-{_s}-white"] = (
        "exact to the fragment, numbered as Horace White's translation numbers "
        "the surviving fragments; other editions of Appian number them "
        "differently, so a fragment reference must name the edition.")
# A level the source misnames: Appian's Syrian and Illyrian Wars mark the
# standard sections as "card" and White's chapters as "textpart".
TEI_PROSE_LEVELS = {
    "origen-commentary-john-grc": "book.section",
    "appian-the-syrian-wars-white": "chapter.section",
    "appian-the-illyrian-wars-white": "chapter.section",
}


# Numbering slips in the source, fixed by rule (rule 2) so a refetch reruns
# them: (milestone unit or division subtype, printed n, which occurrence of
# that n, 1-based) -> the n the sequence and the heading require.
TEI_PROSE_N_FIX = {
    # Book III is headed "Book III" but numbered n="1" like Book I.
    "cicero-de-officiis-miller": {("book", "1", 2): "3"},
    # Two milestones numbered 35; the second sits where 36 belongs (34, 35, 35, 37).
    "cicero-de-senectute-falconer": {("section", "35", 2): "36"},
}


def tei_fix_n(body, slug):
    fix = TEI_PROSE_N_FIX.get(slug)
    if not fix or body is None:
        return
    seen = {}
    for e in body.iter():
        if e.tag == TEI_NS + "div" and e.get("type") == "textpart":
            kind = e.get("subtype")
        elif e.tag == TEI_NS + "milestone":
            kind = e.get("unit")
        else:
            continue
        k = (kind, e.get("n"))
        seen[k] = seen.get(k, 0) + 1
        if k + (seen[k],) in fix:
            e.set("n", fix[k + (seen[k],)])


def tei_cuts(e, units):
    """The numbered milestones of the given units inside e, in order."""
    return [m for m in e.iter(TEI_NS + "milestone")
            if m.get("unit") in units and re.search(r"\d", m.get("n") or "")]


def tei_slice(el, start, end):
    """A copy of el holding only what lies between two milestones in
    document order (start None: from the beginning; end None: to the end).
    Elements cut across keep their tags, so a paragraph split mid-way is
    still a paragraph on each side and tei_split reads both halves the same
    way it reads a whole one."""
    on = [start is None]

    def add(new, t):
        if not t:
            return
        if len(new):
            new[-1].tail = (new[-1].tail or "") + t
        else:
            new.text = (new.text or "") + t

    def rec(e):
        was_on = on[0]
        new = ET.Element(e.tag, e.attrib)
        if on[0]:
            new.text = e.text
        for c in e:
            if c is start:
                on[0] = True
            elif c is end:
                on[0] = False
            else:
                cc = rec(c)
                if cc is not None:
                    new.append(cc)
            if on[0] and c is not end:
                add(new, c.tail)
        return new if (was_on or on[0] or len(new) or new.text) else None

    return rec(el) if el is not start else ET.Element(el.tag)


# A title the file's titleStmt gets wrong, by slug (the text is untouched).
TEI_PROSE_TITLE = {
    "tertullian-de-baptismo-lat": "De Baptismo",       # filed as "De Anima"
    "augustine-contra-secundinum-lat": "Contra Secundinum",
    "augustine-de-duabus-animabus-lat": "De Duabus Animabus",
    "augustine-de-gratia-christi-lat": "De Gratia Christi",
    "augustine-contra-duas-epistulas-pelagianorum-lat": "Contra Duas Epistulas Pelagianorum",
    "ambrose-expositio-lucam-lat": "Expositio Evangelii secundum Lucam",
    "eucherius-passio-agaunensium-lat": "Passio Agaunensium Martyrum",  # titleStmt empty
    "adamnan-de-locis-sanctis-lat": "De Locis Sanctis",
    # Geyer printed it as "S. Silviae Peregrinatio", the old misattribution;
    # since Férotin (1903) the pilgrim is Egeria.
    "egeria-itinerarium-lat": "Itinerarium Egeriae",
}
TEI_PROSE_AUTHOR = {"egeria-itinerarium-lat": "Egeria"}
# A line added to a book's honesty where the file is not what its title says.
TEI_PROSE_HONESTY_ADD = {
    "augustine-de-gratia-christi-lat": (
        "This file holds Book I only, De gratia Christi (55 sections, the ids); "
        "Book II, De peccato originali, printed with it in CSEL 42, is not in it."),
}


def convert_tei_prose(path, slug, abbrev):
    T = TEI_NS
    root = tei_load(path)
    title, author, transl = tei_meta(root)
    title = TEI_PROSE_TITLE.get(slug, title)
    author = TEI_PROSE_AUTHOR.get(slug, author)
    body = root.find(f".//{T}body")
    if (not transl and ogl(path)
            and is_translation(body)):
        # First1KGreek names the translator only as the printed book's author.
        transl = tei_edition(root).get("author", "")
    tei_fix_n(body, slug)
    nbeta = tei_beta(body)
    units, pending_head, levels = [], [], []
    nnotes = 0

    def is_part(e):
        return e.tag == T + "div" and e.get("type") == "textpart"

    parent_of = {c: p for p in body.iter() for c in p} if body is not None else {}

    def aside(e):
        if re.search(r"\d", e.get("n") or ""):
            return False
        return any(is_part(d) and re.search(r"\d", d.get("n") or "")
                   and d.get("subtype") != e.get("subtype")
                   for d in parent_of.get(e, []))

    def visit(e, path_ns):
        nonlocal nnotes
        kids = [c for c in e if is_part(c)]
        # Not every division is a level: Yonge's Philippics put an argument
        # (n="arg", once misspelt subtype="argumnt") beside the numbered
        # chapters -- a unit, but not a level of the citation. An unnumbered
        # division is an aside when numbered siblings of another kind stand
        # beside it. (Plutarch's "Agis" / "Cleomenes" books are unnumbered
        # too, but have no such siblings: they are a level.)
        if (is_part(e) and e.get("subtype") and not aside(e)
                and e.get("subtype").lower() not in levels):
            levels.append(e.get("subtype").lower())
        if is_part(e) and not kids:
            if cut and tei_cuts(e, cut):
                split(e, path_ns)
            elif outside:                       # one section, opened outside
                leaf(e, ".".join(path_ns + outside)); outside.clear()
            else:
                leaf(e, ".".join(path_ns))
            return
        names = csel_part_names(e, is_part) if csel else {}
        for c in e:
            if is_part(c):
                # An unnumbered part (a preface, a table of chapters): "?"
                # in the books already built; a CSEL book names it by its
                # subtype instead (1.preface), a citable name.
                visit(c, path_ns + [c.get("n") or names.get(c) or (c.get("subtype", "?").lower()
                                                                   if csel else "?")])
            elif any(is_part(d) for d in c.iter()):
                visit(c, path_ns)               # a wrapper (the translation div)
            elif c.tag == T + "milestone":
                # A section milestone standing just OUTSIDE the division it
                # opens (Stählin's Clement: <milestone n="1"/><div n="1">):
                # the text before the division's first inner milestone is
                # that section, not a heading.
                if cut and c.get("unit") in cut:
                    outside[:] = [c.get("n")]
            else:
                # Text between divisions (a book's <head>, an argument):
                # kept, riding on the next unit as apparatus.head.
                t, _s, n2, _c = tei_split(c)
                if t:
                    pending_head.append(t)
                if n2:
                    pending_head.extend(n["text"] for n in n2)

    def split(e, path_ns):
        """A division cut at its section milestones (Cicero's essays: the
        sections are <milestone unit="section"/> inside the paragraphs, not
        divisions). Each section becomes a unit; what precedes the first
        (the title) rides on it as apparatus.head."""
        ms = tei_cuts(e, cut)
        pre = tei_slice(e, None, ms[0])
        t, _s, n2, _c = tei_split(pre)
        if t and outside:
            leaf(pre, ".".join(path_ns + outside))
        else:
            if t:
                pending_head.append(t)
            pending_head.extend(n["text"] for n in n2)
        outside.clear()
        chapter = None
        chap = {m: m.get("n") for m in e.iter(T + "milestone") if m.get("unit") == "chapter"}
        order = [m for m in e.iter(T + "milestone") if m in chap or m in ms]
        at = {}
        for m in order:
            if m in chap:
                chapter = chap[m]
            else:
                at[m] = chapter
        for i, m in enumerate(ms):
            piece = tei_slice(e, m, ms[i + 1] if i + 1 < len(ms) else None)
            leaf(piece, ".".join(path_ns + [m.get("n")]),
                 {"chapter": at[m]} if at.get(m) else None)
        if cut[0] not in levels:
            levels.append(cut[0])

    def leaf(e, ref, milestones=None):
        nonlocal nnotes, nrefs, nfol, ncode, nnum
        if True:
            text, _stage, notes, sic = tei_split(e)
            refs, folios = [], []
            if original:
                # The OCR wrote some lunate sigmas as their code point's
                # NAME ("τῆU+03F2"): decoded by rule, counted.
                text, k = re.subn(r"U\+([0-9A-F]{4})", lambda m: chr(int(m.group(1), 16)), text)
                ncode += k
            if slug in TEI_PROSE_VERSE_NUMERALS:
                # Swete prints the verse number glued to the verse's first
                # word ("⁷καὶ"); the unit id already carries it.
                text, k = RE_VERSE_NUMERAL.subn("", text, count=1)
                nnum += k
            if slug in TEI_PROSE_BRACKETS:
                text, refs, folios = tei_brackets(text)
                nrefs += len(refs); nfol += len(folios)
            links, seen = [], set()
            for pl in e.iter(T + "placeName"):
                m = RE_TGN.search(pl.get("key") or "")
                if m and m.group(1) not in seen:
                    seen.add(m.group(1))
                    links.append({"kind": "place", "target": f"tgn:{m.group(1)}",
                                  "name": clean("".join(pl.itertext()))})
            app = {}
            if pending_head:
                app["head"] = list(pending_head); pending_head.clear()
            if notes:
                app["notes"] = notes; nnotes += len(notes)
            if sic:
                app["sic"] = sic
            nlat = greek and sum(1 for w in text.split() if re.search(r"[A-Za-z]", w))
            if nlat:
                app["latin_letters"] = nlat     # a Latin passage, or OCR residue
            if refs:
                app["refs"] = refs
            if folios:
                app["folio"] = folios
            if e.find(f".//{T}gap") is not None:
                app["gap"] = True               # a lacuna: flagged, never filled
            if text:
                u = {"id": f"{slug}:{ref}", "ref": f"{abbrev} {ref}", "text": text,
                     "links": links}
                if milestones:
                    u["milestones"] = milestones
                if app:
                    u["apparatus"] = app
                units.append(u)
            elif units and app:
                for k, v in app.items():
                    a = units[-1].setdefault("apparatus", {})
                    if v is True:
                        a[k] = True             # a lacuna in a textless division
                    else:
                        a.setdefault(k, []).extend(v)

    cut = TEI_PROSE_CUT.get(slug)
    csel = ogl(path) is OGL["csel"]
    outside = []
    nrefs = nfol = ncode = nnum = 0
    # The text itself, not a translation: a First1KGreek edition div. (Not
    # read off the markup alone: some Perseus translations are labelled
    # type="edition", and Smart's English Horace xml:lang="lat".)
    ed_div = body.find(f"{T}div[@type='edition']") if body is not None else None
    lang = ed_div.get("{http://www.w3.org/XML/1998/namespace}lang") if ed_div is not None else None
    original = ((ogl(path) is not None and lang == ogl(path)["lang"])
                or (slug in TEI_ORIGINAL and lang in ("lat", "grc")))
    greek = original and lang == "grc"
    if cut and body is not None and not any(is_part(d) for d in body.iter()):
        split(body, [])                         # no divisions at all: De Senectute
    else:
        visit(body, [])
    if pending_head and units:
        units[-1].setdefault("apparatus", {}).setdefault("head", []).extend(pending_head)
    places = sum(len(u["links"]) for u in units)
    # Is each unit ONE numbered division, or a run of them? Josephus in
    # Perseus is divided at Whiston's paragraphs, numbered by their first
    # Niese section (AJ 1.1, 1.5, 1.27...): a citation of AJ 1.3 lives in
    # unit 1.1. Measured, not assumed: count numbering jumps between
    # siblings.
    jumps = steps = 0
    for a, b in zip(units, units[1:]):
        pa, pb_ = a["id"].split(":", 1)[1].split("."), b["id"].split(":", 1)[1].split(".")
        if pa[:-1] == pb_[:-1] and pa[-1].isdigit() and pb_[-1].isdigit():
            steps += 1
            jumps += int(pb_[-1]) - int(pa[-1]) > 1
    spans = steps and jumps / steps > 0.1
    house = ogl(path)["house"] if ogl(path) else "Perseus"
    honesty = ("each unit is the run of numbered sections from its id to the next "
               f"unit's ({jumps:,} of {steps:,} steps skip numbers): a citation "
               "resolves to the unit that contains it" if spans else
               "exact to the source's innermost division (the standard section "
               "numbering, born-in from Perseus)" if house == "Perseus" else
               "exact to the source's innermost division, numbered as the printed "
               f"edition numbers it ({printed_by(root)}). Where a later edition "
               "renumbered the work, the standard citation can differ.")
    if slug in TEI_PROSE_HONESTY and not spans:
        honesty = TEI_PROSE_HONESTY[slug]
    if csel:
        honesty = (honesty.rstrip(".") + ". The text is OCR of the printed CSEL volume, "
                   "machine-corrected (Leipzig, 2014) and NOT proofread: expect misread and "
                   "run-together words. A part the edition leaves unnumbered (a preface, "
                   "a table of chapters) is named by what it is: 1.preface (several of one "
                   "kind, by the part each stands before: 2.toc, 2.tocb); the editor's "
                   "list of manuscript sigla, where the file has one, is its own unit, "
                   "mss, not the author's text.")
    if slug in TEI_PROSE_HONESTY_ADD:
        honesty = honesty.rstrip(".") + ". " + TEI_PROSE_HONESTY_ADD[slug]
    rights = perseus_rights(root, path, original=slug in TEI_ORIGINAL)
    if slug in TEI_RIGHTS_NOTE:
        rights["note"] += " " + TEI_RIGHTS_NOTE[slug]
    source = {"path": os.path.relpath(path, CORPUS), "format": "tei",
              "translator": transl, "sha256": sha256(path)}
    if original:
        # The text itself, not a translation: say whose edition it is.
        source["edition"] = tei_edition(root)
        source["language"] = ed_div.get("{http://www.w3.org/XML/1998/namespace}lang")
    latin = sum(u.get("apparatus", {}).get("latin_letters", 0) for u in units)
    latin_units = sum(1 for u in units if u.get("apparatus", {}).get("latin_letters"))
    return {"slug": slug, "title": title, "author": author,
            "source": source,
            "scheme": {"citation": f"{abbrev} {TEI_PROSE_LEVELS.get(slug) or '.'.join(levels)}",
                       "resolution": ((TEI_PROSE_LEVELS[slug].split(".")[-1]
                                       if slug in TEI_PROSE_LEVELS else
                                       levels[-1] if levels else "section"))
                                     + (" (span)" if spans else ""),
                       "honesty": honesty,
                       "note": f"{house} TEI, one unit per innermost textpart div. "
                               f"{nnotes} translator's/editor's footnote(s) lifted out of "
                               f"the reading text into apparatus.notes; text between "
                               f"divisions (headings, arguments) kept as apparatus.head"
                               + (f"; {places} place reference(s) linked by Getty TGN id "
                                  f"(Perseus's gazetteer glosses dropped from the text, the "
                                  f"id kept)." if house == "Perseus" else ".")
                               + (f" {nbeta} Greek phrase(s) the file writes in beta code "
                                  f"converted to Unicode by the standard table." if nbeta else "")
                               + (f" {nrefs} bracketed reference(s) the editor printed inside "
                                  f"the text {TEI_PROSE_BRACKETS[slug]} lifted out into "
                                  f"apparatus.refs as printed, NOT resolved"
                                  + (f" to verse ids (his Psalms follow the Greek numbering); "
                                     f"{nfol} manuscript folio mark(s) ([fol. 51]) lifted into "
                                     f"apparatus.folio, a word they split rejoined"
                                     if nfol else "")
                                  + " (a bracket the source leaves unclosed stays in the text)."
                                  if nrefs or nfol else "")
                               + (f" {latin} word(s) in {latin_units} unit(s) carry Latin "
                                  f"letters -- a Latin passage the edition prints, or OCR "
                                  f"residue in the source (r for γ, a for α): left as the "
                                  f"source has them, and counted on each such unit as "
                                  f"apparatus.latin_letters, so a reader can tell a clean "
                                  f"unit from a damaged one." if greek and latin else "")
                               + (f" {nnum} printed verse number(s) glued to a verse's "
                                  f"first word dropped (the id carries the number)." if nnum else "")
                               + (f" {ncode} character(s) the source writes as a code-point "
                                  f"name (U+03F2) decoded to the character." if ncode else "")},
            "rights": rights,
            "units": units}


# CATENAE: J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum
# (Oxford, 1838-44), from First1KGreek. A catena strings the fathers'
# comments (Chrysostom, Origen, Cyril...) on each verse, lemma then
# comments. The files divide only by the ancient KEPHALAIA, never by
# modern chapter. Cramer printed the VERSE number beside each lemma -- as a
# margin note in Matthew, as a bare <lb n="12"/> between paragraphs in the
# epistles, where it is mixed with his page-line numbers (5, 10, 15...).
# The chapter is printed nowhere. So which marks are verses, and in which
# chapter, was MEASURED: pipeline/place_catena.py matches each candidate
# mark's lemma against the Robinson-Pierpont Greek NT (2018, PD; pinned)
# under the rule that chapters only advance, and COMMITS its decisions as
# data/catenae/<slug>.json. This converter only reads them: every placed
# mark names the kephalaion and printed number it expects, so a changed
# source fails loudly instead of misplacing comments.
# A unit is one placed mark: the lemma and the comments after it up to the
# next placed mark, id = chapter.verse (a lemma that runs on over a second
# mark is a range, 7.1-2). A kephalaion with no placed mark is one
# unlinked unit (k41).
CATENA = {
    # slug: (abbrev, OSIS book, Robinson-Pierpont file stem)
    "catena-matthew-cramer-grc": ("Cat. Matt.", "Matt", "MAT"),
    "catena-mark-cramer-grc": ("Cat. Mk.", "Mark", "MAR"),
    "catena-luke-cramer-grc": ("Cat. Lk.", "Luke", "LUK"),
    "catena-john-cramer-grc": ("Cat. Jn.", "John", "JOH"),
    "catena-acts-cramer-grc": ("Cat. Act.", "Acts", "ACT"),
    "catena-romans-cramer-grc": ("Cat. Rom.", "Rom", "ROM"),
    "catena-1corinthians-cramer-grc": ("Cat. 1 Cor.", "1Cor", "1CO"),
    "catena-2corinthians-cramer-grc": ("Cat. 2 Cor.", "2Cor", "2CO"),
    "catena-galatians-cramer-grc": ("Cat. Gal.", "Gal", "GAL"),
    "catena-ephesians-cramer-grc": ("Cat. Eph.", "Eph", "EPH"),
    "catena-philippians-cramer-grc": ("Cat. Phil.", "Phil", "PHP"),
    "catena-colossians-cramer-grc": ("Cat. Col.", "Col", "COL"),
    "catena-1thessalonians-cramer-grc": ("Cat. 1 Thess.", "1Thess", "1TH"),
    "catena-2thessalonians-cramer-grc": ("Cat. 2 Thess.", "2Thess", "2TH"),
    "catena-1timothy-cramer-grc": ("Cat. 1 Tim.", "1Tim", "1TI"),
    "catena-2timothy-cramer-grc": ("Cat. 2 Tim.", "2Tim", "2TI"),
    "catena-titus-cramer-grc": ("Cat. Tit.", "Titus", "TIT"),
    "catena-philemon-cramer-grc": ("Cat. Philem.", "Phlm", "PHM"),
    "catena-hebrews-cramer-grc": ("Cat. Heb.", "Heb", "HEB"),
    "catena-james-cramer-grc": ("Cat. Jas.", "Jas", "JAM"),
    "catena-1peter-cramer-grc": ("Cat. 1 Pet.", "1Pet", "1PE"),
    "catena-2peter-cramer-grc": ("Cat. 2 Pet.", "2Pet", "2PE"),
    "catena-1john-cramer-grc": ("Cat. 1 Jn.", "1John", "1JO"),
    "catena-2john-cramer-grc": ("Cat. 2 Jn.", "2John", "2JO"),
    "catena-3john-cramer-grc": ("Cat. 3 Jn.", "3John", "3JO"),
}
CATENA_DIR = os.path.join(HERE, "..", "data", "catenae")
# Kephalaia that are apparatus, not commentary: Cramer's table of contents,
# his index of authors, addenda, and the "Supplementum" of variant readings
# by page and line (2 Cor, Hebrews), whose numbers are LINE numbers. Their
# numbers are never verse candidates; their text stays, one unit each.
CATENA_APPARATUS = re.compile(r"^(toc|authors|index|addenda|sup\w*)$")


def catena_marks(body):
    """The catena as a flat walk: one item per child of each kephalaion,
    with the CANDIDATE verse marks in document order (ordinal). A candidate
    is a margin note or a bare <lb n> between paragraphs with a number, or
    a margin note inside a paragraph that is not the lemma just marked (a
    mark inside the lemma itself only extends it: `also`)."""
    T = TEI_NS
    items, ordinal = [], -1
    for k in body.iter(T + "div"):
        if k.get("subtype") != "chapter":
            continue
        kn = k.get("n")
        just_marked = False
        apparatus = bool(CATENA_APPARATUS.match(kn or ""))
        for c in k:
            n = None
            if c.tag == T + "note" and c.get("type") == "marginal":
                n, src = clean("".join(c.itertext())), "margin"
            elif c.tag == T + "lb":
                n, src = c.get("n") or "", "lb"
            if n is not None:
                if n.isdigit() and not apparatus:
                    ordinal += 1
                    items.append({"k": kn, "kind": "mark", "n": n, "ord": ordinal, "src": src})
                    just_marked = True
                continue
            inner = [clean("".join(x.itertext())) for x in c.iter(T + "note")
                     if x.get("type") == "marginal"]
            inner = [x for x in inner if x.isdigit() and not apparatus]
            if c.tag == T + "p" and inner and not just_marked:
                ordinal += 1
                items.append({"k": kn, "kind": "mark", "n": inner[0], "ord": ordinal,
                              "src": "margin"})
                inner = inner[1:]
            items.append({"k": kn, "kind": "head" if c.tag == T + "head" else "el",
                          "el": c, "also": inner})
            if c.tag == T + "p":
                just_marked = False
    return items


def catena_lemma(items, i):
    """The lemma a mark at items[i] stands beside: the next paragraph."""
    for it in items[i + 1:]:
        if it["kind"] == "mark":
            return ""
        if it["kind"] == "el" and it["el"].tag == TEI_NS + "p":
            return clean("".join(it["el"].itertext()))
    return ""


def catena_sid(base, seen):
    """A second section on the same verse (or kephalaion) is that id + b, a
    third + c, in the order Cramer prints them: 9.20, 9.20b. Deliberate, so
    main()'s order-dependent ~N dedupe never has to step in."""
    seen[base] = seen.get(base, 0) + 1
    k = seen[base]
    return base if k == 1 else base + "abcdefghijklmnopqrstuvwxyz"[k - 1]


def convert_catena(path, slug):
    T = TEI_NS
    abbrev, osis, _stem = CATENA[slug]
    root = tei_load(path)
    title, _a, _t = tei_meta(root)
    body = root.find(f".//{T}body")
    placed_doc = json.load(open(os.path.join(CATENA_DIR, slug + ".json"), encoding="utf-8"))
    placed = {p["ord"]: p for p in placed_doc["placed"]}
    items = catena_marks(body)
    units, seen = [], {}
    nnotes = 0

    def is_margin(e):
        return e.tag == T + "note" and e.get("type") == "marginal"

    def flush(sec):
        nonlocal nnotes
        if sec is None or not (sec["els"] or sec["head"]):
            return
        texts, notes = [], []
        for el in sec["els"]:
            el = copy.deepcopy(el)
            for par in list(el.iter()):
                for c in list(par):
                    if is_margin(c):
                        # Drop the mark, keep the text after it in place.
                        kids = list(par)
                        j = kids.index(c)
                        if j:
                            kids[j - 1].tail = (kids[j - 1].tail or "") + (c.tail or "")
                        else:
                            par.text = (par.text or "") + (c.tail or "")
                        par.remove(c)
            t, _st, n2, _sic = tei_split(el)
            if t:
                texts.append(t)
            notes.extend(n2)
        app = {}
        if sec["head"]:
            app["head"] = sec["head"]
        if notes:
            app["notes"] = notes; nnotes += len(notes)
        text = " ".join(texts)
        lat = sum(1 for w in text.split() if re.search(r"[A-Za-z]", w))
        if lat:
            app["latin_letters"] = lat
        if "p" in sec:
            pl = sec["p"]
            ch, v = pl["chapter"], pl["verse"]
            also = [int(a) for a in sec["also"] if int(a) > v]
            last = max(also) if also else None
            base = f"{ch}.{v}" + (f"-{last}" if last else "")
            sid = catena_sid(base, seen)
            match = "checked" if pl["score"] >= 0.3 else "weak"
            links = [{"kind": "scripture", "target": f"kjv:{osis}.{ch}.{x}", "match": match}
                     for x in range(v, (last or v) + 1)]
            ms = {"kephalaion": pl["k"], "margin": pl["n"]}
            ref = f"{ch}:{v}" + (f"-{last}" if last else "")
        else:
            sid, links, ms, ref = (catena_sid(f"k{sec['k']}", seen), [], {"kephalaion": sec["k"]},
                                   f"κεφ. {sec['k']}")
        u = {"id": f"{slug}:{sid}", "ref": f"{abbrev} {ref}", "text": text,
             "links": links, "milestones": ms}
        if app:
            u["apparatus"] = app
        units.append(u)

    sec, cur_k = None, None
    for it in items:
        if it["k"] != cur_k:
            # A new kephalaion: what came before stays with its own section;
            # the new one opens unlinked until its first placed mark.
            flush(sec)
            cur_k = it["k"]
            sec = {"k": cur_k, "els": [], "head": [], "also": []}
        if it["kind"] == "mark":
            pl = placed.get(it["ord"])
            if pl is None:
                continue                        # a page-line number, or unplaceable
            if (pl["k"], pl["n"]) != (it["k"], it["n"]):
                raise ValueError(f"{slug}: candidate {it['ord']} is k{it['k']} n{it['n']}, "
                                 f"{CATENA_DIR}/{slug}.json expects k{pl['k']} n{pl['n']}")
            if "p" in sec:
                flush(sec)
                sec = {"k": cur_k, "els": [], "head": [], "also": []}
            elif len(sec["els"]) <= 1:
                # The kephalaion's title paragraph: a heading of the first unit.
                sec["head"] += [t for t in (clean("".join(e.itertext())) for e in sec["els"]) if t]
                sec["els"] = []
            else:
                # More than a title before the first placed mark: its own
                # unlinked unit, k<n>.
                flush(sec)
                sec = {"k": cur_k, "els": [], "head": [], "also": []}
            sec["p"] = pl
            continue
        if it["kind"] == "head":
            sec["head"].append(clean("".join(it["el"].itertext())))
            continue
        sec["els"].append(it["el"])
        if "p" in sec and len([e for e in sec["els"] if e.tag == T + "p"]) == 1:
            sec["also"] += it["also"]           # a mark inside the lemma: a range
    flush(sec)
    linked = sum(1 for u in units if u["links"])
    weak = sum(1 for u in units if u["links"] and u["links"][0]["match"] == "weak")
    return {"slug": slug, "title": title, "author": "Catena (Cramer)",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "tei",
                       "translator": "", "sha256": sha256(path),
                       "edition": tei_edition(root), "language": "grc"},
            "scheme": {"citation": f"{abbrev} chapter.verse (placed sections); k<kephalaion> (the rest)",
                       "resolution": "verse (placed sections); kephalaion (the rest)",
                       "honesty": placed_doc["honesty"],
                       "note": f"First1KGreek TEI of Cramer's catena. One unit per verse mark "
                               f"placed by pipeline/place_catena.py (lemma and the comments "
                               f"after it); {linked} unit(s) link to the KJV verse(s) they "
                               f"comment on ({weak} weak: the lemma shares under 30% of its "
                               f"words with the verse). Where Cramer prints two sections "
                               f"on one verse, the second is that id + b (9.20b), a third + c. "
                               f"{nnotes} footnote(s) in "
                               f"apparatus.notes; kephalaion headings and titles in "
                               f"apparatus.head. Units with Latin-letter words (OCR residue) "
                               f"carry apparatus.latin_letters."},
            "rights": perseus_rights(root, path),
            "units": units}


# Two catenae First1KGreek already divides BY VERSE, each verse div naming
# its passage as a CTS urn (corresp="...tlg0031.tlg006:7.9-7.12"): nothing
# to measure, the encoder's reading is read. The Munich-type Romans
# (Rom 7-16) also divides each verse into its lemma and one div per father
# (corresp="#Chrysostom"): each comment is its own unit, 7.9-12.c1, with
# the father named, so a citation of "Chrysostom on Rom 7:9 in the catena"
# has an address. Jude: one unit per verse div.
CATENA_VERSES = {
    # slug: (abbrev, OSIS book)
    "catena-romans-monacensis-cramer-grc": ("Cat. Rom. Monac.", "Rom"),
    "catena-jude-cramer-grc": ("Cat. Jud.", "Jude"),
}
RE_CTS_PASSAGE = re.compile(r":(\d+)\.(\d+)(?:-(?:(\d+)\.)?(\d+))?$")  # 7.9-7.12, 15.28-29
# Where the encoder's passage is not the KJV's verse. The Byzantine text
# (and so Cramer's catena) prints the doxology "To him that is of power"
# after Rom 14:23, as 14:24-26; the KJV prints it as 16:25-27. The unit id
# keeps the encoder's citation; the link goes to the KJV's verse.
CATENA_KJV_MOVED = {("Rom", 14, 24): (16, 25), ("Rom", 14, 25): (16, 26), ("Rom", 14, 26): (16, 27)}
# The rubric "Τοῦ Αὐτοῦ" (of the same) is encoded as "Same": the father is
# the one before it in the same verse.
CATENA_BY_SAME = "Same"
CATENA_FATHERS = {"Chrysostom", "Theodoret", "Cyril", "Gennadius", "Monachus", "Photius",
                  "Severianus", "Oecumenius", "Isidore", "Basil", "Theodore", "Origen", "Maximus",
                  "Nyssa", "Diodorus", "Chrysologus", "Methodius", "Clement", "Agathius",
                  "Euthalius", "Caesarius", "Patara", "Didymus"}


def kjv_unit_ids():
    with open(os.path.join(HERE, "..", "data", "uids", "wordhoard.uids.json"), encoding="utf-8") as f:
        return {k for k in json.load(f)["uids"] if k.startswith("kjv:")}


def convert_catena_verses(path, slug):
    T = TEI_NS
    abbrev, osis = CATENA_VERSES[slug]
    root = tei_load(path)
    title, _a, _t = tei_meta(root)
    body = root.find(f".//{T}body")
    units, seen, pending_head = [], {}, []
    nnotes = nby = nsame = nmoved = 0
    odd_by = collections.Counter()
    kjv = kjv_unit_ids()

    def target(ch, v):
        nonlocal nmoved
        c2, v2 = CATENA_KJV_MOVED.get((osis, ch, v), (ch, v))
        nmoved += (c2, v2) != (ch, v)
        t = f"kjv:{osis}.{c2}.{v2}"
        if t not in kjv:
            raise ValueError(f"{slug}: the encoder's {ch}:{v} is no KJV verse ({t}); "
                             f"add it to CATENA_KJV_MOVED")
        return t

    def passage(cr):
        m = RE_CTS_PASSAGE.search(cr or "")
        if not m:
            raise ValueError(f"{slug}: verse div without a passage urn: {cr!r}")
        c1, v1 = int(m.group(1)), int(m.group(2))
        c2 = int(m.group(3)) if m.group(3) else c1
        v2 = int(m.group(4)) if m.group(4) else v1
        if c2 != c1:
            raise ValueError(f"{slug}: a passage across chapters: {cr!r}")
        return c1, v1, v2

    def add(sid, ref, e, links, ms, by=None):
        nonlocal nnotes
        text, _stage, notes, _sic = tei_split(e)
        seen[sid] = seen.get(sid, 0) + 1
        if seen[sid] > 1:
            sid = f"{sid}~{seen[sid]}"
        u = {"id": f"{slug}:{sid}", "ref": f"{abbrev} {ref}", "text": text,
             "links": links, "milestones": ms}
        app = {}
        if pending_head:
            app["head"] = list(pending_head); pending_head.clear()
        if notes:
            app["notes"] = notes; nnotes += len(notes)
        lat = sum(1 for w in text.split() if re.search(r"[A-Za-z]", w))
        if lat:
            app["latin_letters"] = lat
        if by:
            u["by"] = by
        if app:
            u["apparatus"] = app
        units.append(u)

    for k in body.iter(T + "div"):
        if k.get("subtype") != "chapter":
            continue
        for c in k:
            if c.tag in (T + "head", T + "p"):
                # A kephalaion's heading or title paragraph: on the next unit.
                t = clean("".join(c.itertext()))
                if t:
                    pending_head.append(t)
                continue
            if not (c.tag == T + "div" and c.get("subtype") == "verse"):
                continue
            parts = [x for x in c if x.tag == T + "div"]
            lemma = [x for x in parts if x.get("n") == "verse"]
            ch, v1, v2 = passage(c.get("corresp") or (lemma[0].get("corresp") if lemma else ""))
            base = f"{ch}.{v1}" + (f"-{v2}" if v2 != v1 else "")
            ref = f"{ch}:{v1}" + (f"-{v2}" if v2 != v1 else "")
            links = [{"kind": "scripture", "target": target(ch, x), "match": "encoded"}
                     for x in range(v1, v2 + 1)]
            ms = {"kephalaion": k.get("n")}
            if not parts:
                add(base, ref, c, links, ms)
                continue
            prev_by = None
            for x in parts:
                if x.get("n") == "verse":
                    add(base, ref, x, links, ms)
                else:
                    by = (x.get("corresp") or "").lstrip("#") or None
                    if by == CATENA_BY_SAME and prev_by:
                        by = prev_by; nsame += 1
                    elif by and by not in CATENA_FATHERS:
                        odd_by[by] += 1
                    prev_by = by or prev_by
                    nby += bool(by) and by in CATENA_FATHERS
                    add(f"{base}.c{x.get('n')}", f"{ref}, {by or 'comment ' + x.get('n')}",
                        x, links, ms, by)
    if pending_head and units:
        units[-1].setdefault("apparatus", {}).setdefault("head", []).extend(pending_head)
    linked = sum(1 for u in units if u["links"])
    return {"slug": slug, "title": title, "author": "Catena (Cramer)",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "tei",
                       "translator": "", "sha256": sha256(path),
                       "edition": tei_edition(root), "language": "grc"},
            "scheme": {"citation": f"{abbrev} chapter.verse[-verse]" + (".c<comment>" if nby else ""),
                       "resolution": "verse" + (" (lemma); comment (each father's)" if nby else ""),
                       "honesty": ("Each unit's verse(s) are the passage the First1KGreek encoder "
                                   "names on its verse div (a CTS urn), read, not measured, and "
                                   "not checked here against the Greek NT. "
                                   + (f"{nby} comment(s) carry the father the file names (by); "
                                      "the name is the encoder's reading of Cramer's rubric"
                                      + (f" ({nsame} \"of the same\" rubric(s) given the father "
                                         "before them)" if nsame else "")
                                      + (". Kept as encoded but not a father's name: "
                                         + ", ".join(f"{k} ({v})" for k, v in sorted(odd_by.items()))
                                         if odd_by else "") + ". "
                                      if nby else "")
                                   + (f"{nmoved} verse(s) link to the KJV's numbering of a verse "
                                      "the encoder numbers otherwise (the Byzantine Romans "
                                      "doxology, 14:24-26, is the KJV's 16:25-27). "
                                      if nmoved else "")
                                   + "The text is unproofread OCR; Latin-letter words are counted "
                                     "per unit as apparatus.latin_letters."),
                       "note": f"First1KGreek TEI of Cramer's catena, divided by verse in the "
                               f"file. {linked} unit(s) link to the KJV verse(s) they comment "
                               f"on (match: encoded). {nnotes} footnote(s) in apparatus.notes; "
                               f"kephalaion headings and titles in apparatus.head."},
            "rights": perseus_rights(root, path),
            "units": units}

# Perseus LETTERS: Cicero's correspondence in Shuckburgh's translation
# (1899-1900). Shuckburgh printed the letters in ONE chronological series,
# numbered I-CMXXXI; Perseus split that series into four files by
# collection and labels each letter with its canonical citation,
# n="text=A:book=4:letter=1". The unit id is that citation (Att. 4.1), the
# spine every other book uses. Three things the files do that the ids must
# not hide:
#   - a letter Shuckburgh split in two carries its section range
#     (Att. 12.5.1-2 and 12.5.4): the range is part of the id;
#   - six citations are printed twice under different Shuckburgh numbers
#     (his own heads repeat them, e.g. LXXXIX and CXXIII both "A IV, 1"):
#     each of those gets its Shuckburgh number in the id, "4.1~s89",
#     because which is right cannot be settled from the translation alone;
#   - the Quintus file holds its 27 letters twice (an artifact of splitting
#     "Q FR" in two), and the Friends file holds them a third time. Each is
#     kept once, in the Quintus book; the copies are counted, not built.
# Shuckburgh's number rides on every unit as edition.shuckburgh.
TEI_LETTERS = {
    "cicero-letters-atticus-shuckburgh": ("Cic. Att.", "A"),
    "cicero-letters-friends-shuckburgh": ("Cic. Fam.", "F"),
    "cicero-letters-quintus-shuckburgh": ("Cic. Q. fr.", "Q FR"),
    "cicero-letters-brutus-shuckburgh": ("Cic. ad Brut.", "BRUT."),
}
RE_LETTER_N = re.compile(r"text=([^:]+):book=(\d+):letter=(\d+[a-z]?)(?:\.(\d+(?:-\d+)?))?$")
LETTER_HEAD = ("epigraph", "head", "argument")


def convert_tei_letters(path, slug, abbrev, text_code):
    T = TEI_NS
    root = tei_load(path)
    title, author, transl = tei_meta(root)
    body = root.find(f".//{T}body")
    nbeta = tei_beta(body)
    letters = [d for d in body.iter(T + "div") if d.get("type") == "letter"]
    snum = lambda d: (d.get("{http://www.w3.org/XML/1998/namespace}id")
                      or d.get("id") or "")
    parsed = []
    for d in letters:
        m = RE_LETTER_N.match(d.get("n") or "")
        parsed.append((d, m))
    seen, other, copies, kept = set(), 0, 0, []
    for d, m in parsed:
        if not m or m.group(1) != text_code:
            other += 1                          # another collection's letter
            continue
        key = (d.get("n"), snum(d), " ".join("".join(d.itertext()).split()))
        if key in seen:
            copies += 1                         # the same letter, again
            continue
        seen.add(key)
        kept.append((d, m))
    base = lambda m: f"{m.group(2)}.{m.group(3)}" + (f".{m.group(4)}" if m.group(4) else "")
    # A "letter" with no Shuckburgh number is his essay on one (Att. 2.24,
    # "L. VETTIUS (LETTER L, A II, 24)"): it rides on that letter as
    # apparatus.appendix, not as a second Att. 2.24.
    appendix = {}
    for d, m in [x for x in kept if not snum(x[0])]:
        if any(base(m) == base(m2) and snum(d2) for d2, m2 in kept):
            appendix.setdefault(base(m), []).append(tei_split(d))
            kept.remove((d, m))
    count = {}
    for d, m in kept:
        count[base(m)] = count.get(base(m), 0) + 1
    units, nnotes, dup = [], 0, 0
    for d, m in kept:
        ref = base(m)
        s_no = snum(d)
        if count[ref] > 1:
            dup += 1
            ref = f"{ref}~{s_no or 'note'}"
        head, notes, sics, links, seen_pl = [], [], [], [], set()
        parts = []
        for c in d:
            local = c.tag.split("}")[-1]
            t, _s, n2, c2 = tei_split(c)
            notes.extend(n2); sics.extend(c2)
            if local in LETTER_HEAD:
                if t: head.append(t)
            elif t:
                parts.append(t)
            if c.tail and c.tail.strip():
                parts.append(tei_clean(c.tail))
        if d.text and d.text.strip():
            parts.insert(0, tei_clean(d.text))
        for pl in d.iter(T + "placeName"):
            mm = RE_TGN.search(pl.get("key") or "")
            if mm and mm.group(1) not in seen_pl:
                seen_pl.add(mm.group(1))
                links.append({"kind": "place", "target": f"tgn:{mm.group(1)}",
                              "name": clean("".join(pl.itertext()))})
        text = " ".join(parts)
        if not text:
            continue
        u = {"id": f"{slug}:{ref}", "ref": f"{abbrev} {ref}", "text": text, "links": links}
        if s_no.startswith("s") and s_no[1:].isdigit():
            u["edition"] = {"shuckburgh": int(s_no[1:])}
        app = {}
        if head: app["head"] = head
        notes = [n for n in notes if n.get("text")]
        if notes: app["notes"] = notes; nnotes += len(notes)
        if sics: app["sic"] = sics
        if d.find(f".//{T}gap") is not None: app["gap"] = True
        for t, _s, n2, _c in appendix.pop(base(m), []):
            app.setdefault("appendix", []).append(t)
            if n2: app.setdefault("notes", []).extend(n2); nnotes += len(n2)
        if app: u["apparatus"] = app
        units.append(u)
    rights = perseus_rights(root)
    return {"slug": slug, "title": title, "author": author,
            "source": {"path": os.path.relpath(path, CORPUS), "format": "tei",
                       "translator": transl, "sha256": sha256(path)},
            "scheme": {"citation": f"{abbrev} book.letter",
                       "resolution": "letter",
                       "honesty": ("one unit per letter, at the canonical book.letter "
                                   "citation Perseus labels it with; where Shuckburgh split "
                                   "a letter, the section range is in the id (12.5.1-2); "
                                   f"{dup} unit(s) whose citation Shuckburgh prints twice "
                                   "carry his number as well (4.1~s89) -- which of the two "
                                   "is right is not settled here. Sections within a letter "
                                   "are not marked in this edition."),
                       "note": (f"Shuckburgh's chronological series, numbered on each unit "
                                f"(edition.shuckburgh). His introductions and heads kept "
                                f"as apparatus.head; {nnotes} footnote(s) under "
                                f"apparatus.notes. {other} letter(s) of other collections "
                                f"in this file left to their own book; {copies} exact "
                                f"duplicate(s) of a letter in this file not built twice."
                                + (f" {nbeta} Greek phrase(s) the file writes in beta code "
                                   f"converted to Unicode by the standard table." if nbeta else ""))},
            "rights": rights,
            "units": units}


# Perseus drama: Greek plays in prose translation, marked up as <sp> speeches
# whose <l n="..."> segments are anchored to the GREEK line numbers -- the
# citation every commentary uses (Ant. 450). One unit per segment, so a
# citation resolves to the segment containing it.
TEI_DRAMA = {
    "sophocles-trachiniae-jebb": "Soph. Trach.",
    "sophocles-antigone-jebb": "Soph. Ant.",
    "sophocles-ajax-jebb": "Soph. Aj.",
    "sophocles-oedipus-tyrannus-jebb": "Soph. OT",
    "sophocles-electra-jebb": "Soph. El.",
    "sophocles-philoctetes-jebb": "Soph. Phil.",
    "sophocles-oedipus-colonus-jebb": "Soph. OC",
    "aeschylus-supplices-smyth": "Aesch. Supp.",
    "aeschylus-persians-smyth": "Aesch. Pers.",
    "aeschylus-prometheus-smyth": "Aesch. PV",
    "aeschylus-seven-smyth": "Aesch. Sept.",
    "aeschylus-agamemnon-smyth": "Aesch. Ag.",
    "aeschylus-libation-bearers-smyth": "Aesch. Cho.",
    "aeschylus-eumenides-smyth": "Aesch. Eum.",
    "euripides-cyclops-coleridge": "Eur. Cyc.",
    "euripides-alcestis-coleridge": "Eur. Alc.",
    "euripides-medea-coleridge": "Eur. Med.",
    "euripides-heracleidae-coleridge": "Eur. Heracl.",
    "euripides-hippolytus-coleridge": "Eur. Hipp.",
    "euripides-andromache-coleridge": "Eur. Andr.",
    "euripides-hecuba-coleridge": "Eur. Hec.",
    "euripides-suppliants-coleridge": "Eur. Supp.",
    "euripides-heracles-coleridge": "Eur. HF",
    "euripides-ion-coleridge": "Eur. Ion",
    "euripides-trojan-women-coleridge": "Eur. Tro.",
    "euripides-electra-coleridge": "Eur. El.",
    "euripides-iphigenia-tauris-coleridge": "Eur. IT",
    "euripides-helen-coleridge": "Eur. Hel.",
    "euripides-phoenissae-coleridge": "Eur. Phoen.",
    "euripides-orestes-coleridge": "Eur. Or.",
    "euripides-bacchae-buckley": "Eur. Ba.",
    "euripides-iphigenia-aulis-coleridge": "Eur. IA",
    "euripides-rhesus-coleridge": "Eur. Rh.",
    "aristophanes-clouds-hickie": "Ar. Nub.",
    "plautus-amphitryon-riley": "Pl. Am.",
    "plautus-asinaria-riley": "Pl. As.",
    "plautus-aulularia-riley": "Pl. Aul.",
    "plautus-bacchides-riley": "Pl. Bac.",
    "plautus-captivi-riley": "Pl. Capt.",
    "plautus-casina-riley": "Pl. Cas.",
    "plautus-cistellaria-riley": "Pl. Cist.",
    "plautus-curculio-riley": "Pl. Curc.",
    "plautus-epidicus-riley": "Pl. Epid.",
    "plautus-menaechmi-riley": "Pl. Men.",
    "plautus-mercator-riley": "Pl. Merc.",
    "plautus-miles-gloriosus-riley": "Pl. Mil.",
    "plautus-mostellaria-riley": "Pl. Mos.",
    "plautus-persa-riley": "Pl. Per.",
    "plautus-poenulus-riley": "Pl. Poen.",
    "plautus-pseudolus-riley": "Pl. Ps.",
    "plautus-rudens-riley": "Pl. Rud.",
    "plautus-stichus-riley": "Pl. St.",
    "plautus-trinummus-riley": "Pl. Trin.",
    "plautus-truculentus-riley": "Pl. Truc.",
    "terence-andria-riley": "Ter. An.",
    "terence-heautontimorumenos-riley": "Ter. Haut.",
    "terence-eunuchus-riley": "Ter. Eun.",
    "terence-phormio-riley": "Ter. Ph.",
    "terence-hecyra-riley": "Ter. Hec.",
    "terence-adelphi-riley": "Ter. Ad.",
}
# Per-book line-number fixes (rule 2: never hand-edit a source; fix here so it
# reruns on refetch). Each is a typo in the Perseus file, shown by context.
TEI_DRAMA_N_FIX = {
    # Antigone's half-line completing Oedipus' 1099 ("Where? Where?" /
    # "Father, father,"), between 1099 and 1100: the file says 1009a.
    ("sophocles-oedipus-colonus-jebb", "1009a"): "1099a",
    # Between 405 and 410, a line number with a stray digit.
    ("aeschylus-supplices-smyth", "4097"): "407",
    # Between 1187 and 1189, and between 562 and 564: digits dropped / doubled.
    ("euripides-iphigenia-tauris-coleridge", "188"): "1188",
    ("euripides-helen-coleridge", "5563"): "563",
}


def convert_tei_drama(path, slug, abbrev):
    T = "{http://www.tei-c.org/ns/1.0}"
    root = tei_load(path)
    title, author, transl = tei_meta(root)
    body = root.find(f".//{T}body")
    units, pending_stage, pending_notes, pending_sic, fixes, gaps = [], [], [], [], 0, 0
    section, speaker, personae = "", "", []
    # Roman comedy is divided into acts and scenes (Pl. Am. act 1, scene 2),
    # and heads them ("THE PROLOGUE."): both ride on the next unit. The
    # Greek plays have neither, so nothing changes for them.
    where, pending_head = {}, []

    note_of, seg_text = tei_note, tei_split

    def visit(e):
        nonlocal section, speaker, fixes, gaps
        tag = e.tag
        if tag == T + "div" and e.get("type") == "textpart":
            section = e.get("subtype") or section
            if section in ("act", "scene"):
                where[section] = e.get("n") or ""
                if section == "act":
                    where.pop("scene", None)
        elif tag == T + "head":
            t, s2, n2, c2 = seg_text(e)
            if t: pending_head.append(t)
            pending_notes.extend(n2)
            return
        elif tag == T + "speaker":
            speaker = clean("".join(e.itertext()))
            return
        elif tag == T + "stage":
            t, s2, n2, c2 = seg_text(e)
            pending_stage.extend(x for x in [t] + s2 if x)
            pending_notes.extend(n2)
            pending_sic.extend(c2)
            return
        elif tag == T + "note":
            ps = [clean(" ".join(p.itertext())) for p in e.iter(T + "p")]
            if ps and ps[0].lower() == "dramatis personae":
                personae.extend(x for x in ps[1:] if x)     # the cast list, kept whole
            else:
                n = note_of(e)
                if n.get("text"):
                    pending_notes.append(n)
            return
        elif tag == T + "l":
            n = e.get("n") or ""
            if (slug, n) in TEI_DRAMA_N_FIX:
                n = TEI_DRAMA_N_FIX[(slug, n)]
                fixes += 1
            text, inner, inotes, isic = seg_text(e)
            gap = e.find(f".//{T}gap") is not None
            gaps += gap
            drama = {"speaker": speaker, "section": section}
            drama.update(where)
            if pending_head:
                drama["head"] = list(pending_head)
                pending_head.clear()
            if pending_stage or inner:
                drama["stage"] = pending_stage + inner
            if pending_notes or inotes:
                drama["notes"] = pending_notes + inotes
            if pending_sic or isic:
                drama["sic"] = pending_sic + isic
            if gap:
                drama["gap"] = True
            pending_stage.clear()
            pending_notes.clear()
            pending_sic.clear()
            if text:
                units.append({"id": f"{slug}:{n}", "ref": f"{abbrev} {n}",
                              "text": text, "links": [], "drama": drama})
            elif units:
                for k in ("stage", "notes", "sic", "head"):
                    if drama.get(k):
                        units[-1]["drama"].setdefault(k, []).extend(drama[k])
            else:
                pending_head.extend(drama.get("head", []))
                pending_stage.extend(drama.get("stage", []))
                pending_notes.extend(drama.get("notes", []))
                pending_sic.extend(drama.get("sic", []))
            return
        elif tag == T + "sp":
            speaker = ""
        for c in e:
            visit(c)

    visit(body)
    if units:                                   # the closing exit, a last note
        for k, v in (("stage", pending_stage), ("notes", pending_notes), ("sic", pending_sic),
                     ("head", pending_head)):
            if v:
                units[-1]["drama"].setdefault(k, []).extend(v)
    nnotes = sum(len(u["drama"].get("notes", [])) for u in units)
    # The original's language (Plautus and Terence are cited by the Latin
    # line), and how long the segments really run -- measured, not assumed.
    base = body.get("{http://www.w3.org/XML/1998/namespace}base") or ""
    lang = "Latin" if ":latinLit:" in base else "Greek"
    starts = [int(m.group()) for m in (re.match(r"\d+", u["id"].split(":", 1)[1])
                                       for u in units) if m]
    steps = [b - a for a, b in zip(starts, starts[1:]) if b > a]
    longest = max(steps, default=1)
    within5 = sum(1 for x in steps if x <= 5)
    book = {"slug": slug, "title": title, "author": author,
            "source": {"path": os.path.relpath(path, CORPUS), "format": "tei",
                       "translator": transl, "sha256": sha256(path)},
            "scheme": {"citation": f"{abbrev} line ({lang} lineation)",
                       "resolution": "segment",
                       "honesty": f"prose translation segmented at {lang} line numbers: "
                                  "a citation resolves to the segment that contains it, "
                                  f"not to an exact line ({within5:,} of {len(steps):,} "
                                  f"segments run 5 {lang} lines or fewer; the longest "
                                  f"runs {longest})",
                       "note": f"Perseus TEI, one unit per <l> segment; speaker, choral "
                               f"section and stage directions under each unit's `drama` "
                               f"(stage directions are kept out of the spoken text, never "
                               f"dropped). {fixes} line number(s) corrected by "
                               f"TEI_DRAMA_N_FIX; {gaps} segment(s) contain a lacuna the "
                               f"translator marks as lost (drama.gap). {nnotes} footnote(s) "
                               f"lifted out of the spoken text into drama.notes"
                               + (f"; the cast list is under dramatis_personae ({len(personae)})"
                                  if personae else "") + "."},
            "rights": perseus_rights(root),
            "units": units}
    if personae:
        book["dramatis_personae"] = personae
    return book


# CATENAE: J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum
# (Oxford, 1838-44), from First1KGreek. A catena strings the fathers'
# comments (Chrysostom, Origen, Cyril...) on each verse, lemma then
# comments. The files divide only by the ancient KEPHALAIA, never by
# modern chapter. Cramer printed the VERSE number beside each lemma -- as a
# margin note in Matthew, as a bare <lb n="12"/> between paragraphs in the
# epistles, where it is mixed with his page-line numbers (5, 10, 15...).
# The chapter is printed nowhere. So which marks are verses, and in which
# chapter, was MEASURED: pipeline/place_catena.py matches each candidate
# mark's lemma against the Robinson-Pierpont Greek NT (2018, PD; pinned)
# under the rule that chapters only advance, and COMMITS its decisions as
# data/catenae/<slug>.json. This converter only reads them: every placed
# mark names the kephalaion and printed number it expects, so a changed
# source fails loudly instead of misplacing comments.
# A unit is one placed mark: the lemma and the comments after it up to the
# next placed mark, id = chapter.verse (a lemma that runs on over a second
# mark is a range, 7.1-2). A kephalaion with no placed mark is one
# unlinked unit (k41).
CATENA = {
    # slug: (abbrev, OSIS book, Robinson-Pierpont file stem)
    "catena-matthew-cramer-grc": ("Cat. Matt.", "Matt", "MAT"),
    "catena-mark-cramer-grc": ("Cat. Mk.", "Mark", "MAR"),
    "catena-luke-cramer-grc": ("Cat. Lk.", "Luke", "LUK"),
    "catena-john-cramer-grc": ("Cat. Jn.", "John", "JOH"),
    "catena-acts-cramer-grc": ("Cat. Act.", "Acts", "ACT"),
    "catena-romans-cramer-grc": ("Cat. Rom.", "Rom", "ROM"),
    "catena-1corinthians-cramer-grc": ("Cat. 1 Cor.", "1Cor", "1CO"),
    "catena-2corinthians-cramer-grc": ("Cat. 2 Cor.", "2Cor", "2CO"),
    "catena-galatians-cramer-grc": ("Cat. Gal.", "Gal", "GAL"),
    "catena-ephesians-cramer-grc": ("Cat. Eph.", "Eph", "EPH"),
    "catena-philippians-cramer-grc": ("Cat. Phil.", "Phil", "PHP"),
    "catena-colossians-cramer-grc": ("Cat. Col.", "Col", "COL"),
    "catena-1thessalonians-cramer-grc": ("Cat. 1 Thess.", "1Thess", "1TH"),
    "catena-2thessalonians-cramer-grc": ("Cat. 2 Thess.", "2Thess", "2TH"),
    "catena-1timothy-cramer-grc": ("Cat. 1 Tim.", "1Tim", "1TI"),
    "catena-2timothy-cramer-grc": ("Cat. 2 Tim.", "2Tim", "2TI"),
    "catena-titus-cramer-grc": ("Cat. Tit.", "Titus", "TIT"),
    "catena-philemon-cramer-grc": ("Cat. Philem.", "Phlm", "PHM"),
    "catena-hebrews-cramer-grc": ("Cat. Heb.", "Heb", "HEB"),
    "catena-james-cramer-grc": ("Cat. Jas.", "Jas", "JAM"),
    "catena-1peter-cramer-grc": ("Cat. 1 Pet.", "1Pet", "1PE"),
    "catena-2peter-cramer-grc": ("Cat. 2 Pet.", "2Pet", "2PE"),
    "catena-1john-cramer-grc": ("Cat. 1 Jn.", "1John", "1JO"),
    "catena-2john-cramer-grc": ("Cat. 2 Jn.", "2John", "2JO"),
    "catena-3john-cramer-grc": ("Cat. 3 Jn.", "3John", "3JO"),
}
CATENA_DIR = os.path.join(HERE, "..", "data", "catenae")
# Kephalaia that are apparatus, not commentary: Cramer's table of contents,
# his index of authors, addenda, and the "Supplementum" of variant readings
# by page and line (2 Cor, Hebrews), whose numbers are LINE numbers. Their
# numbers are never verse candidates; their text stays, one unit each.
CATENA_APPARATUS = re.compile(r"^(toc|authors|index|addenda|sup\w*)$")


def catena_marks(body):
    """The catena as a flat walk: one item per child of each kephalaion,
    with the CANDIDATE verse marks in document order (ordinal). A candidate
    is a margin note or a bare <lb n> between paragraphs with a number, or
    a margin note inside a paragraph that is not the lemma just marked (a
    mark inside the lemma itself only extends it: `also`)."""
    T = TEI_NS
    items, ordinal = [], -1
    for k in body.iter(T + "div"):
        if k.get("subtype") != "chapter":
            continue
        kn = k.get("n")
        just_marked = False
        apparatus = bool(CATENA_APPARATUS.match(kn or ""))
        for c in k:
            n = None
            if c.tag == T + "note" and c.get("type") == "marginal":
                n, src = clean("".join(c.itertext())), "margin"
            elif c.tag == T + "lb":
                n, src = c.get("n") or "", "lb"
            if n is not None:
                if n.isdigit() and not apparatus:
                    ordinal += 1
                    items.append({"k": kn, "kind": "mark", "n": n, "ord": ordinal, "src": src})
                    just_marked = True
                continue
            inner = [clean("".join(x.itertext())) for x in c.iter(T + "note")
                     if x.get("type") == "marginal"]
            inner = [x for x in inner if x.isdigit() and not apparatus]
            if c.tag == T + "p" and inner and not just_marked:
                ordinal += 1
                items.append({"k": kn, "kind": "mark", "n": inner[0], "ord": ordinal,
                              "src": "margin"})
                inner = inner[1:]
            items.append({"k": kn, "kind": "head" if c.tag == T + "head" else "el",
                          "el": c, "also": inner})
            if c.tag == T + "p":
                just_marked = False
    return items


def catena_lemma(items, i):
    """The lemma a mark at items[i] stands beside: the next paragraph."""
    for it in items[i + 1:]:
        if it["kind"] == "mark":
            return ""
        if it["kind"] == "el" and it["el"].tag == TEI_NS + "p":
            return clean("".join(it["el"].itertext()))
    return ""


def catena_sid(base, seen):
    """A second section on the same verse (or kephalaion) is that id + b, a
    third + c, in the order Cramer prints them: 9.20, 9.20b. Deliberate, so
    main()'s order-dependent ~N dedupe never has to step in."""
    seen[base] = seen.get(base, 0) + 1
    k = seen[base]
    return base if k == 1 else base + "abcdefghijklmnopqrstuvwxyz"[k - 1]


def convert_catena(path, slug):
    T = TEI_NS
    abbrev, osis, _stem = CATENA[slug]
    root = tei_load(path)
    title, _a, _t = tei_meta(root)
    body = root.find(f".//{T}body")
    placed_doc = json.load(open(os.path.join(CATENA_DIR, slug + ".json"), encoding="utf-8"))
    placed = {p["ord"]: p for p in placed_doc["placed"]}
    items = catena_marks(body)
    units, seen = [], {}
    nnotes = 0

    def is_margin(e):
        return e.tag == T + "note" and e.get("type") == "marginal"

    def flush(sec):
        nonlocal nnotes
        if sec is None or not (sec["els"] or sec["head"]):
            return
        texts, notes = [], []
        for el in sec["els"]:
            el = copy.deepcopy(el)
            for par in list(el.iter()):
                for c in list(par):
                    if is_margin(c):
                        # Drop the mark, keep the text after it in place.
                        kids = list(par)
                        j = kids.index(c)
                        if j:
                            kids[j - 1].tail = (kids[j - 1].tail or "") + (c.tail or "")
                        else:
                            par.text = (par.text or "") + (c.tail or "")
                        par.remove(c)
            t, _st, n2, _sic = tei_split(el)
            if t:
                texts.append(t)
            notes.extend(n2)
        app = {}
        if sec["head"]:
            app["head"] = sec["head"]
        if notes:
            app["notes"] = notes; nnotes += len(notes)
        text = " ".join(texts)
        lat = sum(1 for w in text.split() if re.search(r"[A-Za-z]", w))
        if lat:
            app["latin_letters"] = lat
        if "p" in sec:
            pl = sec["p"]
            ch, v = pl["chapter"], pl["verse"]
            also = [int(a) for a in sec["also"] if int(a) > v]
            last = max(also) if also else None
            base = f"{ch}.{v}" + (f"-{last}" if last else "")
            sid = catena_sid(base, seen)
            match = "checked" if pl["score"] >= 0.3 else "weak"
            links = [{"kind": "scripture", "target": f"kjv:{osis}.{ch}.{x}", "match": match}
                     for x in range(v, (last or v) + 1)]
            ms = {"kephalaion": pl["k"], "margin": pl["n"]}
            ref = f"{ch}:{v}" + (f"-{last}" if last else "")
        else:
            sid, links, ms, ref = (catena_sid(f"k{sec['k']}", seen), [], {"kephalaion": sec["k"]},
                                   f"κεφ. {sec['k']}")
        u = {"id": f"{slug}:{sid}", "ref": f"{abbrev} {ref}", "text": text,
             "links": links, "milestones": ms}
        if app:
            u["apparatus"] = app
        units.append(u)

    sec, cur_k = None, None
    for it in items:
        if it["k"] != cur_k:
            # A new kephalaion: what came before stays with its own section;
            # the new one opens unlinked until its first placed mark.
            flush(sec)
            cur_k = it["k"]
            sec = {"k": cur_k, "els": [], "head": [], "also": []}
        if it["kind"] == "mark":
            pl = placed.get(it["ord"])
            if pl is None:
                continue                        # a page-line number, or unplaceable
            if (pl["k"], pl["n"]) != (it["k"], it["n"]):
                raise ValueError(f"{slug}: candidate {it['ord']} is k{it['k']} n{it['n']}, "
                                 f"{CATENA_DIR}/{slug}.json expects k{pl['k']} n{pl['n']}")
            if "p" in sec:
                flush(sec)
                sec = {"k": cur_k, "els": [], "head": [], "also": []}
            elif len(sec["els"]) <= 1:
                # The kephalaion's title paragraph: a heading of the first unit.
                sec["head"] += [t for t in (clean("".join(e.itertext())) for e in sec["els"]) if t]
                sec["els"] = []
            else:
                # More than a title before the first placed mark: its own
                # unlinked unit, k<n>.
                flush(sec)
                sec = {"k": cur_k, "els": [], "head": [], "also": []}
            sec["p"] = pl
            continue
        if it["kind"] == "head":
            sec["head"].append(clean("".join(it["el"].itertext())))
            continue
        sec["els"].append(it["el"])
        if "p" in sec and len([e for e in sec["els"] if e.tag == T + "p"]) == 1:
            sec["also"] += it["also"]           # a mark inside the lemma: a range
    flush(sec)
    linked = sum(1 for u in units if u["links"])
    weak = sum(1 for u in units if u["links"] and u["links"][0]["match"] == "weak")
    return {"slug": slug, "title": title, "author": "Catena (Cramer)",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "tei",
                       "translator": "", "sha256": sha256(path),
                       "edition": tei_edition(root), "language": "grc"},
            "scheme": {"citation": f"{abbrev} chapter.verse (placed sections); k<kephalaion> (the rest)",
                       "resolution": "verse (placed sections); kephalaion (the rest)",
                       "honesty": placed_doc["honesty"],
                       "note": f"First1KGreek TEI of Cramer's catena. One unit per verse mark "
                               f"placed by pipeline/place_catena.py (lemma and the comments "
                               f"after it); {linked} unit(s) link to the KJV verse(s) they "
                               f"comment on ({weak} weak: the lemma shares under 30% of its "
                               f"words with the verse). Where Cramer prints two sections "
                               f"on one verse, the second is that id + b (9.20b), a third + c. "
                               f"{nnotes} footnote(s) in "
                               f"apparatus.notes; kephalaion headings and titles in "
                               f"apparatus.head. Units with Latin-letter words (OCR residue) "
                               f"carry apparatus.latin_letters."},
            "rights": perseus_rights(root, path),
            "units": units}


# Two catenae First1KGreek already divides BY VERSE, each verse div naming
# its passage as a CTS urn (corresp="...tlg0031.tlg006:7.9-7.12"): nothing
# to measure, the encoder's reading is read. The Munich-type Romans
# (Rom 7-16) also divides each verse into its lemma and one div per father
# (corresp="#Chrysostom"): each comment is its own unit, 7.9-12.c1, with
# the father named, so a citation of "Chrysostom on Rom 7:9 in the catena"
# has an address. Jude: one unit per verse div.
CATENA_VERSES = {
    # slug: (abbrev, OSIS book)
    "catena-romans-monacensis-cramer-grc": ("Cat. Rom. Monac.", "Rom"),
    "catena-jude-cramer-grc": ("Cat. Jud.", "Jude"),
}
RE_CTS_PASSAGE = re.compile(r":(\d+)\.(\d+)(?:-(?:(\d+)\.)?(\d+))?$")  # 7.9-7.12, 15.28-29
# Where the encoder's passage is not the KJV's verse. The Byzantine text
# (and so Cramer's catena) prints the doxology "To him that is of power"
# after Rom 14:23, as 14:24-26; the KJV prints it as 16:25-27. The unit id
# keeps the encoder's citation; the link goes to the KJV's verse.
CATENA_KJV_MOVED = {("Rom", 14, 24): (16, 25), ("Rom", 14, 25): (16, 26), ("Rom", 14, 26): (16, 27)}
# The rubric "Τοῦ Αὐτοῦ" (of the same) is encoded as "Same": the father is
# the one before it in the same verse.
CATENA_BY_SAME = "Same"
CATENA_FATHERS = {"Chrysostom", "Theodoret", "Cyril", "Gennadius", "Monachus", "Photius",
                  "Severianus", "Oecumenius", "Isidore", "Basil", "Theodore", "Origen", "Maximus",
                  "Nyssa", "Diodorus", "Chrysologus", "Methodius", "Clement", "Agathius",
                  "Euthalius", "Caesarius", "Patara", "Didymus"}


def kjv_unit_ids():
    with open(os.path.join(HERE, "..", "data", "uids", "wordhoard.uids.json"), encoding="utf-8") as f:
        return {k for k in json.load(f)["uids"] if k.startswith("kjv:")}


def convert_catena_verses(path, slug):
    T = TEI_NS
    abbrev, osis = CATENA_VERSES[slug]
    root = tei_load(path)
    title, _a, _t = tei_meta(root)
    body = root.find(f".//{T}body")
    units, seen, pending_head = [], {}, []
    nnotes = nby = nsame = nmoved = 0
    odd_by = collections.Counter()
    kjv = kjv_unit_ids()

    def target(ch, v):
        nonlocal nmoved
        c2, v2 = CATENA_KJV_MOVED.get((osis, ch, v), (ch, v))
        nmoved += (c2, v2) != (ch, v)
        t = f"kjv:{osis}.{c2}.{v2}"
        if t not in kjv:
            raise ValueError(f"{slug}: the encoder's {ch}:{v} is no KJV verse ({t}); "
                             f"add it to CATENA_KJV_MOVED")
        return t

    def passage(cr):
        m = RE_CTS_PASSAGE.search(cr or "")
        if not m:
            raise ValueError(f"{slug}: verse div without a passage urn: {cr!r}")
        c1, v1 = int(m.group(1)), int(m.group(2))
        c2 = int(m.group(3)) if m.group(3) else c1
        v2 = int(m.group(4)) if m.group(4) else v1
        if c2 != c1:
            raise ValueError(f"{slug}: a passage across chapters: {cr!r}")
        return c1, v1, v2

    def add(sid, ref, e, links, ms, by=None):
        nonlocal nnotes
        text, _stage, notes, _sic = tei_split(e)
        seen[sid] = seen.get(sid, 0) + 1
        if seen[sid] > 1:
            sid = f"{sid}~{seen[sid]}"
        u = {"id": f"{slug}:{sid}", "ref": f"{abbrev} {ref}", "text": text,
             "links": links, "milestones": ms}
        app = {}
        if pending_head:
            app["head"] = list(pending_head); pending_head.clear()
        if notes:
            app["notes"] = notes; nnotes += len(notes)
        lat = sum(1 for w in text.split() if re.search(r"[A-Za-z]", w))
        if lat:
            app["latin_letters"] = lat
        if by:
            u["by"] = by
        if app:
            u["apparatus"] = app
        units.append(u)

    for k in body.iter(T + "div"):
        if k.get("subtype") != "chapter":
            continue
        for c in k:
            if c.tag in (T + "head", T + "p"):
                # A kephalaion's heading or title paragraph: on the next unit.
                t = clean("".join(c.itertext()))
                if t:
                    pending_head.append(t)
                continue
            if not (c.tag == T + "div" and c.get("subtype") == "verse"):
                continue
            parts = [x for x in c if x.tag == T + "div"]
            lemma = [x for x in parts if x.get("n") == "verse"]
            ch, v1, v2 = passage(c.get("corresp") or (lemma[0].get("corresp") if lemma else ""))
            base = f"{ch}.{v1}" + (f"-{v2}" if v2 != v1 else "")
            ref = f"{ch}:{v1}" + (f"-{v2}" if v2 != v1 else "")
            links = [{"kind": "scripture", "target": target(ch, x), "match": "encoded"}
                     for x in range(v1, v2 + 1)]
            ms = {"kephalaion": k.get("n")}
            if not parts:
                add(base, ref, c, links, ms)
                continue
            prev_by = None
            for x in parts:
                if x.get("n") == "verse":
                    add(base, ref, x, links, ms)
                else:
                    by = (x.get("corresp") or "").lstrip("#") or None
                    if by == CATENA_BY_SAME and prev_by:
                        by = prev_by; nsame += 1
                    elif by and by not in CATENA_FATHERS:
                        odd_by[by] += 1
                    prev_by = by or prev_by
                    nby += bool(by) and by in CATENA_FATHERS
                    add(f"{base}.c{x.get('n')}", f"{ref}, {by or 'comment ' + x.get('n')}",
                        x, links, ms, by)
    if pending_head and units:
        units[-1].setdefault("apparatus", {}).setdefault("head", []).extend(pending_head)
    linked = sum(1 for u in units if u["links"])
    return {"slug": slug, "title": title, "author": "Catena (Cramer)",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "tei",
                       "translator": "", "sha256": sha256(path),
                       "edition": tei_edition(root), "language": "grc"},
            "scheme": {"citation": f"{abbrev} chapter.verse[-verse]" + (".c<comment>" if nby else ""),
                       "resolution": "verse" + (" (lemma); comment (each father's)" if nby else ""),
                       "honesty": ("Each unit's verse(s) are the passage the First1KGreek encoder "
                                   "names on its verse div (a CTS urn), read, not measured, and "
                                   "not checked here against the Greek NT. "
                                   + (f"{nby} comment(s) carry the father the file names (by); "
                                      "the name is the encoder's reading of Cramer's rubric"
                                      + (f" ({nsame} \"of the same\" rubric(s) given the father "
                                         "before them)" if nsame else "")
                                      + (". Kept as encoded but not a father's name: "
                                         + ", ".join(f"{k} ({v})" for k, v in sorted(odd_by.items()))
                                         if odd_by else "") + ". "
                                      if nby else "")
                                   + (f"{nmoved} verse(s) link to the KJV's numbering of a verse "
                                      "the encoder numbers otherwise (the Byzantine Romans "
                                      "doxology, 14:24-26, is the KJV's 16:25-27). "
                                      if nmoved else "")
                                   + "The text is unproofread OCR; Latin-letter words are counted "
                                     "per unit as apparatus.latin_letters."),
                       "note": f"First1KGreek TEI of Cramer's catena, divided by verse in the "
                               f"file. {linked} unit(s) link to the KJV verse(s) they comment "
                               f"on (match: encoded). {nnotes} footnote(s) in apparatus.notes; "
                               f"kephalaion headings and titles in apparatus.head."},
            "rights": perseus_rights(root, path),
            "units": units}

# Perseus LETTERS: Cicero's correspondence in Shuckburgh's translation
# (1899-1900). Shuckburgh printed the letters in ONE chronological series,
# numbered I-CMXXXI; Perseus split that series into four files by
# collection and labels each letter with its canonical citation,
# n="text=A:book=4:letter=1". The unit id is that citation (Att. 4.1), the
# spine every other book uses. Three things the files do that the ids must
# not hide:
#   - a letter Shuckburgh split in two carries its section range
#     (Att. 12.5.1-2 and 12.5.4): the range is part of the id;
#   - six citations are printed twice under different Shuckburgh numbers
#     (his own heads repeat them, e.g. LXXXIX and CXXIII both "A IV, 1"):
#     each of those gets its Shuckburgh number in the id, "4.1~s89",
#     because which is right cannot be settled from the translation alone;
#   - the Quintus file holds its 27 letters twice (an artifact of splitting
#     "Q FR" in two), and the Friends file holds them a third time. Each is
#     kept once, in the Quintus book; the copies are counted, not built.
# Shuckburgh's number rides on every unit as edition.shuckburgh.
TEI_LETTERS = {
    "cicero-letters-atticus-shuckburgh": ("Cic. Att.", "A"),
    "cicero-letters-friends-shuckburgh": ("Cic. Fam.", "F"),
    "cicero-letters-quintus-shuckburgh": ("Cic. Q. fr.", "Q FR"),
    "cicero-letters-brutus-shuckburgh": ("Cic. ad Brut.", "BRUT."),
}
RE_LETTER_N = re.compile(r"text=([^:]+):book=(\d+):letter=(\d+[a-z]?)(?:\.(\d+(?:-\d+)?))?$")
LETTER_HEAD = ("epigraph", "head", "argument")


def convert_tei_letters(path, slug, abbrev, text_code):
    T = TEI_NS
    root = tei_load(path)
    title, author, transl = tei_meta(root)
    body = root.find(f".//{T}body")
    nbeta = tei_beta(body)
    letters = [d for d in body.iter(T + "div") if d.get("type") == "letter"]
    snum = lambda d: (d.get("{http://www.w3.org/XML/1998/namespace}id")
                      or d.get("id") or "")
    parsed = []
    for d in letters:
        m = RE_LETTER_N.match(d.get("n") or "")
        parsed.append((d, m))
    seen, other, copies, kept = set(), 0, 0, []
    for d, m in parsed:
        if not m or m.group(1) != text_code:
            other += 1                          # another collection's letter
            continue
        key = (d.get("n"), snum(d), " ".join("".join(d.itertext()).split()))
        if key in seen:
            copies += 1                         # the same letter, again
            continue
        seen.add(key)
        kept.append((d, m))
    base = lambda m: f"{m.group(2)}.{m.group(3)}" + (f".{m.group(4)}" if m.group(4) else "")
    # A "letter" with no Shuckburgh number is his essay on one (Att. 2.24,
    # "L. VETTIUS (LETTER L, A II, 24)"): it rides on that letter as
    # apparatus.appendix, not as a second Att. 2.24.
    appendix = {}
    for d, m in [x for x in kept if not snum(x[0])]:
        if any(base(m) == base(m2) and snum(d2) for d2, m2 in kept):
            appendix.setdefault(base(m), []).append(tei_split(d))
            kept.remove((d, m))
    count = {}
    for d, m in kept:
        count[base(m)] = count.get(base(m), 0) + 1
    units, nnotes, dup = [], 0, 0
    for d, m in kept:
        ref = base(m)
        s_no = snum(d)
        if count[ref] > 1:
            dup += 1
            ref = f"{ref}~{s_no or 'note'}"
        head, notes, sics, links, seen_pl = [], [], [], [], set()
        parts = []
        for c in d:
            local = c.tag.split("}")[-1]
            t, _s, n2, c2 = tei_split(c)
            notes.extend(n2); sics.extend(c2)
            if local in LETTER_HEAD:
                if t: head.append(t)
            elif t:
                parts.append(t)
            if c.tail and c.tail.strip():
                parts.append(tei_clean(c.tail))
        if d.text and d.text.strip():
            parts.insert(0, tei_clean(d.text))
        for pl in d.iter(T + "placeName"):
            mm = RE_TGN.search(pl.get("key") or "")
            if mm and mm.group(1) not in seen_pl:
                seen_pl.add(mm.group(1))
                links.append({"kind": "place", "target": f"tgn:{mm.group(1)}",
                              "name": clean("".join(pl.itertext()))})
        text = " ".join(parts)
        if not text:
            continue
        u = {"id": f"{slug}:{ref}", "ref": f"{abbrev} {ref}", "text": text, "links": links}
        if s_no.startswith("s") and s_no[1:].isdigit():
            u["edition"] = {"shuckburgh": int(s_no[1:])}
        app = {}
        if head: app["head"] = head
        notes = [n for n in notes if n.get("text")]
        if notes: app["notes"] = notes; nnotes += len(notes)
        if sics: app["sic"] = sics
        if d.find(f".//{T}gap") is not None: app["gap"] = True
        for t, _s, n2, _c in appendix.pop(base(m), []):
            app.setdefault("appendix", []).append(t)
            if n2: app.setdefault("notes", []).extend(n2); nnotes += len(n2)
        if app: u["apparatus"] = app
        units.append(u)
    rights = perseus_rights(root)
    return {"slug": slug, "title": title, "author": author,
            "source": {"path": os.path.relpath(path, CORPUS), "format": "tei",
                       "translator": transl, "sha256": sha256(path)},
            "scheme": {"citation": f"{abbrev} book.letter",
                       "resolution": "letter",
                       "honesty": ("one unit per letter, at the canonical book.letter "
                                   "citation Perseus labels it with; where Shuckburgh split "
                                   "a letter, the section range is in the id (12.5.1-2); "
                                   f"{dup} unit(s) whose citation Shuckburgh prints twice "
                                   "carry his number as well (4.1~s89) -- which of the two "
                                   "is right is not settled here. Sections within a letter "
                                   "are not marked in this edition."),
                       "note": (f"Shuckburgh's chronological series, numbered on each unit "
                                f"(edition.shuckburgh). His introductions and heads kept "
                                f"as apparatus.head; {nnotes} footnote(s) under "
                                f"apparatus.notes. {other} letter(s) of other collections "
                                f"in this file left to their own book; {copies} exact "
                                f"duplicate(s) of a letter in this file not built twice."
                                + (f" {nbeta} Greek phrase(s) the file writes in beta code "
                                   f"converted to Unicode by the standard table." if nbeta else ""))},
            "rights": rights,
            "units": units}


# Perseus drama: Greek plays in prose translation, marked up as <sp> speeches
# whose <l n="..."> segments are anchored to the GREEK line numbers -- the
# citation every commentary uses (Ant. 450). One unit per segment, so a
# citation resolves to the segment containing it.
TEI_DRAMA = {
    "sophocles-trachiniae-jebb": "Soph. Trach.",
    "sophocles-antigone-jebb": "Soph. Ant.",
    "sophocles-ajax-jebb": "Soph. Aj.",
    "sophocles-oedipus-tyrannus-jebb": "Soph. OT",
    "sophocles-electra-jebb": "Soph. El.",
    "sophocles-philoctetes-jebb": "Soph. Phil.",
    "sophocles-oedipus-colonus-jebb": "Soph. OC",
    "aeschylus-supplices-smyth": "Aesch. Supp.",
    "aeschylus-persians-smyth": "Aesch. Pers.",
    "aeschylus-prometheus-smyth": "Aesch. PV",
    "aeschylus-seven-smyth": "Aesch. Sept.",
    "aeschylus-agamemnon-smyth": "Aesch. Ag.",
    "aeschylus-libation-bearers-smyth": "Aesch. Cho.",
    "aeschylus-eumenides-smyth": "Aesch. Eum.",
    "euripides-cyclops-coleridge": "Eur. Cyc.",
    "euripides-alcestis-coleridge": "Eur. Alc.",
    "euripides-medea-coleridge": "Eur. Med.",
    "euripides-heracleidae-coleridge": "Eur. Heracl.",
    "euripides-hippolytus-coleridge": "Eur. Hipp.",
    "euripides-andromache-coleridge": "Eur. Andr.",
    "euripides-hecuba-coleridge": "Eur. Hec.",
    "euripides-suppliants-coleridge": "Eur. Supp.",
    "euripides-heracles-coleridge": "Eur. HF",
    "euripides-ion-coleridge": "Eur. Ion",
    "euripides-trojan-women-coleridge": "Eur. Tro.",
    "euripides-electra-coleridge": "Eur. El.",
    "euripides-iphigenia-tauris-coleridge": "Eur. IT",
    "euripides-helen-coleridge": "Eur. Hel.",
    "euripides-phoenissae-coleridge": "Eur. Phoen.",
    "euripides-orestes-coleridge": "Eur. Or.",
    "euripides-bacchae-buckley": "Eur. Ba.",
    "euripides-iphigenia-aulis-coleridge": "Eur. IA",
    "euripides-rhesus-coleridge": "Eur. Rh.",
    "aristophanes-clouds-hickie": "Ar. Nub.",
    "plautus-amphitryon-riley": "Pl. Am.",
    "plautus-asinaria-riley": "Pl. As.",
    "plautus-aulularia-riley": "Pl. Aul.",
    "plautus-bacchides-riley": "Pl. Bac.",
    "plautus-captivi-riley": "Pl. Capt.",
    "plautus-casina-riley": "Pl. Cas.",
    "plautus-cistellaria-riley": "Pl. Cist.",
    "plautus-curculio-riley": "Pl. Curc.",
    "plautus-epidicus-riley": "Pl. Epid.",
    "plautus-menaechmi-riley": "Pl. Men.",
    "plautus-mercator-riley": "Pl. Merc.",
    "plautus-miles-gloriosus-riley": "Pl. Mil.",
    "plautus-mostellaria-riley": "Pl. Mos.",
    "plautus-persa-riley": "Pl. Per.",
    "plautus-poenulus-riley": "Pl. Poen.",
    "plautus-pseudolus-riley": "Pl. Ps.",
    "plautus-rudens-riley": "Pl. Rud.",
    "plautus-stichus-riley": "Pl. St.",
    "plautus-trinummus-riley": "Pl. Trin.",
    "plautus-truculentus-riley": "Pl. Truc.",
    "terence-andria-riley": "Ter. An.",
    "terence-heautontimorumenos-riley": "Ter. Haut.",
    "terence-eunuchus-riley": "Ter. Eun.",
    "terence-phormio-riley": "Ter. Ph.",
    "terence-hecyra-riley": "Ter. Hec.",
    "terence-adelphi-riley": "Ter. Ad.",
}
# Per-book line-number fixes (rule 2: never hand-edit a source; fix here so it
# reruns on refetch). Each is a typo in the Perseus file, shown by context.
TEI_DRAMA_N_FIX = {
    # Antigone's half-line completing Oedipus' 1099 ("Where? Where?" /
    # "Father, father,"), between 1099 and 1100: the file says 1009a.
    ("sophocles-oedipus-colonus-jebb", "1009a"): "1099a",
    # Between 405 and 410, a line number with a stray digit.
    ("aeschylus-supplices-smyth", "4097"): "407",
    # Between 1187 and 1189, and between 562 and 564: digits dropped / doubled.
    ("euripides-iphigenia-tauris-coleridge", "188"): "1188",
    ("euripides-helen-coleridge", "5563"): "563",
}


def convert_tei_drama(path, slug, abbrev):
    T = "{http://www.tei-c.org/ns/1.0}"
    root = tei_load(path)
    title, author, transl = tei_meta(root)
    body = root.find(f".//{T}body")
    units, pending_stage, pending_notes, pending_sic, fixes, gaps = [], [], [], [], 0, 0
    section, speaker, personae = "", "", []
    # Roman comedy is divided into acts and scenes (Pl. Am. act 1, scene 2),
    # and heads them ("THE PROLOGUE."): both ride on the next unit. The
    # Greek plays have neither, so nothing changes for them.
    where, pending_head = {}, []

    note_of, seg_text = tei_note, tei_split

    def visit(e):
        nonlocal section, speaker, fixes, gaps
        tag = e.tag
        if tag == T + "div" and e.get("type") == "textpart":
            section = e.get("subtype") or section
            if section in ("act", "scene"):
                where[section] = e.get("n") or ""
                if section == "act":
                    where.pop("scene", None)
        elif tag == T + "head":
            t, s2, n2, c2 = seg_text(e)
            if t: pending_head.append(t)
            pending_notes.extend(n2)
            return
        elif tag == T + "speaker":
            speaker = clean("".join(e.itertext()))
            return
        elif tag == T + "stage":
            t, s2, n2, c2 = seg_text(e)
            pending_stage.extend(x for x in [t] + s2 if x)
            pending_notes.extend(n2)
            pending_sic.extend(c2)
            return
        elif tag == T + "note":
            ps = [clean(" ".join(p.itertext())) for p in e.iter(T + "p")]
            if ps and ps[0].lower() == "dramatis personae":
                personae.extend(x for x in ps[1:] if x)     # the cast list, kept whole
            else:
                n = note_of(e)
                if n.get("text"):
                    pending_notes.append(n)
            return
        elif tag == T + "l":
            n = e.get("n") or ""
            if (slug, n) in TEI_DRAMA_N_FIX:
                n = TEI_DRAMA_N_FIX[(slug, n)]
                fixes += 1
            text, inner, inotes, isic = seg_text(e)
            gap = e.find(f".//{T}gap") is not None
            gaps += gap
            drama = {"speaker": speaker, "section": section}
            drama.update(where)
            if pending_head:
                drama["head"] = list(pending_head)
                pending_head.clear()
            if pending_stage or inner:
                drama["stage"] = pending_stage + inner
            if pending_notes or inotes:
                drama["notes"] = pending_notes + inotes
            if pending_sic or isic:
                drama["sic"] = pending_sic + isic
            if gap:
                drama["gap"] = True
            pending_stage.clear()
            pending_notes.clear()
            pending_sic.clear()
            if text:
                units.append({"id": f"{slug}:{n}", "ref": f"{abbrev} {n}",
                              "text": text, "links": [], "drama": drama})
            elif units:
                for k in ("stage", "notes", "sic", "head"):
                    if drama.get(k):
                        units[-1]["drama"].setdefault(k, []).extend(drama[k])
            else:
                pending_head.extend(drama.get("head", []))
                pending_stage.extend(drama.get("stage", []))
                pending_notes.extend(drama.get("notes", []))
                pending_sic.extend(drama.get("sic", []))
            return
        elif tag == T + "sp":
            speaker = ""
        for c in e:
            visit(c)

    visit(body)
    if units:                                   # the closing exit, a last note
        for k, v in (("stage", pending_stage), ("notes", pending_notes), ("sic", pending_sic),
                     ("head", pending_head)):
            if v:
                units[-1]["drama"].setdefault(k, []).extend(v)
    nnotes = sum(len(u["drama"].get("notes", [])) for u in units)
    # The original's language (Plautus and Terence are cited by the Latin
    # line), and how long the segments really run -- measured, not assumed.
    base = body.get("{http://www.w3.org/XML/1998/namespace}base") or ""
    lang = "Latin" if ":latinLit:" in base else "Greek"
    starts = [int(m.group()) for m in (re.match(r"\d+", u["id"].split(":", 1)[1])
                                       for u in units) if m]
    steps = [b - a for a, b in zip(starts, starts[1:]) if b > a]
    longest = max(steps, default=1)
    within5 = sum(1 for x in steps if x <= 5)
    book = {"slug": slug, "title": title, "author": author,
            "source": {"path": os.path.relpath(path, CORPUS), "format": "tei",
                       "translator": transl, "sha256": sha256(path)},
            "scheme": {"citation": f"{abbrev} line ({lang} lineation)",
                       "resolution": "segment",
                       "honesty": f"prose translation segmented at {lang} line numbers: "
                                  "a citation resolves to the segment that contains it, "
                                  f"not to an exact line ({within5:,} of {len(steps):,} "
                                  f"segments run 5 {lang} lines or fewer; the longest "
                                  f"runs {longest})",
                       "note": f"Perseus TEI, one unit per <l> segment; speaker, choral "
                               f"section and stage directions under each unit's `drama` "
                               f"(stage directions are kept out of the spoken text, never "
                               f"dropped). {fixes} line number(s) corrected by "
                               f"TEI_DRAMA_N_FIX; {gaps} segment(s) contain a lacuna the "
                               f"translator marks as lost (drama.gap). {nnotes} footnote(s) "
                               f"lifted out of the spoken text into drama.notes"
                               + (f"; the cast list is under dramatis_personae ({len(personae)})"
                                  if personae else "") + "."},
            "rights": perseus_rights(root),
            "units": units}
    if personae:
        book["dramatis_personae"] = personae
    return book

# ---------------------------------------------------------------- ThML (CCEL)

RE_DIV2 = re.compile(r"<div[1-4]\b([^>]*)>", re.I)  # flat scan, any level — paragraphs belong to the preceding div
RE_ATTR = re.compile(r'(\w+)="([^"]*)"')
RE_PARA = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S | re.I)
# osisRef prefix varies: "Bible:Rom.8.13" and "Bible.kjv:1John.4.8" both occur
RE_SCRIP = re.compile(r'<scripRef\b[^>]*osisRef="Bible[^:"]*:([^"]+)"[^>]*>', re.I)
# fallback: files with parsed="kjv|Rom|8|13|0|0" or "|Rom|8|13|0|0" and no osisRef
RE_SCRIP_PARSED = re.compile(r'<scripRef\b(?![^>]*osisRef=)[^>]*parsed="[a-z]*\|([1-3]?[A-Za-z]+)\|(\d+)\|(\d+)\|', re.I)
RE_TITLE = re.compile(r"<DC\.Title[^>]*>([^<]+)</DC\.Title>|<title>([^<]+)</title>", re.I)
RE_CREATOR_SHORT = re.compile(r'<DC\.Creator[^>]*sub="Author"[^>]*scheme="short-form"[^>]*>\s*([^<]*?)\s*<', re.I)
RE_CREATOR = re.compile(r'<DC\.Creator[^>]*sub="Author"[^>]*>\s*([^<]*?)\s*<', re.I)

def thml_author(raw, fallback):
    for rx in (RE_CREATOR_SHORT, RE_CREATOR):
        for m in rx.finditer(raw):
            name = m.group(1).strip()
            if name:
                return name
    return fallback

# Per-book corrections to a CCEL head, kept here so they rerun on refetch
# (rule 2: never hand-edit a source). rightworld's short-form creator is
# misspelt "G. K. Chesteron" on CCEL.
THML_AUTHOR_FIX = {"chesterton-rightworld": "G. K. Chesterton"}
# Books whose verse CCEL set in <pre> rather than <p> (read stanza by stanza).
# Opt-in per slug so no existing book's unit ids can move.
THML_PRE_VERSE = {"chesterton-whitehorse"}
RE_PRE = re.compile(r"<pre\b[^>]*>(.*?)</pre>", re.S | re.I)
# Books whose short paragraphs are TEXT, not furniture. convert_thml drops any
# paragraph under 40 characters, which in a novel or a play throws away
# dialogue ("“What?” cried Dr Hood.") and every chapter heading -- 571 lines
# across these books, measured 2026-10-30. Opt-in per slug, like
# THML_PRE_VERSE: the paragraph counter j already counts the dropped lines, so
# keeping them ADDS ids and moves none. Only publisher furniture stays out.
THML_KEEP_SHORT = {
    "chesterton-ball_cross", "chesterton-innocencebrown", "chesterton-longbow",
    "chesterton-magic", "chesterton-napoleon", "chesterton-thursday",
    "chesterton-toomuch", "chesterton-treesofpride", "chesterton-trifles",
    "chesterton-whatwrong", "chesterton-wisdom",
}
# Books whose <verse><l> blocks are part of the text (Thursday's dedication
# poem to E. C. Bentley and its two chapter verses). One unit per <verse>,
# lines kept, id <div>-v<k>, placed where the verse stands among the
# paragraphs. Opt-in: Heretics has verse too but already has read-along
# timings, so it is left alone.
THML_VERSE = {"chesterton-thursday"}
RE_VERSE = re.compile(r"<verse\b[^>]*>(.*?)</verse>", re.S | re.I)
RE_VLINE = re.compile(r"<l\b[^>]*>(.*?)</l>", re.S | re.I)
# Books where CCEL set quoted verse as a run of <argument id="<p id>.N">
# lines after a paragraph (Heretics' cider song, ch. VII; Kipling, ch. III;
# Addison's Cato, ch. V; Orthodoxy's Swinburne, chs. VIII and XI). convert_thml
# read only <p>, so these lines were lost (found 2026-11-09). One unit per run,
# lines kept, id = CCEL's id of its first line (`vii-p4.1`), placed after its
# paragraph. Opt-in per slug. Both books have read-along timings: they name
# their units by id and check each one's text hash, so a NEW unit moves no id,
# changes no text, and is simply not highlighted while it is read.
THML_ARGUMENT_VERSE = {"chesterton-heretics", "chesterton-orthodoxy"}
RE_ARG_RUN = re.compile(r'(?:<argument\b[^>]*\bid="([^"]+?)\.(\d+)"[^>]*>.*?</argument>\s*)+', re.S | re.I)
RE_ARG_LINE = re.compile(r'<argument\b[^>]*\bid="([^"]+?)\.(\d+)"[^>]*>(.*?)</argument>', re.S | re.I)
RE_FURNITURE = re.compile(r"copyright|all rights reserved|knickerbocker press|"
                          r"^printed (in|by)\b", re.I)

def convert_thml(path, slug):
    raw = open(path, encoding="utf-8", errors="replace").read()
    mt = RE_TITLE.search(raw)
    title = (mt.group(1) or mt.group(2)).strip() if mt else slug
    author = THML_AUTHOR_FIX.get(slug) or thml_author(raw, slug.split("-")[0].title())
    units = []
    divs = list(RE_DIV2.finditer(raw))
    if len(divs) < 2:  # no usable divisions — treat whole body as one
        class _Fake:  # minimal stand-in with the two methods used below
            def __init__(s, pos): s._p = pos
            def group(s, _): return ""
            def end(s): return s._p
            def start(s): return s._p
        divs = [_Fake(0)]
    for i, m in enumerate(divs):
        attrs = dict(RE_ATTR.findall(m.group(1)))
        did = attrs.get("id", f"d{i}")
        dtitle = attrs.get("shorttitle") or attrs.get("title") or attrs.get("type", "")
        seg = raw[m.end(): divs[i + 1].start() if i + 1 < len(divs) else len(raw)]
        first = len(units)
        for j, pm in enumerate(RE_PARA.finditer(seg), 1):
            ptext = clean(pm.group(1))
            if len(ptext) < 40 and (slug not in THML_KEEP_SHORT or not ptext
                                    or RE_FURNITURE.search(ptext)):
                continue
            links = set(RE_SCRIP.findall(pm.group(1)))
            links |= {f"{b}.{c}.{v}" for b, c, v in RE_SCRIP_PARSED.findall(pm.group(1))}
            links = sorted(links)
            units.append({"id": f"{slug}:{did}-p{j}",
                          "ref": f"{dtitle}, par. {j}",
                          "text": ptext, "links": links, "_at": pm.start()})
        if slug in THML_VERSE:
            for k, vm in enumerate(RE_VERSE.finditer(seg), 1):
                lines = [clean(l) for l in RE_VLINE.findall(vm.group(1))]
                lines = [l for l in lines if l]
                if lines:
                    units.append({"id": f"{slug}:{did}-v{k}",
                                  "ref": f"{dtitle}, verse {k}",
                                  "text": "\n".join(lines), "links": [],
                                  "_at": vm.start()})
        if slug in THML_ARGUMENT_VERSE:
            for am in RE_ARG_RUN.finditer(seg):
                run = RE_ARG_LINE.findall(am.group(0))
                base = run[0][0]
                if any(b != base for b, _, _ in run):
                    raise ValueError(f"{slug}: one <argument> run quotes after two paragraphs: {run}")
                lines = [clean(t) for _, _, t in run]
                lines = [l for l in lines if l]
                if not lines:
                    continue
                pn = base.rsplit("-p", 1)[-1]
                units.append({"id": f"{slug}:{base}.{run[0][1]}",
                              "ref": f"{dtitle}, par. {pn}, verse quoted",
                              "text": "\n".join(lines), "links": [],
                              "_at": am.start()})
        units[first:] = sorted(units[first:], key=lambda u: u["_at"])
        for u in units[first:]:
            del u["_at"]
        if slug in THML_PRE_VERSE:
            # verse set in <pre>: one unit per stanza, lineation kept
            k = 0
            for pre in RE_PRE.finditer(seg):
                body = html.unescape(re.sub(r"<[^>]+>", "", pre.group(1)))
                for st in re.split(r"\n\s*\n", body):
                    lines = [l.strip() for l in st.strip("\n").splitlines() if l.strip()]
                    if not lines:
                        continue
                    k += 1
                    units.append({"id": f"{slug}:{did}-s{k}",
                                  "ref": f"{dtitle}, st. {k}",
                                  "text": "\n".join(lines), "links": []})
    return {"slug": slug, "title": title, "author": author,
            "source": {"path": os.path.relpath(path, CORPUS), "format": "thml",
                       "sha256": sha256(path)},
            "scheme": {"citation": "CCEL section id + paragraph",
                       "resolution": "paragraph",
                       "honesty": "ThML section ids are CCEL's stable ids; page numbers "
                                  "of print editions need an anchor table (Concordance)"},
            "units": units}

def _kjv_field_rights(map_rel):
    """The rights of each unit's `kjv` field, which comes from a TVTMS-derived
    map (CC BY 4.0), not from the public-domain text it sits beside."""
    return {"from": map_rel, "license": "CC BY 4.0",
            "attribution": "Data created by www.STEPBible.org based on work at Tyndale "
                           "House Cambridge (CC BY 4.0)",
            "source_url": "https://github.com/STEPBible/STEPBible-Data",
            "redistribute_whole": False}

# ---------------------------------------------------------------- KJV (Gutenberg)

KJV_BOOKS = [
    ("The First Book of Moses: Called Genesis", "Gen", "Genesis"),
    ("The Second Book of Moses: Called Exodus", "Exod", "Exodus"),
    ("The Third Book of Moses: Called Leviticus", "Lev", "Leviticus"),
    ("The Fourth Book of Moses: Called Numbers", "Num", "Numbers"),
    ("The Fifth Book of Moses: Called Deuteronomy", "Deut", "Deuteronomy"),
    ("The Book of Joshua", "Josh", "Joshua"),
    ("The Book of Judges", "Judg", "Judges"),
    ("The Book of Ruth", "Ruth", "Ruth"),
    ("The First Book of Samuel", "1Sam", "1 Samuel"),
    ("The Second Book of Samuel", "2Sam", "2 Samuel"),
    ("The First Book of the Kings", "1Kgs", "1 Kings"),
    ("The Second Book of the Kings", "2Kgs", "2 Kings"),
    ("The First Book of the Chronicles", "1Chr", "1 Chronicles"),
    ("The Second Book of the Chronicles", "2Chr", "2 Chronicles"),
    ("Ezra", "Ezra", "Ezra"),
    ("The Book of Nehemiah", "Neh", "Nehemiah"),
    ("The Book of Esther", "Esth", "Esther"),
    ("The Book of Job", "Job", "Job"),
    ("The Book of Psalms", "Ps", "Psalms"),
    ("The Proverbs", "Prov", "Proverbs"),
    ("Ecclesiastes", "Eccl", "Ecclesiastes"),
    ("The Song of Solomon", "Song", "Song of Solomon"),
    ("The Book of the Prophet Isaiah", "Isa", "Isaiah"),
    ("The Book of the Prophet Jeremiah", "Jer", "Jeremiah"),
    ("The Lamentations of Jeremiah", "Lam", "Lamentations"),
    ("The Book of the Prophet Ezekiel", "Ezek", "Ezekiel"),
    ("The Book of Daniel", "Dan", "Daniel"),
    ("Hosea", "Hos", "Hosea"),
    ("Joel", "Joel", "Joel"),
    ("Amos", "Amos", "Amos"),
    ("Obadiah", "Obad", "Obadiah"),
    ("Jonah", "Jonah", "Jonah"),
    ("Micah", "Mic", "Micah"),
    ("Nahum", "Nah", "Nahum"),
    ("Habakkuk", "Hab", "Habakkuk"),
    ("Zephaniah", "Zeph", "Zephaniah"),
    ("Haggai", "Hag", "Haggai"),
    ("Zechariah", "Zech", "Zechariah"),
    ("Malachi", "Mal", "Malachi"),
    ("The Gospel According to Saint Matthew", "Matt", "Matthew"),
    ("The Gospel According to Saint Mark", "Mark", "Mark"),
    ("The Gospel According to Saint Luke", "Luke", "Luke"),
    ("The Gospel According to Saint John", "John", "John"),
    ("The Acts of the Apostles", "Acts", "Acts"),
    ("The Epistle of Paul the Apostle to the Romans", "Rom", "Romans"),
    ("The First Epistle of Paul the Apostle to the Corinthians", "1Cor", "1 Corinthians"),
    ("The Second Epistle of Paul the Apostle to the Corinthians", "2Cor", "2 Corinthians"),
    ("The Epistle of Paul the Apostle to the Galatians", "Gal", "Galatians"),
    ("The Epistle of Paul the Apostle to the Ephesians", "Eph", "Ephesians"),
    ("The Epistle of Paul the Apostle to the Philippians", "Phil", "Philippians"),
    ("The Epistle of Paul the Apostle to the Colossians", "Col", "Colossians"),
    ("The First Epistle of Paul the Apostle to the Thessalonians", "1Thess", "1 Thessalonians"),
    ("The Second Epistle of Paul the Apostle to the Thessalonians", "2Thess", "2 Thessalonians"),
    ("The First Epistle of Paul the Apostle to Timothy", "1Tim", "1 Timothy"),
    ("The Second Epistle of Paul the Apostle to Timothy", "2Tim", "2 Timothy"),
    ("The Epistle of Paul the Apostle to Titus", "Titus", "Titus"),
    ("The Epistle of Paul the Apostle to Philemon", "Phlm", "Philemon"),
    ("The Epistle of Paul the Apostle to the Hebrews", "Heb", "Hebrews"),
    ("The General Epistle of James", "Jas", "James"),
    ("The First Epistle General of Peter", "1Pet", "1 Peter"),
    ("The Second General Epistle of Peter", "2Pet", "2 Peter"),
    ("The First Epistle General of John", "1John", "1 John"),
    ("The Second Epistle General of John", "2John", "2 John"),
    ("The Third Epistle General of John", "3John", "3 John"),
    ("The General Epistle of Jude", "Jude", "Jude"),
    ("The Revelation of Saint John the Divine", "Rev", "Revelation"),
]
TITLE2OSIS = {t: (o, n) for t, o, n in KJV_BOOKS}
RE_PG_END = re.compile(r"^(\*{3}\s*)?END OF (THE|THIS) PROJECT GUTENBERG", re.I)
RE_VMARK = re.compile(r"(?:(?<=^)|(?<=\s))(\d+):(\d+)(?:\s+|$)")  # markers appear inline too,
# and -- the 420-verse bug, fixed 2026-09-11 -- at END OF LINE. Gutenberg hard-wraps
# at ~70 chars; when the wrap falls immediately after a marker there is no trailing
# whitespace for \s+ to match, so the marker was read as body text and its whole verse
# merged into the previous one. 420 of 31,102 verses vanished this way, scattered over
# 60+ books, while scheme.honesty still said "exact".

def convert_kjv(path, slug="kjv"):
    units, cur = [], None
    book_osis = book_name = None
    seen_titles = set()
    skip_alias = False   # "Otherwise Called:" / "Commonly Called:" precede
    with open(path, encoding="utf-8", errors="replace") as f:  # Vulgate-style alternate titles — never book starts
        for line in f:
            t = line.strip()
            if not t:
                continue
            if RE_PG_END.match(t):
                break   # the licence follows; without this it all became Rev.22.21
            if t in ("Otherwise Called:", "Commonly Called:"):
                skip_alias = True
                continue
            if skip_alias:
                skip_alias = False
                continue   # the alias title itself — ignore entirely
            if t in TITLE2OSIS:
                # first occurrence is the TOC; a repeat = the book actually starts
                if t in seen_titles:
                    book_osis, book_name = TITLE2OSIS[t]
                else:
                    seen_titles.add(t)
                continue
            if not book_osis or not t:
                continue
            marks = list(RE_VMARK.finditer(t))
            if not marks:
                if cur:
                    cur["text"] = (cur["text"] + " " + t).strip() if cur["text"] else t
                continue
            lead = t[:marks[0].start()].strip()
            if cur and lead:
                cur["text"] = (cur["text"] + " " + lead).strip() if cur["text"] else lead
            for k, m in enumerate(marks):
                if cur:
                    units.append(cur)
                c, v = m.groups()
                seg = t[m.end(): marks[k + 1].start() if k + 1 < len(marks) else len(t)].strip()
                cur = {"id": f"{slug}:{book_osis}.{c}.{v}",
                       "ref": f"{book_name} {c}:{v}", "text": seg, "links": []}
                # seg is "" when the marker ended the line; the next line fills it
    if cur:
        units.append(cur)
    return {"slug": slug, "title": "The Holy Bible (KJV)", "author": "—",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "gutenberg-txt",
                       "sha256": sha256(path)},
            "scheme": {"citation": "Book chapter:verse (OSIS ids)",
                       "resolution": "verse", "honesty": "exact"},
            "units": units}

# ---------------------------------------------------------------- Vulgate
#
# The Clementine Vulgate (1592), from the Clementine Vulgate Project's own
# files (fetch_sources.VULGATE, pinned). One file per book, one line per
# verse, "chapter:verse text". The project's markup, read from its files
# (counts measured 2026-10-02 over all 35,809 verses):
#     /        a line break inside poetry            28,860
#     \        a paragraph break (2,058 of 2,085 at a verse's end)
#     [ ... ]  a stretch set as poetry; it opens and closes mid-verse too
#     <Name>   a speaker heading (the Song of Songs: Sponsa, Sponsus, Chorus)
# `text` is the verse with the markup turned into layout ("/" a newline,
# "\" a blank line, brackets dropped, speakers lifted into `speakers`);
# `marked` is the line exactly as the file has it, so nothing is lost and
# the change is plain to see (the project asks that modifications be clear).
#
# WHAT IS NOT CLAIMED (rule 4): ids are in the VULGATE's own numbering, which
# is not the KJV's. Its Psalms follow the Greek count (Vulgate Ps 50 is KJV
# Ps 51) and count a title in verse 1, as the Hebrew does; Daniel 3
# carries the Song of the Three Children (3:24-90) and Esther its Greek
# additions (10:4-16:24). So `vulgate:Ps.50.3` stays a citation in the
# Vulgate, and no Word Hoard uid is minted here. Each unit's `kjv` says which
# KJV verse holds the same text, by the map data/versification/vulgate-kjv.json
# (pipeline/build_vulgate_versification.py, STEPBible TVTMS run against this
# very text): {"resolved": true, "target": "kjv:Ps.51.1"}, with `spans` when
# the verse holds several KJV verses; or {"resolved": false, "why": ...} for a
# psalm title (the KJV numbers none) or text the KJV's canon does not hold.

VULGATE_BOOKS = {   # file -> (OSIS, the book's Latin name)
    "Gn": ("Gen", "Genesis"), "Ex": ("Exod", "Exodus"), "Lv": ("Lev", "Leviticus"),
    "Nm": ("Num", "Numeri"), "Dt": ("Deut", "Deuteronomium"), "Jos": ("Josh", "Josue"),
    "Jdc": ("Judg", "Judicum"), "Rt": ("Ruth", "Ruth"), "1Rg": ("1Sam", "1 Regum"),
    "2Rg": ("2Sam", "2 Regum"), "3Rg": ("1Kgs", "3 Regum"), "4Rg": ("2Kgs", "4 Regum"),
    "1Par": ("1Chr", "1 Paralipomenon"), "2Par": ("2Chr", "2 Paralipomenon"),
    "Esr": ("Ezra", "1 Esdrae"), "Neh": ("Neh", "Nehemiae"), "Tob": ("Tob", "Tobiae"),
    "Jdt": ("Jdt", "Judith"), "Est": ("Esth", "Esther"), "Job": ("Job", "Job"),
    "Ps": ("Ps", "Psalmi"), "Pr": ("Prov", "Proverbia"), "Ecl": ("Eccl", "Ecclesiastes"),
    "Ct": ("Song", "Canticum Canticorum"), "Sap": ("Wis", "Sapientia"),
    "Sir": ("Sir", "Ecclesiasticus"), "Is": ("Isa", "Isaias"), "Jr": ("Jer", "Jeremias"),
    "Lam": ("Lam", "Lamentationes"), "Bar": ("Bar", "Baruch"), "Ez": ("Ezek", "Ezechiel"),
    "Dn": ("Dan", "Daniel"), "Os": ("Hos", "Osee"), "Joel": ("Joel", "Joel"),
    "Am": ("Amos", "Amos"), "Abd": ("Obad", "Abdias"), "Jon": ("Jonah", "Jonas"),
    "Mch": ("Mic", "Michaea"), "Nah": ("Nah", "Nahum"), "Hab": ("Hab", "Habacuc"),
    "Soph": ("Zeph", "Sophonias"), "Agg": ("Hag", "Aggaeus"), "Zach": ("Zech", "Zacharias"),
    "Mal": ("Mal", "Malachias"), "1Mcc": ("1Macc", "1 Machabaeorum"),
    "2Mcc": ("2Macc", "2 Machabaeorum"), "Mt": ("Matt", "Matthaeus"), "Mc": ("Mark", "Marcus"),
    "Lc": ("Luke", "Lucas"), "Jo": ("John", "Joannes"), "Act": ("Acts", "Actus Apostolorum"),
    "Rom": ("Rom", "ad Romanos"), "1Cor": ("1Cor", "1 ad Corinthios"),
    "2Cor": ("2Cor", "2 ad Corinthios"), "Gal": ("Gal", "ad Galatas"),
    "Eph": ("Eph", "ad Ephesios"), "Phlp": ("Phil", "ad Philippenses"),
    "Col": ("Col", "ad Colossenses"), "1Thes": ("1Thess", "1 ad Thessalonicenses"),
    "2Thes": ("2Thess", "2 ad Thessalonicenses"), "1Tim": ("1Tim", "1 ad Timotheum"),
    "2Tim": ("2Tim", "2 ad Timotheum"), "Tit": ("Titus", "ad Titum"),
    "Phlm": ("Phlm", "ad Philemonem"), "Hbr": ("Heb", "ad Hebraeos"),
    "Jac": ("Jas", "Jacobi"), "1Ptr": ("1Pet", "1 Petri"), "2Ptr": ("2Pet", "2 Petri"),
    "1Jo": ("1John", "1 Joannis"), "2Jo": ("2John", "2 Joannis"), "3Jo": ("3John", "3 Joannis"),
    "Jud": ("Jude", "Judae"), "Apc": ("Rev", "Apocalypsis"),
}
RE_VULG_LINE = re.compile(r"^(\d+):(\d+)\s(.*)$")
RE_VULG_SPEAKER = re.compile(r"<([^>]*)>")


def vulgate_layout(marked):
    """(text, speakers) for one verse's marked-up line."""
    speakers = [m.strip() for m in RE_VULG_SPEAKER.findall(marked)]
    t = RE_VULG_SPEAKER.sub(" ", marked).replace("[", "").replace("]", "")
    t = t.replace("\\", "\n\n").replace("/", "\n")
    t = "\n".join(re.sub(r"[ \t]+", " ", ln).strip() for ln in t.split("\n"))
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    return t, speakers


def _dc_map():
    """The deuterocanon map (data/versification/deuterocanon.json), or None."""
    import versification as _V
    return _V.load(_V.DC_PATH) if os.path.exists(_V.DC_PATH) else None


def _dc_key(u, ref, slug, dmap, tally):
    """Give a deuterocanonical unit its shared key, `kjva` (resolve_dc)."""
    import versification as _V
    if dmap and slug in dmap["witnesses"]:
        k = _V.resolve_dc(ref, slug, dmap)
        if k is not None:
            u["kjva"] = k
            tally[k["resolved"]] += 1


def _dc_scheme(tally):
    return ({"kjva_keyed": tally[True], "kjva_unkeyed": tally[False],
             "kjva_note": "deuterocanonical verses carry `kjva`: the shared key, the KJV "
                          "Apocrypha verse holding the same text, by "
                          "data/versification/deuterocanon.json (the house's reading, PD), "
                          "or why there is none; `weak` marks a pairing to read first"}
            if tally[True] or tally[False] else {})


def convert_vulgate(vdir, books, digest, slug="vulgate"):
    """`books`: file names in canonical order; `digest`: the pinned digest."""
    import sys as _sys
    if HERE not in _sys.path:       # loaded by path (the tests do), not as a script
        _sys.path.insert(0, HERE)
    import versification as _V
    vmap, kjv_ids = None, set()
    if os.path.exists(_V.VULGATE_PATH):
        vmap = _V.load(_V.VULGATE_PATH)
        with open(os.path.join(HERE, "..", "data", "uids", "wordhoard.uids.json"), encoding="utf-8") as f:
            kjv_ids = {k for k in json.load(f)["uids"] if k.startswith("kjv:")}
    resolved = {True: 0, False: 0}
    dmap, dc = _dc_map(), {True: 0, False: 0}
    units = []
    for b in books:
        osis, name = VULGATE_BOOKS[b]
        with open(os.path.join(vdir, b + ".lat"), encoding="cp1252") as f:
            for n, line in enumerate(f, 1):
                line = line.rstrip("\r\n")
                if not line.strip():
                    continue
                m = RE_VULG_LINE.match(line)
                if not m:
                    raise ValueError(f"{b}.lat line {n}: not 'chapter:verse text'")
                c, v, marked = m.groups()
                text, speakers = vulgate_layout(marked)
                u = {"id": f"{slug}:{osis}.{c}.{v}", "ref": f"{name} {c}:{v}",
                     "text": text, "links": [], "marked": marked}
                if speakers:
                    u["speakers"] = speakers
                if vmap:
                    u["kjv"] = _V.resolve_vulgate(f"{osis}.{c}.{v}", vmap, kjv_ids)
                    resolved[u["kjv"]["resolved"]] += 1
                _dc_key(u, f"{osis}.{c}.{v}", slug, dmap, dc)
                units.append(u)
    return {"slug": slug, "title": "Biblia Sacra Vulgatae Editionis (Clementine Vulgate, 1592)",
            "author": "Jerome and the Old Latin (translators); the Clementine revision (1592)",
            "source": {"path": os.path.relpath(vdir, CORPUS), "format": "clementine-lat",
                       "sha256": digest,
                       "sha256_of": "name<TAB>sha256 lines of the book files, sorted"},
            "scheme": {"citation": "Book chapter:verse in the Vulgate's own numbering (OSIS book ids)",
                       "resolution": "verse", "honesty": "exact",
                       "versification": "vulgate",
                       "kjv_resolved": resolved[True], "kjv_unresolved": resolved[False],
                       **_dc_scheme(dc),
                       "note": "Ids follow the Clementine numbering, NOT the KJV's: the "
                               "Psalms are numbered as in the Greek (Vulgate Ps 50 = KJV "
                               "Ps 51) with a title counted in verse 1, Daniel 3 holds 3:24-90 "
                               "and Esther 10:4-16:24 the Greek additions. Each unit's `kjv` "
                               "names the KJV verse(s) holding the same text, by the map "
                               "data/versification/vulgate-kjv.json (STEPBible TVTMS, CC BY "
                               "4.0, tested against this text), or says why there is none; "
                               "no uids minted. `text` is the verse with the "
                               "project's markup turned into line and paragraph breaks; "
                               "`marked` is the file's line as is. The Clementine appendix "
                               "(Prayer of Manasses, 3-4 Esdras) is not in the source."},
            "rights": {"license": "public-domain",
                       "attribution": "The Clementine Vulgate Project (vulsearch.sourceforge.net)",
                       "source_url": "https://github.com/BibleGet-I-O/Clementine-Vulgate",
                       "requests": "acknowledge the source; report typographical errors to the "
                                   "project; make modifications clear (requests, not a licence)",
                       "kjv_field": _kjv_field_rights("data/versification/vulgate-kjv.json")},
            "units": units}

# ---------------------------------------------------------------- Douay-Rheims
#
# The Douay-Rheims, Challoner revision (fetch_sources.DOUAY, pinned): the
# Vulgate's English companion. One JSON file, books -> chapters -> verses, its
# first 73 books in the Clementine's order and, nearly everywhere, the
# Clementine's numbering. So a unit's id is in that numbering (douay:Ps.50.3)
# and `vulgate` names the Clementine verse(s) holding the same text: the same
# number, except at DOUAY_ROWS, where this edition breaks verses elsewhere.
# `kjv` follows through the Vulgate map (data/versification/vulgate-kjv.json).
#
# WHAT IS NOT CLAIMED (rule 4): the file pads its versification with EMPTY
# verses where the KJV numbers a verse it has not got (John 11:57, 2 Cor
# 1:24, 1 Thess 4:18 ...). An empty verse is no verse of the Douay: it is
# dropped, and counted in the scheme, never given an id. DOUAY_ROWS was found
# by aligning this English against the KJV's (build_vulgate_versification.py
# --audit-douay) and read verse by verse against the Latin.

DOUAY_NAMES = [   # the file's own book names, in order: a reordered file fails loudly
    "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy", "Joshua", "Judges",
    "Ruth", "I Samuel", "II Samuel", "I Kings", "II Kings", "I Chronicles",
    "II Chronicles", "Ezra", "Nehemiah", "Tobit", "Judith", "Esther", "Job", "Psalms",
    "Proverbs", "Ecclesiastes", "Song of Solomon", "Wisdom", "Sirach", "Isaiah",
    "Jeremiah", "Lamentations", "Baruch", "Ezekiel", "Daniel", "Hosea", "Joel", "Amos",
    "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk", "Zephaniah", "Haggai", "Zechariah",
    "Malachi", "I Maccabees", "II Maccabees", "Matthew", "Mark", "Luke", "John", "Acts",
    "Romans", "I Corinthians", "II Corinthians", "Galatians", "Ephesians", "Philippians",
    "Colossians", "I Thessalonians", "II Thessalonians", "I Timothy", "II Timothy",
    "Titus", "Philemon", "Hebrews", "James", "I Peter", "II Peter", "I John", "II John",
    "III John", "Jude", "Revelation of John"]

# Douay verse -> (the Clementine verse(s) holding its text, words that stand in
# the Douay verse), where that is not the verse of the same number. Each was
# read against the Latin; the words are checked, so a changed file fails loudly.
DOUAY_ROWS = {
    # A third element names the KJV verse(s) outright, where the Douay splits a
    # Clementine verse that holds several KJV verses (Clementine Ps 15:10 is the
    # KJV's 16:10-11; the Douay's 15:10 and 15:11 are one each).
    "Ps.15.10": (["Ps.15.10"], "not leave my soul in hell", ["Ps.16.10"]),
    "Ps.15.11": (["Ps.15.10"], "made known to me the ways of life", ["Ps.16.11"]),
    "Ps.42.5": (["Ps.42.4", "Ps.42.5"], "give praise upon the harp"),
    "Ps.42.6": (["Ps.42.5"], "Hope in God"),
    "Ps.125.7": (["Ps.125.6"], "carrying their sheaves"),
    "Ps.135.27": (["Ps.135.26"], "Lord of lords"),
    "Isa.45.24": (["Isa.45.23"], "every knee shall be bowed"),
    "Isa.45.25": (["Isa.45.24"], "In the Lord are my justices"),
    "Isa.45.26": (["Isa.45.25"], "seed of Israel be justified"),
    "Acts.8.8": (["Acts.8.7"], "taken with the palsy"),
    "Acts.8.9": (["Acts.8.8", "Acts.8.9"], "great joy in that city"),
    "1Thess.4.11": (["1Thess.4.11", "1Thess.4.12"], "walk honestly"),
    "1Thess.4.12": (["1Thess.4.13"], "concerning them that are asleep"),
    "1Thess.4.13": (["1Thess.4.14"], "Jesus died and rose again"),
    "1Thess.4.14": (["1Thess.4.15"], "in the word of the Lord"),
    "1Thess.4.15": (["1Thess.4.16"], "voice of an archangel"),
    "1Thess.4.16": (["1Thess.4.17"], "taken up together with them"),
    "1Thess.4.17": (["1Thess.4.18"], "comfort ye one another"),
    "2Thess.2.10": (["2Thess.2.10", "2Thess.2.11"], "operation of error"),
    "2Thess.2.11": (["2Thess.2.12"], "That all may be judged"),
    "2Thess.2.12": (["2Thess.2.13"], "give thanks to God always"),
    "2Thess.2.13": (["2Thess.2.14"], "called you by our gospel"),
    "2Thess.2.14": (["2Thess.2.15"], "hold the traditions"),
    "2Thess.2.15": (["2Thess.2.16"], "who hath loved us"),
    "2Thess.2.16": (["2Thess.2.17"], "Exhort your hearts"),
    # This file prints the Epistle of Jeremy's 6:37 ("Viduae non miserebuntur")
    # in the slot of 6:7 and leaves 6:37 empty; the Clementine's 6:7 ("lingua
    # ipsorum polita") has no English here.
    "Bar.6.7": (["Bar.6.37"], "They shall not pity the widow"),
    # This file runs a verse's last words into the verse before and leaves the
    # last verse of the chapter empty (Isa 46:13, 2 Sam 13:39, Ps 150:6 have no
    # English here; their words close 46:11, 13:38 and 150:5).
    "Isa.46.11": (["Isa.46.11", "Isa.46.12"], "Hear me, O ye hardhearted"),
    "Isa.46.12": (["Isa.46.13"], "I have brought my justice near"),
    "2Sam.13.38": (["2Sam.13.38", "2Sam.13.39"], "king David ceased to pursue"),
    "Ps.150.5": (["Ps.150.5", "Ps.150.6"], "let every spirit praise the Lord"),
    # The Clementine's Sir 29:16-17 ("Super scutum potentis / et super
    # lanceam") is one verse here, so every later verse reads the Clementine's
    # next, through 29:34 = 29:35 ("Gravia haec"); 29:35 is empty.
    "Sir.29.16": (["Sir.29.16", "Sir.29.17"], "better than the spear"),
    "Sir.29.17": (["Sir.29.18"], "It shall fight for thee"),
    "Sir.29.18": (["Sir.29.19"], "A good man is surety"),
    "Sir.29.19": (["Sir.29.20"], "Forget not the kindness of"),
    "Sir.29.20": (["Sir.29.21"], "The sinner and the unclean"),
    "Sir.29.21": (["Sir.29.22"], "A sinner attributeth to himself"),
    "Sir.29.22": (["Sir.29.23"], "A man is surety for"),
    "Sir.29.23": (["Sir.29.24"], "Evil suretyship hath undone many"),
    "Sir.29.24": (["Sir.29.25"], "It hath made powerful men"),
    "Sir.29.25": (["Sir.29.26"], "A sinner that transgresseth the"),
    "Sir.29.26": (["Sir.29.27"], "Recover thy neighbour according to"),
    "Sir.29.27": (["Sir.29.28"], "The chief thing for man's"),
    "Sir.29.28": (["Sir.29.29"], "Better is the poor man's"),
    "Sir.29.29": (["Sir.29.30"], "Be contented with little instead"),
    "Sir.29.30": (["Sir.29.31"], "It is a miserable life"),
    "Sir.29.31": (["Sir.29.32"], "He shall entertain and feed"),
    "Sir.29.32": (["Sir.29.33"], "Go, stranger, and furnish the"),
    "Sir.29.33": (["Sir.29.34"], "Give place to the honourable"),
    "Sir.29.34": (["Sir.29.35"], "These things are grievous to"),
}


def douay_vulgate(ref, vchapters):
    """The Clementine verse(s) Douay verse `ref` ('Ps.42.6') reads."""
    if ref in DOUAY_ROWS:
        return list(DOUAY_ROWS[ref][0])
    b, c, v = ref.split(".")
    return [ref] if 1 <= int(v) <= vchapters.get(f"{b}.{c}", 0) else []


def convert_douay(path, books, sha, slug="douay"):
    """`books`: the Clementine's file names in canonical order (for the OSIS
    ids); `sha`: the pinned sha256."""
    import sys as _sys
    if HERE not in _sys.path:
        _sys.path.insert(0, HERE)
    import versification as _V
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    names = [b["name"] for b in data["books"][:len(DOUAY_NAMES)]]
    if names != DOUAY_NAMES:
        raise ValueError(f"Douay book order differs from the pinned file's: {names[:5]}...")
    vmap, kjv_ids = None, set()
    if os.path.exists(_V.VULGATE_PATH):
        vmap = _V.load(_V.VULGATE_PATH)
        with open(os.path.join(HERE, "..", "data", "uids", "wordhoard.uids.json"), encoding="utf-8") as f:
            kjv_ids = {k for k in json.load(f)["uids"] if k.startswith("kjv:")}
    vch = vmap["vulgate_chapters"] if vmap else {}
    units, empty = [], 0
    resolved = {True: 0, False: 0}
    dmap, dc = _dc_map(), {True: 0, False: 0}
    for b, book in zip(books, data["books"]):
        osis = VULGATE_BOOKS[b][0]
        for ch in book["chapters"]:
            for vs in ch["verses"]:
                text = re.sub(r"\s+", " ", vs["text"]).strip()
                if not text:
                    empty += 1
                    continue
                ref = f"{osis}.{ch['chapter']}.{vs['verse']}"
                if ref in DOUAY_ROWS and DOUAY_ROWS[ref][1] not in text:
                    raise ValueError(f"DOUAY_ROWS {ref}: {DOUAY_ROWS[ref][1]!r} is not in the verse")
                u = {"id": f"{slug}:{ref}", "ref": f"{book['name']} {ch['chapter']}:{vs['verse']}",
                     "text": text, "links": []}
                if vmap:
                    vl = douay_vulgate(ref, vch)
                    u["vulgate"] = [f"vulgate:{x}" for x in vl]
                    rs = [_V.resolve_vulgate(x, vmap, kjv_ids) for x in vl]
                    named = DOUAY_ROWS[ref][2] if len(DOUAY_ROWS.get(ref, ())) > 2 else None
                    if named:
                        ks = [f"kjv:{k}" for k in named]
                        if any(k not in kjv_ids for k in ks):
                            raise ValueError(f"DOUAY_ROWS {ref}: {ks} is not a KJV unit")
                        u["kjv"] = {"resolved": True, "target": ks[0]}
                        if len(ks) > 1:
                            u["kjv"]["spans"] = ks
                    elif rs and all(r["resolved"] for r in rs):
                        ts = []
                        for r in rs:
                            for t in r.get("spans", [r["target"]]):
                                if t not in ts:
                                    ts.append(t)
                        u["kjv"] = {"resolved": True, "target": next(t for t in ts if t.startswith("kjv:"))}
                        if len(ts) > 1:
                            u["kjv"]["spans"] = ts
                    else:
                        why = next((r for r in rs if not r["resolved"]), None)
                        u["kjv"] = dict(why) if why else {"resolved": False,
                                                          "why": "no Clementine verse holds this text"}
                    resolved[u["kjv"]["resolved"]] += 1
                _dc_key(u, ref, slug, dmap, dc)
                units.append(u)
    return {"slug": slug, "title": "The Holy Bible, Douay-Rheims Version (Challoner revision)",
            "author": "Richard Challoner (reviser); Gregory Martin et al. (translators)",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "scrollmapper-json",
                       "sha256": sha},
            "scheme": {"citation": "Book chapter:verse in the Vulgate's numbering (OSIS book ids)",
                       "resolution": "verse", "honesty": "exact",
                       "versification": "vulgate",
                       "empty_verses_dropped": empty,
                       "kjv_resolved": resolved[True], "kjv_unresolved": resolved[False],
                       **_dc_scheme(dc),
                       "note": "The Clementine Vulgate's English companion, numbered as the "
                               "Vulgate is. `vulgate` names the Clementine verse(s) holding the "
                               "same text (the same number except at structure_texts.DOUAY_ROWS); "
                               "`kjv` follows through data/versification/vulgate-kjv.json. "
                               "Empty verses in the file (versification padding) are dropped, "
                               "never given ids. The file's five appendix books (3-4 Esdras, "
                               "Prayer of Manasses, an additional psalm, Laodiceans) are not "
                               "read: the Clementine source has no text for them."},
            "rights": {"license": "public-domain",
                       "attribution": "Douay-Rheims Bible, Challoner revision, via "
                                      "scrollmapper/bible_databases",
                       "source_url": "https://github.com/scrollmapper/bible_databases",
                       "rights_line": "DRC: Douay-Rheims Bible, Challoner Revision. "
                                      "License: Public Domain",
                       "kjv_field": _kjv_field_rights("data/versification/vulgate-kjv.json")},
            "units": units}

# ---------------------------------------------------------------- Brenton
#
# Brenton's English Septuagint (1851), from eBible.org's own USFM archive
# (fetch_sources.BRENTON, pinned: the archive kept unaltered in a GitHub
# repository, because ebible.org is out of this sandbox's reach). One file per
# book. Read: the scripture books; not read: the front matter, Brenton's
# introductions, and his appendix of Alexandrinus readings (FRT, INT, BAK,
# OTH, XX*), and NEH, eBible's own copy of Nehemiah RENUMBERED to the KJV
# (Brenton prints Nehemiah as chapters 11-23 of "Ezra and Nehemiah", the
# Greek's 2 Esdras, and that is the file read).
#
# Markup, read from the files: \v and \c number; \add ... \add* are the
# words Brenton supplies (in italics in print), \sc small capitals, \it
# italics: kept as plain words, with `marked` holding the verse's USFM as is.
# \f ... \f* are Brenton's footnotes and \x ... \x* his cross references:
# out of `text`, into `notes`. \d (a psalm title) and \p, \nb are layout.
#
# WHAT IS NOT CLAIMED (rule 4): ids are in BRENTON's numbering, the Greek's,
# not the KJV's: the Psalms counted as in the Greek with the title as verse 1,
# Jeremiah's oracles in the Greek's order, the Greek's additions LETTERED
# after the verse they follow (1Kgs.12.24a, Esth.1.1b), verses the Greek lacks
# simply absent. `kjv` names the KJV verse(s) holding the same text by the map
# data/versification/brenton-kjv.json (build_brenton_versification.py), or says
# why there is none. No uids are minted.

BRENTON_BOOKS = {   # USFM id -> OSIS (the id's book code)
    "GEN": "Gen", "EXO": "Exod", "LEV": "Lev", "NUM": "Num", "DEU": "Deut", "JOS": "Josh",
    "JDG": "Judg", "RUT": "Ruth", "1SA": "1Sam", "2SA": "2Sam", "1KI": "1Kgs", "2KI": "2Kgs",
    "1CH": "1Chr", "2CH": "2Chr", "EZR": "Ezra", "JOB": "Job", "PSA": "Ps",
    "PRO": "Prov", "ECC": "Eccl", "SNG": "Song", "ISA": "Isa", "JER": "Jer", "LAM": "Lam",
    "EZK": "Ezek", "HOS": "Hos", "JOL": "Joel", "AMO": "Amos", "OBA": "Obad", "JON": "Jonah",
    "MIC": "Mic", "NAM": "Nah", "HAB": "Hab", "ZEP": "Zeph", "HAG": "Hag", "ZEC": "Zech",
    "MAL": "Mal", "TOB": "Tob", "JDT": "Jdt", "ESG": "Esth", "WIS": "Wis", "SIR": "Sir",
    "BAR": "Bar", "LJE": "EpJer", "SUS": "Sus", "BEL": "Bel", "1MA": "1Macc", "2MA": "2Macc",
    "1ES": "1Esd", "MAN": "PrMan", "3MA": "3Macc", "4MA": "4Macc", "DAG": "Dan",
}
BRENTON_SKIP = {"FRT", "INT", "BAK", "OTH", "XXA", "XXB", "XXC", "NEH"}
RE_USFM_NOTE = re.compile(r"\\(f|x) .*?\\\1\*", re.S)
RE_USFM_MARK = re.compile(r"\\[a-z]+[0-9]*\*?")
RE_USFM_PARA = re.compile(r"\\(?:p|d|nb|b|q[0-9]?|m)(?=\s|$)")   # layout: a space
RE_USFM_CHAR = re.compile(r"\\[a-z]+[0-9]*(?:\*| )")          # \add ... \add*: the words stay


def brenton_note(raw):
    """A footnote's or cross reference's text, its markers dropped."""
    body = re.sub(r"^\\[fx] \S+\s*", "", raw)[:-3]
    body = re.sub(r"\\(fr|xo) \S+\s*", "", body)
    return re.sub(r"\s+", " ", RE_USFM_MARK.sub(" ", body)).strip()


def brenton_verses(zpath):
    """[(osis, book name, chapter, verse label, marked USFM)] in file order,
    scripture books only. A label is "12"; "24a" for a lettered addition; "0"
    for text before a chapter's verse 1. Refuses a repeated label."""
    import zipfile
    out = []
    with zipfile.ZipFile(zpath) as z:
        for name in sorted(z.namelist(), key=lambda n: int(n.split("-")[0]) if n[0].isdigit() else 999):
            if not name.endswith(".usfm"):
                continue
            code = name.split("-", 1)[1][:3]
            if code in BRENTON_SKIP:
                continue
            if code not in BRENTON_BOOKS:
                raise ValueError(f"Brenton {name}: an unknown book")
            t = z.read(name).decode("utf-8")
            title = re.search(r"^\\h (.+?)\s*$", t, re.M).group(1)
            ch, seen, in_verse = None, set(), False
            for part in re.split(r"(\\c \d+|\\v \S+)", t):
                m = re.match(r"\\(c|v) (\S+)$", part)
                if m and m.group(1) == "c":
                    ch, in_verse = m.group(2), False
                    continue
                if m:
                    if (ch, m.group(2)) in seen:
                        raise ValueError(f"Brenton {code} {ch}:{m.group(2)} twice")
                    seen.add((ch, m.group(2)))
                    out.append([BRENTON_BOOKS[code], title, ch, m.group(2), ""])
                    in_verse = True
                    continue
                if in_verse:
                    out[-1][4] += part
                elif ch is not None and RE_USFM_MARK.sub("", RE_USFM_NOTE.sub("", part)).strip():
                    # Text Brenton prints before a chapter's verse 1 (the
                    # Greek's prologue to Lamentations): verse "0".
                    seen.add((ch, "0"))
                    out.append([BRENTON_BOOKS[code], title, ch, "0", part])
    return [tuple(x[:4]) + (x[4].strip(),) for x in out]


def brenton_text(marked):
    """(text, notes) for one verse's USFM."""
    notes = [brenton_note(m.group(0)) for m in RE_USFM_NOTE.finditer(marked)]
    t = RE_USFM_PARA.sub(" ", RE_USFM_NOTE.sub("", marked))
    t = re.sub(r"\s+", " ", RE_USFM_CHAR.sub("", t)).strip()
    if "\\" in t:
        raise ValueError(f"Brenton: a marker left in {t[:80]!r}")
    return t, notes


def convert_brenton(zpath, sha, slug="brenton"):
    import sys as _sys
    if HERE not in _sys.path:
        _sys.path.insert(0, HERE)
    import versification as _V
    bmap, kjv_ids = None, set()
    if os.path.exists(_V.BRENTON_PATH):
        bmap = _V.load(_V.BRENTON_PATH)
        with open(os.path.join(HERE, "..", "data", "uids", "wordhoard.uids.json"), encoding="utf-8") as f:
            kjv_ids = {k for k in json.load(f)["uids"] if k.startswith("kjv:")}
    resolved = {True: 0, False: 0}
    dmap, dc = _dc_map(), {True: 0, False: 0}
    units, empty = [], []
    for osis, title, c, v, marked in brenton_verses(zpath):
        text, notes = brenton_text(marked)
        if not text:
            empty.append(f"{osis}.{c}.{v}")     # Prov 30:1: only a note ("see chapter 24")
            continue
        u = {"id": f"{slug}:{osis}.{c}.{v}", "ref": f"{title} {c}:{v}", "text": text,
             "links": [], "marked": marked}
        if notes:
            u["notes"] = notes
        if bmap:
            u["kjv"] = _V.resolve_brenton(f"{osis}.{c}.{v}", bmap, kjv_ids)
            resolved[u["kjv"]["resolved"]] += 1
        _dc_key(u, f"{osis}.{c}.{v}", slug, dmap, dc)
        units.append(u)
    return {"slug": slug, "title": "The Septuagint in English (Brenton, 1851)",
            "author": "Sir Lancelot Charles Lee Brenton (translator)",
            "source": {"path": os.path.relpath(zpath, CORPUS), "format": "ebible-usfm-zip",
                       "sha256": sha},
            "scheme": {"citation": "Book chapter:verse in Brenton's (the Greek's) numbering; "
                                   "the Greek's additions lettered (OSIS book ids)",
                       "resolution": "verse", "honesty": "exact",
                       "versification": "lxx-brenton",
                       "kjv_resolved": resolved[True], "kjv_unresolved": resolved[False],
                       **_dc_scheme(dc),
                       "empty_verses_not_units": empty,
                       "note": "Ids follow Brenton's numbering, NOT the KJV's: the Psalms "
                               "as in the Greek with a title as verse 1, Jeremiah's oracles "
                               "in the Greek's order, Nehemiah as chapters 11-23 of Ezra "
                               "(the Greek's 2 Esdras), the Greek's additions lettered after "
                               "the verse they follow. Each unit's `kjv` names the KJV "
                               "verse(s) holding the same text by "
                               "data/versification/brenton-kjv.json, or says why there is "
                               "none; no uids minted. `text` drops Brenton's notes, which "
                               "are in `notes`; `marked` is the verse's USFM as is. eBible's "
                               "corrections to the printing are in the text; its "
                               "KJV-renumbered Nehemiah and Brenton's appendix are not read."},
            "rights": {"license": "public-domain",
                       "attribution": "Brenton's English Septuagint, transcribed and corrected "
                                      "by eBible.org (eng-Brenton)",
                       "source_url": "https://ebible.org/eng-Brenton/",
                       "requests": "eBible asks that errors in the text be reported to it",
                       "kjv_field": _kjv_field_rights("data/versification/brenton-kjv.json")},
            "units": units}

# ---------------------------------------------------------------- historic English Bibles
#
# Geneva 1599, Tyndale, Young's, Darby, the ASV 1901 (fetch_sources.ENGLISH:
# scrollmapper's JSON of CrossWire's modules, pinned), and Coverdale and the
# Bishops' (Bible SuperSearch's JSON, ENGLISH_BSS, pinned). A module sits on the
# KJV's verse grid, so the ids are its slots: the Bible's own numbers, except
# where a chapter numbers otherwise and its overflow is merged into the last
# slot. Each unit's `kjv` comes from data/versification/<slug>-kjv.json
# (build_english_versification.py), read off the English against the KJV's.
# Empty slots are not units. The text is the source's, never edited.

# Per-book rules (golden rule 2: fixes live here, so they rerun on refetch).
# Darby: CrossWire's module marks every "God", and scrollmapper's stripping of
# the mark ate the space before it. The glued forms, counted in the source:
# after a letter ("In the beginningGod", "OGod", "Am IGod"), after
# punctuation (",God" 97 times, "]God", ":God", ".God", "?God", ";God") and
# after a plural possessive ("fathers'God", Acts 24:14), with "Godhead"
# twice. No English word ends in a letter or this punctuation and runs on
# into "God". Left alone: an opening quote ("'God", Matt 1:23) and Ps 59:10's
# dash ("me, —God"), where the source has its space before the dash.
ENGLISH_RULES = {
    "darby": [(re.compile(r"(?<=[A-Za-z0-9,.;:?!\]])(?=God(?:head)?\b)|(?<=s')(?=God\b)"), " ",
               "a space restored before 'God', lost when the source's markup was stripped")],
    "tyndale": [(re.compile(r"\b(sayde|them|him|saynge)(?=(?:Wylt|And|Beholde|Whe)\b)"), r"\1 ",
                 "a space restored between two words the source runs together (Gen 18:23, "
                 "19:9, 27:39, 32:17); 'BenIamin' and 'xM' (Rev 9:16) are left as printed")],
    "geneva": [(re.compile(r"\btoAsaph\b"), "to Asaph",
                "a space restored in Ps 75:1's title ('committed toAsaph')")],
    # Bishops': one stray "/>" (the tail of a markup tag) ends Gen 46:27.
    "bishops": [(re.compile(r"\s*/>"), "",
                 "a stray '/>' removed, the tail of markup left in the source")],
}


def convert_english(path, slug, sha):
    import sys as _sys
    if HERE not in _sys.path:
        _sys.path.insert(0, HERE)
    import versification as _V
    import fetch_sources as _fs
    e = _fs.ENGLISH[slug]
    bss = e.get("source") == "bss"
    with open(os.path.join(HERE, "..", "data", "uids", "wordhoard.uids.json"), encoding="utf-8") as f:
        kjv_ids = {k for k in json.load(f)["uids"] if k.startswith("kjv:")}
    with open(os.path.join(HERE, "..", "data", "greppable", "kjv.tsv"), encoding="utf-8") as f:
        books = list(dict.fromkeys(l.split("\t", 1)[0][4:].split(".")[0]
                                   for l in f if l.startswith("kjv:")))
    slots = _fs.english_slots(slug, path, len(books))
    emap = None
    if os.path.exists(_V.english_path(slug)):
        emap = _V.load(_V.english_path(slug))
    units, empty, fixed = [], 0, 0
    resolved = {True: 0, False: 0}
    for n, name, c, v, raw in slots:
        text = re.sub(r"\s+", " ", raw).strip()
        if not text:
            empty += 1
            continue
        for rx, rep, _why in ENGLISH_RULES.get(slug, []):
            text, k = rx.subn(rep, text)
            fixed += k
        ref = f"{books[n - 1]}.{c}.{v}"
        u = {"id": f"{slug}:{ref}", "ref": f"{name} {c}:{v}", "text": text, "links": []}
        if emap:
            u["kjv"] = _V.resolve_english(ref, emap, kjv_ids)
            resolved[u["kjv"]["resolved"]] += 1
        units.append(u)
    merged = sum(isinstance(x, list) for x in emap["map"].values()) if emap else 0
    module = "Bible SuperSearch module" if bss else "CrossWire module"
    return {"slug": slug, "title": e["title"], "author": e["author"],
            "source": {"path": os.path.relpath(path, CORPUS),
                       "format": "biblesupersearch-json" if bss else "scrollmapper-json",
                       "sha256": sha,
                       **({"module_version": _fs.ENGLISH_BSS["module_version"],
                           "retrieved": _fs.ENGLISH_BSS["retrieved"]} if bss else {})},
            "scheme": {"citation": f"Book chapter:verse as the source's {module} "
                                   "numbers it (the KJV's grid; OSIS book ids)",
                       "resolution": "verse",
                       "honesty": "exact" if not merged else
                                  f"exact, except {merged} verses holding several KJV verses "
                                  f"(a merged last slot or the Bible's own division)",
                       "versification": f"{slug} ({'Bible SuperSearch' if bss else 'CrossWire'}, "
                                        "KJV grid)",
                       "kjv_resolved": resolved[True], "kjv_unresolved": resolved[False],
                       "empty_slots_not_units": empty,
                       **({"coverage": e["coverage"]} if "coverage" in e else {}),
                       **({"rules": [{"why": w, "applied": fixed}
                                     for _r, _p, w in ENGLISH_RULES[slug]]}
                          if slug in ENGLISH_RULES else {}),
                       "note": "Ids are the module's slots: the Bible's own numbers wherever it "
                               "numbers as the KJV does; where a chapter numbers otherwise "
                               + ("(the Geneva follows the Hebrew in Num 13, Dan 4 and others) "
                                  if slug == "geneva" else
                                  "(the map's `aligned_chapters` lists any; often none) ")
                               + "its verses fill the KJV's slots in order and the overflow sits "
                               "in the last slot. Each unit's `kjv` names the KJV verse(s) "
                               "holding the same words, by "
                               f"data/versification/{slug}-kjv.json; no uids minted.",
                       **({"numbering": e["numbering"]} if "numbering" in e else {})},
            "rights": ({"license": "public-domain",
                        "attribution": f"{e['title']}, via Bible SuperSearch "
                                       f"(module '{e['module']}'); the source does not name "
                                       "the transcription it publishes",
                        "source_url": _fs.english_url(slug),
                        "rights_line": e["readme"],
                        **({"finding": e["rights_finding"]} if "rights_finding" in e else {})}
                       if bss else
                       {"license": "public-domain",
                        "attribution": f"{e['title']}, via scrollmapper/bible_databases "
                                       "(from CrossWire's SWORD module)",
                        "source_url": "https://github.com/scrollmapper/bible_databases",
                        "rights_line": e["readme"]}),
            "units": units}

# ---------------------------------------------------------------- the KJV's Apocrypha
#
# The fourteen books the KJV prints as Apocrypha, from eBible.org's KJV
# Cambridge Paragraph Bible (fetch_sources.KJVA, PD, pinned). Read for one
# purpose: their verse numbers are the SHARED KEY the deuterocanon map aligns
# the Vulgate, the Douay and Brenton under (build_deuterocanon.py), and their
# English is what those maps are audited against. Ids are `kjva:Tob.1.1`, in
# the KJV's own numbering.
#
# Two things in the file are not plain verses, and each has a rule:
#   * Sirach opens with two prologues (an uncertain author's, then the
#     translator's), printed before 1:1 with no verse number: units
#     kjva:Sir.0.1 and kjva:Sir.0.2.
#   * The Rest of Esther is printed in the Greek's order (each addition where
#     the Greek places it), with the KJV's chapter number as \cp and verse
#     numbers that do not run as the KJV's (its 12:1-6 are 12a, 13-17). The
#     KJV numbers it 10:4-16:24, in Jerome's order. KJVA_ESTHER gives, segment
#     by segment in the file's order, the KJV verse the segment starts at;
#     verses are counted on from there, and each segment must end where the
#     KJV's chapter or passage does. Units are in the KJV's order.
KJVA_BOOKS = {   # USFM id -> the shared key's book id (OSIS)
    "TOB": "Tob", "JDT": "Jdt", "ESG": "AddEsth", "WIS": "Wis", "SIR": "Sir", "BAR": "Bar",
    "S3Y": "PrAzar", "SUS": "Sus", "BEL": "Bel", "1MA": "1Macc", "2MA": "2Macc",
    "1ES": "1Esd", "MAN": "PrMan", "2ES": "2Esd",
}
KJVA_ESTHER = [   # (KJV chapter, first verse, last verse), in the file's order
    (11, 2, 12), (12, 1, 6), (13, 1, 7), (13, 8, 18), (14, 1, 19), (15, 1, 16),
    (16, 1, 24), (10, 4, 13), (11, 1, 1),
]


def kjva_verses(zpath):
    """[(osis, book name, chapter, verse, marked USFM)] for the Apocrypha, in
    the KJV's numbering and order."""
    import zipfile
    out = []
    with zipfile.ZipFile(zpath) as z:
        for name in sorted(z.namelist()):
            code = name.split("-", 1)[1][:3] if "-" in name else ""
            if not name.endswith(".usfm") or code not in KJVA_BOOKS:
                continue
            osis = KJVA_BOOKS[code]
            t = z.read(name).decode("utf-8")
            title = re.search(r"^\\h (.+?)\s*$", t, re.M).group(1)
            rows, ch, seg, fresh = [], None, -1, True
            if code == "SIR":   # the two prologues, before 1:1
                head = t.split("\\c 1", 1)[0]
                pro = re.findall(r"\\im (.*?)(?=\\is1|\\im|\Z)", head, re.S)
                if len(pro) != 2:
                    raise ValueError(f"KJVA Sirach: {len(pro)} prologues, expected 2")
                rows += [[osis, title, 0, i, p] for i, p in enumerate(pro, 1)]
            for part in re.split(r"(\\c \d+|\\cp \d+|\\v \S+)", t):
                m = re.match(r"\\(c|cp|v) (\S+)$", part)
                if m and m.group(1) in ("c", "cp"):
                    if m.group(1) == "cp" and code != "ESG":
                        raise ValueError(f"KJVA {code}: an unexpected \\cp")
                    if m.group(1) == "c":
                        ch = int(m.group(2))
                    fresh = True    # Esther: the next verse opens a new segment
                    continue
                if m and code == "ESG":
                    if fresh:
                        seg, fresh = seg + 1, False
                        kc, lo, hi = KJVA_ESTHER[seg]
                        v = lo
                    else:
                        v += 1
                        if v > hi:
                            raise ValueError(f"KJVA Esther: segment {seg + 1} runs past {kc}:{hi}")
                    rows.append([osis, title, kc, v, ""])
                    continue
                if m:
                    if not m.group(2).isdigit():
                        raise ValueError(f"KJVA {code} {ch}:{m.group(2)}: not a number")
                    rows.append([osis, title, ch, int(m.group(2)), ""])
                    continue
                if rows and (code != "SIR" or rows[-1][2] != 0):
                    rows[-1][4] += part
            if code == "ESG":
                for r in rows:   # where the file prints the KJV's own number, it must agree
                    vp = re.match(r"\s*\\vp (\d+)\\vp\*", r[4])
                    if vp and int(vp.group(1)) != r[3]:
                        raise ValueError(f"KJVA Esther {r[2]}:{r[3]} prints itself as {vp.group(1)}")
                want = [(c, v) for c, lo, hi in KJVA_ESTHER for v in range(lo, hi + 1)]
                if [(r[2], r[3]) for r in rows] != want:
                    raise ValueError(f"KJVA Esther: {len(rows)} verses do not fill 10:4-16:24 "
                                     f"segment by segment")
                rows.sort(key=lambda r: (r[2], r[3]))
            seen = set()
            for r in rows:
                if (r[2], r[3]) in seen:
                    raise ValueError(f"KJVA {code} {r[2]}:{r[3]} twice")
                seen.add((r[2], r[3]))
            out += [tuple(r[:4]) + (r[4].strip(),) for r in rows]
    return out


RE_KJVA_DROP = re.compile(r"\\vp \S+\\vp\*|\\(?:iex|ms1|imi) [^\n]*")


def convert_kjva(zpath, sha, slug="kjva"):
    units = []
    for osis, title, ch, v, marked in kjva_verses(zpath):
        # \vp is the printed number (checked above), \iex and \ms1 the
        # editor's placement notes and headings, \mi a paragraph: not text.
        text, notes = brenton_text(re.sub(r"\\mi(?=\s|$)", " ", RE_KJVA_DROP.sub(" ", marked)))
        if not text:
            raise ValueError(f"KJVA {osis} {ch}:{v} is empty")
        ref = f"{title} {ch}:{v}" if ch else f"{title}, prologue {v}"
        units.append({"id": f"{slug}:{osis}.{ch}.{v}", "ref": ref, "text": text,
                      "links": [], "marked": marked, **({"notes": notes} if notes else {})})
    books = list(dict.fromkeys(u["id"].split(":")[1].split(".")[0] for u in units))
    return {"slug": slug, "title": "The Apocrypha of the King James Version (Cambridge "
                                   "Paragraph Bible)",
            "author": "the King James translators (1611); F. H. A. Scrivener (ed., 1873)",
            "source": {"path": os.path.relpath(zpath, CORPUS), "format": "usfm-zip",
                       "sha256": sha},
            "scheme": {"citation": "Book chapter:verse in the KJV's own numbering (OSIS book "
                                   "ids); Sirach's two prologues are chapter 0",
                       "resolution": "verse", "honesty": "exact",
                       "versification": "kjv-apocrypha",
                       "books": books,
                       "note": "The KJV's Apocrypha only (the Old and New Testaments of this "
                               "file are not read: the shelf's KJV is the Gutenberg text). "
                               "These verse numbers are the shared key of "
                               "data/versification/deuterocanon.json. The Rest of Esther is "
                               "renumbered 10:4-16:24 from the file's Greek-order segments "
                               "(structure_texts.KJVA_ESTHER); every other number is the "
                               "file's."},
            "rights": {"license": "public-domain",
                       "attribution": "KJV Cambridge Paragraph Bible, eBible.org (engkjvcpb)",
                       "source_url": "https://ebible.org/engkjvcpb/",
                       "rights_line": "Public Domain",
                       "note": "eBible: letters patent restrict printing the KJV in the "
                               "United Kingdom; elsewhere it is in the public domain"},
            "units": units}

# ---------------------------------------------------------------- Lexicons
#
# A lexicon is not a linear text; it is a reference work keyed by lemma. It
# still fits this pipeline's one output shape with no schema change, because
# the unit id was always the citation hub -- and for a lexicon the canonical
# citation IS the entry number:
#
#     strongs-hebrew:H2617  <->  the printed entry H2617  <->  any edition's page
#
# The cross-references a lexicon is full of (a Greek entry citing a Hebrew
# one, a BDB entry carrying its Strong's number) go in links[] -- the same
# field the ThML scripRef harvest already fills for Calvin. Ingested this way
# the lexicons are one connected graph, not three isolated word lists.
#
# Structured lexical fields hang off each unit under "lex", so the unit
# contract {id, ref, text, links[]} stays exactly what every converter emits.
#
# WHAT IS NOT CLAIMED HERE (rule 4, honesty fields are load-bearing):
# BDB cites scripture in HEBREW versification, which parts company with the
# KJV's -- most visibly in the Psalms, where a Hebrew superscription is
# counted as verse 1 and every later verse in that psalm is off by one. So a
# scripture citation is recorded as what the source actually said (its own
# reference string, plus the OSIS book/chapter/verse it states). A labelled
# hole beats a confident wrong label.
#
# Since 2026-10-02 that hole is filled where it can be: the Hebrew -> KJV map
# (data/versification/bhs-kjv.json, pipeline/build_versification.py) turns
# the stated reference into a kjv: unit id, added as `target` with
# `resolved: true`; the stated `osis` is kept as it was. A citation of a psalm
# title (the KJV's unnumbered superscription) or of a verse the KJV lacks
# stays `resolved: false` and says why. `build_versification.py --measure`
# is the evidence BDB numbers in Hebrew: where the two schemes differ, the
# entry's own word is in the cited Hebrew verse 72% of the time and in the
# same-numbered KJV verse 5.5%.

HEB_NS = "{http://openscriptures.github.com/morphhb/namespace}"

# BDB's <ref b="..."> is the Protestant canonical book number (1 = Genesis).
BOOKNUM2OSIS = {i + 1: osis for i, (_t, osis, _n) in enumerate(KJV_BOOKS)}


def strongs_id(raw, lang):
    """'0175' | '175' | 'H175' -> 'H175'. The leading zeros are a formatting
    artifact of the source files, never part of the number."""
    s = str(raw or "").strip().upper()
    prefix = "H" if lang == "hebrew" else "G"
    if s[:1] in ("H", "G"):
        prefix, s = s[0], s[1:]
    s = s.lstrip("0") or "0"
    return prefix + s


def el_text(el):
    """Flatten an element and its children to plain text, document order."""
    if el is None:
        return ""
    return clean(ET.tostring(el, encoding="unicode", method="text"))


def convert_strongs_hebrew(path, slug="strongs-hebrew"):
    """Strong's Hebrew Dictionary (1890). H1-H8674."""
    root = ET.parse(path).getroot()
    units = []
    for e in root.findall(HEB_NS + "entry"):
        sid = strongs_id(e.get("id"), "hebrew")
        w = e.find(HEB_NS + "w")
        lemma = (w.text or "").strip() if w is not None else ""
        lex = {"lemma": lemma,
               "translit": (w.get("xlit") or "") if w is not None else "",
               "pron": (w.get("pron") or "") if w is not None else "",
               "pos": (w.get("pos") or "") if w is not None else "",
               "lang": (w.get("{http://www.w3.org/XML/1998/namespace}lang") or "")
                       if w is not None else "",
               "derivation": el_text(e.find(HEB_NS + "source")),
               "kjv_usage": el_text(e.find(HEB_NS + "usage"))}
        meaning = el_text(e.find(HEB_NS + "meaning"))
        lex["meaning"] = meaning
        # a <w src="H1"> inside the entry is a cross-reference, not the headword
        links = [{"kind": "strongs", "target": f"{slug}:{strongs_id(r.get('src'), 'hebrew')}"}
                 for r in e.iter(HEB_NS + "w") if r.get("src")]
        text = " ".join(p for p in (lex["derivation"], meaning, lex["kjv_usage"]) if p)
        units.append({"id": f"{slug}:{sid}",
                      "ref": f"{sid} {lemma}".strip() + (f" ({lex['translit']})" if lex["translit"] else ""),
                      "text": text, "links": links, "lex": lex})
    return {"slug": slug,
            "title": "Strong's Hebrew Dictionary",
            "author": "James Strong (1890)",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "lexicon-xml",
                       "sha256": sha256(path)},
            "scheme": {"citation": "Strong's number (H1-H8674)",
                       "resolution": "entry", "honesty": "exact",
                       "note": "Dictionary text is public domain; this transcription is "
                               "the OpenScriptures HebrewLexicon (CC BY 4.0 on the markup). "
                               "Cross-references resolved; no scripture links in this source."},
            "units": units}


def greek_derivation(el):
    """<strongs_derivation> carries its cross-references as EMPTY elements whose
    number lives in an attribute, so plain text-flattening yields 'from ;'.
    Put the number back where the reader expects to see it."""
    if el is None:
        return ""
    out = []
    def walk(node):
        if node.tag == "strongsref":
            lang = "H" if (node.get("language") or "").lower().startswith("hebrew") else "G"
            out.append(strongs_id(node.get("strongs"), "hebrew" if lang == "H" else "greek"))
        if node.text:
            out.append(node.text)
        for kid in node:
            walk(kid)
            if kid.tail:
                out.append(kid.tail)
    if el.text:
        out.append(el.text)
    for kid in el:
        walk(kid)
        if kid.tail:
            out.append(kid.tail)
    return clean(" ".join(out))


GREEK_MAX = 5624        # G1-G5624 is the whole dictionary. A <see>/<strongsref>
                        # above it is a Robinson grammar/parsing code riding in
                        # the same attribute, not a lexicon entry -- emitting
                        # those as cross-references manufactures dangling links.


def convert_strongs_greek(path, slug="strongs-greek"):
    """Strong's Greek Dictionary (1890). G1-G5624."""
    root = ET.parse(path).getroot()
    entries = root.find("entries")
    units = []
    grammar_refs = 0
    for e in entries.findall("entry"):
        sid = strongs_id(e.get("strongs"), "greek")
        g = e.find("greek")
        lemma = (g.get("unicode") or "") if g is not None else ""
        pr = e.find("pronunciation")
        kjv = el_text(e.find("kjv_def")).lstrip(": -—").strip()
        lex = {"lemma": lemma,
               "translit": (g.get("translit") or "") if g is not None else "",
               "beta": (g.get("BETA") or "") if g is not None else "",
               "pron": (pr.get("strongs") or "") if pr is not None else "",
               "derivation": greek_derivation(e.find("strongs_derivation")),
               "meaning": el_text(e.find("strongs_def")),
               "kjv_usage": kjv}
        links, seen = [], set()
        for r in list(e.iter("see")) + list(e.iter("strongsref")):
            lang = "hebrew" if (r.get("language") or "").lower().startswith("hebrew") else "greek"
            tid = strongs_id(r.get("strongs"), lang)
            if lang == "greek" and int(tid[1:] or 0) > GREEK_MAX:
                grammar_refs += 1        # parsing code, not a dictionary entry
                continue
            target = f"{'strongs-hebrew' if lang == 'hebrew' else slug}:{tid}"
            if target in seen:
                continue
            seen.add(target)
            links.append({"kind": "strongs", "target": target})
        text = " ".join(p for p in (lex["derivation"], lex["meaning"], kjv) if p)
        if not text:
            # Strong's own placeholder numbers say "Not Used" as loose text on
            # the entry, with no child elements. Keep what the book says.
            text = clean("".join(e.itertext()).replace(str(int(e.get("strongs"))), "", 1))
            lex["not_used"] = text.lower().startswith("not used")
        units.append({"id": f"{slug}:{sid}",
                      "ref": f"{sid} {lemma}".strip() + (f" ({lex['translit']})" if lex["translit"] else ""),
                      "text": text, "links": links, "lex": lex})
    return {"slug": slug,
            "title": "Strong's Greek Dictionary",
            "author": "James Strong (1890)",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "lexicon-xml",
                       "sha256": sha256(path)},
            "scheme": {"citation": "Strong's number (G1-G5624)",
                       "resolution": "entry", "honesty": "exact",
                       "note": "Dictionary text is public domain; transcription from the "
                               "OpenScriptures strongs repo (Sandborg-Petersen lineage). "
                               "Cross-references to Hebrew entries resolved across books; "
                               f"{grammar_refs} refs above G{GREEK_MAX} dropped as Robinson "
                               "parsing codes, not entries. Strong's own 'Not Used' "
                               "placeholder numbers are kept, flagged lex.not_used."},
            "units": units}


HEBREW_MAX = 8674       # H1-H8674 is the whole dictionary; see GREEK_MAX.
RE_BDB_FURNITURE = re.compile(r'<h1>.*?</h1>|<div class="navigation">.*?</div>', re.S)
RE_BDB_REF = re.compile(r'<ref\b[^>]*?\bb="(\d+)"[^>]*?\bcBegin="(\d+)"[^>]*?\bvBegin="(\d+)"[^>]*?>'
                        r'(.*?)</ref>', re.S)


def convert_bdb(path, slug="bdb-hebrew"):
    """Brown-Driver-Briggs (1906), unabridged. Tab-separated:
    BDBid \\t StrongNumber \\t content(HTML)."""
    import csv as _csv
    _csv.field_size_limit(1 << 27)          # single entries run past 200k chars
    import sys as _sys
    if HERE not in _sys.path:       # loaded by path (the tests do), not as a script
        _sys.path.insert(0, HERE)
    import versification as _V
    units, furniture, extended = [], 0, 0
    resolved = {True: 0, False: 0}
    vmap, kjv_ids = None, set()
    if os.path.exists(_V.PATH):
        vmap = _V.load()
        with open(os.path.join(HERE, "..", "data", "uids", "wordhoard.uids.json"), encoding="utf-8") as f:
            kjv_ids = {k for k in json.load(f)["uids"] if k.startswith("kjv:")}
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        rows = _csv.reader(f, delimiter="\t")
        header = next(rows, None)
        for row in rows:
            if len(row) < 3:
                continue
            bdbid, strong, content = row[0].strip(), row[1].strip(), row[2]
            if not bdbid:
                continue
            # Page furniture, stripped by pattern and counted -- never silently.
            # The <h1> repeats the entry id and the nav strip is prev|next
            # links; neither is lexicon content, and both would otherwise open
            # every single entry's text with "BDB2965 [ H2617 ] BDB2964 |
            # BIBLICAL HEBREW | BDB2966".
            body, n = RE_BDB_FURNITURE.subn("", content)
            furniture += n
            links = []
            # A BDB entry can map to SEVERAL Strong's numbers ("H6_H8" = this
            # root covers H6 through H8). One link each; H0/blank is "no
            # Strong's equivalent" and gets none.
            for part in re.split(r"[_,;/\s]+", strong):
                if not part.strip():
                    continue
                tid = strongs_id(part, "hebrew")
                if tid in ("H0", "H"):
                    continue
                if int(tid[1:] or 0) > HEBREW_MAX:
                    extended += 1   # H9000+ = extended Strong's for prefixes and
                    continue        # particles, not entries in the 1890 dictionary
                links.append({"kind": "strongs", "target": f"strongs-hebrew:{tid}"})
            # scripture citations: recorded as stated, deliberately unresolved
            seen_refs = set()
            for b, c, v, label in RE_BDB_REF.findall(body):
                osis = BOOKNUM2OSIS.get(int(b))
                if not osis:
                    continue
                key = f"{osis}.{c}.{v}"
                if key in seen_refs:
                    continue
                seen_refs.add(key)
                link = {"kind": "scripture", "osis": key,
                        "ref": clean(label) or key, "versification": "bhs",
                        "resolved": False}
                if vmap:
                    link.update(_V.resolve(key, vmap, kjv_ids))
                resolved[link["resolved"]] += 1
                links.append(link)
            lemma = ""
            m = re.search(r"<bdbheb>(.*?)</bdbheb>", body, re.S)
            if m:
                lemma = clean(m.group(1))
            units.append({"id": f"{slug}:{bdbid}",
                          "ref": f"{bdbid} {lemma}".strip() +
                                 (f" [{strongs_id(strong, 'hebrew')}]" if strong else ""),
                          "text": clean(body),
                          "links": links,
                          "lex": {"lemma": lemma,
                                  "strongs": strongs_id(strong, "hebrew") if strong else ""}})
    return {"slug": slug,
            "title": "A Hebrew and English Lexicon of the Old Testament (Brown-Driver-Briggs)",
            "author": "Francis Brown, S. R. Driver & C. A. Briggs (1906)",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "lexicon-tsv",
                       "sha256": sha256(path)},
            "scheme": {"citation": "BDB entry id (BDB1-BDB9000s); Strong's number where mapped",
                       "resolution": "entry", "honesty": "exact text, partial keying",
                       "note": "Unabridged. 9,176 of 10,022 entries carry a Strong's number; "
                               "the rest are cross-reference and sub-root entries with no "
                               "Strong's equivalent. Scripture citations are recorded in the "
                               "source's own (Hebrew/BHS) versification (`osis`, as stated) and "
                               "resolved to a kjv: unit id (`target`) through the Hebrew->KJV "
                               "map data/versification/bhs-kjv.json (STEPBible TVTMS, CC BY "
                               f"4.0): {resolved[True]:,} resolved, {resolved[False]:,} left "
                               "unresolved with the reason (psalm titles, which the KJV does "
                               "not number; references that name no Hebrew verse; NT "
                               "references). "
                               f"{furniture} navigation/header furniture blocks stripped; "
                               f"{extended} refs above H{HEBREW_MAX} dropped as extended "
                               "Strong's prefix/particle codes."},
            "units": units}

GRK = "Ͱ-Ͽἀ-῿̀-ͯ"
RE_GREEK = re.compile(f"[{GRK}]")
# A headword is followed by a comma or full stop (nouns: "ἐλπίς, -ίδος"), a
# semicolon or colon (verbs: "γυμνάζω; [pf. ..."), or an opening bracket
# ("ἐλπίς [sometimes written ..."). OCR leaves a stray quote or star before
# some of them ("“κόμη", "*Ἀχαΐα").
RE_THAYER_HEAD = re.compile(rf"^[\"“”'‘«»„*\[(]?([{GRK}][{GRK}’'\-]*)\s*(?:[,.;;·:]|(?=[\[(]))\s*")


def _thayer_page(raw):
    """One OCR page -> (furniture, body_lines). Page furniture: line 1 of a
    body page is the running head (the Greek catchword) and bare page numbers
    sit on their own line. Stripped by pattern and counted, never silently.
    Shared by the page book and the entry book so both see the same body."""
    lines = raw.split("\n")
    furniture = []
    if lines and lines[0].strip() and len(lines[0].strip()) < 40:
        furniture.append(lines[0].strip())
        lines = lines[1:]
    body_lines = []
    for l in lines:
        if re.fullmatch(r"\s*\d{1,4}\s*", l):
            furniture.append(l.strip())
            continue
        body_lines.append(l)
    return furniture, body_lines


def convert_thayer(path, slug="thayer"):
    """Thayer's Greek-English Lexicon of the New Testament (1889), OCR'd.

    WHY THE UNIT IS A PAGE AND NOT AN ENTRY.

    Every other lexicon here arrives as data with its entries already
    delimited. Thayer's does not exist as data -- see the note in
    fetch_sources.py -- so its entries have to be inferred from OCR, and they
    cannot be inferred reliably. Measured on this scan (2026-09-06): requiring
    a paragraph break before a Greek headword finds 4,532 entries; dropping
    that requirement finds 7,983. Thayer's really has about 5,600. The strict
    rule loses entries wherever OCR dropped a blank line; the loose rule
    promotes mid-entry Greek words and mis-read small-caps in the front
    matter. Neither number is the entry list, and averaging two wrong answers
    does not produce a right one.

    So the unit is the printed page, which is exact, verifiable against the
    scan, and is already what this project's citation hub is built on --
    canonical citation <-> unit id <-> any edition's page. Detected headwords
    ride along on each page under lex.headwords, explicitly flagged heuristic,
    because they are genuinely useful for lookup and harmless when wrong.
    Someone refining entry detection later can do it against a stable
    page-anchored base without re-running a four-hour OCR.
    """
    pages = json.load(open(path, encoding="utf-8"))
    units = []
    heads_total = 0
    for pno in sorted(pages, key=int):
        furniture, body_lines = _thayer_page(pages[pno])
        text = clean("\n".join(body_lines))
        if not text:
            continue
        headwords = []
        for i, l in enumerate(body_lines):
            if i and body_lines[i - 1].strip():
                continue                      # paragraph-initial only
            m = RE_THAYER_HEAD.match(l.strip())
            if m and len(m.group(1)) > 1:
                headwords.append(m.group(1))
        heads_total += len(headwords)
        units.append({"id": f"{slug}:p.{int(pno)}",
                      "ref": f"Thayer p. {int(pno)}",
                      "text": text, "links": [],
                      "lex": {"headwords": headwords,
                              "headwords_are": "heuristic (paragraph-initial Greek word); "
                                               "not an entry list -- see converter docstring",
                              "running_head": furniture[0] if furniture else "",
                              "greek_chars": len(RE_GREEK.findall(text))}})
    greek = sum(u["lex"]["greek_chars"] for u in units)
    return {"slug": slug,
            "title": "A Greek-English Lexicon of the New Testament (Thayer)",
            "author": "C. L. W. Grimm & C. G. Wilke, tr./rev./enl. Joseph Henry Thayer (1889)",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "lexicon-ocr",
                       "sha256": sha256(path)},
            "scheme": {"citation": "printed page of the 1889 edition",
                       "resolution": "page",
                       "honesty": "page-exact; entries NOT segmented",
                       "note": f"OCR'd from the Internet Archive scan "
                               f"(greekenglishlexi00grimuoft, 760pp) with tesseract "
                               f"grc+eng at 300dpi on 2026-09-06, because no "
                               f"machine-readable Thayer's exists: that scan's own text "
                               f"layer contains ZERO Greek codepoints. This pass recovered "
                               f"{greek:,}. 744 pages carry text; the other 16 were checked "
                               f"individually and are the two cloth covers plus 14 blank "
                               f"leaves. {heads_total:,} headwords detected heuristically and "
                               f"flagged as such -- Thayer's has ~5,600 entries and OCR "
                               f"cannot delimit them reliably, so no entry claim is made. "
                               f"Text is OCR output: it has not been proofread against the "
                               f"page, and Greek diacritics are where OCR errs most."},
            "units": units}

# ---------------------------------------------------------------- Brewer (1894)
#
# Brewer's Dictionary of Phrase and Fable, "New and Enlarged Edition of 1894"
# (E. Cobham Brewer, 1810-1897; PD). Source of record: Adam's PDF, pinned by
# sha256 in pipeline/extract_brewer.py, which writes the page-anchored
# paragraphs this reads. Added 2026-10-19.
#
# HOW A HEADWORD IS FOUND, and why this one IS segmented when Thayer's is not.
# The typeset carries no bold and no markup: a headword is a paragraph like any
# other. But Brewer's headwords have three properties the body text almost
# never has together, and the rule requires all three:
#   1. the paragraph is ONE line, under 70 characters, starting upper-case;
#   2. it does not end in sentence punctuation (the transcription drops the
#      headword's own full stop: "A.B", "A.U.C") -- unless it is a dotted
#      abbreviation, and it holds no mid-line sentence ("Cato Major was so
#      called. (B.C. ...)") and no "(See";
#   3. its initial is the letter section it sits in (sections from the PDF's
#      own bookmarks: the printed letter headings are missing for half the
#      alphabet) AND it lies on the longest alphabetical run through that
#      section's candidates, compared word-by-word on three letters, the way
#      Brewer files ("Ca Ira" before "Cab"; abbreviations first; "St." as
#      Saint, "Dr." as Doctor).
# Rule 3 is what Thayer's OCR could not support: here the text is exact, so a
# one-line verse quotation that passes 1 and 2 ("Full many a sprightly race")
# falls out because it breaks the alphabet. What the rule misses is NOT lost:
# a rejected line stays in the text of the entry before it, and the count is
# reported. Headwords run into their own first sentence ("Abram-Man or
# Abraham Cove. A Tom o' Bedlam...") are the known miss of this kind.
BREWER_SAINT = re.compile(r"\bSt\.\s*")
BREWER_DOCTOR = re.compile(r"\bDr\.\s*")
BREWER_ABBR = re.compile(r"[A-Z][A-Z.,'’ &]*")
BREWER_SENT = re.compile(r"[a-z)]\.\s|\(See|\(see")
BREWER_SEE = re.compile(r"\((?:See|see)(?: also)?\s+([^()]{1,120}?)\s*\.?\s*\)")
# A scripture citation the way Brewer prints one: "Rev. ix. 11", "1 Kings xviii.
# 27", "Exodus vii. 10--12". Roman chapter, arabic verse.
BREWER_SCRIP = re.compile(r"\b(?:(III|II|I|[123])\s?)?([A-Z][a-z]{1,13})\.?\s+([ivxlc]+)\.\s*(\d+)"
                          r"(?:\s*[—–-]+\s*(\d+))?")
BREWER_BOOKS = {   # spelling in Brewer -> (osis, takes a number prefix)
    "gen": "Gen", "genesis": "Gen", "exod": "Exod", "exodus": "Exod", "ex": "Exod",
    "lev": "Lev", "leviticus": "Lev", "num": "Num", "numb": "Num", "numbers": "Num",
    "deut": "Deut", "deuteronomy": "Deut", "josh": "Josh", "joshua": "Josh",
    "judg": "Judg", "judges": "Judg", "ruth": "Ruth", "sam": "Sam", "samuel": "Sam",
    "kings": "Kgs", "kgs": "Kgs", "chron": "Chr", "chronicles": "Chr", "chr": "Chr",
    "ezra": "Ezra", "neh": "Neh", "nehemiah": "Neh", "esth": "Esth", "esther": "Esth",
    "job": "Job", "ps": "Ps", "psa": "Ps", "psalm": "Ps", "psalms": "Ps",
    "prov": "Prov", "proverbs": "Prov", "eccl": "Eccl", "eccles": "Eccl", "ecc": "Eccl",
    "ecl": "Eccl", "ecclesiastes": "Eccl", "cant": "Song", "song": "Song",
    "isa": "Isa", "isaiah": "Isa", "jer": "Jer", "jeremiah": "Jer", "lam": "Lam",
    "lamentations": "Lam", "ezek": "Ezek", "ezekiel": "Ezek", "dan": "Dan",
    "daniel": "Dan", "hos": "Hos", "hosea": "Hos", "joel": "Joel", "amos": "Amos",
    "obad": "Obad", "jonah": "Jonah", "mic": "Mic", "micah": "Mic", "nah": "Nah",
    "hab": "Hab", "zeph": "Zeph", "hag": "Hag", "zech": "Zech", "mal": "Mal",
    "malachi": "Mal", "matt": "Matt", "matthew": "Matt", "mark": "Mark",
    "luke": "Luke", "john": "John", "acts": "Acts", "act": "Acts", "rom": "Rom",
    "romans": "Rom", "cor": "Cor", "corinthians": "Cor", "gal": "Gal",
    "galatians": "Gal", "eph": "Eph", "ephesians": "Eph", "phil": "Phil",
    "philippians": "Phil", "col": "Col", "colossians": "Col", "thess": "Thess",
    "tim": "Tim", "timothy": "Tim", "tit": "Titus", "titus": "Titus",
    "philem": "Phlm", "heb": "Heb", "hebrews": "Heb", "jas": "Jas", "james": "Jas",
    "pet": "Pet", "peter": "Pet", "jude": "Jude", "rev": "Rev", "revelation": "Rev",
}
BREWER_NUMBERED = {"Sam", "Kgs", "Chr", "Cor", "Thess", "Tim", "Pet"}
# KJV chapters per book: a citation past the last chapter is a typo or an
# Apocrypha book under a canonical abbreviation, and is refused, not linked.
BREWER_CHAPTERS = dict(zip(
    "Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps "
    "Prov Eccl Song Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal "
    "Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm "
    "Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev".split(),
    [50, 40, 27, 36, 34, 24, 21, 4, 31, 24, 22, 25, 29, 36, 10, 13, 10, 42, 150, 31, 12, 8, 66, 52,
     5, 48, 12, 14, 3, 9, 1, 4, 7, 3, 3, 3, 2, 14, 4, 28, 16, 24, 21, 28, 16, 16, 13, 6, 6, 4, 4, 5,
     3, 6, 4, 3, 1, 13, 5, 5, 3, 5, 1, 1, 1, 22]))
BREWER_ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


def _brewer_roman(r):
    total, prev = 0, 0
    for ch in reversed(r):
        n = BREWER_ROMAN[ch]
        total += -n if n < prev else n
        prev = max(prev, n)
    return total


def _brewer_fold(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return s.replace("æ", "ae").replace("œ", "oe")


def _brewer_sortkey(head, abbr):
    if abbr:
        return _brewer_fold(head)[0] + " "
    h = BREWER_DOCTOR.sub("Doctor ", BREWER_SAINT.sub("Saint ", head))
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"[—–\-]", " ", _brewer_fold(h)))[:3]


def brewer_slug(head):
    s = re.sub(r"[^a-z0-9]+", "-", _brewer_fold(head)).strip("-")
    return s or "x"


def _brewer_candidate(t, sec):
    """(is it a headword-shaped line, is it a dotted abbreviation)."""
    if not sec or len(t) > 70 or not t[:1].isupper():
        return False, False
    abbr = bool(BREWER_ABBR.fullmatch(t)) and "." in t
    if t.endswith((".", ":", ";", ",", "”", '"', "!", "?")) and not abbr:
        return False, abbr
    body = re.sub(r"\b(St|Dr|Mr|Mrs|Mt|Gen|No|Sir|Ste|Messrs)\.", "", t)
    if not abbr and BREWER_SENT.search(body):
        return False, abbr
    key = re.sub(r"[^a-z0-9]", "", _brewer_fold(t))
    return bool(key) and key[0] == sec.lower(), abbr


def _brewer_longest_run(keys):
    """Indices of the longest non-decreasing subsequence of keys."""
    import bisect
    tails, tidx, prev = [], [], [None] * len(keys)
    for j, k in enumerate(keys):
        pos = bisect.bisect_right(tails, k)
        if pos == len(tails):
            tails.append(k); tidx.append(j)
        else:
            tails[pos] = k; tidx[pos] = j
        prev[j] = tidx[pos - 1] if pos else None
    keep, j = set(), (tidx[-1] if tidx else None)
    while j is not None:
        keep.add(j); j = prev[j]
    return keep


def brewer_scripture(text):
    """Brewer's own citations -> links. Only canonical KJV books; the rest
    (Ecclesiasticus, Esdras, Horace's Odes, Shakespeare) are not scripture
    or not in the KJV build, and are left alone, not guessed."""
    out, seen, unknown = [], set(), 0
    for m in BREWER_SCRIP.finditer(text):
        num, book, ch, v, v2 = m.groups()
        osis = BREWER_BOOKS.get(book.lower())
        if not osis:
            continue
        if osis in BREWER_NUMBERED or (osis == "John" and num):
            if not num:
                unknown += 1             # "Kings vi. 2" -- which Kings?
                continue
            osis = {"I": "1", "II": "2", "III": "3"}.get(num, num) + osis
        c = _brewer_roman(ch)
        if not 1 <= c <= BREWER_CHAPTERS.get(osis, 0) or int(v) < 1:
            unknown += 1
            continue
        key = f"{osis}.{c}.{int(v)}"
        if key in seen:
            continue
        seen.add(key)
        link = {"kind": "scripture", "osis": key, "ref": m.group(0).strip(),
                "target": f"kjv:{key}", "versification": "kjv", "resolved": True}
        if v2 and int(v2) > int(v):
            link["end"] = f"{osis}.{c}.{int(v2)}"
        out.append(link)
    return out, unknown


_BREWER_JOIN = {"of", "and", "the", "in", "on", "de", "du", "la", "le", "a", "an", "to"}
_BREWER_WORD = r"[A-ZÀ-ÞÆŒ][\w'’—-]*$"


def _brewer_run_in(line):
    """The headword run into the first line of its definition (`Nickel Silver A
    mixed metal`), or None. This transcription gives no boundary, so: the first
    word, then each next capitalised word (or `of`, `and` ... before one) for as
    long as the word AFTER it also opens with a capital or `(` -- the
    definition's first word is the last capital before a lower-case one -- but
    never past `A`, `An` or `The`, which open a definition (`Bodle A Scotch coin`)."""
    w = line.split(" ")
    if len(w) < 2 or not re.match(_BREWER_WORD, w[0]) or not re.match(r"[A-Z(“]", w[1]):
        return None
    n = 1
    while n + 1 < len(w):
        a, b = w[n], w[n + 1]
        if a in _BREWER_JOIN and n + 2 < len(w) and re.match(r"[A-Z]", b) \
                and re.match(r"[A-Z(“]", w[n + 2]):
            n += 2; continue
        if a in ("A", "An", "The"):
            break
        if re.match(_BREWER_WORD, a) and re.match(r"[A-Z(“]", b):
            n += 1; continue
        break
    return " ".join(w[:n])


def convert_brewer(path, slug="brewer"):
    """Brewer's Dictionary of Phrase and Fable (1894). One unit per headword."""
    data = json.load(open(path, encoding="utf-8"))
    toc = sorted(data["toc"], key=lambda x: x[1])
    paras = data["paras"]

    def section(pg):
        s = None
        for letter, p0 in toc:
            if pg >= p0:
                s = letter
        return s

    by_sec = {}
    for i, p in enumerate(paras):
        if len(p["lines"]) != 1:
            continue
        t = p["lines"][0].strip()
        sec = section(p["p"])
        ok, abbr = _brewer_candidate(t, sec)
        if ok:
            by_sec.setdefault(sec, []).append((i, _brewer_sortkey(t, abbr)))
    heads, offrun = set(), 0
    for sec, cs in by_sec.items():
        keep = _brewer_longest_run([k for _, k in cs])
        heads |= {cs[j][0] for j in keep}
        offrun += len(cs) - len(keep)

    # Headwords run into their own first sentence ("Agnus-castus A shrub of the
    # Vitex tribe..."): a paragraph between two headwords whose opening words,
    # cut by _brewer_run_in, fall alphabetically between them opens an entry of
    # its own. a + 1 is a's own definition, so the search starts at a + 2.
    # One that shares its name with a headword found the first way is left
    # where it was: it would come first in page order and push that entry's id
    # to ~2, and ids do not move (rule 3).
    run_in, hl, run_in_same = {}, sorted(heads), 0
    head_slugs = {brewer_slug(paras[i]["lines"][0]) for i in heads}
    for a, b in zip(hl, hl[1:] + [len(paras)]):
        ka = brewer_slug(paras[a]["lines"][0])
        kb = brewer_slug(paras[b]["lines"][0]) if b < len(paras) else "zzz"
        sec = section(paras[a]["p"])
        for i in range(a + 2, b):
            h = _brewer_run_in(paras[i]["lines"][0].strip())
            if not h:
                continue
            kh = brewer_slug(h)
            if (sec and kh[:1] == sec.lower() and ka < kh <= kb
                    and kh.split("-")[0] != ka.split("-")[0]):
                if kh in head_slugs:
                    run_in_same += 1
                    continue
                run_in[i] = h
                ka = kh

    units, cur, joined, dashes = [], None, 0, 0
    front = []                          # anything before the first headword
    for i, p in enumerate(paras):
        text = " ".join(l.strip() for l in p["lines"]).strip()
        if not text:
            continue
        if i in run_in:
            rest = text[len(run_in[i]):].strip()
            dashes += rest.count("——")
            cur = {"head": run_in[i], "page": p["p"], "pages": [p["p"]], "run_in": True,
                   "paras": [re.sub(r"\s+", " ", rest.replace("——", "–"))] if rest else []}
            units.append(cur)
            continue
        # Per-book rule (rule 2, never a hand edit): this transcription prints
        # an en-dash range as a doubled em dash ("1440——1493").
        dashes += text.count("——")
        text = re.sub(r"\s+", " ", text.replace("——", "–"))
        if i in heads:
            cur = {"head": p["lines"][0].strip(), "page": p["p"], "pages": [p["p"]], "paras": []}
            units.append(cur)
            continue
        if cur is None:
            front.append(text)
            continue
        if p["p"] not in cur["pages"]:
            cur["pages"].append(p["p"])
        # A page break looks like a paragraph break. If the paragraph before
        # it did not finish a sentence, this is that paragraph, continued.
        if p.get("top") and cur["paras"] and not cur["paras"][-1].endswith(
                (".", "!", "?", "”", '"', ":", ")")):
            cur["paras"][-1] += " " + text
            joined += 1
        else:
            cur["paras"].append(text)

    # A "headword" with no body is a list line the rule promoted (e.g. a run of
    # sword names under Sword): give it back to the entry before it, as text.
    kept = []
    for u in units:
        if not u["paras"] and kept:
            kept[-1]["paras"].append(u["head"])
            offrun += 1
        else:
            kept.append(u)
    units = kept
    slugs = {brewer_slug(u["head"]) for u in units}

    def see_target(t):
        t = re.sub(r"^under\s+", "", t.strip().rstrip(".").strip())
        for s in (brewer_slug(t), brewer_slug(t)[:-1] if t.endswith("s") else None):
            if s and s in slugs:
                return s
        return None
    out, see_ok, see_miss, scrip, kings = [], 0, 0, 0, 0
    for u in units:
        text = "\n\n".join(u["paras"])
        links = []
        for m in BREWER_SEE.finditer(text):
            for tgt in re.split(r";|,| and ", m.group(1)):
                s = see_target(tgt)
                if s:
                    if not any(l.get("target") == f"{slug}:{s}" for l in links):
                        links.append({"kind": "see", "target": f"{slug}:{s}"})
                    see_ok += 1
                else:
                    see_miss += 1
        sl, unk = brewer_scripture(text)
        links += sl; scrip += len(sl); kings += unk
        out.append({"id": f"{slug}:{brewer_slug(u['head'])}",
                    "ref": f"Brewer, s.v. {u['head']}",
                    "text": text, "links": links,
                    "lex": dict({"headword": u["head"], "page": u["page"], "pages": u["pages"]},
                                **({"run_in": True} if u.get("run_in") else {}))})
    return {"slug": slug,
            "title": "Dictionary of Phrase and Fable",
            "author": "E. Cobham Brewer (New and Enlarged Edition, 1894)",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "lexicon-pdf-text",
                       "sha256": data["source_sha256"],
                       "pdf_pages": data["pages"]},
            "scheme": {"citation": "headword (Brewer, s.v.)", "resolution": "entry",
                       "honesty": "entries segmented by rule from an exact (not OCR) text; "
                                  "a headword the rule misses stays inside the entry before it",
                       "note": f"{len(out):,} entries. Text is the born-digital PDF typeset "
                               "(2003, htmldoc) of the 1894 edition, not proofread against a "
                               "scan; check copy archive.org dictionaryofphra01brew (1895). "
                               f"{offrun} headword-shaped lines fell off the alphabetical run "
                               "or had no body, and were kept as text of the preceding entry. "
                               f"{len(run_in):,} headwords run into their own first sentence "
                               "were split out by rule (lex.run_in); where the name ends is "
                               f"the rule's guess. {run_in_same} more share a name with an "
                               "entry found the first way and stay inside the entry before "
                               "them, so that no existing id moves. "
                               "Italics are not "
                               "carried. Compound hyphens print as em dashes in this "
                               "transcription (first—rate) and are left as printed; "
                               f"{dashes} doubled em dashes (ranges) set as en dashes. "
                               f"{joined} paragraphs rejoined across page breaks. "
                               f"'See' cross-references: {see_ok:,} resolved to an entry, "
                               f"{see_miss:,} name no headword this build found -- mostly 'above', "
                               "'below', 'Notes and Queries', years, page refs -- and are not linked. "
                               f"{scrip:,} scripture citations parsed to kjv: verse ids "
                               "(chapter checked against KJV chapter counts; verse not checked); "
                               f"{kings} left out: no book number where one is needed (\"Kings\"), "
                               "or a chapter past the book's last (typos, Apocrypha). "
                               "Unit ids are headword slugs; repeated headwords take ~2, ~3 "
                               "in page order. Front matter before the first headword: "
                               f"{len(front)} paragraphs, not units."},
            "units": out}

# ------------------------------------------------- Thayer, split into entries
#
# A SECOND book over the same OCR, not a change to the first. `thayer` stays
# the page book, byte for byte: its ids (thayer:p.300) are citations and rule 3
# says existing id schemes don't move without a vault ruling. `thayer-entries`
# is a new door onto the same pages, one unit per inferred entry, and every
# entry links back to the page(s) it sits on so it can always be checked
# against the scan.

# Greek -> Latin for ids only (never for display). Rough breathing becomes h.
_GR2LAT = dict(zip("αβγδεζηθικλμνξοπρστυφχψως",
                   ["a", "b", "g", "d", "e", "z", "e", "th", "i", "k", "l", "m", "n",
                    "x", "o", "p", "r", "s", "t", "u", "ph", "ch", "ps", "o", "s"]))


def thayer_key(word):
    """The alphabetising key: accents, breathings, case, final sigma and stray
    apostrophes/hyphens all ignored. OCR errs most in diacritics (see the page
    book's honesty field), so ordering on bare letters is what survives it."""
    d = unicodedata.normalize("NFD", word)
    d = "".join(c for c in d if not unicodedata.combining(c)).lower()
    d = d.replace("ς", "σ").replace("ϲ", "σ")
    return re.sub(r"[^α-ω]", "", d)


def thayer_form(word):
    """The headword WITH its accents (case and final sigma still ignored):
    what tells εἰμί 'I am' from εἶμι 'I go', which thayer_key merges."""
    d = unicodedata.normalize("NFC", word).lower()
    return d.replace("ς", "σ").replace("ϲ", "σ")


def thayer_translit(word):
    d = unicodedata.normalize("NFD", word)
    rough = "̔" in d[:4]
    out = "".join(_GR2LAT.get(c, "") for c in thayer_key(word))
    if rough and out.startswith("r"):
        return "rh" + out[1:]              # ῥῆμα -> rhema, not hrema
    return ("h" + out) if rough else out


def _lis_weighted(keys, weights, forms=None, homograph=None):
    """Max-weight STRICTLY increasing subsequence, in reading order. Fenwick
    tree over key ranks: O(n log n), n ~ 8k. Returns the chosen indices.
    Ties on total weight go to the EARLIER predecessor, so a rerun on the same
    input picks the same chain -- the build must be deterministic.

    One exception to "strictly": two candidates may share a key when both are
    flagged `homograph` and their accented `forms` differ -- εἰμί then εἶμι,
    two real entries that only an accent tells apart. A repeated mention of
    the SAME form never qualifies, which is what keeps a headword cited again
    mid-entry from opening a second entry."""
    ranks = {k: i + 1 for i, k in enumerate(sorted(set(keys)))}
    size = len(ranks)
    tree = [(0, -1)] * (size + 1)          # (best weight, index) per prefix

    def query(r):                          # best over ranks 1..r
        best = (0, -1)
        while r > 0:
            if tree[r][0] > best[0]:
                best = tree[r]
            r -= r & -r
        return best

    def update(r, val):
        while r <= size:
            if val[0] > tree[r][0]:
                tree[r] = val
            r += r & -r

    dp, prev = [0] * len(keys), [-1] * len(keys)
    same = {}                              # key -> {form: (best dp, index)}, homographs only
    for i, k in enumerate(keys):
        r = ranks[k]
        w, j = query(r - 1)                # strictly smaller keys only
        if homograph and homograph[i]:
            for f, (hw, hj) in sorted(same.get(k, {}).items()):
                if f != forms[i] and hw > w:
                    w, j = hw, hj
        dp[i], prev[i] = w + weights[i], j
        update(r, (dp[i], i))
        if homograph and homograph[i]:
            bucket = same.setdefault(k, {})
            if dp[i] > bucket.get(forms[i], (0, -1))[0]:
                bucket[forms[i]] = (dp[i], i)
    if not keys:
        return []
    end = max(range(len(keys)), key=lambda i: (dp[i], -i))
    chain = []
    while end != -1:
        chain.append(end)
        end = prev[end]
    return chain[::-1]


def strongs_greek_lemmas(path):
    """Strong's Greek headwords -> {thayer_key: [(G-number, thayer_form), ...]}. Strong's
    covers the same New Testament vocabulary Thayer's does, so a candidate
    headword that IS a Strong's lemma is far likelier to open an entry than a
    Greek word that merely starts a line."""
    out = {}
    for e in ET.parse(path).getroot().find("entries").findall("entry"):
        g = e.find("greek")
        if g is None or not g.get("unicode"):
            continue
        out.setdefault(thayer_key(g.get("unicode")), []).append(
            (strongs_id(e.get("strongs"), "greek"), thayer_form(g.get("unicode"))))
    return out


# OCR misreads of a headword, READ back to a Strong's lemma. Two kinds, both
# accepted only when exactly ONE lemma fits, so a misread is never guessed:
#   * a Greek headword one letter off a lemma (Τεθσημανῆ for Γεθσημανῆ,
#     προτέρχομαι for προέρχομαι), at least 5 letters long;
#   * a headword OCR'd in Latin lookalikes (épeOltw for ἐρεθίζω, Grtw for
#     ἅπτω), only at a paragraph start, within one letter of a lemma when
#     each Latin letter may stand for the Greek letters listed for it here.
_THAYER_LOOK = {
    "a": "α", "d": "αδ", "G": "αγ", "A": "λαδ", "v": "νυ", "p": "ρ", "x": "χξ",
    "B": "β", "S": "δσ", "s": "σ", "t": "τιζ", "w": "ω", "y": "γυν", "e": "ε",
    "é": "ε", "è": "ε", "ê": "ε", "o": "ο", "ó": "ο", "ò": "ο", "u": "υ",
    "n": "ηπ", "k": "κ", "K": "κ", "r": "πρτ", "l": "ιλ", "i": "ι", "í": "ι",
    "I": "ι", "L": "λ", "O": "θο", "T": "γτ", "E": "ε", "h": "η", "z": "ζ",
    "f": "φ", "c": "σ", "P": "ρπ", "X": "χ", "Z": "ζ", "H": "η", "N": "ν",
    "M": "μ", "m": "μ", "b": "βδ", "g": "γ", "j": "ι", "q": "θ", "Y": "υ",
    "V": "υν", "D": "δ", "R": "ρ", "F": "φ", "C": "σ", "W": "ω", "U": "υ",
    "Q": "θ", "á": "α", "à": "α", "ä": "α", "ú": "υ", "ü": "υ", "ö": "ο",
    "ï": "ι", "ë": "ε"}
RE_THAYER_LATIN = re.compile(rf"^[\"“”'‘«»„*\[(]?([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ{GRK}’'\-]{{2,}})"
                             rf"\s*(?:[,.;;·:]|(?=[\[(]))")


def _thayer_slots(tok):
    """A token -> for each letter, the set of Greek letters it can be."""
    out = []
    for ch in tok:
        if ch in "-'’":
            continue
        g = thayer_key(ch)
        if g:
            out.append(g)
        elif ch in _THAYER_LOOK:
            out.append(_THAYER_LOOK[ch])
        else:
            return None
    return out


def _thayer_within1(slots, key):
    """True if `key` is one substitution, insertion or deletion away from
    some reading of `slots` (or matches one exactly)."""
    n, m = len(slots), len(key)
    if abs(n - m) > 1:
        return False
    i = 0
    while i < min(n, m) and key[i] in slots[i]:
        i += 1
    if i == n == m:
        return True

    def rest(a, b):
        return n - a == m - b and all(key[b + j] in slots[a + j] for j in range(n - a))
    return rest(i + 1, i + 1) or rest(i + 1, i) or rest(i, i + 1)


def thayer_read(tok, lemmas, by_len, spelled=frozenset()):
    """The one Strong's key an OCR'd headword can be read as, else None. A
    lemma in `spelled` -- one the OCR already prints correctly at a paragraph
    start -- is never a reading: then the near-miss is a different word
    (ἄγαμος beside ἀγαθός), not a misprint of that one."""
    slots = _thayer_slots(tok)
    if not slots:
        return None
    exact_greek = all(len(s) == 1 for s in slots)
    if len(slots) < (5 if exact_greek else 4):
        return None
    hits = [k for L in (len(slots) - 1, len(slots), len(slots) + 1)
            for k in by_len.get(L, ()) if _thayer_within1(slots, k)]
    same = [k for k in hits if len(k) == len(slots) and all(c in s for c, s in zip(k, slots))]
    hits = same or hits
    return hits[0] if len(hits) == 1 and hits[0] not in spelled else None


def _thayer_second_heads(parsed1, second, body, lemmas):
    """Where the SECOND OCR shows a headword the first one lost.

    For each body page, every paragraph-initial line of the second reading
    whose headword IS a Strong's lemma (accents ignored) is aligned to the
    first reading's line on the same page whose text AFTER the headword
    matches it best. A match must be close (ratio >= 0.6) and clear (no other
    line of that page within 0.1 of it), or it is not used. Returns
    {(page, line_no_in_page): (second_head, key)}. Only the boundary comes
    from the second OCR; every word of the entry text stays the first's."""
    import difflib
    out = {}
    for p in body:
        if p not in second:
            continue
        rows1 = [l.strip() for l in parsed1[p][1]]
        tails1 = [(i, RE_THAYER_HEAD.sub("", r, count=1) if RE_THAYER_HEAD.match(r)
                   else r.split(" ", 1)[-1]) for i, r in enumerate(rows1) if r]
        prev_blank = True
        for l in _thayer_page(second[p])[1]:
            s2 = l.strip()
            if not s2:
                prev_blank = True
                continue
            m = RE_THAYER_HEAD.match(s2) if prev_blank else None
            prev_blank = False
            if not m or thayer_key(m.group(1)) not in lemmas:
                continue
            tail = s2[m.end():][:60]
            if len(tail) < 12:
                continue
            scored = sorted(((difflib.SequenceMatcher(None, tail, t[:60]).ratio(), i)
                             for i, t in tails1), reverse=True)
            if not scored or scored[0][0] < 0.6:
                continue
            if len(scored) > 1 and scored[1][0] > scored[0][0] - 0.1:
                continue
            out[(p, scored[0][1])] = (m.group(1), thayer_key(m.group(1)))
    return out


def convert_thayer_entries(path, slug="thayer-entries", strongs_path=None,
                           page_slug="thayer", second_path=None):
    """Thayer's (1889) one unit per ENTRY, inferred from the page OCR.

    The page book's docstring explains why neither line rule alone finds the
    entries: requiring a blank line before a Greek headword finds 4,532 (OCR
    drops blank lines), dropping the requirement finds 7,983 (it promotes Greek
    words that merely start a line). This converter adds the one fact both
    rules ignore: A LEXICON IS IN ALPHABETICAL ORDER.

      1. Body pages only: the run from the first page whose running head has
         Greek in it to the last. Preface, abbreviations and the English-index
         appendix are outside that run and contribute no entries.
      2. Candidates: every line that opens with a Greek word and a comma or
         full stop -- the LOOSE rule, so an entry whose blank line OCR lost is
         still a candidate.
      3. Weight each: 1, +1 if paragraph-initial (the strict rule), +1 if the
         word is a Strong's Greek lemma (accents ignored).
      4. Keep the max-weight strictly-increasing chain under thayer_key.
         Mid-entry Greek is mostly out of order with its neighbours, so the
         chain drops it; a real headword that OCR garbled at its first letter
         falls out too, and its text joins the entry before it (counted).
      5. A chain member must ALSO be paragraph-initial or a Strong's lemma.
         A bare line-initial Greek word that merely happens to sort in order
         is not evidence of an entry.
      6. Two exceptions. A ONE-LETTER headword (ὁ the article, ἤ, ὦ) is a
         candidate only with a paragraph break AND a Strong's match, since a
         lone letter is usually a numeral. And two headwords that differ ONLY
         by accent (εἰμί / εἶμι) may share a key on the chain when both open
         a paragraph and match a Strong's lemma accent for accent.

    The result is a heuristic and says so: the count is reported against the
    ~5,600 entries Thayer's really has, every unit links back to the exact
    page(s) it was cut from, and the page book is untouched.
    """
    pages = json.load(open(path, encoding="utf-8"))
    order = sorted(pages, key=int)
    parsed = {p: _thayer_page(pages[p]) for p in order}
    greek_head = [p for p in order if parsed[p][0] and RE_GREEK.search(parsed[p][0][0])]
    body = order[order.index(greek_head[0]):order.index(greek_head[-1]) + 1] if greek_head else []
    # The lexicon ends where the APPENDIX begins (vocabulary classes, forms
    # of verbs, additions): those pages have Greek running heads too, and
    # without this stop the last entry swallowed all of them.
    for i, p in enumerate(body):
        if parsed[p][0] and "APPENDIX" in parsed[p][0][0].upper():
            body = body[:i]
            break

    lemmas = strongs_greek_lemmas(strongs_path) if strongs_path else {}
    display = {}                           # G-number -> Strong's own spelling
    if strongs_path:
        for e in ET.parse(strongs_path).getroot().find("entries").findall("entry"):
            g = e.find("greek")
            if g is not None and g.get("unicode"):
                display[strongs_id(e.get("strongs"), "greek")] = g.get("unicode")
    by_len = {}
    for k in lemmas:
        by_len.setdefault(len(k), []).append(k)

    spelled = set()                        # lemmas the OCR spells right, paragraph-initial
    for p in body:
        prev_blank = True
        for l in parsed[p][1]:
            s = l.strip()
            m = RE_THAYER_HEAD.match(s) if s and prev_blank else None
            if m and thayer_key(m.group(1)) in lemmas:
                spelled.add(thayer_key(m.group(1)))
            prev_blank = not s

    second = json.load(open(second_path, encoding="utf-8")) if second_path else {}
    second_heads = _thayer_second_heads(parsed, second, body, lemmas) if second else {}

    lines, cands = [], []                  # lines: (page, text); cands index into lines
    for p in body:
        prev_blank = True                  # a page/column top counts as a break
        for li, l in enumerate(parsed[p][1]):
            s = l.strip()
            if not s:
                prev_blank = True
                continue
            m = RE_THAYER_HEAD.match(s)       # anywhere, not only after a blank line
            k = thayer_key(m.group(1)) if m else ""
            read = ""
            if k and k not in lemmas and lemmas:
                read = thayer_read(m.group(1), lemmas, by_len, spelled) or ""
            elif not k and prev_blank and lemmas:
                ml = RE_THAYER_LATIN.match(s)
                if ml:
                    read = thayer_read(ml.group(1), lemmas, by_len, spelled) or ""
                    if read:
                        m = ml
            by = "first-ocr" if read else ""
            # The second OCR fills ONLY where the first found no Strong's
            # headword on this line at all.
            if (not k or k not in lemmas) and not read and (p, li) in second_heads:
                h2, k2 = second_heads[(p, li)]
                read, by = k2, "second-ocr"
                m = m or re.match(r"^(\S+?)[,.;;·:]?(?:\s|$)", s)
            if read:
                k = read
            # One-letter headwords are real (ὁ the article, ἤ, ὦ) but a lone
            # Greek letter starting a line is usually a numeral or a siglum,
            # so one letter needs BOTH a paragraph break and a Strong's lemma.
            if k and (len(k) > 1 or (prev_blank and k in lemmas)):
                hw = m.group(1)
                f = thayer_form(hw)
                exact = any(f == lf for _, lf in lemmas.get(k, ()))
                cands.append({"line": len(lines), "page": p, "head": hw, "key": k,
                              "form": f, "para": prev_blank, "strongs": k in lemmas,
                              "homograph": prev_blank and exact, "read": bool(read),
                              "read_by": by})
            lines.append((p, s))
            prev_blank = False

    weights = [1 + c["para"] + c["strongs"] for c in cands]
    chain = _lis_weighted([c["key"] for c in cands], weights,
                          [c["form"] for c in cands], [c["homograph"] for c in cands])
    heads = [cands[i] for i in chain if cands[i]["para"] or cands[i]["strongs"]]
    stats = {"candidates": len(cands),
             "off_order": len(cands) - len(chain),
             "weak": len(chain) - len(heads),
             "paragraph_initial_candidates": sum(c["para"] for c in cands),
             "ocr_read_entries": sum(h["read_by"] == "first-ocr" for h in heads),
             "second_ocr_entries": sum(h["read_by"] == "second-ocr" for h in heads)}

    units, used_ids, strongs_linked, ambiguous = [], set(), 0, 0
    for n, h in enumerate(heads):
        stop = heads[n + 1]["line"] if n + 1 < len(heads) else len(lines)
        span = lines[h["line"]:stop]
        spanned = []
        for p, _ in span:
            if p not in spanned:
                spanned.append(p)
        pno = int(h["page"])
        # A misread headword is read back to its Strong's lemma; the id is
        # built from that reading, the OCR'd form stays in ref and lex.
        pairs = lemmas.get(h["key"], [])
        shown = display.get(pairs[0][0], h["head"]) if h["read"] and pairs else h["head"]
        base = f"{slug}:p.{pno}.{thayer_translit(shown) or 'x'}"
        unit_id, i = base, 2
        while unit_id in used_ids:
            unit_id, i = f"{base}-{i}", i + 1
        used_ids.add(unit_id)
        links = [{"kind": "page", "target": f"{page_slug}:p.{int(p)}"} for p in spanned]
        # Accents decide first (εἰμί G1510, not εἶμι); only when the OCR'd
        # accents match nothing do they get ignored.
        exact = [g for g, f in pairs if f == h["form"]]
        gs = exact or [g for g, _ in pairs]
        if len(gs) == 1:
            links.append({"kind": "strongs", "target": f"strongs-greek:{gs[0]}",
                          "match": "headword, OCR misread read back" if h["read"]
                                   else "headword, accents matched" if exact
                                   else "headword, accents ignored"})
            strongs_linked += 1
        elif gs:
            ambiguous += 1
        units.append({"id": unit_id,
                      "ref": f"Thayer p. {pno}, s.v. {h['head']}",
                      "text": clean(" ".join(t for _, t in span)),
                      "links": links,
                      "lex": {"headword": h["head"],
                              **({"headword_read": shown} if h["read"] else {}),
                              "pages": [int(p) for p in spanned],
                              "evidence": [w for w, on in (("paragraph-initial", h["para"]),
                                                           ("strongs-lemma", h["strongs"]),
                                                           ("ocr-read", h["read_by"] == "first-ocr"),
                                                           ("second-ocr", h["read_by"] == "second-ocr"),
                                                           ("alphabetical-order", True)) if on],
                              **({"strongs_candidates": gs} if len(gs) > 1 else {}),
                              "greek_chars": len(RE_GREEK.findall(" ".join(t for _, t in span)))}})
    target = 5600
    src = {"path": os.path.relpath(path, CORPUS), "format": "lexicon-ocr", "sha256": sha256(path)}
    if strongs_path:
        src["strongs_sha256"] = sha256(strongs_path)
    if second_path:
        src["second_ocr_sha256"] = sha256(second_path)
    return {"slug": slug,
            "title": "A Greek-English Lexicon of the New Testament (Thayer), by entry",
            "author": "C. L. W. Grimm & C. G. Wilke, tr./rev./enl. Joseph Henry Thayer (1889)",
            "source": src,
            "scheme": {"citation": "page of the 1889 edition + headword (s.v.)",
                       "resolution": "entry",
                       "honesty": "entries INFERRED from OCR; not proofread; "
                                  "ids provisional until segmentation is ruled on",
                       "segmentation": stats,
                       "note": f"{len(units):,} entries inferred from the page OCR of "
                               f"{len(body)} body pages, against the ~{target:,} Thayer's "
                               f"really has. Rule: line-initial Greek headword, kept only "
                               f"on the max-weight alphabetical chain and only if "
                               f"paragraph-initial or a Strong's lemma (see "
                               f"convert_thayer_entries). {stats['off_order']:,} candidates "
                               f"dropped as out of alphabetical order, {stats['weak']:,} "
                               f"in order but with no other evidence. A real entry the "
                               f"rule missed is not lost: its text is inside the entry "
                               f"before it. Every unit links to the page(s) of the page "
                               f"book `{page_slug}` it was cut from, which is the "
                               f"checkable citation. {stats['ocr_read_entries']:,} entries "
                               f"open on a headword OCR misread (one letter off, or in Latin "
                               f"lookalikes) and read back to the one Strong's lemma it can "
                               f"be: lex.headword keeps the OCR, lex.headword_read the "
                               f"reading. "
                               + (f"{stats['second_ocr_entries']:,} more open where a SECOND "
                                  f"OCR (pipeline/ocr_thayer2.py, the original JP2 scans) "
                                  f"prints a Strong's headword the first OCR lost; only the "
                                  f"boundary is taken from it, never a word of the text. "
                                  if second else "")
                               + f"The appendix pages after the last entry are not "
                               f"part of any entry. "
                               + (f"{strongs_linked:,} entries linked to strongs-greek by "
                                  f"headword (accents ignored); {ambiguous:,} matched more "
                                  f"than one Strong's lemma and are left unlinked with the "
                                  f"candidates under lex.strongs_candidates."
                                  if strongs_path else
                                  "Built WITHOUT Strong's Greek (not fetched): the lemma "
                                  "evidence and strongs links are absent from this build.")},
            "units": units}

RE_STEP_ROW = re.compile(r"^[GH]\d{4}\t")


RE_STEP_KEY = re.compile(r"^([GH]\d+[A-Za-z]*)")


def _step_one_target(key, slug):
    """One key -> one unit id. A Hebrew key points out of this book: STEPBible's
    Greek files cross-reference Hebrew for transliterated names (ἀββά -> H0002,
    σαβαώθ -> H6635)."""
    if key[:1] == "H":
        return f"strongs-hebrew:{strongs_id(re.sub(r'[A-Za-z]+$', '', key[1:]), 'hebrew')}"
    return f"{slug}:{key}"


def _step_targets(raw, slug):
    """A target cell is a key, optionally followed by a compound in parentheses:
    'G0473 (G0473+G3739)' means this word is built from those two. Reading the
    whole cell as one key manufactures dangling links (104 of them, measured
    2026-09-06) and loses the compound's parts, which are the interesting bit.
    Returns (primary, [parts])."""
    raw = (raw or "").strip()
    if not raw:
        return None, []
    m = RE_STEP_KEY.match(raw)
    if not m:
        return None, []
    primary = _step_one_target(m.group(1), slug)
    parts = []
    inner = re.search(r"\(([^)]*)\)", raw)
    if inner:
        for piece in re.split(r"[+,]", inner.group(1)):
            pm = RE_STEP_KEY.match(piece.strip())
            if pm:
                parts.append(_step_one_target(pm.group(1), slug))
    return primary, parts


def _step_body(html):
    """LSJ's hover citations live in title= attributes and carry REAL GREEK --
    973,610 characters of quoted ancient authors in the full LSJ, 44% of all
    the Greek in the file. Stripping tags first throws every one of them away,
    silently. Pull them inline before clean() runs."""
    html = re.sub(r'<a\b[^>]*\btitle="([^"]*)"[^>]*>(.*?)</a>', r" \2 [\1] ", html, flags=re.S)
    html = re.sub(r'<[^>]*\btitle="([^"]*)"[^>]*>', r" [\1] ", html)
    return clean(html)


def convert_stepbible_greek(paths, slug, title, author, scheme_note):
    """STEPBible's Greek lexicons (TBESG brief / TFLSJ full LSJ), 8-column TSV.

    KEYED ON THE EXTENDED STRONG'S NUMBER, WHICH IS NOT COLUMN 0.

    The obvious readings of this file are both wrong and both lose text, so
    they are worth naming (measured 2026-09-06):

      * Column 2 looks like the key. It is not -- it is the TARGET of a
        cross-reference. Keying on it merges Ἀπολλύων (G0623) into Ἀβαδδών
        (G0003), because Apollyon is "a Name of" Abaddon.
      * Column 0 looks like the key. It is not either -- G0001 carries TWO
        different words, the letter α and the interjection ἆ, told apart only
        by the extended suffix (G0001G vs G0001H). Keying on column 0 drops
        one definition of every such pair.

    The real key is the extended Strong's number that opens column 1. Grouping
    on it yields one unit per row with zero collisions across all three files,
    which is what "Extended Strongs" means and what the file header says.

    Column 1 also carries the relation ("= a Name of", "= the Greek of"), and
    column 2 its target, so those become links[] exactly as the Strong's
    cross-references do.
    """
    units, relations = [], 0
    for path in paths:
        for line in open(path, encoding="utf-8", errors="replace"):
            if not RE_STEP_ROW.match(line):
                continue
            c = line.rstrip("\n").split("\t")
            if len(c) < 8:
                continue
            m = re.match(r"^(\S+)\s*=\s*(.*)$", c[1].strip())
            if not m:
                continue
            key, relation = m.group(1), m.group(2).strip()
            target, parts = _step_targets(c[2], slug)
            links = []
            if relation and target and target != f"{slug}:{key}":
                links.append({"kind": "lexical", "relation": relation, "target": target})
                relations += 1
            for part in parts:
                if part != f"{slug}:{key}":
                    links.append({"kind": "lexical", "relation": "a Combination of",
                                  "target": part})
                    relations += 1
            lemma, translit, pos, gloss, body = c[3], c[4], c[5], c[6], c[7]
            text = " ".join(p for p in (gloss, _step_body(body)) if p)
            units.append({"id": f"{slug}:{key}",
                          "ref": f"{key} {lemma}".strip() + (f" ({translit})" if translit else ""),
                          "text": text, "links": links,
                          "lex": {"lemma": lemma, "translit": translit,
                                  "pos": pos, "gloss": gloss,
                                  "strongs": strongs_id(re.sub(r"[A-Za-z]+$", "", key[1:]), "greek")
                                             if key[:1] == "G" else ""}})
    return {"slug": slug, "title": title, "author": author,
            "source": {"path": ", ".join(os.path.relpath(p, CORPUS) for p in paths),
                       "format": "lexicon-tsv",
                       "sha256": sha256(paths[0])},
            # ---- rights are load-bearing here, not decoration ----
            # CC BY 4.0 permits redistribution outright. STEPBible additionally
            # ASKS that the data not be mirrored, so that corrections flow from
            # one source. Honored, and enforced by where the bytes live: the
            # source TSV and the built JSON are both gitignored, so nothing but
            # this pointer is ever committed or published. A consumer (Armarium)
            # may quote, cite and link; it must not serve the whole text.
            "rights": {"license": "CC BY 4.0",
                       "attribution": "Data created by www.STEPBible.org based on work "
                                      "at Tyndale House Cambridge (CC BY 4.0)",
                       "source_url": "https://github.com/STEPBible/STEPBible-Data",
                       "redistribute_whole": False,
                       "note": "Licence permits redistribution; the maintainers request "
                               "you point people at github.com/STEPBible rather than "
                               "mirror it. Quote and cite freely WITH attribution; do "
                               "not serve or ship the whole lexicon."},
            "scheme": {"citation": "Extended Strong's number (e.g. G0001G)",
                       "resolution": "entry", "honesty": "exact",
                       "note": scheme_note + f" {relations} cross-references "
                               "('a Name of', 'the Greek of', 'a Spelling of', ...) "
                               "resolved into links[], including into strongs-hebrew "
                               "for transliterated Hebrew names."},
            "units": units}

# ---------------------------------------------------------------- reference dictionaries
# Two dictionaries of a different kind from the lexicons above (2026-10-19): they
# explain NAMES, not words. Smith's Biography and Mythology is the classical
# dictionary (who was Abaris, which Apicius wrote the cookbook); Brewer's
# Character Sketches is the literary one (who is Captain Absolute, what is the
# Faultless Painter). Both keyed at ENTRY level, both through the same
# {id, ref, text, links[]} contract, extra fields under `lex`.

TEI = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


def _tei_flat(el, skip=()):
    """Text of a TEI element in reading order, minus any child whose tag is in
    `skip` (the entry's own head, its byline, nested sub-entries). The tail of a
    skipped child is kept: it is the text that follows it, not part of it."""
    out = []
    def walk(node):
        if node.text:
            out.append(node.text)
        for kid in node:
            if kid.tag in skip or (kid.tag == TEI + "div" and kid.get("type") == "subentry"):
                pass
            else:
                walk(kid)
            if kid.tail:
                out.append(kid.tail)
    walk(el)
    return re.sub(r"\s+", " ", "".join(out)).strip()


def _smith_lemma(head):
    """Smith prints the stress on the headword with an apostrophe after the
    stressed vowel (Abanti'ades, A'baris). The ref keeps it as printed; the
    lemma used for lookup drops it."""
    return re.sub(r"\s+", " ", head.replace("'", "").replace("’", "")).strip()


def convert_smith_dgrbm(path, slug="smith-dgrbm"):
    """Smith, A Dictionary of Greek and Roman Biography and Mythology
    (London: John Murray, 1848; the 1873 printing), Perseus TEI.

    THE KEY IS PERSEUS'S xml:id, NOT THE HEADWORD.

    Smith numbers homonyms -- there are 19 men called Apollonius -- and the
    headword alone cannot tell them apart. Perseus gave every entry an xml:id
    (`abaris-bio-1`, `apicius-bio-3`), and Smith's own internal cross-references
    are already encoded as <ref target="..."> pointing at those ids. Keying on
    the xml:id makes every one of those cross-references resolve exactly,
    with no inference. 163 entries have an xml:id but no `n`; the xml:id is
    the one key present on all of them.

    Three kinds of link come out of an entry:
      * `see`: <ref target> to another entry's xml:id. Exact.
      * `see` with `by: "headword"`: Smith's printed [SEE-NAME.] cross-
        reference in small capitals, which Perseus did NOT encode as a ref.
        Resolved by headword only when exactly one entry carries it; when
        several do (homonyms), every candidate is listed and `resolved` is
        False. A labelled hole beats a confident wrong label.
      * `classical`: a <bibl n="Hdt. 8.33"> citation of an ancient author,
        recorded as Perseus normalised it, `resolved: False`. Resolving these
        to Perseus CTS passages is its own piece of work, like BDB's scripture.
    The contributor initials in each entry's byline ([L.S], [P.S]) go under
    lex.contributors; the key to the initials is in the volume's front matter.
    The printed page(s) an entry spans come from <pb n> and go under lex.pages.
    """
    root = ET.parse(path).getroot()
    body = root.find(f".//{TEI}body")
    entries = []          # (div, pages)
    page = None
    def walk(node, cur):
        nonlocal page
        for kid in node:
            if kid.tag == TEI + "pb":
                page = kid.get("n")
                if cur is not None and page not in cur:
                    cur.append(page)
                continue
            is_entry = (kid.tag == TEI + "div" and kid.get(XML_ID)
                        and (kid.get("subtype") == "entry" or kid.get("type") == "subentry"))
            if is_entry:
                pages = [page] if page else []
                entries.append((kid, pages))
                walk(kid, pages)
                if cur is not None:     # a sub-entry's pages are its parent's too
                    for p in pages:
                        if p not in cur:
                            cur.append(p)
            else:
                walk(kid, cur)
    walk(body, None)
    ids = {e.get(XML_ID) for e, _ in entries}
    by_lemma = {}
    heads = {}
    for e, _ in entries:
        h = e.find(TEI + "head")
        head = _tei_flat(h) if h is not None else ""
        heads[e.get(XML_ID)] = head
        by_lemma.setdefault(_smith_lemma(head).lower(), []).append(e.get(XML_ID))
    parent = {c: p for p in body.iter() for c in p}
    units = []
    exact = headword = ambiguous = unresolved = cites = works = 0
    for e, pages in entries:
        xid = e.get(XML_ID)
        head = heads[xid]
        paras = [_tei_flat(p, skip=(TEI + "head", TEI + "byline"))
                 for p in e if p.tag not in (TEI + "head", TEI + "byline", TEI + "pb")
                 and not (p.tag == TEI + "div" and p.get("type") == "subentry")]
        # a <div> that only groups sub-entries keeps its own head as a line
        paras = [p for p in paras if p]
        # the entry reads as printed, headword first: "Abaeus (Ἀβαῖος), a surname of Apollo"
        if paras and head:
            sep = "" if paras[0][:1] in ",." else " "
            paras[0] = head + sep + paras[0]
        links, contributors, seen = [], [], set()
        subs = [s.get(XML_ID) for s in e.iter(TEI + "div")
                if s is not e and s.get("type") == "subentry" and s.get(XML_ID)]
        def mine(node):
            """Elements of this entry, not of a nested sub-entry (that one is its own unit)."""
            for kid in node:
                if kid.tag == TEI + "div" and kid.get("type") == "subentry":
                    continue
                yield kid
                yield from mine(kid)
        for el in mine(e):
            if el.tag == TEI + "ref":
                t = (el.get("target") or "").strip()
                if t.startswith("author."):
                    contributors.append(t[len("author."):])
                elif t in ids and t != xid:
                    if ("see", t) not in seen:
                        seen.add(("see", t))
                        links.append({"kind": "see", "target": f"{slug}:{t}"})
                        exact += 1
                elif re.match(r"(phi|tlg|stoa)-?\d", t):
                    # a work, by its PHI/TLG number (phi-0959.008 = Ovid, Metamorphoses)
                    works += 1
                    links.append({"kind": "work", "work": t, "ref": _tei_flat(el),
                                  "resolved": False})
                elif t:
                    unresolved += 1
                    links.append({"kind": "see", "target_as_encoded": t, "resolved": False})
            elif el.tag == TEI + "hi" and el.get("rend") == "smallcaps":
                # Small capitals are Smith's type for any name in passing; only
                # one in square brackets, [ARISTAEUS] or [See ARISTAEUS, No. 2.],
                # is a cross-reference.
                tail = el.tail or ""
                par = parent.get(el)
                before = ""
                if par is not None:
                    sibs = list(par)
                    k = sibs.index(el)
                    before = (sibs[k - 1].tail or "") if k else (par.text or "")
                if not (tail.lstrip().startswith("]") or before.rstrip().endswith("[")
                        or re.search(r"\[\s*(See|see|comp\.)?\s*$", before)):
                    continue
                name = _tei_flat(el).rstrip(".,; ")
                cands = [c for c in by_lemma.get(_smith_lemma(name).lower(), []) if c != xid]
                if not cands or ("sc", name) in seen:
                    continue
                seen.add(("sc", name))
                num = re.match(r"\s*,?\s*No\.\s*(\d+)", tail)
                if num and len(cands) > 1:
                    pick = [c for c in cands if c.endswith(f"-{num.group(1)}")]
                    if len(pick) == 1:
                        cands = pick
                if len(cands) == 1:
                    links.append({"kind": "see", "by": "headword", "label": name,
                                  "target": f"{slug}:{cands[0]}"})
                    headword += 1
                else:
                    links.append({"kind": "see", "by": "headword", "label": name,
                                  "candidates": [f"{slug}:{c}" for c in cands],
                                  "resolved": False})
                    ambiguous += 1
            elif el.tag == TEI + "bibl" and el.get("n"):
                links.append({"kind": "classical", "cite": el.get("n").strip(),
                              "ref": _tei_flat(el), "resolved": False})
                cites += 1
        units.append({"id": f"{slug}:{xid}",
                      "ref": head + (f" ({e.get('n')})" if e.get("n") else ""),
                      "text": "\n\n".join(paras),
                      "links": links,
                      "lex": {"lemma": _smith_lemma(head),
                              "n": e.get("n") or "",
                              "pages": pages,
                              "contributors": contributors,
                              **({"subentries": [f"{slug}:{s}" for s in subs]} if subs else {}),
                              }})
    # sub-entries point back at their parent
    parent_of = {s: u["id"] for u in units for s in u["lex"].get("subentries", [])}
    for u in units:
        if u["id"] in parent_of:
            u["lex"]["subentry_of"] = parent_of[u["id"]]
    return {"slug": slug,
            "title": "A Dictionary of Greek and Roman Biography and Mythology",
            "author": "ed. William Smith (London: John Murray, 1848; 1873 printing)",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "dictionary-tei",
                       "sha256": sha256(path)},
            "rights": {"license": "text public domain (1848); Perseus markup CC BY-SA 4.0",
                       "attribution": "Text provided under a CC BY-SA license by Perseus "
                                      "Digital Library, http://www.perseus.tufts.edu, with "
                                      "funding from the NEH and Tufts University. Data accessed "
                                      "from https://github.com/PerseusDL/canonical-pdlrefwk/ "
                                      "on 2026-10-19.",
                       "source_url": "https://github.com/PerseusDL/canonical-pdlrefwk",
                       "redistribute_whole": False,
                       "note": "Smith's text is US public domain. Perseus's encoding of it "
                               "is CC BY-SA 4.0, which asks for credit, share-alike and that "
                               "changes be offered back to Perseus. Held like every other "
                               "Perseus text here (redistribute_whole false) until Adam rules "
                               "on CC BY-SA wholes; quote and cite with the credit line."},
            "scheme": {"citation": "Perseus xml:id of the entry (e.g. abaris-bio-1); "
                                   "printed page under lex.pages",
                       "resolution": "entry", "honesty": "exact",
                       "note": f"{len(units):,} entries and sub-entries, as Perseus delimited "
                               f"them. Cross-references: {exact:,} encoded by Perseus and "
                               f"exact; {headword:,} printed [SEE-NAME.] references resolved "
                               f"by a unique headword; {ambiguous:,} left unresolved with "
                               f"their candidates because the headword names several "
                               f"people; {unresolved:,} encoded targets that match no entry, "
                               f"kept as encoded. {cites:,} citations of ancient authors, and "
                               f"{works:,} references to a work by its PHI/TLG number, are "
                               f"recorded as Perseus normalised them and NOT resolved to "
                               f"passages. Accents printed as apostrophes (A'baris) are kept "
                               f"in the ref and dropped from lex.lemma."},
            "units": units}


# Brewer's Character Sketches: four Gutenberg volumes, transcribed by different
# hands, so the headword is marked two different ways. Volume I (PG 11431) keeps
# the printed SMALL CAPITALS as capitals: `ABSOLUTE (_Sir Anthony_), a testy...`.
# Volumes II-IV (PG 58596, 20851, 58988) mark the bold headword `=Faulkland=,`.
# The rule is per volume, measured, not guessed: vol. I has no `=...=` headwords
# and vols. II-IV have capitals only inside lists (Vol. II's jesters).
RE_BREWER_CAPS = re.compile(
    r"^([A-ZÆŒÀ-Þ][A-ZÆŒÀ-Þ'’´`&. -]*?[A-ZÆŒÀ-Þ'’´`.])(?=,| \(|\.|;| _| [a-z]|$)")
RE_BREWER_BOLD = re.compile(r"^=([^=\n]{1,100})=")
BREWER_VOLS = (  # (file, PG id, first headword of the body, headword style)
    ("brewer-character-sketches-1.txt", 11431, "AA'RON, a Moor", "caps"),
    ("brewer-character-sketches-2.txt", 58596, "=Falkland=", "bold"),
    ("brewer-character-sketches-3.txt", 20851, "=Mark Tapley=", "bold"),
    ("brewer-character-sketches-4.txt", 58988, "=Skeggs=", "bold"),
)


def _brewer_key(head):
    """`Abou Ben Adhem` -> `abou-ben-adhem`; accents marked with ' or ´ go."""
    import unicodedata
    head = re.sub(r"['’´`]", "", head)      # before NFKD, which splits ´ into space + accent
    s = unicodedata.normalize("NFKD", head.replace("Æ", "Ae").replace("æ", "ae")
                              .replace("Œ", "Oe").replace("œ", "oe"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"['’´`]", "", s.lower())
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "x"


def _brewer_head(p, style):
    """(headword as printed, qualifier) of a paragraph that opens an entry, else None.
    The qualifier is the parenthesis after the name: ABSOLUTE (_Sir Anthony_)."""
    s = p.lstrip()
    indent = len(p) - len(p.lstrip(" "))
    # Indented means a verse quotation or a list item, never a headword -- except
    # that vol. IV's transcription indents EVERY paragraph by two spaces from
    # =Theresa= to the end, so a bold mark at an indent of two still opens one.
    if indent > (2 if style == "bold" else 0):
        return None
    if style == "bold":
        m = RE_BREWER_BOLD.match(s)
        if not m:
            return None
        head, rest = m.group(1).strip().rstrip(",.;: "), s[m.end():]
    else:
        m = RE_BREWER_CAPS.match(s)
        if not m or len(re.sub(r"[^A-ZÆŒÀ-Þ]", "", m.group(1))) < 2:
            return None
        head, rest = m.group(1).strip().rstrip("."), s[m.end():]
        if re.fullmatch(r"[IVXLC]+|N\.B|B\.C|A\.D|Q\.E\.D", head):
            return None             # a list's roman numeral, or an abbreviation
        if re.fullmatch(r"(?:[A-Z]\.\s?)+[A-Z]?", head):
            return None             # initials opening a signature or a quotation's source
    q = re.match(r"\s*_?\(([^)]*)\)_?", rest)      # (_Sir Anthony_) or _(Sir Anthony)_
    qual = q.group(1).replace("_", "").strip() if q else ""
    return head, qual


def _brewer_case(head):
    """ABOU BEN ADHEM -> Abou Ben Adhem; AB'SALOM -> Ab'salom (not Ab'Salom)."""
    return " ".join(w[:1] + w[1:].lower() for w in head.split(" "))


def _brewer_in_order(keys):
    """Indexes of the longest run of headword candidates whose first two
    letters never go backwards (a longest non-decreasing subsequence).

    WHY: Brewer has list entries -- Dying Sayings, Dwarfs, Errors of Authors,
    the court jesters -- whose items are printed with the same capitals or
    bold as a headword (`ADDISON`, `ANAXAGORAS` ... under DYING SAYINGS).
    Taken at face value each item opens a false entry and the alphabet jumps
    back to A. The dictionary's own alphabetical order is the evidence: the
    real headwords are the longest sequence that keeps the order, and a
    candidate outside it is an item of the list it sits in."""
    import bisect
    tails, tails_i, prev = [], [], [None] * len(keys)
    for i, k in enumerate(keys):
        j = bisect.bisect_right(tails, k)
        if j == len(tails):
            tails.append(k); tails_i.append(i)
        else:
            tails[j] = k; tails_i[j] = i
        prev[i] = tails_i[j - 1] if j else None
    keep, i = set(), (tails_i[-1] if tails_i else None)
    while i is not None:
        keep.add(i); i = prev[i]
    return keep


def _brewer_appendix(text, vol):
    """Volume IV's three appendices, one unit per item: I a bibliography of
    English and American authors (one block per =Author=), II dates of foreign
    poems and novels (one paragraph each), III authors and dates of dramas and
    operas (one line each). Keyed by appendix and the item's own name."""
    out = []
    # each appendix title stands alone on its line; "LIST OF ABBREVIATIONS IN
    # APPENDIX III." (which sits inside Appendix II) must not match
    a1, a2, a3 = (re.search(rf"^\s*APPENDIX {n}\.\s*$", text, re.M).start()
                  for n in ("I", "II", "III"))
    t1, t2, t3 = text[a1:a2], text[a2:a3], text[a3:]
    for blk in re.split(r"\n(?=  =)", t1)[1:]:
        m = re.match(r"\s*=([^=]+)=\s*(\(([^)]*)\))?", blk)
        if m:
            out.append(("app1", m.group(1).strip() + (f" ({m.group(3)})" if m.group(3) else ""),
                        re.sub(r"[ \t]+", " ", blk.strip())))
    t2 = t2[t2.index("8 syl. v."):t2.index("LIST OF ABBREVIATIONS IN APPENDIX III")]
    for p in re.split(r"\n\s*\n", t2)[1:]:
        p = p.strip()
        m = RE_BREWER_BOLD.match(p) or re.match(r"([^,]+),", p)
        if m and p:
            out.append(("app2", m.group(1).strip(), re.sub(r"\s+", " ", p)))
    body = t3.split("----------", 2)[-1]
    item = None
    for line in body.split("\n"):
        if re.match(r"^  [^\s_]", line):          # "  _If any discrepancy..." is the preface
            if item:
                out.append(item)
            name = re.split(r",| \(", line.strip(), maxsplit=1)[0]
            item = ("app3", name, line.strip())
        elif line.strip() and item and line.startswith("   "):
            item = (item[0], item[1], item[2] + " " + line.strip())
        elif not line.strip() and item:
            out.append(item); item = None
    if item:
        out.append(item)
    return out


def _number_repeats(units):
    """Give a repeated id `~2`, `~3` in book order -- what main() would do --
    before links are drawn, so a link can name the right homonym."""
    seen = {}
    for u in units:
        if u["id"] in seen:
            seen[u["id"]] += 1
            u["id"] = f"{u['id']}~{seen[u['id']]}"
        else:
            seen[u["id"]] = 1


def convert_brewer_character_sketches(paths, slug="brewer-character-sketches"):
    """Brewer, Character Sketches of Romance, Fiction and the Drama -- the
    revised American edition of THE READER'S HANDBOOK, ed. Marion Harland
    (New York: Selmar Hess, 1892), four volumes, A-Z plus three appendices.

    Unit = one headword entry. A paragraph opens a new entry only when it
    starts with the volume's headword mark (see BREWER_VOLS); every paragraph
    after it -- quotations, a second sense in italics (`_Captain Absolute_,
    son of sir Anthony`), the source line -- belongs to that entry until the
    next headword. The italic second senses are Brewer's sub-entries; they
    are listed under lex.subheads, not split out, because the transcription
    does not distinguish them from an italic book title that opens a line.

    Ids are the headword as a slug (`brewer-character-sketches:absolute`);
    a second entry with the same headword gets `~2` from main(), in book
    order, so ids are stable for this pinned edition. `See X` cross-
    references are resolved when exactly one entry has headword X.
    """
    units = []
    list_items = tn_marks = 0
    for (path, (fn, pg, start, style)) in zip(paths, BREWER_VOLS):
        raw = open(path, encoding="utf-8").read().replace("\r", "")
        raw = strip_boilerplate(raw)
        # the transcribers' closing note (their list of corrections) is not
        # Brewer's text; it is the last "Transcriber's Note" in the volume
        j = max(raw.rfind("Transcriber’s Note"), raw.rfind("Transcriber's Note"))
        if j > len(raw) * 0.9:
            raw = raw[:j]
        # vol. III marks each printer's error it kept with [TN-12], a pointer
        # into the transcribers' list; the pointer is theirs, not Brewer's
        raw, k = re.subn(r"\[TN-\d+\]", "", raw)
        tn_marks += k
        body = raw[raw.index(start):]
        appendix = []
        if pg == 58988:
            cut = body.index("APPENDICES.")
            appendix = _brewer_appendix(body[cut:], 4)
            body = body[:cut]
        vol = BREWER_VOLS.index((fn, pg, start, style)) + 1
        paras = [p for p in re.split(r"\n\s*\n", body)
                 if p.strip() and not p.strip().startswith("[Illustration")]
        heads = [_brewer_head(p, style) for p in paras]
        cand = [i for i, h in enumerate(heads) if h]
        keep = _brewer_in_order([_brewer_key(heads[i][0])[:2] for i in cand])
        cur = None
        for n, i in enumerate(cand):
            if n not in keep:
                list_items += 1
                heads[i] = ("list", heads[i][0])
        for p, h in zip(paras, heads):
            if h and h[0] == "list":
                if cur is not None:
                    cur["lex"].setdefault("list_items", []).append(
                        _brewer_case(h[1]) if style == "caps" else h[1])
                h = None
            if h:
                head, qual = h
                head_disp = _brewer_case(head) if style == "caps" else head
                # the qualifier is part of the key: Brewer prints AGNES (St.) and
                # AGNES (in The Spectator) as separate entries
                # ...but not a syllable count, AMINE (3 syl.), which is pronunciation
                kq = "" if re.match(r"\d+ syl", qual) else qual
                cur = {"id": f"{slug}:{_brewer_key(head + ' ' + kq)}",
                       "ref": head_disp + (f" ({qual})" if qual else ""),
                       "paras": [re.sub(r"\s+", " ", p.strip())],
                       "lex": {"headword": head, "qualifier": qual, "volume": vol,
                               "subheads": []}}
                units.append(cur)
            elif cur is not None:
                s = p.strip()
                if s.startswith("_") and re.match(r"_[^_]{1,60}_,", s):
                    cur["lex"]["subheads"].append(re.match(r"_([^_]{1,60})_,", s).group(1))
                verse = len(p) - len(p.lstrip(" ")) >= (1 if style == "caps" else 3)
                cur["paras"].append(re.sub(r"[ \t]+", " ", s) if verse
                                    else re.sub(r"\s+", " ", s))
        for kind, name, text in appendix:
            units.append({"id": f"{slug}:{kind}:{_brewer_key(name)}",
                          "ref": f"Appendix {'I' * int(kind[-1])}: {name}",
                          "paras": [text],
                          "lex": {"headword": name, "appendix": kind, "volume": 4,
                                  "subheads": []}})
    _number_repeats(units)
    key = {}
    for u in units:
        if "appendix" not in u["lex"]:
            key.setdefault(_brewer_key(u["lex"]["headword"]), []).append(u["id"])
    resolved = ambiguous = 0
    for u in units:
        u["text"] = "\n\n".join(u.pop("paras"))
        links, seen = [], set()
        for m in re.finditer(r"\(?See ([A-Z][A-Za-zÆŒÀ-ÿ'’´ .-]{1,40}?)[).;,]", u["text"]):
            name = m.group(1).strip().rstrip(".")
            k = _brewer_key(name)
            if k in seen or k == _brewer_key(u["lex"]["headword"]):
                continue
            seen.add(k)
            cands = key.get(k, [])
            if len(cands) == 1:
                links.append({"kind": "see", "label": name, "target": cands[0]}); resolved += 1
            elif cands:
                links.append({"kind": "see", "label": name, "candidates": sorted(set(cands)),
                              "resolved": False}); ambiguous += 1
        u["links"] = links
        if not u["lex"]["subheads"]:
            del u["lex"]["subheads"]
    n_app = sum(1 for u in units if "appendix" in u["lex"])
    return {"slug": slug,
            "title": "Character Sketches of Romance, Fiction and the Drama "
                     "(The Reader's Handbook, revised American edition)",
            "author": "E. Cobham Brewer; ed. Marion Harland (New York: Selmar Hess, 1892)",
            "source": {"path": ", ".join(os.path.relpath(p, CORPUS) for p in paths),
                       "format": "dictionary-gutenberg",
                       "sha256": sha256(paths[0]),
                       "sha256_all": [sha256(p) for p in paths]},
            "scheme": {"citation": "headword as a slug; `~2` for a repeated headword; "
                                   "`app1:`/`app2:`/`app3:` for the three appendices",
                       "resolution": "entry",
                       "honesty": "entry boundaries from the transcription's headword marks",
                       "note": f"{len(units) - n_app:,} dictionary entries across four "
                               f"Gutenberg volumes (PG 11431, 58596, 20851, 58988) plus "
                               f"{n_app:,} appendix items (authors' works; dates of foreign "
                               f"poems and novels; dramas and operas). Volume I marks headwords "
                               f"in capitals, II-IV in bold, and Brewer's list entries (Dying "
                               f"Sayings, Dwarfs, court jesters) print their items the same "
                               f"way. {list_items:,} such items were told from headwords by "
                               f"the dictionary's own alphabetical order and kept inside their "
                               f"entry (lex.list_items). The same test would fold a real "
                               f"headword Brewer himself printed out of order; the folded "
                               f"names are kept in lex.list_items so that can be checked. "
                               f"Italic second "
                               f"senses ride inside their entry under lex.subheads. "
                               f"{resolved:,} `See X` references resolved to a unique headword; "
                               f"{ambiguous:,} left with their candidates. The text is the "
                               f"1892 printing as the Gutenberg transcribers keyed it: they "
                               f"list their corrections at the end of each volume and "
                               f"modernised nothing; vol. III's {tn_marks} [TN-n] pointers to "
                               f"kept printer's errors are stripped. Printed page numbers "
                               f"are not in the transcription, so no page is claimed."},
            "units": units}




# ------------------------------------- Bible dictionaries (2026-11-03, vision map 37)
#
# Three reference works for the hub pages: Easton's Bible Dictionary (1897),
# Nave's Topical Bible (1896) and Hurlbut's Bible Atlas (Rand-McNally, 1910
# printing). Easton's and Nave's are CCEL's ThML: entries are <term>/<def>
# pairs and every scripture reference is already a <scripRef> with a parsed
# OSIS reference, so nothing is guessed about where a citation points. What
# IS checked: that the verse exists in the KJV (the committed
# data/parallel/kjv-parallel.tsv lists every KJV verse, one row each), so a
# link that names a verse the KJV does not have is kept unresolved with why.

KJV_PARALLEL = os.path.join(HERE, "..", "data", "parallel", "kjv-parallel.tsv")
_KJV_SET = None


def kjv_verse_index(path=None):
    """(set of KJV verse keys 'Gen.1.1', {('Gen', 1): last verse}) from the
    committed parallel index. Cached for the default path."""
    global _KJV_SET
    if path is None and _KJV_SET is not None:
        return _KJV_SET
    verses, last = set(), {}
    with open(path or KJV_PARALLEL, encoding="utf-8") as f:
        next(f)
        for line in f:
            key = line.split("\t", 1)[0]
            b, c, v = key.rsplit(".", 2)
            verses.add(key)
            if int(v) > last.get((b, int(c)), 0):
                last[(b, int(c))] = int(v)
    out = (verses, last)
    if path is None:
        _KJV_SET = out
    return out


def kjv_link(book, c, v, c2, v2, ref, kjv):
    """One scripture link in the house shape (as Brewer's), checked against the
    KJV's verses. c/v/c2/v2 are ints; 0 means 'not given' (ThML's convention):
    v == 0 is a whole chapter, c == 0 a whole book."""
    verses, last = kjv
    link = {"kind": "scripture", "ref": ref, "versification": "kjv"}
    if not any(b == book for b, _ in last):
        return dict(link, osis=f"{book}.{c}.{v}" if c else book, resolved=False,
                    why="book not in the KJV build (Apocrypha)")
    if not c:
        return dict(link, osis=book, resolved=False, why="whole book: no verse to point at")
    if not v:
        if (book, c) not in last:
            return dict(link, osis=f"{book}.{c}", resolved=False, why="no such chapter in the KJV")
        link.update(osis=f"{book}.{c}.1", target=f"kjv:{book}.{c}.1", resolved=True, chapter=True)
        end_c = c2 if c2 and c2 > c and (book, c2) in last else c
        link["end"] = f"{book}.{end_c}.{last[(book, end_c)]}"
        return link
    key = f"{book}.{c}.{v}"
    if key not in verses:
        return dict(link, osis=key, resolved=False, why="no such verse in the KJV")
    link.update(osis=key, target=f"kjv:{key}", resolved=True)
    if c2 or v2:
        ec, ev = (c2 or c), v2
        if not ev and (book, ec) in last:
            ev = last[(book, ec)]
        end = f"{book}.{ec}.{ev}"
        if end in verses and (ec, ev) > (c, v):
            link["end"] = end
    return link


RE_THML_GLOSSARY = re.compile(r"<glossary\b[^>]*>(.*?)</glossary>", re.S)
RE_THML_TERM = re.compile(r"<term\b[^>]*>(.*?)</term>\s*<def\b[^>]*>(.*?)</def>", re.S)
RE_THML_SCRIPREF = re.compile(r'<scripRef\b([^>]*)>(.*?)</scripRef>', re.S)
RE_THML_A = re.compile(r'<a\b([^>]*)>(.*?)</a>', re.S)
RE_THML_P = re.compile(r"<p\b([^>]*)>(.*?)</p>", re.S)
RE_TAG = re.compile(r"<[^>]+>")


def _thml_plain(frag):
    return re.sub(r"\s+", " ", html.unescape(RE_TAG.sub("", frag))).strip()


def _thml_term_target(attrs):
    """The entry an <a href> names: `ebd2.m.html?term=moses`, `bible.p.html?term=priest,+high`,
    or `ebd2.Moses.html`. None for anything else."""
    import urllib.parse
    m = re.search(r'href="([^"]*)"', attrs)
    if not m:
        return None
    href = html.unescape(m.group(1))
    q = urllib.parse.urlparse(href)
    term = urllib.parse.parse_qs(q.query).get("term")
    if term:
        return term[0]
    m = re.search(r"\.([A-Z][^./]*)\.html$", q.path)
    return urllib.parse.unquote(m.group(1)) if m else None


def _thml_see_slug(term, slugs):
    """(entry slug, how) for a cross-reference's term, or (None, None). In
    order: exact; the other number (`courts` -> COURT); for Nave's `PRIEST, HIGH`
    (the sub-topic HIGH under PRIEST) the topic before the first comma; the one
    entry whose name begins with it (`abstinence` -> ABSTINENCE, TOTAL). How it
    matched rides on the link as `match`."""
    s = brewer_slug(term)
    if s in slugs:
        return s, "exact"
    for alt in (s[:-1] if s.endswith("s") else None, s[:-2] if s.endswith("es") else None, s + "s"):
        if alt and alt in slugs:
            return alt, "number"
    if "," in term:
        head = brewer_slug(term.split(",")[0])
        if head in slugs:
            return head, "topic"
    longer = [x for x in slugs if x.startswith(s + "-")]
    if len(longer) == 1:                # `abstinence` -> the one ABSTINENCE, TOTAL
        return longer[0], "prefix"
    return None, None


def _thml_scripture(attrs, label, kjv):
    """A <scripRef>'s parsed="|Book|c|v|c2|v2" (several joined by ';') -> links."""
    m = re.search(r'parsed="([^"]*)"', attrs)
    p = re.search(r'passage="([^"]*)"', attrs)
    ref = html.unescape(p.group(1)) if p else _thml_plain(label)
    out = []
    for part in (m.group(1).split(";") if m else []):
        f = part.strip().strip("|").split("|")
        if len(f) < 5 or not all(x.isdigit() for x in f[1:5]):
            continue
        out.append(kjv_link(f[0], *map(int, f[1:5]), ref, kjv))
    return out


def convert_ccel_dictionary(path, slug, title, author, kjv_path=None):
    """A CCEL ThML glossary (Easton's, Nave's) -> one unit per <term>.

    Ids are the headword as a slug, as Brewer's (`easton:aaron`); a repeated
    headword takes ~2 in file order (main()). `ref` is the headword as printed,
    so a hub page finds the entry by its name. Paragraph classes (Nave's
    index2/index3/index4: topic, sub-topic, sub-sub-topic) ride in lex.levels."""
    raw = open(path, encoding="utf-8").read()
    kjv = kjv_verse_index(kjv_path)
    entries = []
    for g in RE_THML_GLOSSARY.finditer(raw):
        for t in RE_THML_TERM.finditer(g.group(1)):
            entries.append((_thml_plain(t.group(1)), t.group(2)))
    slugs = {}
    for head, _ in entries:
        slugs.setdefault(brewer_slug(head), head)
    units = []
    n_scrip = n_ok = n_un = see_ok = see_miss = 0
    why, see_how = {}, {}
    for head, body in entries:
        paras, levels, links, seen = [], [], [], set()
        for pm in RE_THML_P.finditer(body):
            cls = re.search(r'class="index(\d)"', pm.group(1))
            inner = pm.group(2)
            for sm in RE_THML_SCRIPREF.finditer(inner):
                for l in _thml_scripture(sm.group(1), sm.group(2), kjv):
                    n_scrip += 1
                    if l["resolved"]:
                        n_ok += 1
                    else:
                        n_un += 1
                        why[l["why"]] = why.get(l["why"], 0) + 1
                    k = (l["osis"], l.get("end"), l["resolved"])
                    if k not in seen:
                        seen.add(k)
                        links.append(l)
            for am in RE_THML_A.finditer(inner):
                term = _thml_term_target(am.group(1))
                if term is None:
                    continue
                s, match = _thml_see_slug(term, slugs)
                if s:
                    see_ok += 1
                    see_how[match] = see_how.get(match, 0) + 1
                    tgt = f"{slug}:{s}"
                    if not any(l.get("target") == tgt for l in links):
                        links.append(dict({"kind": "see", "label": _thml_plain(am.group(2)), "target": tgt},
                                          **({"match": match} if match != "exact" else {})))
                else:
                    see_miss += 1
                    links.append({"kind": "see", "label": _thml_plain(am.group(2)),
                                  "resolved": False, "why": "names no entry in this file"})
            text = _thml_plain(inner)
            if text:
                paras.append(text)
                levels.append(int(cls.group(1)) if cls else 0)
        lex = {"headword": head}
        if any(levels):
            lex["levels"] = levels
        units.append({"id": f"{slug}:{brewer_slug(head)}", "ref": head,
                      "text": "\n\n".join(paras), "links": links, "lex": lex})
    stats = {"entries": len(units), "scripture_refs": n_scrip, "scripture_resolved": n_ok,
             "scripture_unresolved": n_un, "unresolved_why": dict(sorted(why.items())),
             "scripture_links": sum(1 for u in units for l in u["links"] if l["kind"] == "scripture"),
             "units_with_scripture": sum(1 for u in units if any(l["kind"] == "scripture" for l in u["links"])),
             "see_resolved": see_ok, "see_how": dict(sorted(see_how.items())),
             "see_unresolved": see_miss,
             "empty": sum(1 for u in units if not u["text"])}
    return {"slug": slug, "title": title, "author": author,
            "source": {"path": os.path.relpath(path, CORPUS), "format": "dictionary-thml",
                       "sha256": sha256(path)},
            "stats": stats, "units": units}


EASTON_RIGHTS = {
    "license": "public-domain",
    "rights_line": "Public Domain",
    "attribution": "Easton's Bible Dictionary, electronic edition by the Christian Classics "
                   "Ethereal Library (ccel.org/ccel/easton/ebd2), version 2.0, from the Online "
                   "Bible's text.",
    "source_url": "https://ccel.org/ccel/easton/ebd2",
    "redistribute_whole": True,
    "note": "The file's own DC.Rights reads 'Public Domain'; its header comment reads "
            "'Copyright Christian Classics Ethereal Library'. Read 2026-11-03 from a byte "
            "copy at github.com/neuu-org/bible-dictionary-dataset (CCEL itself was not "
            "reachable from the session), so CCEL's per-work page was not read: Adam to "
            "confirm CCEL lists no non-commercial request for ebd2 (CLAUDE.md rule 6)."}

NAVE_RIGHTS = {
    "license": "public-domain text (Nave 1896/1897); CCEL electronic edition",
    "rights_line": "(none: the file's DC.Rights is empty)",
    "attribution": "Nave's Topical Bible, electronic edition by the Christian Classics "
                   "Ethereal Library (ccel.org/ccel/nave/bible).",
    "source_url": "https://ccel.org/ccel/nave/bible",
    "redistribute_whole": False,
    "note": "Orville J. Nave d. 1917; the work was published 1896-97: US public domain. "
            "This file's DC.Rights is EMPTY and its header comment reads 'Copyright "
            "Christian Classics Ethereal Library', so CCEL's terms for this electronic "
            "edition were not seen. Held redistribute_whole false (quote, cite, link) until "
            "Adam reads CCEL's page for it. Read 2026-11-03 from a byte copy at "
            "github.com/neuu-org/bible-topics-dataset; CCEL itself was not reachable."}


def convert_easton(path, slug="easton", kjv_path=None):
    b = convert_ccel_dictionary(path, slug, "Easton's Bible Dictionary",
                                "M. G. Easton (Illustrated Bible Dictionary, 3rd ed., 1897)", kjv_path)
    s = b.pop("stats")
    b["rights"] = EASTON_RIGHTS
    b["scheme"] = {"citation": "headword as a slug (easton:aaron); ~2 for a repeated headword",
                   "resolution": "entry", "honesty": "exact",
                   "note": f"{s['entries']:,} entries as CCEL's ThML delimits them (<term>/<def>). "
                           f"{s['scripture_refs']:,} scripture references, each tagged by CCEL "
                           f"with its OSIS reference: {s['scripture_resolved']:,} name a verse "
                           f"(or chapter) the KJV has and link to its kjv: unit; "
                           f"{s['scripture_unresolved']:,} are kept unresolved with why "
                           f"{s['unresolved_why']}. A whole-chapter reference links the "
                           f"chapter's first verse with `end` its last; a range keeps `end`. "
                           f"{s['scripture_links']:,} links after merging repeats within an entry, "
                           f"in {s['units_with_scripture']:,} entries. Cross-references: "
                           f"{s['see_resolved']:,} resolved to an entry ({s['see_how']}: 'number' "
                           f"is singular for plural or back, 'prefix' the one entry whose name "
                           f"begins with it; link.match says so), "
                           f"{s['see_unresolved']:,} name none and are kept unresolved. Italics are not carried. Easton's printed pages are not "
                           f"in this text, so no page is claimed.",
                   "stats": s}
    return b


def convert_nave(path, slug="nave", kjv_path=None):
    b = convert_ccel_dictionary(path, slug, "Nave's Topical Bible",
                                "Orville J. Nave (1896)", kjv_path)
    s = b.pop("stats")
    b["rights"] = NAVE_RIGHTS
    b["scheme"] = {"citation": "topic as a slug (nave:aaron); ~2 for a repeated topic",
                   "resolution": "entry (topic); sub-topics are paragraphs inside it, "
                                 "their depth in lex.levels (2 topic, 3 sub-topic, 4 below)",
                   "honesty": "exact",
                   "note": f"{s['entries']:,} topics as CCEL's ThML delimits them. This is the "
                           f"reference edition (topics, sub-topics and references), not the "
                           f"printed one that also quotes each verse: the verses are the KJV's "
                           f"own units, reached by link. {s['scripture_refs']:,} scripture "
                           f"references, each tagged by CCEL with its OSIS reference: "
                           f"{s['scripture_resolved']:,} link to a kjv: unit; "
                           f"{s['scripture_unresolved']:,} are kept unresolved with why "
                           f"{s['unresolved_why']}. {s['scripture_links']:,} links after merging "
                           f"repeats within a topic, in {s['units_with_scripture']:,} topics. "
                           f"'See' references: {s['see_resolved']:,} resolved to a topic "
                           f"({s['see_how']}: 'topic' is the topic a 'TOPIC, SUB-TOPIC' "
                           f"reference sits under, 'number' singular for plural, 'prefix' the one "
                           f"topic whose name begins with it; link.match says so), {s['see_unresolved']:,} name none and are kept unresolved. Headwords print in capitals, "
                           f"as the source has them.",
                   "stats": s}
    return b


# Hurlbut's Bible Atlas: The Rand-McNally Bible Atlas, a Manual of Biblical
# Geography and History, by Jesse L. Hurlbut (Rand, McNally, 1884; this text the
# 1910 printing), Project Gutenberg 41140, read from the Internet Archive's
# mirror of Gutenberg. The maps are pictures and are not here. What the text
# gives honestly is (1) the book's prose, paragraph by paragraph, and (2) its
# three printed indexes, which ARE a gazetteer: every name on the map of
# Palestine and on the map of the Old Testament World with its grid square, and
# the index to the descriptive matter with its printed pages. A name's unit
# gathers its lines from all three indexes, as printed (a name, not a place:
# two Apheks share one unit, with both squares). The printed pages are not in
# the transcription, so "described on" pages are carried but not linked; the
# prose paragraphs that print the name in bold (=Name=) are linked instead.
HURLBUT_START = "CHART OF BIBLE HISTORY."
HURLBUT_PAL = "INDEX TO MAP OF PALESTINE."
HURLBUT_OTW = "INDEX TO MAP OF OLD TESTAMENT WORLD,"
HURLBUT_DESC = "INDEX TO DESCRIPTIVE MATTER."
HURLBUT_END = "Transcriber's Notes:"
HURLBUT_MAPS = {"palestine": "Map of Palestine (pp. 152-153)",   # contents: "Map on pp. 152, 153"
                "ot_world": "Map of the Old Testament World (pp. 18-19)"}  # "See Map, pages 18, 19"
RE_HURLBUT_SQ = re.compile(r"^(\s+)(\S.*?)\s{2,}([A-Z])[- ](\d{1,2})\s*$")
RE_HURLBUT_DESC = re.compile(r"^\s+(\S.*?),\s*(\d[\d, ]*)$")
RE_HURLBUT_BOLD = re.compile(r"=([^=\n]{1,80})=")
RE_HURLBUT_OPEN = re.compile(r"^(?:\(?\d+\.\)?\s+|[IVXL]+\.\s+)*=([^=]{1,80})=")
RE_HURLBUT_SCRIP = re.compile(r"\b(?:([123])\s?)?([A-Z][a-z]{1,13})\.?\s+(\d{1,3}):(\d{1,3})"
                              r"(?:\s*[-–]+\s*(\d{1,3})(?!\s*:))?")


def _hurlbut_name(label):
    """'Abronas, _Nahr Ibrahim_, R.' -> ('Abronas, R.', ['Nahr Ibrahim'])."""
    modern = [m.strip() for m in re.findall(r"_([^_]+)_", label)]
    name = re.sub(r"_[^_]+_", "", label)
    name = re.sub(r"\s*,\s*(,\s*)+", ", ", name)
    name = re.sub(r"\s+", " ", name).strip(" ,")
    return name, modern


def hurlbut_scripture(text, kjv):
    out, seen, refused = [], set(), 0
    for m in RE_HURLBUT_SCRIP.finditer(text):
        num, book, c, v, v2 = m.groups()
        osis = BREWER_BOOKS.get(book.lower())
        if not osis:
            continue
        if osis in BREWER_NUMBERED or (osis == "John" and num):
            if not num:
                refused += 1
                continue
            osis = num + osis
        elif num:
            continue                     # "2 Acts"? not a citation shape this book uses
        link = kjv_link(osis, int(c), int(v), 0, int(v2 or 0), m.group(0).strip(), kjv)
        if not link["resolved"]:
            refused += 1
            continue
        k = (link["osis"], link.get("end"))
        if k not in seen:
            seen.add(k)
            out.append(link)
    return out, refused


def convert_hurlbut_atlas(path, slug="hurlbut-bible-atlas", kjv_path=None):
    """Hurlbut's Bible Atlas -> prose paragraphs (`slug:text.<chapter>.<para>`)
    and a gazetteer of the printed indexes (`slug:<name>`)."""
    kjv = kjv_verse_index(kjv_path)
    lines = open(path, encoding="latin-1").read().splitlines()

    def at(marker, start=0):
        for i in range(start, len(lines)):
            if lines[i].rstrip() == marker:
                return i
        raise ValueError(f"marker not found: {marker!r}")
    b0 = at(HURLBUT_START)
    i_pal = at(HURLBUT_PAL, b0)
    i_otw = at(HURLBUT_OTW, i_pal)
    i_desc = at(HURLBUT_DESC, i_otw)
    i_end = at(HURLBUT_END, i_desc)

    # ---- the prose
    paras, cur = [], []
    for s in lines[b0:i_pal] + [""]:
        if s.strip():
            cur.append(s.rstrip())
        elif cur:
            paras.append(cur); cur = []
    units, chapter, sub, c, p, skip, figures = [], None, None, 0, 0, False, 0
    for para in paras:
        first, last = para[0].lstrip(), para[-1].rstrip()
        if skip or first.startswith("[Illustration") or first.startswith("[Transcriber"):
            if first.startswith("[Illustration"):
                figures += 1
            skip = not last.endswith("]")
            continue
        if (len(para) == 1 and not para[0].startswith(" ") and len(first) < 90
                and re.search(r"[A-Z]{2}", first) and first.upper() == first):
            if re.match(r"^[IVXL]+\.\s", first):
                sub = first
            else:
                chapter, sub, c, p = first, None, c + 1, 0
            continue
        p += 1
        tabular = any(l.startswith("  ") for l in para)
        raw = "\n".join(para) if tabular else " ".join(l.strip() for l in para)
        names = [re.sub(r"[.,:;]+$", "", n.strip()) for n in RE_HURLBUT_BOLD.findall(raw)]
        text = re.sub(r"_([^_\n]+)_", r"\1", RE_HURLBUT_BOLD.sub(r"\1", raw))
        opener = RE_HURLBUT_OPEN.match(raw.strip())
        head = re.sub(r"[.,:;]+$", "", opener.group(1).strip()) if opener else None
        links, _ = hurlbut_scripture(text, kjv)
        lex = {"chapter": chapter, **({"section": sub} if sub else {}),
               **({"headword": head} if head else {}), **({"names": names} if names else {})}
        if tabular:
            lex["layout"] = "table"
        units.append({"id": f"{slug}:text.{c}.{p}",
                      "ref": head or f"Hurlbut, {(chapter or '').rstrip('.').title()}, para. {p}",
                      "text": text, "links": links, "lex": lex})
    bold_at = {}
    for u in units:
        for n in u["lex"].get("names", []):
            bold_at.setdefault(brewer_slug(n), []).append(u["id"])

    # ---- the gazetteer: three printed indexes
    gaz, order, unparsed = {}, [], 0

    def entry(name):
        k = brewer_slug(name)
        if k not in gaz:
            gaz[k] = {"headword": name, "palestine": [], "ot_world": [], "pages": []}
            order.append(k)
        return gaz[k]
    joined = 0
    for key, a, b in (("palestine", i_pal, i_otw), ("ot_world", i_otw, i_desc)):
        pending, started = None, False  # (indent, text) of a name wrapped onto a deeper line
        for s in lines[a + 1:b]:
            m = RE_HURLBUT_SQ.match(s)
            if not m:
                w = re.match(r"^( {2,10})([A-Z].*)$", s)
                if w and started:
                    pending = (len(w.group(1)), w.group(2).strip())
                else:
                    pending = None
                continue
            label, started = m.group(2), True
            if pending and len(m.group(1)) > pending[0]:
                label, joined = pending[1] + " " + label, joined + 1
            elif pending:
                unparsed += 1
            pending = None
            name, modern = _hurlbut_name(label)
            e = entry(name)
            e[key].append(dict({"square": f"{m.group(3)}-{m.group(4)}"},
                               **({"modern": modern} if modern else {})))
    for s in lines[i_desc + 1:i_end]:
        m = RE_HURLBUT_DESC.match(s)
        if m:
            e = entry(_hurlbut_name(m.group(1))[0])
            e["pages"] += [int(x) for x in re.findall(r"\d+", m.group(2))]
        elif s.strip(" *") and not re.fullmatch(r"\s*(PAGE|[A-Z])\s*", s):
            unparsed += 1
    n_pal = n_otw = n_desc = 0
    gunits = []
    for k in order:
        e = gaz[k]
        parts = []
        if e["palestine"]:
            n_pal += 1
            parts.append(f"{HURLBUT_MAPS['palestine']}, square " + "; ".join(x["square"] for x in e["palestine"]) + ".")
        if e["ot_world"]:
            n_otw += 1
            parts.append(f"{HURLBUT_MAPS['ot_world']}, square " + "; ".join(
                x["square"] + (f" (modern {', '.join(x['modern'])})" if x.get("modern") else "")
                for x in e["ot_world"]) + ".")
        if e["pages"]:
            n_desc += 1
            parts.append("Described on p" + ("p. " if len(e["pages"]) > 1 else ". ")
                         + ", ".join(map(str, e["pages"])) + ".")
        links = [{"kind": "described", "target": t} for t in bold_at.get(k, [])]
        lex = {"headword": e["headword"], "kind": "gazetteer"}
        for f in ("palestine", "ot_world", "pages"):
            if e[f]:
                lex[f] = e[f]
        gunits.append({"id": f"{slug}:{k}", "ref": e["headword"],
                       "text": f"{e['headword']}. " + " ".join(parts), "links": links, "lex": lex})
    all_units = gunits + units
    n_scrip = sum(1 for u in units for l in u["links"])
    n_desc_linked = sum(1 for u in gunits if u["links"])
    return {"slug": slug,
            "title": "The Rand-McNally Bible Atlas: A Manual of Biblical Geography and History",
            "author": "Jesse L. Hurlbut (Rand, McNally & Co., 1884; this text the 1910 printing)",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "atlas-gutenberg",
                       "sha256": sha256(path)},
            "rights": {"license": "public-domain",
                       "rights_line": "Project Gutenberg EBook #41140, header read 2026-11-03: no "
                                      "COPYRIGHTED marker; 'for the use of anyone anywhere at no "
                                      "cost'. Printed copyrights 1884-1910 (Rand, McNally): US "
                                      "public domain.",
                       "source_url": "https://archive.org/details/bibleatlasamanua41140gut",
                       "redistribute_whole": True},
            "scheme": {"citation": "gazetteer: the name as a slug (hurlbut-bible-atlas:bethel); "
                                   "prose: text.<chapter>.<paragraph> in the order of the book",
                       "resolution": "index entry / paragraph",
                       "honesty": "the maps are images and are not carried; squares are the "
                                  "printed index's",
                       "note": f"{len(gunits):,} gazetteer names from the book's three printed "
                               f"indexes ({n_pal:,} on the map of Palestine, {n_otw:,} on the map "
                               f"of the Old Testament World, {n_desc:,} in the index to "
                               f"descriptive matter); a name's text is its index lines put into "
                               f"words (map, square, modern name, printed pages), nothing more. "
                               f"One unit per printed name, not per place: a name two places "
                               f"share carries both squares. Printed pages are not in the "
                               f"transcription, so 'described on' is carried, not linked; "
                               f"{n_desc_linked:,} names instead link the paragraphs that print "
                               f"them in bold. {len(units):,} prose paragraphs in {c} chapters "
                               f"(a chapter is a top-level capitals heading; roman-numbered "
                               f"headings are lex.section); a paragraph that opens with a bold "
                               f"name takes that name as its ref. Tables keep their line layout "
                               f"(lex.layout). {figures} illustrations and their captions are "
                               f"left out. {n_scrip:,} scripture citations (\"Gen. 12:6-8\") "
                               f"parsed to kjv: verses and checked against the KJV's verse list; "
                               f"one that names no KJV verse is left out. {joined} index names "
                               f"wrapped onto a second line were joined; {unparsed} index lines "
                               f"did not parse. The Gutenberg transcribers corrected the printed "
                               f"typos they list at the end of the book."},
            "units": all_units}


# ---------------------------------------------------------------- Gutenberg .txt

def strip_boilerplate(raw):
    m = re.search(r"\*\*\*\s*START OF (THE|THIS) PROJECT GUTENBERG.*?\*\*\*", raw, re.I)
    if m:
        raw = raw[m.end():]
    m = re.search(r"\*\*\*\s*END OF (THE|THIS) PROJECT GUTENBERG", raw, re.I)
    if m:
        raw = raw[:m.start()]
    return raw

def _flush_verse(units, slug, abbr, div, lines):
    """Chunk a division's lines into 12-line blocks with running line refs."""
    for i in range(0, len(lines), 12):
        block = lines[i:i + 12]
        start = i + 1
        units.append({"id": f"{slug}:{div}.{start}",
                      "ref": f"{abbr} {div}.{start}", "text": " ".join(block),
                      "links": []})

# ---------------------------------------------- per-book body extraction
#
# Gutenberg files ship the apparatus INSIDE the work: a translator's
# introduction, a glossary, an appendix of corrections, a parallel
# transliteration. None of it is marked as anything other than more text, so a
# converter reads it as the author's own words and every measurement
# downstream inherits it. Rule 2 says never hand-edit a source text, so the
# boundaries live here and rerun on every refetch.
#
# Found 2026-09-11 by phrase extraction, which is a good apparatus detector
# precisely because apparatus repeats itself:
#   gilgamesh  -- ~70% of the file is Jastrow's monograph plus two blocks of
#                 transliterated Akkadian. Its top "fingerprint phrases" were
#                 `iz za ka r am a` and `i pu sa am ma iz`.
#   beowulf    -- CONTENTS at line 64 opens a roman-numeral division that then
#                 swallows the preface, bibliography and both glossaries; the
#                 poem's own `I.` is not until line 937. The glossary of proper
#                 names was sitting inside unit Beo XIV.217.

BODY_RULES = {
    # A Christmas Carol (PG 46): the title page and Leech credit come before the
    # Preface, and the Contents (five "Stave" lines) sits between the Preface's
    # signature and Stave I. Neither is Dickens's text.
    "dickens-carol": {
        "start_at": r"^PREFACE$",
        "stop_at": r"^End of (the )?Project Gutenberg",   # the 2004 file's closing line
        "scrub": [r"(?m)^CONTENTS[ \t]*\n(?:[ \t]*\n)*(?:Stave[^\n]*\n)+"],
    },
    # G. A. Henty (2026-10-16). Each keeps its Preface (Henty's own letter to "my dear lads") and stops at
    # THE END. A chapter heading is two paragraphs in the source ("CHAPTER I." then "THE KING OF THE
    # REBU."); `rewrite` joins them into one heading line, AFTER the scrubs, so the Contents scrub can
    # still find the bare "CHAPTER I." line it stops at.
    "henty-bubastes": {
        "start_at": r"^PREFACE\.?$", "stop_at": r"^THE END\.?$",
        "scrub": [r"(?m)^CONTENTS\.[ \t]*\n.*?(?=^CHAPTER I\.[ \t]*$)",   # the Contents (after the Preface here)
                  r"\[Illustration[^\]]*\]"],
        "rewrite": [(r"(?m)^[ \t]*(CHAPTER [IVXLC]+\.)[ \t]*\n(?:[ \t]*\n)+[ \t]*([^\n]{2,70}?)[ \t]*$", r"\1 \2")],
    },
    "henty-freedom": {
        "start_at": r"^PREFACE\.?$", "stop_at": r"^THE END\.?$",   # the Contents comes before the Preface: cut
        "scrub": [r"\[Illustration[^\]]*\]"],
        "rewrite": [(r"(?m)^[ \t]*(Chapter [IVXLC]+)[ \t]*\n(?:[ \t]*\n)+[ \t]*([^\n]{2,70}?)[ \t]*$", r"\1. \2")],
    },
    # Winning His Spurs has no Preface: it starts at the bare "CHAPTER I." (the Contents lines carry their
    # titles, so they never match). The PG file numbers chapter VII "VIII." a second time and prints
    # "CHAPTER XXIV" with no stop; the rewrites mend both, keyed on the chapter title, so a refetch reruns them.
    "henty-spurs": {
        "start_at": r"^CHAPTER I\.$", "stop_at": r"^THE END\.?$",
        "scrub": [r"\[Illustration[^\]]*\]"],
        "rewrite": [(r"(?m)^CHAPTER VIII\.([ \t]*\n(?:[ \t]*\n)+[ \t]*REVENGE\.)", r"CHAPTER VII.\1"),
                    (r"(?m)^[ \t]*(CHAPTER [IVXLC]+)\.?[ \t]*\n(?:[ \t]*\n)+[ \t]*([^\n]{2,70}?)[ \t]*$", r"\1. \2")],
    },
    "beowulf": {
        "start_at": r"^I\.\s*$", "start_min_line": 900,
        "stop_at":  r"^ADDENDA\.",
        "scrub": [r"\[\s*\d{1,3}\s*\]",   # inline footnote references
                  r"\{[^}]*\}"],            # the translator's marginal glosses
    },
    "gilgamesh": {
        # The English epic appears ONLY inside TRANSLATION sections.
        "keep_between": (r"^TRANSLATION\.\s*$",
                         r"^(?:TRANSLITERATION\.|CORRECTIONS\b|APPENDIX\b|NOTES\b)"),
        # Jastrow's philological notes are interleaved with the translation and
        # have no header, so they cannot be a section boundary -- treating them
        # as one cut the epic from 12,268 words to 2,461. They are PARAGRAPH
        # shaped: they open with "Line NN." and run to the next blank line.
        "scrub": [r"\[\s*\d{1,3}\s*\]",
                  r"(?m)^Lines?\s+\d+[^\n]*(?:\n(?!\s*$)[^\n]*)*"],
    },
}

# The Year 0 shelf (2026-11-02): one rule for all twenty picture books and read-alouds, by rule not by
# hand (rule 2). An old 1990s etext carries its licence ABOVE the work, ending at "*END*THE SMALL
# PRINT!", which strip_boilerplate does not know; start there when it is present (a modern file has
# none, and the rule then keeps everything). Stop at Gutenberg's closing line, in either spelling.
# Scrub the picture placeholders ("[Illustration]", "[Illustration: caption]": the pictures are not in a
# text file, and a caption is the illustrator's, not the author's) and the producers' credit lines.
YEAR0_BODY_RULE = {
    "start_at": r"^\*END\*?\s*THE SMALL PRINT",
    "stop_at": r"^(\*\*\*\s*)?END OF (THE |THIS )?PROJECT GUTENBERG|^End of (the )?Project Gutenberg",
    "scrub": [r"(?m)^\*END\*?\s*THE SMALL PRINT[^\n]*$",
              r"\[Illustration[^\]]*\]",
              r"(?m)^(E-?text prepared|Produced|Etext scanned) by[^\n]*(\n[^\n]*\S[^\n]*)*",
              r"(?m)^Note: Project Gutenberg also has an HTML[^\n]*(\n[^\n]*\S[^\n]*)*"],
}

# What one Year 0 book needs beyond that rule (2026-12-26). The shared heading rule reads a book's own
# Contents plus any line in capitals; these books break it in the ways named here, and until now five of
# Jacobs's tales and thirty-odd of Childhood's Favorites' ran on under another story's heading.
#   start_at / start_last  where the work begins, past a title page, a Contents or a list of plates; the
#                          LAST matching line when the Contents prints the same heading as the body
#   stop_at                where it ends, before a publisher's list or a transcriber's note
#   scrub                  removed as well as YEAR0_BODY_RULE's own scrubs
#   one                    (label, key): a single tale with no chapters, so nothing in it is a heading
#   heads                  headings as the body prints them, where the Contents words them otherwise
#   not_heads              regex: lines in capitals (or in the Contents) that are not headings: a byline,
#                          a speaker's name, a line the tale shouts. They stay in the text.
#   authors                the Contents names each piece's author ("Polly--_William Brighty Rands_"): those
#                          names are signatures under the pieces, not headings
YEAR0_SHAPE = {
    "potter-peter-rabbit": {"start_at": r"^Once upon a time", "one": ("The Tale of Peter Rabbit", "tale")},
    "potter-two-bad-mice": {"start_at": r"^ONCE upon a time", "one": ("The Tale of Two Bad Mice", "tale")},
    "potter-tiggy-winkle": {"start_at": r"^Once upon a time", "one": ("The Tale of Mrs. Tiggy-Winkle", "tale")},
    "potter-jeremy-fisher": {"start_at": r"^Once upon a time", "one": ("The Tale of Mr. Jeremy Fisher", "tale")},
    "potter-tom-kitten": {"start_at": r"^Once upon a time", "one": ("The Tale of Tom Kitten", "tale")},
    "potter-jemima": {"start_at": r"^What a funny sight", "one": ("The Tale of Jemima Puddle-Duck", "tale")},
    "potter-flopsy-bunnies": {"start_at": r"^It is said that the effect", "stop_at": r"^BY BEATRIX POTTER$",
                              "one": ("The Tale of the Flopsy Bunnies", "tale")},
    "potter-tittlemouse": {"start_at": r"^Once upon a time", "stop_at": r"^THE END\.?$",
                           "one": ("The Tale of Mrs. Tittlemouse", "tale")},
    # Uncle Remus's Contents is unbroken, so the reader runs on into the first tale and takes its lines too.
    "harris-remus": {"start_at": r"^PREFACE AND DEDICATION$",
                     "scrub": [r"(?m)^CONTENTS[ \t]*$.*?(?=^I\. UNCLE REMUS INITIATES THE LITTLE BOY)"],
                     "not_heads": r"^[\"\u201c']|^DEAR FROST|^[12]\. ?A PLANTATION"},
    "harris-remus-brer-rabbit": {"start_at": r"^THE CREETURS GO TO THE BARBECUE$"},
    "burgess-reddy-fox": {"heads": ["XIX Unc' Billy Possum Gives Warning"]},
    "burgess-johnny-chuck": {"start_at": r"^I\. GENTLE SISTER SOUTH WIND ARRIVES$", "start_last": True},
    "burgess-peter-cottontail": {"start_at": r"^I\. PETER RABBIT DECIDES"},
    "stevenson-garden-verses": {
        "start_at": r"^TO ALISON CUNNINGHAM$", "stop_at": r"^THE SCRIBNER ILLUSTRATED CLASSICS$",
        "scrub": [r"(?m)^THE ORIGINAL[ \t]*$.*?(?=^BED IN SUMMER[ \t]*$)"],
        "heads": ["TO ALISON CUNNINGHAM"], "not_heads": r"^FROM HER BOY$"},
    "jacobs-english-fairy": {
        "start_at": r"^_HOW TO GET INTO THIS BOOK\._$",
        "scrub": [r"(?m)^CONTENTS[ \t]*$.*?(?=^TOM TIT TOT[ \t]*$(?:\s*^[ \t]*$)*\s*^Once upon a time)"],
        "not_heads": r"^[\"\u201c]|^BE BOLD|^(?:_TO MY DEAR LITTLE MAY_|JOSEPH JACOBS|OYEZ-OYEZ-OYEZ|THE ENGLISH FAIRY TALES"
                     r"|ARE NOW CLOSED|LITTLE BOYS AND GIRLS|MUST NOT READ ANY FURTHER)\.?$"},
    # The Contents says "The Pied Piper of Franchville", "The King 'o the Cats"; the pages say otherwise.
    "jacobs-more-english-fairy": {
        "start_at": r"^_YOU KNOW HOW$",
        "scrub": [r"(?m)^[ \t]*Fourteenth Impression[ \t]*$", r"(?m)^Contents[ \t]*$.*?(?=^The Pied Piper[ \t]*$)"],
        "heads": ["Preface", "The Pied Piper", "Black Bull of Norroway", "The King o' the Cats",
                  "Puddock, Mousie, and Ratton", "Princess of Canterbury"],
        "not_heads": r"^(?:_WALK IN_|\xc6TAT\. XIII|JOSEPH JACOBS|MOUSIE|PUDDOCK|MACLEOD\..*)\.?$"},
    "aesop-winter": {"start_at": r"^THE WOLF AND THE KID$"},
    "real-mother-goose": {"start_at": r"^LITTLE BO-PEEP$"},
    # An anthology signs every piece: "BY HANS CHRISTIAN ANDERSEN" under the title of a tale, "ROBERT
    # LOUIS STEVENSON" under the last line of a poem. Read as headings, the bylines took the tales over.
    "childhoods-favorites": {
        "start_at": r"^GENERAL INTRODUCTION$", "stop_at": r"^LIST OF BEST BOOKS OF FAIRY TALES",
        "scrub": [r"(?m)^CONTENTS[ \t]*$.*?^FAIRY STORIES[ \t]*$"],
        "authors": True,
        "not_heads": r"^[\"\u201c]|^(?:BY(?! COOL)|ADAPTED BY|FROM) [A-Z]|^[IVX]+$|^\(A CAT'S TALE"
                     r"|^(?:UNKNOWN|ANONYMOUS|OLD CAROL|MORAL|A FABLE|A MIDSUMMER LEGEND|A STORY OF THE OLDEN TIME|PART I+"
                     r"|WILLIAM BYRON FORBUSH|HAMILTON W\. MABIE|GEORGE COOPER|SYDNEY DOBELL|WILLIAM ROBERT SPENCER"
                     r"|LITTLE B\. \(TAYLOR\?\))\.?$"},
}

def _year0_authors(raw):
    """The authors an anthology's Contents names, as its pages sign them (in capitals)."""
    m = RE_CONTENTS_HEAD.search(raw)
    names = re.findall(r"_([A-Z][^_\n]{3,60})_", raw[m.end():m.end() + 40000]) if m else []
    return {re.sub(r"^(Adapted by|By) ", "", re.sub(r"\s+", " ", n)).strip().upper() for n in names}

def _year0_fs():
    try:
        import fetch_sources
    except ImportError:     # imported from tests/, not run from pipeline/
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import fetch_sources
    return fetch_sources

def apply_body_rules(raw, slug):
    """Keep only the lines that are the work. Returns (text, note); the note
    goes into scheme.apparatus so the file states what was removed (rule 4)."""
    r = BODY_RULES.get(slug)
    if not r and slug in getattr(_year0_fs(), "YEAR0_GUTENBERG", {}):
        shape = YEAR0_SHAPE.get(slug, {})
        r = {**YEAR0_BODY_RULE, **{k: shape[k] for k in ("start_at", "start_last") if k in shape},
             "stop_at": "|".join(x for x in (YEAR0_BODY_RULE["stop_at"], shape.get("stop_at")) if x),
             "scrub": YEAR0_BODY_RULE["scrub"] + shape.get("scrub", [])}
    if not r and slug.startswith("kipling-") and slug in _year0_fs().kipling_books():
        r = YEAR0_BODY_RULE     # the Kipling shelf (2026-11-03): the same rule serves its Gutenberg files
    if not r:
        return raw, None
    lines = raw.splitlines()
    n0 = len(lines)
    if "keep_between" in r:
        start_rx, stop_rx = (re.compile(x) for x in r["keep_between"])
        out, keeping = [], False
        for ln in lines:
            t = ln.strip()
            if start_rx.match(t):
                keeping = True
                continue
            if keeping and stop_rx.match(t):
                keeping = False
                continue
            if keeping:
                out.append(ln)
        lines = out
    else:
        start_rx = re.compile(r["start_at"])
        stop_rx = re.compile(r["stop_at"]) if r.get("stop_at") else None
        lo = 0
        for i, ln in enumerate(lines):
            if i + 1 >= r.get("start_min_line", 0) and start_rx.match(ln.strip()):
                lo = i
                if not r.get("start_last"):
                    break
        hi = len(lines)
        if stop_rx:
            for i in range(lo, len(lines)):
                if stop_rx.match(lines[i].strip()):
                    hi = i
                    break
        lines = lines[lo:hi]
    # scrubs run over the joined text, not line by line: a translator's
    # marginal gloss routinely opens on one line and closes on the next, and a
    # per-line regex silently leaves both halves behind.
    text = "\n".join(lines)
    for pat in r.get("scrub", []):
        text = re.compile(pat, re.S).sub(" ", text)
    for pat, rep in r.get("rewrite", []):     # (2026-10-16) reshape, never remove: e.g. join a two-line heading
        text = re.compile(pat).sub(rep, text)
    lines = text.splitlines()
    note = (f"apparatus removed by BODY_RULES: kept {len(lines)} of {n0} source "
            f"lines; the remainder is front matter, glossary, appendix or "
            f"non-English parallel text, not the work")
    return "\n".join(lines), note


def convert_gutenberg_verse(path, slug, title, author, abbr, divre, cantica=None):
    """Verse works: divisions (book/canto), 12-line blocks. `cantica` maps a
    higher header (HELL->Inf) so Divine Comedy gets Inf/Purg/Par prefixes.
    Contents-list entries collapse: their between-heading segment is empty."""
    raw = strip_boilerplate(open(path, encoding="utf-8", errors="replace").read())
    raw, apparatus_note = apply_body_rules(raw, slug)
    units, div, cur_cantica, buf = [], None, "", []
    DIV = re.compile(divre)
    CANT = re.compile(cantica[0]) if cantica else None
    for line in raw.splitlines():
        t = line.strip()
        if CANT:
            cm = CANT.match(t)
            if cm:
                cur_cantica = cantica[1].get(cm.group(1).upper(), cm.group(1))
                continue
        dm = DIV.match(t)
        if dm:
            if div is not None:
                _flush_verse(units, slug, abbr, div, buf)
            label = next((g for g in dm.groups() if g), dm.group(0))
            div = f"{cur_cantica}{label}" if cur_cantica else label
            buf = []
            continue
        if div is not None and t:
            buf.append(t)
    if div is not None:
        _flush_verse(units, slug, abbr, div, buf)
    return {"slug": slug, "title": title, "author": author,
            "source": {"path": os.path.relpath(path, CORPUS), "format": "gutenberg-txt",
                       "sha256": sha256(path)},
            "scheme": {"apparatus": apparatus_note, "citation": f"{abbr} division.line", "resolution": "line-block",
                       "honesty": "division exact; line = running line within division "
                                  "(translation lineation), 12-line blocks"},
            "units": units}

# A book whose headings make poor ids ("STAVE I:  MARLEY'S GHOST" would give
# `dickens-carol:STAVE_I:_MARLEY'S_GHOST.3`, a colon and an apostrophe inside
# an id) names its divisions here: heading -> (label for the ref, id key).
# A book not listed keeps the default (heading, heading with "_" for " "),
# so every existing id is unchanged.
def _carol_division(h):
    m = re.match(r"^STAVE\s+([IVX]+):\s*(.+)$", h, re.I)
    if not m:
        return "Preface", "preface"
    small = {"a", "an", "and", "of", "the", "to", "in"}
    words = m.group(2).lower().split()
    title = " ".join(w if i and w in small else w[:1].upper() + w[1:] for i, w in enumerate(words))
    return f"Stave {m.group(1).upper()}: {title}", f"stave{sh_roman(m.group(1))}"

# Title case for a heading printed in capitals ("HOME AT LAST." -> "Home at Last"); small words stay small.
def _title_case(s):
    small = {"a", "an", "and", "of", "the", "to", "in", "at", "on", "for", "by", "with", "from", "or"}
    words = re.sub(r"\s+", " ", s).strip().rstrip(".").lower().split()
    return " ".join(w if i and w in small else w[:1].upper() + w[1:] for i, w in enumerate(words))

# Henty (2026-10-16): "CHAPTER I. THE KING OF THE REBU." -> ("Chapter I: The King of the Rebu", "ch1").
def _henty_division(h):
    m = re.match(r"^CHAPTER\s+([IVXLC]+)\.?\s*(.*)$", h, re.I)
    if not m:
        return "Preface", "preface"
    t = _title_case(m.group(2))
    return (f"Chapter {m.group(1).upper()}: {t}" if t else f"Chapter {m.group(1).upper()}"), f"ch{sh_roman(m.group(1))}"

PROSE_DIVISIONS = {"dickens-carol": _carol_division,
                   "henty-bubastes": _henty_division, "henty-freedom": _henty_division,
                   "henty-spurs": _henty_division}

def convert_gutenberg_prose(path, slug, title, author, chapre):
    """Prose: paragraphs grouped under detected chapter headings."""
    raw = strip_boilerplate(open(path, encoding="utf-8", errors="replace").read())
    shape = YEAR0_SHAPE.get(slug, {})
    signed = _year0_authors(raw) if shape.get("authors") else set()
    raw, apparatus_note = apply_body_rules(raw, slug)
    CH = re.compile(chapre) if chapre else None
    heads = {re.sub(r"\s+", " ", h) for h in shape.get("heads", [])}
    NOT = re.compile(shape["not_heads"]) if shape.get("not_heads") else None
    units, chap, key, pnum = [], None, None, 0
    if shape.get("one"):
        (chap, key), CH = shape["one"], None
    for para in re.split(r"\n\s*\n", raw):
        p = re.sub(r"\s+", " ", para).strip()
        if not p:
            continue
        if p in heads or (CH and CH.match(p) and len(p) < 90
                          and re.sub(r"(\s*\*)+$", "", p) not in signed and not (NOT and NOT.match(p))):
            chap = re.sub(r"(\s*~)+$", "", p).rstrip(".")   # "Lamp-Posts ~ ~ ~" leaders
            chap, key = PROSE_DIVISIONS[slug](chap) if slug in PROSE_DIVISIONS else (chap, chap.replace(' ', '_'))
            pnum = 0
            continue
        pnum += 1
        ref = f"{chap}, par. {pnum}" if chap else f"par. {pnum}"
        cid = f"{slug}:{key if chap else 'x'}.{pnum}"
        units.append({"id": cid, "ref": ref, "text": p, "links": []})
    return {"slug": slug, "title": title, "author": author,
            "source": {"path": os.path.relpath(path, CORPUS), "format": "gutenberg-txt",
                       "sha256": sha256(path)},
            "scheme": {"apparatus": apparatus_note, "citation": "chapter + paragraph", "resolution": "paragraph",
                       "honesty": ("one tale with no chapters: its title stands for the chapter; paragraph running"
                                   if shape.get("one") else
                                   "chapter headings detected; paragraph running within chapter")},
            "units": units}

# ---------------------------------------------- the illustrated-classics queue (2026-11-01)
# Five books brought in for the plates, each from a pinned GITenberg commit (fetch_sources.GITENBERG,
# saved as data/corpus/gitenberg/<slug>.<i>.txt). One converter reads them all; what differs between
# them is the config in QUEUE_BOOKS, so a refetch reruns every cut and every mend (rule 2):
#   files     one body cut per source file: start_at / stop_at (regexes on a stripped line), and
#             start_min_line where the Contents prints the same heading first;
#   scrub     regexes removed from the joined body (footnotes, footnote markers, Contents);
#   rewrite   (regex, replacement) reshapes that remove nothing (a heading run into its first line);
#   heads     (regex, handler) tried in order on each paragraph, whitespace collapsed. A handler
#             returns None (not a heading after all), "drop" (furniture: the paragraph goes),
#             {"mute": True} (apparatus up to the next heading goes: Riley's EXPLANATION notes), or
#             {"label", "key"} to open a division, optionally with "emit" (a rubric that is the
#             author's own text, kept as unit <key>.0 marked heading: true) or "title_next" (the
#             next paragraph is the division's title: Bulfinch prints "Chapter I" and "Introduction"
#             as two paragraphs);
#   where     optional (paragraph, state) -> the finer place a paragraph names for itself: Hesiod's
#             "(ll. 1-10)" and "Fragment #2", carried into the ref of it and of the paragraphs after.
#   verse     optional True: a paragraph whose every line is indented is verse, its lines joined " / "
#             (the author shelves' convention) instead of run together; a "* ..." footnote is not verse.
#   title_case optional True: a title_next title printed in capitals is given in title case.
# Unit ids are <slug>:<key>.<paragraph within the division>; paragraphs before the first heading
# are not the work and are dropped (each config's start_at puts the first heading first).

def _q_roman(r):
    return sh_roman(r.rstrip(".").upper())

_Q_ORD = {w: i + 1 for i, w in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth "
    "fourteenth fifteenth".split())}

def _q_norm(s):
    return re.sub(r"[^a-z]", "", s.lower())

def _q_contents(raw, start_rx, stop_rx):
    """The titles a book's own Contents lists, in order (normalised for matching)."""
    out, on = [], False
    for ln in raw.splitlines():
        t = ln.strip()
        if not on and re.match(start_rx, t):
            on = True
            continue
        if on and re.match(stop_rx, t):
            break
        if on and t:
            out.append(_q_norm(t))
    return out

def _hesiod_section(m, st):
    name = m.group(1).strip()
    keys = {"WORKS AND DAYS": "wd", "THE THEOGONY": "th", "THE SHIELD OF HERACLES": "sh"}
    key = keys.get(name) or re.sub(r"[^a-z]+", "-", re.sub(r"^THE ", "", name).lower()).strip("-")
    st["section"], st["seckey"] = _title_case(re.sub(r"^THE ", "", name)), key
    tag = (m.group(2) or "").strip()
    if tag and "fragments" in tag:
        st["section"] += " (fragments)"
    return {"label": st["section"], "key": key}

def _hesiod_sub(m, st):
    if st.get("seckey") != "catalogues-of-women-and-eoiae":
        return None
    n = _q_roman(m.group(1))
    return {"label": f"{st['section']}, book {m.group(1)}", "key": f"{st['seckey']}{n}"}

def _hesiod_where(p, st):
    m = re.match(r"^\(ll\. ([\d-]+)\)", p)
    if m:
        st["where"] = f"ll. {m.group(1)}"
    m = re.match(r"^Fragment #(\d+)", p)
    if m:
        st["where"] = f"fr. {m.group(1)}"
    return st.get("where")

def _rh_chapter(m, st):
    t = _q_norm(m.group(0))
    if t not in st["contents"]:
        return None
    i = st["contents"].index(t) + 1
    if t == "epilogue":
        return {"label": "Epilogue", "key": "epilogue"}
    return {"label": m.group(0).strip(), "key": f"ch{i}"}

def _malory_book(m, st):
    st["book"] = _q_roman(m.group(1))
    st["book_r"] = m.group(1).rstrip(".")
    return "drop"

def _malory_chapter(m, st):
    if not st.get("book"):
        return None
    c = _q_roman(m.group(1))
    out = {"label": f"Book {st['book_r']}, Chapter {m.group(1)}", "key": f"{st['book']}.{c}"}
    if m.group(2):
        out["emit"] = m.group(0)
    else:                       # "CHAPTER XXV" alone, its rubric the next paragraph (Pollard's note between)
        out["rubric_next"] = True
    return out

def _aof_chapter(m, st):
    r = m.group(1).upper()
    return {"label": f"Chapter {r}", "key": f"ch{sh_roman(r)}", "title_next": True}

def _ovid_book(m, st):
    st["book"] = _Q_ORD[m.group(1).lower()]
    st["book_r"] = sh_roman_to_str(st["book"])
    return "drop"

def _ovid_part(m, st):
    head, rng = m.group(1).strip().rstrip("."), (m.group(2) or "").strip()
    b = st["book"]
    if head.upper().startswith("THE ARGUMENT"):
        label, key = f"Book {st['book_r']}, The Argument", f"{b}.arg"
    else:
        nums = [sh_roman(x) for x in re.findall(r"\b([IVXL]+)\b", head.split(" ", 1)[1])]
        rs = [sh_roman_to_str(n) for n in nums]
        label = f"Book {st['book_r']}, " + (f"Fable {rs[0]}" if len(rs) == 1 else
                                            "Fables " + ", ".join(rs[:-1]) + " and " + rs[-1])
        key = f"{b}.f" + "-".join(str(n) for n in nums)
    return {"label": label + (f" {rng}" if rng else ""), "key": key}

def _cc_title(s):
    """A title printed in capitals, in title case, minding a word that opens with a quotation mark or
    follows a colon: "THE “COVENANT”" -> "The “Covenant”"."""
    return re.sub(r"([“‘\"]|: )([a-z])", lambda m: m.group(1) + m.group(2).upper(), _title_case(s))

def _cc_chapter(m, st):
    """"CHAPTER IV. The Rabbit Sends in a Little Bill" / "CHAPTER IV-- ..." / "4.  The Road Through the Forest"."""
    n = int(m.group(1)) if m.group(1).isdigit() else _q_roman(m.group(1))
    title = m.group(2).strip().rstrip(".")
    title = _cc_title(title) if title.isupper() else title
    return {"label": f"Chapter {sh_roman_to_str(n)}: {title}", "key": f"ch{n}"}

def _cc_chapter_alone(m, st):
    n = _q_roman(m.group(1))
    return {"label": f"Chapter {sh_roman_to_str(n)}", "key": f"ch{n}", "title_next": True}

# Pyle's King Arthur is two books (The Book of King Arthur, The Book of Three Worthies), each with a Foreword
# or Prologue, then Parts, then Chapters, then a Conclusion. Keys are book.part.chapter: 2.1.3; what stands
# before a book's first Part has part 0, what stands before a Part's first chapter has chapter 0.
def _ka_front(m, st):
    name = m.group(1).capitalize()
    if name == "Foreword":
        st["ka_fore"] = st.get("ka_fore", 0) + 1
        st["book"], st["part"] = (0 if st["ka_fore"] == 1 else 2), 0   # the whole work's Foreword is book 0
    elif name == "Prologue":
        st["book"], st["part"] = max(st.get("book", 0), 1), 0
    label = name if st["book"] == 0 else f"Book {sh_roman_to_str(st['book'])}, " + (
        f"Part {sh_roman_to_str(st['part'])}, " if st["part"] else "") + name
    return {"label": label, "key": f"{st['book']}.{st['part']}.{name.lower()}"}

def _ka_part(m, st):
    st["part"] = _q_roman(m.group(1))
    return {"label": f"Book {sh_roman_to_str(st['book'])}, Part {m.group(1)}", "key": f"{st['book']}.{st['part']}.0",
            "title_next": True}

def _ka_chapter(m, st):
    c = _Q_ORD[m.group(1).lower()]
    return {"label": f"Book {sh_roman_to_str(st['book'])}, Part {sh_roman_to_str(st['part'])}, Chapter {sh_roman_to_str(c)}",
            "key": f"{st['book']}.{st['part']}.{c}", "rubric_next": True}

QUEUE_BOOKS = {
    "hesiod-evelyn-white": {
        "title": "The Works of Hesiod", "author": "Hesiod (tr. Hugh G. Evelyn-White)",
        "source_note": "Project Gutenberg #348 (Loeb, 1914) by way of the GITenberg mirror",
        "files": [{"start_at": r"^THE WORKS OF HESIOD$", "stop_at": r"^WORKS ATTRIBUTED TO HOMER$"}],
        "scrub": [r"[ \t]?\[\d{4}\]", r"(?m)^THE WORKS OF HESIOD[ \t]*$"],
        # the transcription leaves a garbled "{[0-9]}" where a paragraph break belongs (before ll. 805)
        "rewrite": [(r"[ \t]*\{\[0-9\]\}[ \t]*", "\n\n")],
        "heads": [(r"^((?:THE )?[A-Z][A-Z' ]+[A-Z])(?: \(([^)]*(?:lines|fragments)[^)]*)\))?$", _hesiod_section),
                  (r"^([IVX]+)\.$", _hesiod_sub)],
        "where": _hesiod_where,
        "citation": "poem or fragment group + paragraph (hesiod-evelyn-white:th.12); the ref names the "
                    "translation's own line range, (ll. 116-138), or the fragment number",
        "honesty": "Evelyn-White's prose translation as Gutenberg transcribes it; line ranges are the "
                   "translator's marks, carried to the paragraphs that follow them. The Homeric Hymns "
                   "and Homerica in the same volume are not ingested here; the introduction is not.",
    },
    "pyle-robin-hood": {
        "title": "The Merry Adventures of Robin Hood", "author": "Howard Pyle",
        "source_note": "Project Gutenberg #10148 by way of the GITenberg mirror",
        "files": [{"start_at": r"^PREFACE$", "stop_at": r"^End of Project Gutenberg"}],
        "contents": (r"^CONTENTS$", r"^PROLOGUE$"),
        "scrub": [r"(?m)^CONTENTS[ \t]*\n.*?(?=^PROLOGUE[ \t]*$)",
                  r"(?m)^[ \t]+\[\d+\][^\n]*(?:\n(?![ \t]*\n)[^\n]*)*", r"\[\d+\]"],
        "rewrite": [(r"(?m)^(PART FIRST)[ \t]*\n", r"\1\n\n")],
        "heads": [(r"^PREFACE$", lambda m, st: {"label": "Preface", "key": "preface"}),
                  (r"^FROM THE AUTHOR TO THE READER$", lambda m, st: "drop"),
                  (r"^PROLOGUE$", lambda m, st: {"label": "Prologue", "key": "prologue"}),
                  (r"^PART FIRST$", lambda m, st: {"label": "Part First", "key": "part1"}),
                  (r"^[A-Z][A-Za-z,' ]{3,70}$", _rh_chapter)],
        "citation": "chapter + paragraph (pyle-robin-hood:ch2.5); chapters numbered in the order of the "
                    "book's Contents, the Prologue's adventure being ch1",
        "honesty": "Gutenberg's transcription; Pyle's part divisions survive only as 'Part First' and "
                   "his pictures are not in the text; footnotes removed",
    },
    "malory-morte": {
        "title": "Le Morte d'Arthur", "author": "Sir Thomas Malory (Caxton's text, ed. A. W. Pollard)",
        "source_note": "Project Gutenberg #1251 and #1252 (Pollard's 1900 edition of Caxton, 1485) by way "
                       "of the GITenberg mirror",
        "files": [{"start_at": r"^PREFACE OF WILLIAM CAXTON$", "start_min_line": 400, "stop_at": r"^GLOSSARY$"},
                  {"start_at": r"^BOOK X\.?$", "stop_at": r"^GLOSSARY$"}],
        # Pollard's textual notes ("[*3] In Caxton's edition this chapter is misnumbered...") and their marks
        # (volume II marks them "[1]")
        "scrub": [r"(?m)^\[\*?\d+\][^\n]*(?:\n(?![ \t]*\n)[^\n]*)*", r"\[\*?\d+\]"],
        "rewrite": [(r"(?m)^CHAP TER ", "CHAPTER ")],      # the transcription's split heading in Book IX
        "heads": [(r"^PREFACE OF WILLIAM CAXTON$", lambda m, st: {"label": "Caxton's Preface", "key": "preface"}),
                  (r"^BOOK ([IVXL]+\.?)$", _malory_book),
                  (r"^CHAPTER ([IVXL]+)\.?(?:\s+(.*))?$", _malory_chapter)],
        "head_max": 400,
        "citation": "Caxton's book + chapter + paragraph (malory-morte:7.3.2); each chapter's rubric is "
                    "unit .0, marked heading: true",
        "honesty": "Caxton's book and chapter division as Pollard prints it, spelling modernised by "
                   "Pollard; his introduction and glossary are not ingested",
    },
    "bulfinch-age-of-fable": {
        "title": "The Age of Fable", "author": "Thomas Bulfinch (rev. E. E. Hale)",
        "source_note": "Project Gutenberg #3327 by way of the GITenberg mirror",
        "files": [{"start_at": r"^Stories of Gods and Heroes\.$",
                   "stop_at": r"^SKETCH OF THE HISTORY OF GREEK SCULPTURE$"}],
        "scrub": [r"(?m)^Stories of Gods and Heroes\.[ \t]*$"],
        "heads": [(r"^Chapter ([IVXL]+)\.?$", _aof_chapter), (r"^CHAPTER ([IVXL]+)\.?$", _aof_chapter)],
        "citation": "chapter + paragraph (bulfinch-age-of-fable:ch4.7)",
        "honesty": "Gutenberg's transcription of the revised Age of Fable; the closing sketch of Greek "
                   "sculpture, the proverbial expressions and the index are not ingested",
    },
    "ovid-riley": {
        "title": "The Metamorphoses", "author": "Ovid (tr. Henry T. Riley)",
        "source_note": "Project Gutenberg #21765 and #26073 (Riley's literal prose, Bohn) by way of the "
                       "GITenberg mirror",
        "files": [{"start_at": r"^BOOK THE FIRST\.$", "stop_at": r"^Transcriber.s Note on the Text:"},
                  {"start_at": r"^BOOK THE EIGHTH\.$", "stop_at": r"^THE END\.$"}],
        "scrub": [r"\[Footnote [^:\]]*:.*?\]\s*(?=\n[ \t]*\n|\Z)", r"\[\d+\*?\]"],
        "rewrite": [(r"\{([^{}]*)\}", r"\1")],
        "heads": [(r"^BOOK THE ([A-Z]+)\.$", _ovid_book),
                  (r"^(THE ARGUMENT\.?|FABLES? [IVXL. ]+?(?:AND [IVXL]+\.?)?)\s*(\[[IVXL]+\.\s?[\d-]+\])?$", _ovid_part),
                  (r"^EXPLANATION\.?$", lambda m, st: {"mute": True})],
        "citation": "book + fable + paragraph (ovid-riley:1.f4.2); the ref carries Riley's Latin line "
                    "range, [I.113-150]; a fable's indented summary is its paragraph 1",
        "honesty": "Riley's literal prose; his braces marking words supplied in English are removed "
                   "(the words kept), his footnotes and his EXPLANATION commentary are not ingested",
    },
    # ---- the children's classics (2026-12-24)
    "carroll-alice-wonderland": {
        "title": "Alice's Adventures in Wonderland", "author": "Lewis Carroll", "verse": True,
        "source_note": "Project Gutenberg #11 by way of the GITenberg mirror",
        "files": [{"start_at": r"^CHAPTER I\. ", "stop_at": r"^THE END$"}],
        "scrub": [r"(?m)^[ \t]*\*(?:[ \t]+\*)+[ \t]*$", r"_"],
        "rewrite": [(r"\[(‘[^\[\]()]*\))", r"(\1")],     # "[‘That’s Bill,’ thought Alice,)": the file's bracket slips
        "heads": [(r"^CHAPTER ([IVXL]+)\.? (.+)$", _cc_chapter)],
        "citation": "chapter + paragraph (carroll-alice-wonderland:ch4.7)",
        "honesty": "Gutenberg's transcription (first published 1865); its capitals stand for Carroll's italics, "
                   "and the Mouse's tale is not set in the shape of a tail. Lines of verse are parted by \" / \"",
    },
    "carroll-looking-glass": {
        "title": "Through the Looking-Glass, and What Alice Found There", "author": "Lewis Carroll", "verse": True,
        "source_note": "Project Gutenberg #12 by way of the GITenberg mirror",
        "files": [{"start_at": r"^CHAPTER I\. ", "stop_at": r"^THE END$"}],
        "scrub": [r"(?m)^[ \t]*\*(?:[ \t]+\*)+[ \t]*$", r"_"],
        "heads": [(r"^CHAPTER ([IVXL]+)\.? (.+)$", _cc_chapter)],
        "citation": "chapter + paragraph (carroll-looking-glass:ch4.7)",
        "honesty": "Gutenberg's transcription (first published 1871); its capitals stand for Carroll's italics, "
                   "and the chess diagram and preface are not in it. Lines of verse are parted by \" / \"",
    },
    "baum-wonderful-wizard-of-oz": {
        "title": "The Wonderful Wizard of Oz", "author": "L. Frank Baum", "verse": True,
        "source_note": "Project Gutenberg #55 by way of the GITenberg mirror",
        "files": [{"start_at": r"^Introduction$", "start_min_line": 40, "stop_at": r"^End of Project Gutenberg"}],
        "heads": [(r"^Introduction$", lambda m, st: {"label": "Introduction", "key": "intro"}),
                  (r"^(\d{1,2})\.\s+([A-Z].+)$", _cc_chapter)],
        "citation": "chapter + paragraph (baum-wonderful-wizard-of-oz:ch4.7)",
        "honesty": "Gutenberg's transcription (first published 1900)",
    },
    "pyle-king-arthur": {
        "title": "The Story of King Arthur and His Knights", "author": "Howard Pyle",
        "source_note": "Project Gutenberg #60184 by way of the GITenberg mirror",
        "files": [{"start_at": r"^Foreword\.$", "stop_at": r"^End of the Project Gutenberg|^Transcriber.s [Nn]ote"}],
        "scrub": [r"\[Illustration[^\]]*\]", r"\[Sidenote:[^\]]*\]", r"(?m)^[ \t]*\*(?:[ \t]+\*)+[ \t]*$",
                  r"(?m)^Contents\.?[ \t]*$.*?(?=^[ \t]*Prologue\.)", r"[_=]"],
        "heads": [(r"^(Foreword|Prologue|Conclusion|CONCLUSION)\.?$", _ka_front),
                  (r"^PART ([IVX]+)$", _ka_part),
                  (r"^Chapter ([A-Z][a-z]+)\.$", _ka_chapter)],
        "citation": "book.part.chapter + paragraph (pyle-king-arthur:2.1.3.5); each chapter's own heading is "
                    "unit .0, marked heading: true; chapter 0 is what opens a Part",
        "honesty": "Gutenberg's transcription of the 1903 first edition; italics are not carried, and Pyle's "
                   "marginal summaries (sidenotes) and his picture titles are not ingested",
    },
    "stevenson-kidnapped": {
        "title": "Kidnapped", "author": "Robert Louis Stevenson", "verse": True, "title_case": True,
        "source_note": "Project Gutenberg #421 by way of the GITenberg mirror",
        "files": [{"start_at": r"^CHAPTER I$", "stop_at": r"^End of the Project Gutenberg"}],
        "heads": [(r"^CHAPTER ([IVXL]+)$", _cc_chapter_alone)],
        "citation": "chapter + paragraph (stevenson-kidnapped:ch4.7)",
        "honesty": "Gutenberg's transcription (first published 1886); Mrs. Stevenson's preface and the "
                   "dedication are not ingested",
    },
    "defoe-robinson-crusoe": {
        "title": "Robinson Crusoe", "author": "Daniel Defoe",
        "scrub": [r"_"],
        "source_note": "Project Gutenberg #521 (from the Seeley, Service edition, 1919) by way of the GITenberg mirror",
        "files": [{"start_at": r"^CHAPTER I\W+START IN LIFE$",
                   "stop_at": r"^\*\*\* ?END OF THE PROJECT GUTENBERG"}],
        "heads": [(r"^CHAPTER ([IVXL]+)\W+([A-Z].+)$", _cc_chapter)],
        "citation": "chapter + paragraph (defoe-robinson-crusoe:ch4.7)",
        "honesty": "Gutenberg's transcription of the first part (1719), in the modern chapters of the Seeley "
                   "edition: Defoe's own book has no chapters",
    },
}

def convert_divided(paths, slug, cfg):
    raws, kept, total = [], 0, 0
    contents = []
    for path, fc in zip(paths, cfg["files"]):
        raw = strip_boilerplate(open(path, encoding="utf-8", errors="replace").read()).replace("\r", "")
        if cfg.get("contents") and not contents:
            contents = _q_contents(raw, *cfg["contents"])
        lines = raw.splitlines()
        total += len(lines)
        lo = next(i for i, ln in enumerate(lines)
                  if i + 1 >= fc.get("start_min_line", 0) and re.match(fc["start_at"], ln.strip()))
        hi = len(lines)
        if fc.get("stop_at"):
            hi = next((i for i in range(lo + 1, len(lines)) if re.match(fc["stop_at"], lines[i].strip())), hi)
        kept += hi - lo
        raws.append("\n".join(lines[lo:hi]))
    text = "\n\n".join(raws)
    for pat in cfg.get("scrub", []):          # to nothing, not a space: "asphodel [1301]." must read "asphodel."
        text = re.compile(pat, re.S).sub("", text)
    for pat, rep in cfg.get("rewrite", []):
        text = re.compile(pat).sub(rep, text)
    heads = [(re.compile(rx), fn) for rx, fn in cfg["heads"]]
    head_max = cfg.get("head_max", 90)
    st = {"contents": contents}
    units, label, key, pnum, mute, title_next, rubric_next = [], None, None, 0, False, False, False
    for para in re.split(r"\n\s*\n", text):
        p = re.sub(r"\s+", " ", para).strip()
        if not p:
            continue
        if cfg.get("verse"):                  # a paragraph every line of which is indented is verse: keep its lines
            vs = [ln for ln in para.split("\n") if ln.strip()]
            if len(vs) > 1 and not vs[0].lstrip().startswith("*") and all(re.match(r"^[ \t]{2,}\S", ln) for ln in vs):
                p = " / ".join(re.sub(r"\s+", " ", ln).strip() for ln in vs)
        hit = None
        if len(p) <= head_max:
            for rx, fn in heads:
                m = rx.match(p)
                if m:
                    hit = fn(m, st)
                    if hit is not None:
                        break
        if hit == "drop":
            continue
        if isinstance(hit, dict) and hit.get("mute"):
            mute = True
            continue
        if isinstance(hit, dict):
            label, key, pnum, mute = hit["label"], hit["key"], 0, False
            st.pop("where", None)
            title_next = bool(hit.get("title_next"))
            rubric_next = bool(hit.get("rubric_next"))
            if hit.get("emit"):
                units.append({"id": f"{slug}:{key}.0", "ref": f"{label}, rubric", "text": hit["emit"],
                              "heading": True, "links": []})
            continue
        if mute or key is None:
            continue
        if title_next:
            label, title_next = f"{label}: {_cc_title(p) if cfg.get('title_case') else p.rstrip('.')}", False
            continue
        if rubric_next:
            units.append({"id": f"{slug}:{key}.0", "ref": f"{label}, rubric", "text": p,
                          "heading": True, "links": []})
            rubric_next = False
            continue
        pnum += 1
        where = cfg["where"](p, st) if cfg.get("where") else None
        ref = f"{label}, {where}" if where else f"{label}, par. {pnum}"
        units.append({"id": f"{slug}:{key}.{pnum}", "ref": ref, "text": p, "links": []})
    digest = hashlib.sha256(" ".join(sha256(x) for x in paths).encode("ascii")).hexdigest() \
        if len(paths) > 1 else sha256(paths[0])
    return {"slug": slug, "title": cfg["title"], "author": cfg["author"],
            "source": {"path": [os.path.relpath(x, CORPUS) for x in paths] if len(paths) > 1
                       else os.path.relpath(paths[0], CORPUS),
                       "format": "gutenberg-txt", "sha256": digest, "note": cfg["source_note"]},
            "scheme": {"apparatus": f"body cut by QUEUE_BOOKS: kept {kept} of {total} source lines "
                                    f"(front matter, contents, notes and back matter are not the work)",
                       "citation": cfg["citation"], "resolution": "paragraph", "honesty": cfg["honesty"]},
            "units": units}

# ---------------------------------------------------------------- scans (archive.org OCR)
# Alfred J. Church's "for Boys and Girls" Homer (2026-10-16) exists only as library scans. Their OCR
# text carries every printed page's furniture: a page number, a running head in capitals (the book's
# title on one page, the chapter's on the facing one), plate captions in capitals, and scanner specks.
# The rules, in order:
#   - the work starts at the first "CHAPTER" line (everything before is title page, Contents, plates);
#   - a "CHAPTER <n>" line opens a chapter the FIRST time that number is seen; its title is the lines
#     in capitals that follow it, up to the first line with a lower-case letter, another CHAPTER line,
#     or the book's own running head (any line naming "BOYS" or "GIRLS"). A repeat of the same number
#     (the half-title and the plate pages print the heading twice more) is skipped;
#   - `extra_heads` names unnumbered sections ("THE END OF TROY"), opened the same way;
#   - every other line with no lower-case letter is furniture and is dropped: page numbers, running
#     heads, captions, specks. So is a line of four characters or fewer without two letters together;
#   - paragraphs end at a blank line, and also at a line that ends a sentence while falling well short
#     of the measure (under 3/4 of the median line): the scan's text often runs a page's paragraphs
#     together with no blank line between them, and a paragraph's last line is the short one;
#   - a heading's OCR specks (a trailing "*" or "»") are trimmed, and `heading_fixes` mends a misread
#     word in a heading only (the text itself is left as read);
#   - paragraphs are the blocks that remain. A page break cuts paragraphs mid-sentence, so a
#     block that does not end a sentence (. ! ? or a closing quote or bracket) is joined to the next;
#   - a line ending in "-" before a lower-case letter is a word broken at the margin and is rejoined.
# What this cannot do (stated in the book's honesty field): correct the OCR's own misreadings, keep a
# real one-word line in capitals ("O!"), or tell a paragraph that ends exactly at a page's foot from one
# the page break cut. It is unproofread OCR and says so.
RE_OCR_CHAPTER = re.compile(r"^CHAPTER\s+([IVXLC1l]+)\s*\.?$")

def _ocr_join(lines):
    out = ""
    for ln in lines:
        ln = re.sub(r"\s+", " ", ln).strip()
        if not ln:
            continue
        if out.endswith("-") and ln[:1].islower():
            out = out[:-1] + ln
        else:
            out = (out + " " + ln) if out else ln
    return out

def convert_archive_ocr_prose(path, slug, title, author, ident, extra_heads=(), heading_fixes=None):
    raw = open(path, encoding="utf-8", errors="replace").read()
    lines = raw.splitlines()
    start = next((i for i, l in enumerate(lines) if RE_OCR_CHAPTER.match(re.sub(r"\s+", " ", l.strip()))), 0)
    body = sorted(len(re.sub(r"\s+", " ", l.strip())) for l in lines[start:] if re.search(r"[a-z].*[a-z].*[a-z]", l))
    short = 0.75 * body[len(body) // 2] if body else 0
    TERMINAL = re.compile(r"[.!?\"\u201d\u2019')\]]$")
    def fix_heading(t):
        t = re.sub(r"[^A-Za-z]+$", "", t).strip()
        for bad, good in (heading_fixes or {}).items():
            t = re.sub(rf"\b{re.escape(bad)}\b", good, t)
        return t
    extras = {re.sub(r"\s+", " ", h).upper(): h for h in extra_heads}
    divisions, seen = [], set()      # [ (label, key, [paragraph blocks]) ]
    block, blocks = [], None
    i, dropped = start, 0
    def flush():
        nonlocal block
        if block and blocks is not None:
            blocks.append(block)
        block = []
    while i < len(lines):
        s = re.sub(r"\s+", " ", lines[i].strip())
        m = RE_OCR_CHAPTER.match(s)
        if m or s.upper() in extras:
            flush()
            if m:
                num = sh_roman(m.group(1).replace("1", "I").replace("l", "I"))
                tag = f"ch{num}"
            else:
                tag = re.sub(r"[^a-z]+", "-", s.lower()).strip("-")
            j, tparts = i + 1, []
            if m:
                while j < len(lines):
                    t = re.sub(r"\s+", " ", lines[j].strip())
                    if not t:
                        j += 1; continue
                    if re.search(r"[a-z]", t) or RE_OCR_CHAPTER.match(t) or re.search(r"BOYS|GIRLS", t):
                        break
                    tparts.append(t); j += 1
            if tag not in seen:
                seen.add(tag)
                if m:
                    tt = fix_heading(_title_case(" ".join(tparts)))
                    label = f"Chapter {sh_roman_to_str(num)}: {tt}" if tt else f"Chapter {sh_roman_to_str(num)}"
                else:
                    label = _title_case(extras[s.upper()])
                blocks = []
                divisions.append((label, tag, blocks))
            i = j if m else i + 1
            continue
        if not s:
            flush()
        elif not re.search(r"[a-z]", s) or (len(s) <= 4 and not re.search(r"[A-Za-z]{2}", s)):
            dropped += 1                  # page number, running head, caption, speck
        else:
            block.append(s)
            if TERMINAL.search(s) and len(s) < short:
                flush()                   # a short last line: the paragraph ends here
        i += 1
    flush()
    units = []
    for label, key, bl in divisions:
        paras = []
        for b in bl:
            text = _ocr_join(b)
            if paras and (not TERMINAL.search(paras[-1]) or text[:1].islower()):
                paras[-1] = _ocr_join([paras[-1], text])   # a page break cut this paragraph
            else:
                paras.append(text)
        for n, p in enumerate(paras, 1):
            units.append({"id": f"{slug}:{key}.{n}", "ref": f"{label}, par. {n}", "text": p, "links": []})
    return {"slug": slug, "title": title, "author": author,
            "source": {"path": os.path.relpath(path, CORPUS), "format": "archive-ocr",
                       "archive_id": ident, "sha256": sha256(path)},
            "scheme": {"apparatus": f"page furniture removed by rule ({dropped} lines: page numbers, running heads, "
                                    f"plate captions, scanner specks); paragraphs cut by page breaks rejoined",
                       "citation": "chapter + paragraph", "resolution": "paragraph",
                       "honesty": f"UNPROOFREAD OCR of a library scan (archive.org {ident}): the scanner's misreadings "
                                  f"stand; a paragraph that ended exactly at a page's foot may be joined to the next "
                                  f"or vice versa; chapter headings read from the scan, paragraph running within chapter"},
            "units": units}

def convert_unscanned(path, slug, title, author, ident):
    """A scan the Unscanner (unscanner/, 2026-10-16) re-read: its units.json, copied into the corpus
    with `python3 -m unscanner run <slug> --to-corpus`. Preferred over the Archive's djvu text when
    present, because its paragraphs come from the printed indentation rather than a guess, and each
    unit names the scan pages and printed page labels it came from. The scheme and honesty fields are
    the Unscanner's own, carried through unchanged."""
    book = json.load(open(path, encoding="utf-8"))
    units = [{"id": u["id"], "ref": u["ref"], "text": u["text"], "links": u.get("links", []),
              "pages": u.get("pages", []), "printed": u.get("printed", [])} for u in book["units"]]
    src = dict(book.get("source", {}))
    src.update({"path": os.path.relpath(path, CORPUS), "format": "unscanner", "archive_id": ident,
                "sha256": sha256(path)})
    scheme = book["scheme"]
    # A collated text (2026-11-03, pipeline/collate_church_homer.py): the same units, same ids, their
    # words voted against other scans of the book and read on the page image where the scans disagree.
    # Committed beside the shipped working text; preferred when present and made from this very file.
    coll = os.path.join(HERE, "..", "data", "unscanned", slug + ".collated.json")
    if os.path.exists(coll):
        cb = json.load(open(coll, encoding="utf-8"))
        if cb["source"]["base"].get("unpacked_sha256") == src["sha256"]:
            units = [{k: u[k] for k in ("id", "ref", "text", "links", "pages", "printed", "notes")
                      if k in u} for u in cb["units"]]
            st = cb["stats"]
            pl = st["places"]
            wits = ", ".join(f"{w['siglum']} {w['archive_id']}" for w in cb["source"]["witnesses"])
            scheme = dict(scheme)
            scheme["apparatus"] = (
                scheme["apparatus"] + f"; then COLLATED word by word against {len(cb['source']['witnesses'])} "
                f"OCR readings of the same and other pre-1931 printings ({wits}): {pl.get('witnesses', 0)} "
                f"places take the witnesses' shared reading, {pl.get('read', 0)} are read on the page image, "
                f"{pl.get('base', 0)} keep the base; names in their printed marked forms; footnotes taken "
                "out of the running text into the paragraph's notes (data/unscanned/README.md)")
            scheme["honesty"] = (
                f"COLLATED OCR, not proofread line by line: a misreading every scan shares stands, and "
                f"stops and commas are the base OCR's (only words, case and quotation marks are voted); "
                f"{len(book['units']) - len(units)} units that held only a heading, a footnote (now in its paragraph's notes) or plate junk are "
                "dropped, every other id kept; each unit names its scan pages and printed page labels")
            src.update({"collated": os.path.relpath(coll, os.path.join(HERE, "..")),
                        "collated_sha256": sha256(coll), "sha256": sha256(coll)})
    return {"slug": slug, "title": title, "author": author, "source": src, "scheme": scheme,
            "units": units}

def convert_voted(path, slug):
    """A text voted from several scans of one printing (pipeline/vote_scans.py, 2027-01-02): the document as
    shipped, its scheme, rights, scan leaves and footnotes carried through."""
    book = json.load(open(path, encoding="utf-8"))
    src = {**book["source"], "path": os.path.relpath(path, CORPUS), "sha256": sha256(path)}
    return {"slug": slug, "title": book["title"], "author": book["author"], "lang": "en", "source": src,
            "scheme": {"citation": "chapter + paragraph", "resolution": "paragraph", **book["scheme"]},
            "rights": book["rights"], "units": [{"links": [], **u} for u in book["units"]]}

def sh_roman_to_str(n):
    vals = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"),
            (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, r in vals:
        while n >= v:
            out += r; n -= v
    return out

RE_CONTENTS_HEAD = re.compile(r"^\s*(TABLE OF )?CONTENTS\.?\s*$", re.I | re.M)
# A number or roman numeral is stripped from either end of a Contents line
# ONLY when something separates it from the title. Until 2026-10-02 neither
# end asked: the tail took any run of lower-case c/i/l/v/x as a roman page
# number, so "The Mice in Council" became "The Mice in Coun" and the body
# heading was never matched; the head, case-insensitive, took any leading run
# of I/V/X/L/C as a chapter number ("Civilization" -> "zation", "Civic" ->
# nothing). Now a numeral must be well formed and stand apart (a space, a
# stop, a bracket or a dash). Fixing it CAN move the chapter boundaries, and so
# the unit ids, of a book built from its own Contents: needs Adam's ruling
# (rule 3). Measured 0 ids moved in the 36 committed books
# (docs/review/2026-10-02-contents-key-ids.md); uncommitted shelves do move.
_ROMAN = r"(?=[ivxlc])c{0,3}(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})"   # a well-formed numeral, 1-399
RE_CONTENTS_NUM = re.compile(rf"^(?:CHAPTER|CHAP\.)?\s*(?:(?:{_ROMAN}|\d+)(?=[\s.:)\-–—]|$))?\s*[.:)\-–—]?\s*", re.I)
RE_CONTENTS_TAIL = re.compile(rf"(?:[\s.~_*·…]+(?:\d+|{_ROMAN}))?[\s.~_*·…]*$")
# The rule before 2026-10-02, kept so contents_key_diff.py can show what the
# fix moves. Not used by any build.
RE_CONTENTS_NUM_OLD = re.compile(r"^(?:CHAPTER|CHAP\.)?\s*(?:[IVXLC]+|\d+)?\s*[.:)]?\s*", re.I)
RE_CONTENTS_TAIL_OLD = re.compile(r"[\s.~_*·…]*(?:\d+|[ivxlc]+)?\s*$")
# The one-line fallback: a short paragraph with no lower-case letters and at
# least three capitals in a row (ESSAY TITLES, CHAPTER I, THE BLUE CROSS).
CAPS_HEADING = r"(?=[^a-z]*[A-Z]{3})[^a-z]{3,88}"

def _contents_key(line, old=False):
    num, tail = (RE_CONTENTS_NUM_OLD, RE_CONTENTS_TAIL_OLD) if old else (RE_CONTENTS_NUM, RE_CONTENTS_TAIL)
    t = num.sub("", line.strip(), count=1)
    t = tail.sub("", t).strip(" .:-—")
    return t

def contents_chapre(path, old=False):
    """Heading regex for a Gutenberg prose book, read from the book's OWN
    Contents: an essay collection prints its titles in title case in the body
    ("The Meaning of Mock Turkey") and in capitals in the Contents, so no
    single house regex finds them all. Every Contents entry becomes an
    alternative (case-insensitive, any numbering, any trailing page number or
    leader), unioned with CAPS_HEADING. No Contents -> CAPS_HEADING alone."""
    raw = strip_boilerplate(open(path, encoding="utf-8", errors="replace").read())
    m = RE_CONTENTS_HEAD.search(raw)
    keys = []
    if m:
        blank_run = 0
        for line in raw[m.end():].splitlines()[:400]:
            if not line.strip():
                blank_run += 1
                if blank_run >= 4 and keys:
                    break
                continue
            blank_run = 0
            if len(line.strip()) > 80 and keys and not re.search(r"\d\s*$", line):
                break     # ran off the end of the Contents into running prose
            k = _contents_key(line, old)
            if k.upper() in ("PAGE", "CHAPTER", "CONTENTS") or not re.search(r"[A-Za-z]{3}", k):
                continue
            if 3 <= len(k) <= 80:
                keys.append(k)
    alts = sorted({re.escape(k).replace(r"\ ", r"\s+") for k in keys}, key=len, reverse=True)
    body = f"(?:CHAPTER\\s+|CHAP\\.\\s+)?(?:[IVXLC]+|\\d+)?\\s*[.:)]?\\s*(?:{'|'.join(alts)})[\\s.~_*]*$"
    return f"(?i:{body})|(?-i:{CAPS_HEADING}$)" if alts else f"{CAPS_HEADING}$"

RE_SH_ACT = re.compile(r"^ACT\s+([IVXL]+)", re.I)
RE_SH_SCENE = re.compile(r"^SCENE\s+([IVXL0-9]+)", re.I)
# The class must admit the CURLY apostrophe (U+2019) and the semicolon. Until
# 2026-09-07 it held only the ASCII apostrophe, so five real plays were never
# detected at all and their text was filed under whichever play preceded them:
# ALL'S WELL, LOVE'S LABOUR'S LOST, A MIDSUMMER NIGHT'S DREAM, THE WINTER'S TALE
# (curly apostrophe) and TWELFTH NIGHT; OR, WHAT YOU WILL (semicolon).
RE_SH_PLAY = re.compile("^[A-Z][A-Z0-9 ,;.'’&-]{5,70}$")
SH_NOTPLAY = re.compile(r"^(ACT|SCENE|CONTENTS|DRAMATIS|PROLOGUE|EPILOGUE|CHORUS|"
                        r"THE END|FINIS|INDUCTION|PERSONS|THE PERSONS)\b", re.I)

# What an editor does NOT give a line number to: the speaker's name, and a
# stage direction. Counting those put "To be, or not to be" at line 86 when
# every printed edition calls it 3.1.56 — a citation that looks exact and is
# thirty lines wrong, which is worse than no line number at all.
RE_SH_SPEAKER = re.compile(r"^[A-Z][A-Z0-9 ,'’.-]{0,31}\.$")
RE_SH_STAGE = re.compile(r"^\[|^(Enter|Exit|Exeunt|Re-enter|Alarum|Flourish|"
                         r"Sennet|Retreat|Manet)\b")
def sh_numbered(t):
    """True if this line takes a line number."""
    return not (RE_SH_SPEAKER.match(t) or RE_SH_STAGE.match(t))

# A row of a play's own contents table, not a division of the play itself.
RE_SH_CONTENTS_ROW = re.compile(
    r"^(Contents|ACT\b|INDUCTION\b|PROLOGUE\b|EPILOGUE\b|Scene\b)", re.I)
RE_SH_DRAMATIS = re.compile(r"^(Dramatis\s+Person|DRAMATIS\s+PERSON)", re.I)

SH_ROMAN = [("XL",40),("X",10),("IX",9),("V",5),("IV",4),("I",1)]
def sh_roman(r):
    """Roman numeral -> int, for act and scene numbers. Returns 0 if unreadable."""
    r = (r or "").upper().strip()
    if r.isdigit(): return int(r)
    total, i = 0, 0
    vals = {"I":1,"V":5,"X":10,"L":50,"C":100}
    while i < len(r):
        if r[i] not in vals: return 0
        if i+1 < len(r) and r[i+1] in vals and vals[r[i+1]] > vals[r[i]]:
            total += vals[r[i+1]] - vals[r[i]]; i += 2
        else:
            total += vals[r[i]]; i += 1
    return total

# Regnal numbers, so the histories slug as scholars name them.
SH_REGNAL = {"second":"ii","third":"iii","fourth":"iv","fifth":"v",
             "sixth":"vi","eighth":"viii"}
# NOT "the comedy of": stripping it leaves "errors", which names nothing.
SH_STRIP = [r"^the tragedy of ", r"^the tragedie of ",
            r"^the life and death of ", r"^the life of ", r"^the history of ",
            r"^the famous history of the life of ", r"^the "]

SH_SMALL = {"a", "an", "and", "as", "at", "but", "by", "for", "from", "if",
            "in", "into", "nor", "of", "on", "or", "the", "to", "upon", "with"}

def sh_titlecase(s):
    """ALL'S WELL THAT ENDS WELL -> All's Well That Ends Well.

    str.title() capitalises the letter after an apostrophe, so it produced
    "All'S Well", "Love'S Labour'S Lost" and "The Winter'S Tale". Not merely a
    heading: a play's name is in the ref of every one of its units, so the
    error reached search results and copied citations too.
    """
    words = re.sub(r"\s+", " ", (s or "").strip().lower()).split()
    out = []
    for i, w in enumerate(words):
        small = w.strip(",;:.") in SH_SMALL
        if 0 < i < len(words) - 1 and small:
            out.append(w)
        else:
            out.append(re.sub(r"^([a-z\u00e0-\u00ff])",
                              lambda m: m.group(1).upper(), w))
    return " ".join(out)

def sh_manifest(lines):
    """The works this book says it contains, in order, from its own front
    Contents -- 38 plays and 6 poems.

    THIS IS THE CHECK THAT WAS MISSING. The Sonnets sit before the first play
    and have no Contents block of their own, so nothing recognised them as a
    work: flush() returns early while no work is open, and all 154 were
    dropped. No error, no warning, and the book still looked right because the
    38 plays were all present. A parser that can silently lose a sixth of its
    source needs a manifest to be checked against, and the book carries one.
    """
    # EVERY play carries its own "Contents" block too, listing "ACT I" and
    # "Scene I." -- so take the first Contents whose entries are work TITLES
    # rather than act and scene rows. Without that the guard read a play's
    # table as the book's manifest and failed the offline fixture.
    for start in [i for i, l in enumerate(lines) if l.strip() == "Contents"]:
        out = []
        for l in lines[start + 1:start + 90]:
            t = l.strip()
            if not t:
                if out:
                    break
                continue
            out.append(t)
        if len(out) >= 5 and not any(RE_SH_CONTENTS_ROW.match(t) for t in out):
            return out
    return []

RE_SH_SECTION = re.compile(r"^(\d{1,3}|[IVXL]{1,6})$")
RE_SH_ENDMARK = re.compile(r"^(THE END|FINIS|THE END\.|FINIS\.)$", re.I)

# Venus and Adonis carries the printed edition's marginal line numbers inside
# the text -- "Saith that the world hath ending with thy life.     12" -- on
# 196 of its 204 stanzas. Left in, they corrupt the line for reading, copying,
# search and the vocabulary digest alike.
# The lookbehind is load-bearing: without it this also ate the SONNET
# NUMBERS, which are themselves an indented bare numeral on a line of
# their own, and all 154 sonnets silently merged into one continuous
# 2,308-line poem. A marginal number only counts as one when the line
# has text in front of it.
RE_SH_MARGIN = re.compile(r"(?<=\S)\s{3,}\d{1,4}\s*$")

def _sh_blocks(lines):
    """Blank-line-separated blocks: a stanza, a sonnet, a paragraph."""
    out, cur = [], []
    for l in lines:
        if l.strip():
            cur.append(RE_SH_MARGIN.sub("", l).strip())
        elif cur:
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out

def _sh_allcaps(t):
    return t.upper() == t and bool(re.search(r"[A-Z]", t))

def _sh_poem_start(blocks):
    """The block where the poem proper begins, so Lucrece line 1 is "From the
    besieged Ardea all in post" and not the first line of its dedication.

    Measured across all six poems: the prose apparatus is hard-wrapped and runs
    to 71 characters, while no verse line in any of them exceeds 56. So a block
    whose longest line passes 58 is prose, and the poem starts at the first
    verse-shaped block of three or more lines that follows the last prose seen
    SO FAR (not the last prose anywhere -- some verse later in the Sonnets runs
    long, which made a whole-poem scan pick block 199 of Venus) and that does
    not open with an ALL-CAPS heading: TO THE RIGHT HONOURABLE, THE ARGUMENT.,
    VENUS AND ADONIS.
    """
    last_prose = -1
    for i, bl in enumerate(blocks):
        if max(len(x) for x in bl) > 58:
            last_prose = i
            continue
        if len(bl) >= 3 and not _sh_allcaps(bl[0]) and i > last_prose:
            return i
    return 0

def convert_sh_poem(lines, slug, title, book="shakespeare"):
    """One of the six poems, as its own work.

    Sections where the text numbers them (the 154 sonnets; the Passionate
    Pilgrim's I-XX); otherwise one continuous run of numbered verse lines.
    Dedications and arguments are kept as unnumbered apparatus so they cannot
    shift the line numbers of the poem they precede.
    """
    blocks = _sh_blocks(lines)
    start = _sh_poem_start(blocks)
    units, section, label, lineno, appar = [], 0, None, 0, 0
    for i, bl in enumerate(blocks):
        if len(bl) == 1 and RE_SH_SECTION.match(bl[0]):
            label = bl[0]
            section = sh_roman(bl[0])
            lineno = 0
            continue
        # Gutenberg's end markers are not lines of the poem. Left in, "THE END"
        # became line 15 of Sonnet 154, which has fourteen.
        if len(bl) == 1 and RE_SH_ENDMARK.match(bl[0]):
            continue
        text = "\n".join(bl)
        # A lone ALL-CAPS line inside a poem is a heading, not a line of verse:
        # "THRENOS" was being numbered, which made The Phoenix and the Turtle
        # 68 lines long where it is 67. Kept as text, excluded from the count.
        if i >= start and len(bl) == 1 and _sh_allcaps(bl[0]):
            appar += 1
            units.append({
                "id": "%s:%s.%d.%ds%d" % (book, slug, section, lineno, appar),
                "ref": title, "text": text, "lines": None,
                "kind": "heading", "links": []})
            continue
        if i < start:
            appar += 1
            units.append({
                "id": "%s:%s.%d.%ds%d" % (book, slug, section, lineno, appar),
                "ref": title, "text": text, "lines": None,
                "kind": "apparatus", "links": []})
            continue
        first = lineno + 1
        lineno += len(bl)
        if slug == "sonnets" and section:
            ref = "Sonnet %d" % section
        elif label:
            ref = "%s, %s" % (title, label)
        else:
            # "l. 145" and not ", l." -- the scholarly abbreviation for a line
            # collides with the Roman numeral L (fifty), so the reader's table
            # of contents read "A Lover's Complaint, l" as a numbered division
            # and stopped trimming there. A bare number cites just as well.
            ref = "%s, %d" % (title, first)
        units.append({
            "id": "%s:%s.%d.%d" % (book, slug, section, first),
            "ref": ref, "text": text, "lines": [first, lineno], "links": []})
    return units

def sh_play_slug(title):
    """A stable, readable slug per play, derived from the title itself rather
    than from a hand-written abbreviation table (which would be one more thing
    to get wrong). 'The Tragedy Of Macbeth' -> macbeth; 'The First Part Of King
    Henry The Fourth' -> henry-iv-1."""
    t = re.sub(r"\s+", " ", title.strip().lower()).replace("’", "'")
    m = re.match(r"^the (first|second|third) part of (?:king )?henry the (\w+)", t)
    if m:
        part = {"first":"1","second":"2","third":"3"}[m.group(1)]
        return "henry-%s-%s" % (SH_REGNAL.get(m.group(2), m.group(2)), part)
    m = re.match(r"^(?:the life (?:and death )?of )?king (henry|richard|john)"
                 r"(?: the (\w+))?", t)
    if m:
        reg = SH_REGNAL.get(m.group(2) or "", m.group(2) or "")
        if not reg:                      # King John: no regnal number
            return "king-%s" % m.group(1)
        return ("%s-%s" % (m.group(1), reg)).strip("-")
    for pat in SH_STRIP:
        t2 = re.sub(pat, "", t)
        if t2 != t: t = t2; break
    t = t.split(",")[0].split(";")[0]
    t = re.sub(r"[^a-z0-9 ]", "", t)
    return re.sub(r"\s+", "-", t.strip())[:40] or "untitled"

def convert_shakespeare(path, slug="shakespeare"):
    """Complete Works (Gutenberg 100): play -> act -> scene -> speech-block,
    with the verse LINEATION PRESERVED and each block carrying its line range.

    Before 2026-09-07 this joined every line of a speech with a space, so
    "To be, or not to be" was stored as one 1,505-character prose paragraph and
    0 of 38,434 units contained a newline. The source has perfect lineation;
    the parser was destroying it. Line numbers are therefore never IN the text
    — they are a property of the line, rendered in a gutter, so a reader copies
    the poem and gets the poem.

    A play heading is an ALL-CAPS line followed, past blanks, by a line reading
    exactly "Contents". That is what separates a real title from a Dramatis
    Personae entry (A COURTESAN, BANDITTI, PRIEST, SHERIFF OF WILTSHIRE were all
    previously admitted as plays) and from the table of contents at the front.
    """
    raw = strip_boilerplate(open(path, encoding="utf-8", errors="replace").read())
    lines = raw.splitlines()

    # The book's own front Contents is the manifest: 38 plays and 6 poems. The
    # poems are found here rather than in the main loop, because the loop's
    # test for a work is "an ALL-CAPS line with a Contents block after it" and
    # NOT ONE OF THE SIX POEMS HAS ONE. The Sonnets were therefore dropped
    # outright and the other five were swallowed by whatever play preceded
    # them -- all of A Lover's Complaint, The Passionate Pilgrim, The Phoenix
    # and the Turtle, The Rape of Lucrece and Venus and Adonis were filed as
    # lines of The Winter's Tale, Act V Scene iii.
    manifest = sh_manifest(lines)
    man_slugs = [sh_play_slug(t) for t in manifest]
    poem_at, expect = {}, 0
    if manifest:
        # Candidates are taken IN MANIFEST ORDER. A cast list can hold a line
        # that slugs to a real work -- Richard II's Dramatis Personae opens
        # with "KING RICHARD THE SECOND" -- and an order-checked gate rejects
        # it, because that work has already been taken.
        man_end = next(i for i, l in enumerate(lines) if l.strip() == "Contents") \
                  + len(manifest)
        starts = []
        for i, line in enumerate(lines):
            if i <= man_end or expect >= len(man_slugs):
                continue
            t = line.strip()
            if not RE_SH_PLAY.match(t) or t.endswith(".") or SH_NOTPLAY.match(t):
                continue
            if sh_play_slug(t) != man_slugs[expect]:
                continue
            starts.append((i, man_slugs[expect], sh_titlecase(t)))
            expect += 1
        for n, (i, sl, title) in enumerate(starts):
            end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
            # A play has acts; a poem does not. That is the whole distinction,
            # and it is read from the text rather than from a list of titles.
            if not any(RE_SH_ACT.match(x.strip()) for x in lines[i + 1:end]):
                poem_at[i] = (sl, title, end)

    units = []
    skip_until = -1
    play = playslug = None
    act = scene = None
    act_n = scene_n = 0
    lineno = 0                    # running line within the current scene
    buf = []                      # [(lineno, text)]
    nonlocal_stage = [0]          # stage directions seen, for their ids
    in_contents = False           # inside a play's own table of contents
    contents_run = 0              # lines consumed by it, as a safety cap

    def ref_now():
        r = play
        if act: r += ", Act %s" % act
        if scene: r += " Sc. %s" % scene
        return r

    def flush():
        nonlocal buf
        rows = [(n, t) for n, t in buf if t]
        buf = []
        if not rows or not playslug:
            return
        text = "\n".join(t for _, t in rows)
        numbered = [n for n, _ in rows if n]
        if not numbered:
            # A stage direction standing alone. It takes no line number, but it
            # is still text and must stay findable — dropping it would quietly
            # delete "Enter Hamlet." and 5,000 like it from the corpus.
            nonlocal_stage[0] += 1
            units.append({
                "id": "%s:%s.%d.%d.%ds%d" % (slug, playslug, act_n, scene_n,
                                             lineno, nonlocal_stage[0]),
                "ref": ref_now(), "text": text, "lines": None,
                "kind": "stage", "links": []})
            return
        first, last = numbered[0], numbered[-1]
        units.append({
            "id": "%s:%s.%d.%d.%d" % (slug, playslug, act_n, scene_n, first),
            "ref": ref_now(), "text": text,
            "lines": [first, last],          # the range, for the citation
            "links": []})

    for i, line in enumerate(lines):
        if i < skip_until:
            continue
        if i in poem_at:
            # Emit the poem HERE, in source order, rather than appending all
            # six at the end -- the Sonnets come before the first play.
            flush()
            p_slug, p_title, p_end = poem_at[i]
            units.extend(convert_sh_poem(lines[i + 1:p_end], p_slug, p_title, slug))
            play = playslug = None
            act = scene = None
            act_n = scene_n = lineno = 0
            skip_until = p_end
            continue
        t = line.strip()

        # Each play opens with its own table of contents, whose entries read
        # "ACT V" and "Scene II" and were being consumed as real act/scene
        # markers. The front matter then inherited the LAST act and scene in
        # the table, and its units collided with the real Act V Scene II later
        # in the play — 263 duplicate ids across 38 plays. Skip the table.
        if in_contents:
            contents_run += 1
            # The table ends at the cast list. Not at "the first line that isn't
            # a contents row": plays differ, and Antony puts each scene's title
            # on the line AFTER its "Scene I." — which ended the block early and
            # emitted the whole table as text.
            # Ends at the cast list. Verified 2026-09-08: all 38 plays carry a
            # "Dramatis Personae" block within 220 lines of their heading, so
            # this terminator is sufficient; the 200-line cap is the seatbelt.
            # (Ending on the first speaker label instead looks tempting and is
            # wrong: Romeo's table trips it early and emits the cast heading as
            # a unit at 5.3.1, colliding with the real Act V Scene III.)
            if RE_SH_DRAMATIS.match(t) or contents_run > 200:
                in_contents = False   # fall through and treat this line normally
            else:
                continue

        am = RE_SH_ACT.match(t)
        if am:
            flush(); act, act_n = am.group(1), sh_roman(am.group(1))
            scene, scene_n, lineno = None, 0, 0
            continue
        sm = RE_SH_SCENE.match(t)
        if sm:
            flush(); scene, scene_n = sm.group(1), sh_roman(sm.group(1))
            lineno = 0; nonlocal_stage[0] = 0
            continue
        if (RE_SH_PLAY.match(t) and not t.endswith(".") and not SH_NOTPLAY.match(t)):
            # A play's own heading is followed by its Contents block. The TOC at
            # the front is followed by more titles; a Dramatis entry by more names.
            ahead = [x.strip() for x in lines[i + 1:i + 9]]
            if any(x == "Contents" for x in ahead):
                flush()
                play, act, scene = sh_titlecase(t), None, None
                playslug = sh_play_slug(t)
                act_n = scene_n = lineno = 0
                nonlocal_stage[0] = 0
                in_contents = True     # the heading rule guarantees one follows
                contents_run = 0
                continue
        if not t:
            if buf: flush()
        else:
            # Speaker labels and stage directions stay in the text but take no
            # line number, which is how an edition counts.
            if sh_numbered(t):
                lineno += 1
                buf.append((lineno, t))
            else:
                buf.append((0, t))
    flush()

    # 🔴 A work that produced nothing is a BUILD FAILURE, not an omission. This
    # is the guard whose absence let 154 sonnets disappear without a word.
    produced = {u["id"].split(":", 1)[1].split(".")[0] for u in units}
    missing = [t for t, sl in zip(manifest, man_slugs) if sl not in produced]
    if manifest and missing:
        raise ValueError(
            "shakespeare: %d of %d works in the book's own Contents produced no "
            "units: %s" % (len(missing), len(manifest), ", ".join(missing)))

    return {"slug": slug, "title": "The Complete Works of William Shakespeare",
            "author": "William Shakespeare",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "gutenberg-txt",
                       "sha256": sha256(path)},
            "scheme": {"citation": "plays play.act.scene.line (shakespeare:macbeth.5.5.17); "
                                   "poems poem.section.line (shakespeare:sonnets.18.1, "
                                   "shakespeare:venus-and-adonis.0.145)",
                       "resolution": "speech-block or stanza, with its line range; "
                                     "a sonnet is one unit, so the poem is copied whole",
                       "honesty": "act/scene from headings; lineation preserved from "
                                  "the source; lines numbered per scene, counting spoken "
                                  "lines only (speaker names and stage directions excluded, "
                                  "as an editor excludes them). This Gutenberg text is our "
                                  "edition of record: numbers land within a line or two of "
                                  "standard editions where verse is unshared, and drift "
                                  "further where editors join a verse line split between "
                                  "speakers. Verify against a printed edition before any "
                                  "number is published as exact."},
            "units": [u for u in units if len(u["text"]) > 1]}

# ---------------------------------------------------------------- Aphthonius, Progymnasmata (2026-10-20)
# The fourteen exercises of the Word Hoard's ProGym room, in three editions, each its own book:
#   aphthonius-rabe      Greek, ed. Hugo Rabe (Teubner, Rhetores Graeci X, 1926): the edition scholars cite
#   aphthonius-agricola  Latin, tr. Rudolph Agricola (Paris: Vascosan, 1540)
#   rainolde-foundacion  English, Richard Rainolde, The Foundacion of Rhetorike (1563): an ADAPTATION, with
#                        Rainolde's own model orations, not a translation
# Every unit id is <slug>:<exercise>.<n>, and the exercise keys are the room's own
# (wordhoard apps/progym/data/exercises.json), so one exercise has the same key in all three.
# pipeline/build_progym.py composes the three into one work with one uid per exercise.
PROGYM_EXERCISES = [
    ("fable", "Fable"), ("narrative", "Narrative"), ("chreia", "Chreia"), ("maxim", "Maxim"),
    ("refutation", "Refutation"), ("confirmation", "Confirmation"), ("commonplace", "Commonplace"),
    ("encomium", "Encomium"), ("invective", "Invective"), ("comparison", "Comparison"),
    ("characterization", "Characterization"), ("description", "Description"), ("thesis", "Thesis"),
    ("law", "Proposal of a law"),
]

def _progym_require(slug, found):
    """All fourteen, in order, or the build fails: a missing exercise is a build failure, not an omission."""
    want = [k for k, _ in PROGYM_EXERCISES]
    if found != want:
        raise ValueError(f"{slug}: expected the fourteen exercises in order, found {found}")

def _hocr_pages(path):
    """Tesseract hOCR -> per page, its lines: {x0, y0, x1, y1, xs (x_size, the font's size), par, text}."""
    raw = open(path, encoding="utf-8").read()
    out = []
    for page in re.split(r"<div class=['\"]ocr_page['\"]", raw)[1:]:
        lines = []
        for pn, par in enumerate(re.split(r"<p class=['\"]ocr_par['\"]", page)[1:]):
            for m in re.finditer(r"<span class=['\"]ocr_(?:line|caption|header|textfloat)['\"][^>]*title=['\"]([^'\"]*)['\"][^>]*>"
                                 r"(.*?)(?=<span class=['\"]ocr_(?:line|caption|header|textfloat)|$)", par, re.S):
                words = re.findall(r"<span class=['\"]ocrx_word['\"][^>]*>(.*?)</span>", m.group(2), re.S)
                text = html.unescape(" ".join(re.sub(r"<[^>]+>", "", w) for w in words)).strip()
                bb = re.search(r"bbox (\d+) (\d+) (\d+) (\d+)", m.group(1))
                xs = re.search(r"x_size ([\d.]+)", m.group(1))
                if text and bb:
                    x0, y0, x1, y1 = map(int, bb.groups())
                    lines.append({"x0": x0, "y0": y0, "x1": x1, "y1": y1, "par": pn,
                                  "xs": float(xs.group(1)) if xs else 0.0, "text": text})
        out.append(lines)
    return out

def _bare_upper(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s.upper()) if not unicodedata.combining(c))

def _join_lines(lines):
    """Lines -> one string; a word broken at the margin ("-" before a lower-case letter) is rejoined."""
    out = ""
    for ln in lines:
        ln = re.sub(r"\s+", " ", ln).strip()
        if not ln:
            continue
        if out.endswith("-") and ln[:1].islower():
            out = out[:-1] + ln
        else:
            out = (out + " " + ln) if out else ln
    return out

# Rabe (2026-10-20). archive.org's Tesseract OCR of the Teubner, read from its hOCR because the plain text
# runs the critical apparatus into the text. Each printed page is: a running head (the work's name and the
# exercises on the page, small type), the text, Rabe's line numbers in the margin, and at the foot the
# apparatus of sources and variants in smaller type. The rules, per page:
#   - the text starts on the scan page whose first lines name ΑΦΘΟΝΙΟΥ ΣΟΦΙΣΤΟΥ, and ends with Rabe's
#     page 51 (RABE_LAST_PAGE; the fragments, indices and Latin praefatio around it are not Aphthonius's
#     text, and their Latin was OCR'd as Greek);
#   - printed page = scan page - RABE_PAGE_OFFSET (archive.org's _page_numbers.json agrees: leaf 33 is
#     page 2, leaf 82 page 51), and the running head's number is checked against it where the OCR read it;
#   - a line in the right margin (x0 > 780), a line that is only digits and marks, and the running head
#     (the first line, when small type or naming the work) are dropped; a leading margin line number
#     (5, 10, 15 ...) merged into a line is trimmed;
#   - the apparatus is everything from the first line where the type turns smaller (that line 3 or
#     more below the text's x_size, and 80% of the lines from there on 2 or more below it) AND either a
#     gap opens above it (over 1.15x the text's line spacing) or the lines close up (its next three
#     spacings under 0.85x; the OCR splits a line into pieces a few pixels apart, which are not spacings): dropped, and counted. The apparatus never holds a heading, so no cut falls
#     above one. The OCR's own line order is not reading order, so each page's lines are sorted top
#     to bottom first;
#   - an exercise opens at a heading line: a numeral (as the OCR reads Roman numerals: Π, ΥΙ, ΧΙΝ ...),
#     then ΠΕΡΙ, in large type ("Ι. ΠΕΡΙ ΜΥΘΟΥ"). The
#     fourteen are assigned in order and the build fails unless exactly fourteen are found;
#   - one unit per exercise per printed page, so a unit cites as Rabe's page ("Rabe p. 8").
RABE_PAGE_OFFSET = 31
RABE_LAST_PAGE = 51
RE_RABE_HEAD = re.compile(r"^(?:\d{1,2}\s+)?[0-9ΙΠΥΓΤΧΝVIXl]{1,5}[.,]?\s*[«{(\"“]?\s*ΠΕΡΙ\s")

def convert_rabe_hocr(path, slug, title, author, ident):
    import statistics
    pages = _hocr_pages(path)
    start = next(i for i, p in enumerate(pages) if any("ΑΦΘΟΝΙΟΥ ΣΟΦΙΣΤΟ" in _bare_upper(l["text"]) for l in p[:3]))
    stop = RABE_LAST_PAGE + RABE_PAGE_OFFSET
    found, segs, dropped_app, dropped_furn, folio_agree, folio_read = [], [], 0, 0, 0, 0
    cur = None
    for pi in range(start, min(stop + 1, len(pages))):
        printed = pi - RABE_PAGE_OFFSET
        L = sorted((l for l in pages[pi] if l["x0"] <= 780), key=lambda l: l["y0"])
        dropped_furn += len(pages[pi]) - len(L)
        if L:
            head = L[0]
            bh = _bare_upper(head["text"])
            if RE_RABE_HEAD.match(bh):
                pass
            elif head["xs"] < 26 or re.search(r"ΑΦΘΟΝ|ΠΡΟΓ.?.?ΜΝΑ", bh):
                n = re.findall(r"\b(\d{1,2})\b", head["text"])
                if n:
                    folio_read += 1
                    folio_agree += int(n[-1]) == printed or int(n[0]) == printed
                L = L[1:]; dropped_furn += 1
        body = []
        for l in L:
            if re.fullmatch(r"[\d\W_]{1,4}", l["text"]):
                dropped_furn += 1; continue
            body.append(l)
        if not body:
            continue
        xs = sorted(l["xs"] for l in body)
        xm = statistics.median(xs[len(xs) // 3:])
        big = [l for l in body if l["xs"] > xm - 3]
        gaps = [b["y0"] - a["y0"] for a, b in zip(big, big[1:])]
        norm = statistics.median(gaps) if gaps else 0
        cut = len(body)
        for j in range(1, len(body)):
            rest = body[j:]
            if rest[0]["xs"] > xm - 3 or sum(r["xs"] <= xm - 2 for r in rest) < 0.8 * len(rest) \
                    or any(RE_RABE_HEAD.match(_bare_upper(r["text"])) for r in rest):
                continue
            steps = [d for d in (b["y0"] - a["y0"] for a, b in zip(rest, rest[1:])) if d >= 12]   # not a split line
            if body[j]["y0"] - body[j - 1]["y0"] > 1.15 * norm or \
               (len(steps) >= 3 and all(st < 0.85 * norm for st in steps[:3])):
                cut = j; break
        dropped_app += len(body) - cut
        for l in body[:cut]:
            t = l["text"]
            if RE_RABE_HEAD.match(_bare_upper(t)) and len(t) < 50 and l["xs"] >= 26:
                if len(found) >= len(PROGYM_EXERCISES):
                    raise ValueError(f"{slug}: a fifteenth heading on scan page {pi}")
                found.append(PROGYM_EXERCISES[len(found)][0])
                cur = None
                continue
            if not found:
                continue                       # the title above the first heading
            if pi == start and l["xs"] >= 40:
                continue
            t = re.sub(r"^(?:5|10|15|20|25|30)\s+(?=\S)", "", t)
            if cur is None or cur["page"] != printed:
                cur = {"ex": found[-1], "page": printed, "lines": []}
                segs.append(cur)
            cur["lines"].append(t)
    _progym_require(slug, found)
    labels = dict(PROGYM_EXERCISES)
    units = []
    for s in segs:
        units.append({"id": f"{slug}:{s['ex']}.{s['page']}", "ref": f"{labels[s['ex']]}, Rabe p. {s['page']}",
                      "text": _join_lines(s["lines"]), "links": [], "page": s["page"]})
    return {"slug": slug, "title": title, "author": author, "lang": "grc",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "archive-hocr",
                       "archive_id": ident, "sha256": sha256(path)},
            "rights": "US public domain (Teubner, Leipzig, 1926). The archive.org uploader tagged the scan "
                      "CC BY-ND 4.0; the text is Rabe's 1926 edition and its OCR is a mechanical reading.",
            "scheme": {"apparatus": f"Rabe's critical apparatus dropped by rule ({dropped_app} lines), and page "
                                    f"furniture ({dropped_furn} lines: running heads, margin line numbers, specks). "
                                    f"Rabe's page = scan page - {RABE_PAGE_OFFSET}, as archive.org's page map has "
                                    f"it; the running head's own number agreed on {folio_agree} of {folio_read} "
                                    f"pages where the OCR read one (the rest are misread digits, 3/8 and 5/9)",
                       "citation": "exercise + Rabe page (aphthonius-rabe:chreia.8)", "resolution": "page",
                       "honesty": f"UNPROOFREAD OCR (Tesseract, archive.org {ident}) of Rabe's Greek: accents, "
                                  f"breathings and some letters are misread; Rabe's line numbers are not kept, so a "
                                  f"citation resolves to the page, never the line. A line of apparatus that the rule "
                                  f"missed, or a line of text it took for apparatus, is possible at a page's foot. "
                                  f"Pages 1-{RABE_LAST_PAGE} only: the fragments and indices are not ingested."},
            "units": units}

def _djvu_pages(path):
    """archive.org djvu.xml -> per page, its lines: {x0, y0, x1, y1, text}, in reading order (top to bottom).
    The file's own line order is not reading order: a page's title can come after its text."""
    raw = open(path, encoding="utf-8").read()
    out = []
    for page in re.split(r"<OBJECT ", raw)[1:]:
        lines = []
        for ln in re.findall(r"<LINE>(.*?)</LINE>", page, re.S):
            ws = re.findall(r'<WORD coords="(\d+),(\d+),(\d+),(\d+)[^"]*"[^>]*>([^<]*)</WORD>', ln)
            if ws:
                lines.append({"x0": min(int(w[0]) for w in ws), "y1": max(int(w[1]) for w in ws),
                              "x1": max(int(w[2]) for w in ws), "y0": min(int(w[3]) for w in ws),
                              "text": html.unescape(" ".join(w[4] for w in ws)).strip()})
        lines.sort(key=lambda l: (l["y0"], l["x0"]))
        out.append(lines)
    return out

# Agricola (2026-10-20). archive.org's OCR of a Google Books scan of the 1540 Paris printing, read from its
# djvu.xml for the lines' positions. The print uses the long s, which the OCR reads as f ("eft" for "est");
# that is left as read. Per page:
#   - lines are put in reading order by position (the file's order misplaces the opening title);
#   - the running head (APHTHONII SOPHISTAE / PROGYMNASMATA, within 130 of the top, however misread), a catchword or
#     signature at the foot (a short line below 2280), "Digitized by", and a line of no two letters
#     together are dropped;
#   - Agricola's printed side-notes stand in the margin beside the text: a short line (under 20
#     characters) starting past 1300, or 60 or more left of the text's edge, is a side-note and is
#     dropped, and counted;
#   - the text starts at the title "... interprete." (the Censura's table before it is a diagram);
#   - an exercise opens at its heading, matched in order by RE_AGRICOLA_HEADS (the OCR misreads some:
#     "Wasrat-io. II." is Narratio, "Defirudio" is Destructio, "Legillatio" is Legislatio);
#   - the Progymnasmata end where "AVTOR INNOMINATVS" begins: the anonymous treatise bound after it is
#     kept as its own division, "appendix", outside the fourteen;
#   - paragraphs: the print indents a paragraph's first line; a line starting 35 or more right of the
#     text's edge near it (the scans are skewed, so the edge is measured on the nearest long lines)
#     opens one, and so does a short centred line ("Exemplum."), which stands as its own paragraph.
#     A page break never ends a paragraph unless the next page indents.
RE_AGRICOLA_HEADS = [
    r"^Fab[uv][lI]a\.?$", r"^\W*[NW]a\S{2,6}io\W+II\b", r"^\W*[CG]hria\W", r"^Sententia\.",
    r"^De\S{3,6}io\s+f\S*e\s*[fs]ub", r"^Confirmatio\s", r"^Locus communis\.", r"^Laus\.",
    r"^Vituperatio\.", r"^Comparatio\.", r"^Ethopoeia\.", r"^De\S{1,3}[cr]iptio\.", r"^The[fs]is\.",
    r"^Legi\S{1,4}io\.",
]

def convert_agricola_djvu(path, slug, title, author, ident):
    import statistics
    pages = _djvu_pages(path)
    found, units_src, cur, started, notes, furn = [], [], None, False, 0, 0
    appendix = False
    for pi, L in enumerate(pages):
        body = []
        for l in L:
            t = l["text"]
            if (l["y0"] < 130 and (re.search(r"aphthon|sophist|prog\s?y|progt", t, re.I)
                                   or not re.search(r"[a-z]{3}", t))) or "Digitized" in t or not re.search(r"[A-Za-z]{2}", t) or \
               (l["y0"] > 2280 and len(t) < 20):
                furn += 1; continue
            body.append(l)
        longs = [l for l in body if len(l["text"]) > 35]
        def margin(l):                     # the text's left edge near this line (the scan is skewed)
            near = sorted(longs, key=lambda o: abs(o["y0"] - l["y0"]))[:7]
            return statistics.median(o["x0"] for o in near) if near else l["x0"]
        brk = False                        # the line before was a centred sub-heading
        for l in body:
            t = l["text"]
            if not started:
                if re.search(r"interprete\.?$", t):
                    started = True
                continue
            m = margin(l)
            if len(t) < 20 and (l["x0"] > 1300 or l["x0"] < m - 60):
                notes += 1; continue
            if re.match(r"^\W*A\s?VTOR INNOMINATVS", t):
                appendix = True
                cur = {"ex": "appendix", "paras": [[t]]}; units_src.append(cur); brk = True
                continue
            if not appendix and len(found) < len(RE_AGRICOLA_HEADS) and len(t) < 40 and \
               re.search(RE_AGRICOLA_HEADS[len(found)], t):
                found.append(PROGYM_EXERCISES[len(found)][0])
                cur = {"ex": found[-1], "paras": []}; units_src.append(cur)
                continue
            if cur is None:
                continue
            if re.fullmatch(r"\W*[IVX]+\W*", t):       # a heading's numeral on a line of its own
                continue
            centred = len(t) < 30 and l["x0"] > m + 150
            if not cur["paras"] or brk or centred or l["x0"] >= m + 35:
                cur["paras"].append([])
            cur["paras"][-1].append(t)
            brk = centred
    _progym_require(slug, found)
    labels = dict(PROGYM_EXERCISES, appendix="Auctor innominatus de rhetoricis (appendix)")
    units = []
    for s in units_src:
        for n, p in enumerate(s["paras"], 1):
            units.append({"id": f"{slug}:{s['ex']}.{n}", "ref": f"{labels[s['ex']]}, par. {n}",
                          "text": _join_lines(p), "links": []})
    return {"slug": slug, "title": title, "author": author, "lang": "la",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "archive-djvu-xml",
                       "archive_id": ident, "sha256": sha256(path)},
            "scheme": {"apparatus": f"page furniture dropped by rule ({furn} lines: running heads, catchwords, "
                                    f"signatures, specks) and Agricola's printed side-notes ({notes} lines)",
                       "citation": "exercise + paragraph (aphthonius-agricola:chreia.3)", "resolution": "paragraph",
                       "honesty": f"UNPROOFREAD OCR of a Google Books scan (archive.org {ident}): the long s reads "
                                  f"as f and other misreadings stand; paragraphs are found by indentation, so a "
                                  f"misjudged indent splits or joins one. The anonymous treatise bound after the "
                                  f"Progymnasmata is kept as 'appendix'; the Censura's table is not ingested."},
            "units": units}

# Rainolde (2026-10-20). Project Gutenberg's transcription of the 1563 print (from microfiche), clean text.
# Its divisions are lines opening with "¶" (or "[¶]"). The rules:
#   - RAINOLDE_HEADS gives each exercise's heading and which occurrence of it opens the exercise ("¶ A
#     comparison." appears inside the dispraise of Nero before the exercise itself, so the second);
#   - before the Fable, the dedication, "To the Reader" and the introduction are kept as "front"; the
#     title page and the table of contents are not;
#   - the text ends at the transcriber's "*  *  *" line (the errata list follows);
#   - "[Fol. ...]" folio marks and "[Sidenote: ...]" side-notes (the transcriber placed them in-line, and
#     some run over several lines) are dropped from the text and counted; one on lines of its own goes
#     with its line ends, so it never splits the paragraph it stood in;
#   - within an exercise every other "¶" line is a sub-heading: it is kept as its own short unit, so the
#     order of the oration stays visible;
#   - paragraphs end at a blank line.
RAINOLDE_HEADS = [
    ("fable", "¶ A Fable.", 1), ("narrative", "¶ Narratio.", 1), ("chreia", "[¶] _Chria._", 1),
    ("maxim", "¶ A Sentence.", 1), ("refutation", "¶ The destruccion.", 1),
    ("confirmation", "¶ Confirmacion.", 1), ("commonplace", "¶ A common place.", 1),
    ("encomium", "¶ The parte of Rhetorike, called praise.", 1),
    ("invective", "¶ The parte of Rhetorike, called dispraise.", 1), ("comparison", "¶ A comparison.", 2),
    ("characterization", "¶ _Ethopoeia._", 1), ("description", "¶ The descripcion.", 1),
    ("thesis", "¶ _Thesis._", 1), ("law", "¶ _Legislacio._", 1),
]

def convert_rainolde(path, slug, title, author):
    lines = strip_boilerplate(open(path, encoding="utf-8").read()).splitlines()
    stop = next(i for i, l in enumerate(lines) if re.fullmatch(r"\s*(\*\s+){4}\*\s*", l))
    lines = lines[:stop]
    def at(text, nth, after):
        seen = 0
        for i in range(after, len(lines)):
            if lines[i].strip() == text:
                seen += 1
                if seen == nth:
                    return i
        raise ValueError(f"{slug}: heading {text!r} (occurrence {nth}) not found")
    opens, pos = [], 0
    for key, text, nth in RAINOLDE_HEADS:
        pos = at(text, nth, pos)
        opens.append((pos, key))
    front = next(i for i, l in enumerate(lines) if l.startswith("¶ _To the right honorable"))
    contents = next(i for i, l in enumerate(lines) if l.startswith("¶ _The contentes of_"))
    intro = next(i for i, l in enumerate(lines) if l.startswith("[Fol. j.r]"))
    spans = [("front", front, contents), ("front", intro, opens[0][0])]
    for n, (p, key) in enumerate(opens):
        spans.append((key, p, opens[n + 1][0] if n + 1 < len(opens) else len(lines)))
    labels = dict(PROGYM_EXERCISES, front="Front matter")
    units, counters, marks = [], {}, 0
    for key, a, b in spans:
        text = "\n".join(lines[a:b])
        # a side-note or folio mark on lines of its own goes with its line ends, so the paragraph
        # it sat in stays one paragraph
        text, k1 = re.subn(r"^[ \t]*\[Sidenote:[^\]]*\][ \t]*\n", "", text, flags=re.M)
        text, k2 = re.subn(r"\[Sidenote:[^\]]*\]", "", text)
        text, k3 = re.subn(r"^[ \t]*\[Fol\.[^\]]*\][ \t]*\n", "", text, flags=re.M)
        k2 += k3
        marks += k1 + k2
        sub = None
        for block in re.split(r"\n\s*\n", text):
            bl = [l.strip() for l in block.splitlines() if l.strip()]
            while bl:
                if bl[0].startswith(("¶", "[¶]")):
                    # a heading runs on to the next line when it ends mid-phrase ("¶ A booke cal-")
                    h = [bl.pop(0)]
                    while bl and (h[-1].endswith("-") or not re.search(r"[.:_]$", h[-1])) and len(bl[0]) < 60 \
                            and not bl[0].startswith("¶"):
                        h.append(bl.pop(0))
                    sub = _join_lines(h)
                    counters[key] = counters.get(key, 0) + 1
                    units.append({"id": f"{slug}:{key}.{counters[key]}", "ref": f"{labels[key]}, par. {counters[key]}",
                                  "text": sub, "links": [], "heading": True})
                    continue
                para = _join_lines(bl); bl = []
                counters[key] = counters.get(key, 0) + 1
                units.append({"id": f"{slug}:{key}.{counters[key]}", "ref": f"{labels[key]}, par. {counters[key]}",
                              "text": para, "links": []})
    return {"slug": slug, "title": title, "author": author, "lang": "en",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "gutenberg-txt", "sha256": sha256(path)},
            "scheme": {"apparatus": f"folio marks and in-line side-notes dropped ({marks}); the title page, "
                                    f"table of contents and the transcriber's errata are not ingested",
                       "citation": "exercise + paragraph (rainolde-foundacion:chreia.4); 'front' is the dedication, "
                                   "To the Reader and the introduction",
                       "resolution": "paragraph; sub-headings are units of their own, marked heading: true",
                       "honesty": "Gutenberg's transcription of the 1563 print, original spelling kept. Rainolde "
                                  "ADAPTS Aphthonius (by way of Lorichius's Latin), with his own model orations: "
                                  "a witness to each exercise's method, not a translation of Aphthonius's text."},
            "units": units}

# slug -> converter job. Verse works give (abbr, division-regex[, cantica]).
GUTEN_VERSE = {
    "paradise_lost": ("Paradise Lost", "John Milton", "PL", r"^BOOK\s+([IVXLC]+)", None),
    "paradise_regained": ("Paradise Regained", "John Milton", "PR",
                          r"^THE\s+(FIRST|SECOND|THIRD|FOURTH)\s+BOOK", None),
    "divine_comedy": ("The Divine Comedy", "Dante Alighieri (tr. Cary)", "DC",
                      r"^CANTO\s+([IVXLC]+)",
                      (r"^(HELL|PURGATORY|PARADISE)$", {"HELL": "Inf.", "PURGATORY": "Purg.", "PARADISE": "Par."})),
    "beowulf": ("Beowulf", "tr. J. Lesslie Hall", "Beo", r"^([IVXLC]+)\."),
    "faust": ("Faust, Part I", "Goethe (tr. Bayard Taylor)", "Faust",
              r"^SCENE\s+([IVXL]+)|^(PROLOGUE IN HEAVEN)$"),
}
GUTEN_PROSE = {
    "gilgamesh": ("The Gilgamesh Epic (Old Babylonian)", "tr. Morris Jastrow & A. Clay",
                  r"^(TABLET|COLUMN|CHAPTER|PART)\b"),
    "treasure_island": ("Treasure Island", "Robert Louis Stevenson",
                        r"^(PART\s+\w+|Chapter\s+\d+|[0-9]+\.)"),
    # Upper case only: the Contents spells the staves in title case and is scrubbed.
    "dickens-carol": ("A Christmas Carol", "Charles Dickens", r"^(PREFACE|STAVE\s+[IVX]+:.*)$"),
    "henty-bubastes": ("The Cat of Bubastes: A Tale of Ancient Egypt", "G. A. Henty",
                       r"^(PREFACE\.?|CHAPTER\s+[IVXLC]+\.\s+\S.*)$"),
    "henty-freedom": ("In Freedom's Cause: A Story of Wallace and Bruce", "G. A. Henty",
                      r"^(PREFACE\.?|Chapter\s+[IVXLC]+\.\s+\S.*)$"),
    "henty-spurs": ("Winning His Spurs: A Tale of the Crusades", "G. A. Henty",
                    r"^(CHAPTER\s+[IVXLC]+\.\s+\S.*)$"),
}
# Scans (fetch_sources.ARCHIVE_OCR): slug -> (title, author, unnumbered section headings)
ARCHIVE_PROSE = {
    "church-iliad-boys": ("The Iliad for Boys and Girls", "Alfred J. Church", ("THE END OF TROY",),
                          {"Phcenix": "Phoenix", "Phc:nix": "Phoenix"}),     # heading OCR fixes (rule 2: by rule, never by hand)
    "church-odyssey-boys": ("The Odyssey for Boys and Girls", "Alfred J. Church", (), {}),
}

# ---------------------------------------------- the author shelves (2026-11-03)
# Standard Ebooks productions, joined from SE's pinned repository by fetch_sources.fetch_se into
# data/corpus/standardebooks/<slug>.xhtml (one `<!-- se-file: name -->` line before each spine file).
# SE marks its structure, so nothing is detected: each file's top section (or article) is a division, its
# heading (hgroup / h2-h6) gives the label and is not text, and every block after it is a unit. A block
# is a <p>, an <li> with no <p> inside it, or a table row; verse lines (<span>s split by <br/>) are kept as
# lines, joined " / ". A stanza that SE numbers (Dymer: <section id="dymer-chapter-1-stanza-3">) is ONE
# unit at its own number, so `lewis-dymer:1.3` is Canto I, stanza 3, the poem's own citation. Inside a
# division, headers that hold more than the heading (a letter's dateline and salutation, The Documents in
# the Case) are text. SE's own pages (title page, imprint, colophon, uncopyright) are not the book.
# Ids: <slug>:<key>.<n>; key = the chapter's number ("chapter-3", "dymer-chapter-3" -> 3), else SE's
# section id (a story's name, "preface", "dedication"); n = running block within the division.
SE_SKIP_IDS = {"titlepage", "imprint", "colophon", "uncopyright", "halftitlepage", "loi", "toc"}
_XH = "{http://www.w3.org/1999/xhtml}"
_EP = "{http://www.idpf.org/2007/ops}type"

def _se_text(el):
    """An element's words, with <br/> as a line break and endnote markers dropped."""
    out = []
    def walk(e):
        t = e.get(_EP) or ""
        if e.tag == _XH + "a" and "noteref" in t:
            if e.tail: out.append(e.tail)
            return
        if e.tag == _XH + "br":
            out.append("\n")
        elif e.text:
            out.append(e.text)
        for c in e:
            walk(c)
        if e.tail and e is not el:
            out.append(e.tail)
    walk(el)
    lines = [re.sub(r"\s+", " ", l).strip() for l in "".join(out).split("\n")]
    return " / ".join(l for l in lines if l).replace("⁠", "")

def _se_heading(div):
    for c in div.iter():
        if c.tag in (_XH + "hgroup",) + tuple(_XH + f"h{i}" for i in range(1, 7)):
            return c
    return None

def convert_se_book(path, slug, title, author, row=None):
    raw = open(path, encoding="utf-8").read()
    parts = re.split(r"<!-- se-file: ([^ ]+) -->\n", raw)[1:]
    units, divisions = [], []
    for fn, doc in zip(parts[0::2], parts[1::2]):
        body = ET.fromstring(doc.strip().encode("utf-8")).find(_XH + "body")
        top = next((c for c in body if c.tag in (_XH + "section", _XH + "article")), None)
        if top is None or top.get("id") in SE_SKIP_IDS:
            continue
        sid = top.get("id")
        m = re.fullmatch(r"(?:.*-)?chapter-(\d+)", sid)
        key = m.group(1) if m else re.sub(r"^%s-" % re.escape((row or {}).get("files") or "~"), "", sid)
        head = _se_heading(top)
        flat = lambda e: re.sub(r"\s+", " ", " ".join(e.itertext())).strip()
        if head is None:
            label = sid.replace("-", " ").title()
        elif head.tag == _XH + "hgroup":
            label = ". ".join(flat(c) for c in head if flat(c))
        else:
            label = flat(head)
        skip = set()
        if head is not None:
            skip.update(head.iter())
        for f in top.iter(_XH + "figure"):
            skip.update(f.iter())
        n, made = 0, 0
        def emit(k, text, stanza=False):
            nonlocal made
            units.append({"id": f"{slug}:{key}.{k}", "ref": f"{title}, {label}" + (f", stanza {k}" if stanza else f", par. {k}"),
                          "text": text, "links": []})
            made += 1
        stanza_secs = [s for s in top.iter(_XH + "section") if re.search(r"-stanza-(\d+)$", s.get("id") or "")]
        if stanza_secs:
            for s in stanza_secs:
                k = re.search(r"-stanza-(\d+)$", s.get("id")).group(1)
                lines = [_se_text(p) for p in s.iter(_XH + "p") if "ordinal" not in (p.get(_EP) or "")]
                emit(k, " // ".join(l for l in lines if l), stanza=True)
        else:
            for e in top.iter():
                if e in skip:
                    continue
                if e.tag == _XH + "p" or (e.tag == _XH + "li" and e.find(".//" + _XH + "p") is None) or e.tag == _XH + "tr":
                    if e.tag != _XH + "tr" and any(e in r.iter() and e is not r for r in top.iter(_XH + "tr")):
                        continue
                    text = _se_text(e) if e.tag != _XH + "tr" else " | ".join(_se_text(c) for c in e)
                    if text:
                        n += 1; emit(n, text)
        if made:
            divisions.append(key)
    ids = [u["id"] for u in units]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{slug}: duplicate unit ids")
    r = row or {}
    return {"slug": slug, "title": f"{title} ({r['year']})" if r.get("year") else title, "author": author, "lang": "en",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "standard-ebooks-xhtml",
                       "repo": f"https://github.com/standardebooks/{r.get('repo')}", "commit": r.get("commit"),
                       "sha256": sha256(path)},
            "scheme": {"citation": "division + paragraph (a numbered stanza at its own number)",
                       "resolution": "paragraph / stanza",
                       "apparatus": "SE's title page, imprint, colophon and uncopyright are not ingested; headings are labels, not units",
                       "honesty": "Standard Ebooks' proofread text, not a transcription of one printing: SE corrects "
                                  "against scans and modernizes some spelling and typography. Divisions are SE's "
                                  "marked sections, exact; paragraphs run within each division as SE sets them."
                                  + (f" Printed in {r['year']} under the name {r['printed_as']}." if r.get("printed_as") else "")},
            "rights": {"license": "Public domain in the United States (first published "
                                  f"{r.get('year')}); Standard Ebooks' production dedicated to the public domain (CC0 1.0)",
                       "jurisdiction": "US. Outside the United States the author's life-plus term may still run.",
                       "redistribute_whole": True},
            "units": units}

def convert_middle_english_vocabulary(path, slug, title, author):
    """Tolkien's Middle English Vocabulary (1922), Gutenberg's transcription. One unit per entry: an entry
    is a paragraph that opens with a #bold# headword. Ids are the headword's letter and its running number
    under it (`tolkien-middle-english-vocabulary:A.12`); the headword rides in `lex.headword`. What stands
    before the first entry (the preface and the list of abbreviations) is `front.N`; transcriber's notes
    in [brackets] are not Tolkien's and are dropped."""
    raw = strip_boilerplate(open(path, encoding="utf-8", errors="replace").read())
    units, counts, front, dropped = [], collections.Counter(), 0, 0
    started = False
    for para in re.split(r"\n\s*\n", raw):
        p = re.sub(r"\s+", " ", para).strip()
        if not p:
            continue
        if p.startswith("[Transcriber") or p.startswith("Produced by"):
            dropped += 1; continue
        m = re.match(r"#([^#]+)#", p)
        if m:
            started = True
            hw = m.group(1).strip().rstrip(",.")
            letter = next((c for c in unicodedata.normalize("NFD", hw) if c.isalpha()), "x").upper()
            letter = "V" if letter == "U" else letter     # the vocabulary files U with V, as printed
            counts[letter] += 1
            units.append({"id": f"{slug}:{letter}.{counts[letter]}", "ref": f"Tolkien, Middle English Vocabulary, s.v. {hw}",
                          "text": p, "links": [], "lex": {"headword": hw}})
        elif not started:
            front += 1
            units.append({"id": f"{slug}:front.{front}", "ref": f"Tolkien, Middle English Vocabulary, front matter, par. {front}",
                          "text": p, "links": []})
        else:
            units[-1]["text"] += " " + p       # a sense continued after a blank line
    return {"slug": slug, "title": title, "author": author, "lang": "en",
            "source": {"path": os.path.relpath(path, CORPUS), "format": "gutenberg-txt", "sha256": sha256(path)},
            "scheme": {"citation": "letter + entry number; the headword in lex.headword", "resolution": "entry",
                       "apparatus": f"transcriber's notes dropped ({dropped}); Gutenberg's marks kept: _italic_, #bold#, "
                                    "<> letters the editor supplied, ^1 superscripts",
                       "honesty": "Gutenberg's proofread transcription of the 1922 Clarendon Press printing. An entry is "
                                  "a paragraph opening with a bold headword; the numbers under each letter are the "
                                  "house's, not Tolkien's. References are to Sisam's Fourteenth Century Verse & Prose "
                                  "(text number, line), recorded as printed and not resolved."},
            "rights": {"license": "Public domain in the United States (published 1922)", "redistribute_whole": True},
            "units": units}

# ---------------------------------------------------------------- driver

def main():
    os.makedirs(BOOKS, exist_ok=True)
    # Seed from the committed manifest, never start empty. The manifest IS the
    # collection (rule 1) and a run only sees the sources fetched locally, so
    # starting empty means a partial-corpus build silently deletes the
    # acquisitions ledger for every book it didn't happen to build. Found the
    # hard way 2026-09-06: a lexicons-only run rewrote a 66-book manifest with
    # 3 entries.
    manifest = {}
    mpath = os.path.join(BOOKS, "manifest.json")
    if os.path.exists(mpath):
        try:
            manifest = json.load(open(mpath, encoding="utf-8"))
        except (ValueError, OSError):
            manifest = {}
    jobs = []
    kjv = os.path.join(CORPUS, "kjv_bible.txt")
    if os.path.exists(kjv):
        jobs.append(("kjv", lambda: convert_kjv(kjv)))
    for slug, fn, conv in (("strongs-hebrew", "strongs-hebrew.xml", convert_strongs_hebrew),
                           ("strongs-greek",  "strongs-greek.xml",  convert_strongs_greek),
                           ("bdb-hebrew",     "bdb-hebrew.tsv",     convert_bdb),
                           ("thayer",         "thayer-pages.json",  convert_thayer),
                           ("brewer",         "brewer-1894.paras.json", convert_brewer)):
        p = os.path.join(CORPUS, "lexicons", fn)
        if os.path.exists(p):
            jobs.append((slug, lambda p=p, s=slug, c=conv: c(p, s)))
    for slug, fn, conv in (("easton", "easton-ebd.xml", convert_easton),
                           ("nave", "nave-bible.xml", convert_nave),
                           ("hurlbut-bible-atlas", "hurlbut-bible-atlas.txt", convert_hurlbut_atlas)):
        p = os.path.join(CORPUS, "lexicons", fn)
        if os.path.exists(p):
            jobs.append((slug, lambda p=p, s=slug, c=conv: c(p, s)))
    smith = os.path.join(CORPUS, "lexicons", "smith-dgrbm.xml")
    if os.path.exists(smith):
        jobs.append(("smith-dgrbm", lambda: convert_smith_dgrbm(smith)))
    brewer = [os.path.join(CORPUS, "lexicons", v[0]) for v in BREWER_VOLS]
    if all(os.path.exists(x) for x in brewer):
        jobs.append(("brewer-character-sketches",
                     lambda: convert_brewer_character_sketches(brewer)))
    # Thayer's by entry: the same OCR as the page book, cut into entries. It
    # uses Strong's Greek as evidence when that file is fetched (it is a plain
    # GitHub fetch, so it normally is); without it the build still runs and
    # its note says the lemma evidence is absent.
    th = os.path.join(CORPUS, "lexicons", "thayer-pages.json")
    sg = os.path.join(CORPUS, "lexicons", "strongs-greek.xml")
    if os.path.exists(th):
        th2 = os.path.join(CORPUS, "lexicons", "thayer-pages-2.json")
        jobs.append(("thayer-entries", lambda: convert_thayer_entries(
            th, strongs_path=sg if os.path.exists(sg) else None,
            second_path=th2 if os.path.exists(th2) else None)))
    for slug, files, title, author, note in (
        ("tbesg-greek", ["tbesg-greek.txt"],
         "Translators Brief Lexicon of Extended Strong's for Greek (TBESG)",
         "Abbott-Smith definitions, ed. Tyndale House / STEPBible.org",
         "Brief NT/LXX Greek lexicon based on Abbott-Smith (1922), edited to the "
         "extended Strong's numbering and filled from Middle Liddell where "
         "Abbott-Smith lacks an entry."),
        ("lsj-greek", ["tflsj-greek-0-5624.txt", "tflsj-greek-extra.txt"],
         "Liddell-Scott-Jones Greek Lexicon, Bible edition (TFLSJ)",
         "H. G. Liddell, R. Scott & H. S. Jones; ed. Tyndale House / STEPBible.org",
         "The full LSJ edited by Tyndale House scholars, abbreviations expanded, "
         "keyed to extended Strong's; the two files (0-5624 and the 6000+ extras "
         "for LXX and variant vocabulary) are one book."),
    ):
        ps = [os.path.join(CORPUS, "lexicons", f) for f in files]
        if all(os.path.exists(x) for x in ps):
            jobs.append((slug, lambda ps=ps, s=slug, t=title, a=author, n=note:
                         convert_stepbible_greek(ps, s, t, a, n)))
    tei_abbrevs = {"iliad-butler": "Il.", "odyssey-eng4": "Od.", "aeneid-williams": "Aen."}
    pdir = os.path.join(CORPUS, "perseus")
    if os.path.isdir(pdir):
        for fn in sorted(os.listdir(pdir)):
            slug = fn[:-4]
            path = os.path.join(pdir, fn)
            if slug in TEI_DRAMA:
                jobs.append((slug, lambda p=path, s=slug: convert_tei_drama(p, s, TEI_DRAMA[s])))
                continue
            if slug in TEI_PROSE:
                jobs.append((slug, lambda p=path, s=slug: convert_tei_prose(p, s, TEI_PROSE[s])))
                continue
            if slug in TEI_LETTERS:
                jobs.append((slug, lambda p=path, s=slug: convert_tei_letters(p, s, *TEI_LETTERS[s])))
                continue
            jobs.append((slug, lambda p=path, s=slug: convert_tei(p, s, tei_abbrevs.get(s, s))))
    # Open Greek and Latin (First1KGreek, CSEL): the fathers, through the
    # prose converter only (a file with no TEI_PROSE entry is not built).
    for fdir in (os.path.join(CORPUS, d) for d in OGL):
        if not os.path.isdir(fdir):
            continue
        for fn in sorted(os.listdir(fdir)):
            slug = fn[:-4]
            if slug in TEI_PROSE:
                jobs.append((slug, lambda p=os.path.join(fdir, fn), s=slug:
                             convert_tei_prose(p, s, TEI_PROSE[s])))
            elif slug in CATENA:
                jobs.append((slug, lambda p=os.path.join(fdir, fn), s=slug:
                             convert_catena(p, s)))
            elif slug in CATENA_VERSES:
                jobs.append((slug, lambda p=os.path.join(fdir, fn), s=slug:
                             convert_catena_verses(p, s)))
    cdir = os.path.join(CORPUS, "ccel")
    if os.path.isdir(cdir):
        for fn in sorted(os.listdir(cdir)):
            slug = fn[:-4]
            path = os.path.join(cdir, fn)
            jobs.append((slug, lambda p=path, s=slug: convert_thml(p, s)))
    # Gutenberg .txt shelf
    for slug, spec in GUTEN_VERSE.items():
        path = os.path.join(CORPUS, slug + ".txt")
        if os.path.exists(path):
            title, author, abbr, divre = spec[0], spec[1], spec[2], spec[3]
            cantica = spec[4] if len(spec) > 4 else None
            jobs.append((slug, lambda p=path, s=slug, t=title, a=author, ab=abbr,
                         d=divre, c=cantica: convert_gutenberg_verse(p, s, t, a, ab, d, c)))
    for slug, (title, author, chapre) in GUTEN_PROSE.items():
        path = os.path.join(CORPUS, slug + ".txt")
        if os.path.exists(path):
            jobs.append((slug, lambda p=path, s=slug, t=title, a=author, c=chapre:
                         convert_gutenberg_prose(p, s, t, a, c)))
    import fetch_sources as _fsa
    for slug, (title, author, extra, hfix) in ARCHIVE_PROSE.items():
        path = os.path.join(CORPUS, "archive", slug + ".txt")
        unscanned = os.path.join(CORPUS, "archive", slug + ".unscanned.json")
        if os.path.exists(unscanned):           # the Unscanner's reading wins over the Archive's text
            ident = _fsa.ARCHIVE_OCR[slug][0]
            jobs.append((slug, lambda p=unscanned, s=slug, t=title, a=author, i=ident:
                         convert_unscanned(p, s, t, a, i)))
        elif os.path.exists(path):
            ident = _fsa.ARCHIVE_OCR[slug][0]
            jobs.append((slug, lambda p=path, s=slug, t=title, a=author, i=ident, x=extra, h=hfix:
                         convert_archive_ocr_prose(p, s, t, a, i, x, h)))
    for slug in _fsa.VOTED_TEXTS:
        path = os.path.join(CORPUS, "archive", slug + ".unscanned.json")
        if os.path.exists(path):
            jobs.append((slug, lambda p=path, s=slug: convert_voted(p, s)))
    # The illustrated-classics queue (2026-11-01): pinned GITenberg texts, one converter (QUEUE_BOOKS).
    gdir = os.path.join(CORPUS, "gitenberg")
    for slug, cfg in QUEUE_BOOKS.items():
        ps = [os.path.join(gdir, f"{slug}.{i}.txt") for i in range(len(cfg["files"]))]
        if all(os.path.exists(x) for x in ps):
            jobs.append((slug, lambda ps=ps, s=slug, c=cfg: convert_divided(ps, s, c)))
    # Aphthonius, Progymnasmata (2026-10-20): three editions, one converter each (see PROGYM_EXERCISES).
    for slug, conv in (("aphthonius-rabe", convert_rabe_hocr), ("aphthonius-agricola", convert_agricola_djvu)):
        ident, fn, ext, title, author = _fsa.ARCHIVE_LAYOUT[slug]
        path = os.path.join(CORPUS, "archive", slug + ext)
        if os.path.exists(path):
            jobs.append((slug, lambda p=path, s=slug, t=title, a=author, i=ident, c=conv: c(p, s, t, a, i)))
    path = os.path.join(CORPUS, "rainolde-foundacion.txt")
    if os.path.exists(path):
        jobs.append(("rainolde-foundacion", lambda p=path: convert_rainolde(
            p, "rainolde-foundacion", "A Booke Called the Foundacion of Rhetorike (1563)", "Richard Rainolde")))
    # Author shelves declared in fetch_sources.py (Chesterton, 2026-09-29):
    # headings come from each book's own Contents, not a hand-written regex.
    import fetch_sources as _fs
    # The Year 0 shelf (2026-11-02) goes the same way.
    for slug, (_gid, title, author) in {**getattr(_fs, "CHESTERTON_GUTENBERG", {}),
                                        **getattr(_fs, "YEAR0_GUTENBERG", {})}.items():
        path = os.path.join(CORPUS, slug + ".txt")
        if os.path.exists(path):
            # A Year 0 book with no Contents still numbers its chapters "I. Granny Fox Gives Reddy a Scare".
            extra = r"|^[IVXLC]+\.\s+[A-Z][^.]{3,70}$" if slug in getattr(_fs, "YEAR0_GUTENBERG", {}) else ""
            jobs.append((slug, lambda p=path, s=slug, t=title, a=author, x=extra:
                         convert_gutenberg_prose(p, s, t, a, contents_chapre(p) + x)))
    # The Kipling shelf (2026-11-03): pipeline/kipling_shelf.json, the same converter and the same
    # Contents-read headings; a story collection with no Contents still heads its stories in capitals.
    # A novel whose Contents names only "CHAPTER I", "CHAPTER II" (no titles) names its heading in the
    # ledger instead (`chapters`): reading such a Contents runs on into the novel's first page.
    for slug, row in _fs.kipling_books().items():
        path = os.path.join(CORPUS, "kipling", slug + ".txt")
        if os.path.exists(path):
            jobs.append((slug, lambda p=path, s=slug, t=f"{row['title']} ({row['year']})", c=row.get("chapters"):
                         convert_gutenberg_prose(p, s, t, "Rudyard Kipling", c or contents_chapre(p))))
    # The author shelves (2026-11-03): pipeline/author_shelves.json.
    for slug, row in _fs.se_books().items():
        path = os.path.join(CORPUS, "standardebooks", slug + ".xhtml")
        if os.path.exists(path):
            jobs.append((slug, lambda p=path, s=slug, r=row: convert_se_book(p, s, r["title"], r["author"], r)))
    for slug, row in _fs.archive_gutenberg_books().items():
        path = os.path.join(CORPUS, "archive", slug + ".txt")
        if os.path.exists(path) and slug == "tolkien-middle-english-vocabulary":
            jobs.append((slug, lambda p=path, s=slug, r=row: convert_middle_english_vocabulary(
                p, s, f"{r['title']} ({r['year']})", r["author"])))
    vdir = os.path.join(CORPUS, "vulgate")
    if os.path.isdir(vdir) and all(os.path.exists(os.path.join(vdir, b + ".lat"))
                                   for b in _fs.VULGATE["books"]):
        jobs.append(("vulgate", lambda: convert_vulgate(vdir, _fs.VULGATE["books"],
                                                         _fs.vulgate_digest(vdir))))
    drc = os.path.join(CORPUS, "douay", "DRC.json")
    if os.path.exists(drc):
        jobs.append(("douay", lambda: convert_douay(drc, _fs.VULGATE["books"], sha256(drc))))
    bz = os.path.join(CORPUS, "brenton", "eng-Brenton_usfm.zip")
    if os.path.exists(bz):
        jobs.append(("brenton", lambda: convert_brenton(bz, sha256(bz))))
    kz = os.path.join(CORPUS, "kjva", "engkjvcpb_usfm.zip")
    if os.path.exists(kz):
        jobs.append(("kjva", lambda: convert_kjva(kz, sha256(kz))))
    for eslug, e in _fs.ENGLISH.items():
        ep = os.path.join(CORPUS, "english", e["file"])
        if os.path.exists(ep):
            jobs.append((eslug, lambda p=ep, s=eslug: convert_english(p, s, sha256(p))))
    shk = os.path.join(CORPUS, "shakespeare.txt")
    if os.path.exists(shk):
        jobs.append(("shakespeare", lambda: convert_shakespeare(shk)))
    force = "--force" in os.sys.argv
    # A Bible's `kjv` fields come from a committed map, read at build time. A
    # kept book records the map it was built with; a changed (or newly built)
    # map rebuilds it, so the fields never go stale behind the resume.
    vdir_ = os.path.join(HERE, "..", "data", "versification")
    map_of = {"vulgate": ["vulgate-kjv.json", "deuterocanon.json"],
              "douay": ["vulgate-kjv.json", "deuterocanon.json"],
              "brenton": ["brenton-kjv.json", "deuterocanon.json"],
              **{s_: [f"{s_}-kjv.json"] for s_ in _fs.ENGLISH}}

    def map_sha(slug):
        """sha256 of the book's map(s): one, or several joined, as present."""
        mps = [os.path.join(vdir_, m) for m in map_of.get(slug, [])]
        shas = [sha256(mp) for mp in mps if os.path.exists(mp)]
        if not shas:
            return None
        if len(shas) == 1 and len(mps) == 1:
            return shas[0]
        return hashlib.sha256(" ".join(shas).encode("ascii")).hexdigest()
    for slug, job in jobs:
        out = os.path.join(BOOKS, slug + ".json")
        book = None
        if os.path.exists(out) and not force:   # resumable: reuse, still record in manifest
            book = json.load(open(out, encoding="utf-8"))
            if book["scheme"].get("kjv_map_sha256") != map_sha(slug):
                print(f"{slug}: its KJV map changed since it was built: rebuilding")
                book = None
        if book is not None:
            manifest[slug] = {"title": book["title"], "author": book["author"],
                              "format": book["source"]["format"],
                              "sha256": book["source"]["sha256"],
                              "units": len(book["units"]), "scheme": book["scheme"],
                              **({"rights": book["rights"]} if book.get("rights") else {})}
            print(f"{slug}: {len(book['units'])} units (kept)")
            continue
        book = job()
        if map_sha(slug):
            book["scheme"]["kjv_map_sha256"] = map_sha(slug)
        seen = {}                       # guarantee unique unit ids (stable refs)
        for u in book["units"]:
            if u["id"] in seen:
                seen[u["id"]] += 1
                u["id"] = f"{u['id']}~{seen[u['id']]}"
            else:
                seen[u["id"]] = 1
        with open(out + ".tmp", "w", encoding="utf-8") as f:   # atomic write
            json.dump(book, f, ensure_ascii=False)
        os.replace(out + ".tmp", out)
        manifest[slug] = {"title": book["title"], "author": book["author"],
                          "format": book["source"]["format"],
                          "sha256": book["source"]["sha256"],
                          "units": len(book["units"]),
                          "scheme": book["scheme"],
                          **({"rights": book["rights"]} if book.get("rights") else {})}
        print(f"{slug}: {len(book['units'])} units — {book['title']}")
    with open(os.path.join(BOOKS, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
    print(f"MANIFEST: {len(manifest)} books")

if __name__ == "__main__":
    main()
