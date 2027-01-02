#!/usr/bin/env python3
"""Several scans of one printing, voted against each other word by word -> a working text.

    python3 pipeline/vote_scans.py --fetch <slug>|all    # each copy's OCR (djvu.xml) -> data/corpus/votes/ (gitignored)
    python3 pipeline/vote_scans.py <slug>|all            # -> data/unscanned/<slug>.unscanned.json.gz (committed)
    python3 pipeline/vote_scans.py --check <slug>|all    # the committed file is what the copies give
    python3 pipeline/vote_scans.py --text <slug>         # the text as `mend` sees it, to proofread
    python3 pipeline/vote_scans.py --report <slug>       # where the copies could not settle it; writes nothing

Books and copies: pipeline/vote_scans.json. Each copy is the Internet Archive's OCR of a different physical
copy of the SAME setting of type, so the pages and lines match and the scanning errors do not. Rules:

1. Running heads go: leading lines of a page that are mostly capitals, a bare folio or the title, and a folio alone at the foot.
2. Leaves are paired by their words, never by number.
3. On each page the copies are aligned on letters only. Where every copy prints the same token, it stands. In
   between, each copy's whole reading votes (case, stops and quotation marks included). Most votes wins; a tie goes to
   the reading whose words are all known words; a tie still open keeps the base's reading and is counted `unsettled`.
   A copy that lost whole lines there does not vote. When no whole reading has two votes the readings of the commonest length vote token by token.
4. A paragraph begins where most copies indent the line. Indented lines in a run that stop short of the right margin
   are verse, kept as one unit with " / ".
5. A hyphen at a line's end goes, unless the book prints the word with its hyphen elsewhere.
6. Quotation marks are made curly by position. Nothing is typed in by hand except a row in `fix` (leaf, wrong, right)
   `mend` (words in the finished text), `everywhere` or `sweep` (pattern, replacement; before and after the vote): scan dirt, and letters read on the page image.
7. Two words run together, one of them the, of, a, to, in, is, it, and, was, that, for, with: parted, if in one way only.
8. A paragraph whose double quotation marks do not pair and which has ONE single mark standing where a double one would:
   that mark is made double.

Chapters are named in the config: [leaf, label, opening words], with the leaf of the first copy; the opening words are
given where the printed initial is an ornament no OCR reads (each read on the page image). Footnotes: on the
leaves named in `notes` the small type at the foot is cut from the page, and the note as given there (the copies' own reading,
put right against the page image) rides as `notes` on the paragraph that holds its mark. Where the width of the type does not
show where the notes begin, `foot` gives the words their first line opens with ("" where the page has none to cut).
A book with hundreds of numbered notes says `"feet": true` instead: pipeline/vote_notes.py finds, votes and places them by rule.
prov: 2027-01-02 claude-opus-5-6 drafted; fable_review: pending.
"""
import collections, difflib, gzip, hashlib, html, io, json, os, re, statistics, sys, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vote_notes as vn  # noqa: E402
ROOT = os.path.dirname(HERE)
COPIES = os.path.join(ROOT, "data", "corpus", "votes")
OUT = os.path.join(ROOT, "data", "unscanned")
SHIPPED = os.path.join(OUT, "voted.json")             # slug -> sha256 of the unpacked text; fetch_sources.py and structure_texts.py read it
CONFIG = os.path.join(HERE, "vote_scans.json")
WORDS_URL = "https://raw.githubusercontent.com/dwyl/english-words/master/words_alpha.txt"   # Unlicense; as proof_charles.py

Line = collections.namedtuple("Line", "x0 y0 x1 y1 h toks")
STRAIGHT = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "„": '"', "ʼ": "'", "`": "'", "´": "'", "–": "—", "ﬁ": "fi", "ﬂ": "fl", "¬": "-", "•": "", "■": ""})
key = lambda t: re.sub(r"[^a-z0-9à-ÿ]", "", t.lower()) or t


SMALL = {"the", "of", "a", "to", "in", "is", "it", "and", "was", "that", "for", "with", "don't"}
SOFT = "\x01"                                            # a line's end inside a word: "pro-<SOFT>duce"
I_READ_AS = [(r"(?:T|J|!|\||1)(?=\s|$)", "I"), (r"[PT1l]['l]?ll?(?=\s|$)", "I'll"), (r"[PT1]'?d(?=\s|$)", "I'd"), (r"[PT1]'?ve(?=\s|$)", "I've"),
             (r"[PT1]'?m(?=\s|$)", "I'm"), (r"[TYl1]([fsnt])(?=\s|$)", r"I\1")]        # a capital I is what these scans misread most


def split_tokens(words, read_as=()):
    s = " ".join(words).translate(STRAIGHT).replace("--", "—").replace("…", "...")
    s = re.sub(r"(?<=[\s.,?!])' '(?=[\s\w]|$)|^' '(?=\w)", '"', re.sub(r"''", '"', s))
    s = re.sub(r"(^|\s)[\"'*°]*\*[\"'*°]*(?=\w)", r'\1"', s)
    s = re.sub(r'""+', '"', s)
    for bad, good in read_as:
        s = re.sub(bad, good, s)
    s = re.sub(r"(?<=\w)\s+([;:!?]['\"]*)(?=\s|$)", r"\1", s)
    s = re.sub(r"(?<=\S')\s+\"(?=\s|$)", '"', s)
    s = re.sub(r"\s*\.(?:\s*\.){2,}", lambda m: (". …" if m.group(0).count(".") > 3 else "…"), s)
    s = re.sub(r"…(?=\w)", "… ", s)
    for bad, good in I_READ_AS:
        s = re.sub(r"(^|\s)([\"'*]*)" + bad, r"\1\2" + good, s)
    return re.sub(r"\s*—+\s*", " — ", s).split()


def read_copy(path, read_as=(), rejoin=False):
    """[[Line]] per leaf."""
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        src = f.read()
    for page in src.split("<OBJECT")[1:]:
        rows = []
        for body in re.findall(r"<LINE[^>]*>(.*?)</LINE>", page, re.S):
            ws = [([int(v) for v in c.split(",")[:4]], html.unescape(t).strip())
                  for c, t in re.findall(r'<WORD coords="([^"]+)"[^>]*>([^<]*)</WORD>', body)]
            ws = [w for w in ws if w[1]]
            toks = split_tokens([w[1] for w in ws], read_as)
            if toks:
                hs = [b[1] - b[3] for b, _ in ws]
                rows.append(Line(ws[0][0][0], min(b[3] for b, _ in ws), ws[-1][0][2], max(b[1] for b, _ in ws),
                                 statistics.median(hs), toks))
        out.append(one_line(rows) if rejoin else rows)
    return out


def one_line(rows):
    """A line the OCR cut at a long dash, its second half set down elsewhere on the page: joined again."""
    if len(rows) < 6:
        return rows
    h = statistics.median(l.h for l in rows)
    rows, k = list(rows), 0
    while k < len(rows):
        a = rows[k]
        if len("".join(a.toks)) < 4:                    # a mark in the margin
            k += 1; continue
        for j, b in enumerate(rows):
            if j != k and 0 <= b.x0 - a.x1 < 12 * h and abs((a.y0 + a.y1) - (b.y0 + b.y1)) < 0.7 * h and min(a.y1, b.y1) - max(a.y0, b.y0) > 0.5 * h:
                dash = ["—"] if b.x0 - a.x1 > 1.6 * h and not re.search(r"[—…]$", a.toks[-1]) and re.match(r"[\"']?\w|\"", b.toks[0]) else []
                rows[k] = Line(a.x0, min(a.y0, b.y0), b.x1, max(a.y1, b.y1), a.h, a.toks + dash + b.toks)
                del rows[j]
                k -= j < k
                break
        else:
            k += 1
    return rows


def caps(line):
    s = re.sub(r"[^A-Za-z]", "", " ".join(line.toks))
    return sum(c.isupper() for c in s) / len(s) if s else 1.0


def junk(line):
    """A picture read as letters: nearly every token one or two characters, or not letters at all."""
    bits = [re.sub(r"[^\w]", "", t) for t in line.toks]
    return len(bits) > 2 and sum(len(b) < 3 or not b.isalpha() for b in bits) >= 0.8 * len(bits) and not re.search(r"[a-z]{4}", " ".join(bits))


def strip_furniture(rows, head=None, titles=(), cites=False):
    """Rule 1. `cites`: a line of references (\"9 P. 248. 10 P. 283.\") is not scan dirt."""
    cite = lambda l: cites and l.h < 60 and re.search(vn.CITE, " ".join(l.toks))
    rows = list(rows)
    n = 0
    bare = lambda s: re.sub(r"[^a-z]", "", s.lower())
    like = lambda l: len(l.toks) < 14 and any(difflib.SequenceMatcher(None, bare(" ".join(l.toks)), x).ratio() > 0.72 for x in titles)
    rows = [l for l in rows if not junk(l) or cite(l)]
    for k in range(1, min(6, len(rows))):                # a vignette read as letters, then the running head
        if caps(rows[k]) > 0.7 and any(x and x in bare(" ".join(rows[k].toks)) for x in titles) and not any(len(l.toks) > 6 for l in rows[:k]):
            rows = rows[k:]; break
    while rows and n < 6 and (caps(rows[0]) > 0.6 or len("".join(rows[0].toks)) < 3
                              or (n < 2 and like(rows[0])) or (head and re.search(head, " ".join(rows[0].toks)))):
        rows.pop(0); n += 1
    while rows and (not re.search(r"[A-Za-z]{2}", " ".join(rows[-1].toks)) and not cite(rows[-1]) or re.fullmatch(r"[IVXLlOSTJ\d]{1,4}", " ".join(rows[-1].toks))):
        rows.pop()
    return rows


def grams(rows):
    t = [key(w) for l in rows for w in l.toks]
    return {tuple(t[i:i + 3]) for i in range(len(t) - 2)}


def pair(base, other, near=14):
    """Rule 2: {base leaf: other leaf}."""
    gb, go = [grams(p) for p in base], [grams(p) for p in other]
    out, shift = {}, 0
    for i, g in enumerate(gb):
        if len(g) < 8:
            continue
        best = max(((len(g & go[j]), j) for j in range(max(0, i + shift - near), min(len(go), i + shift + near + 1))), default=(0, 0))
        if best[0] >= 0.25 * len(g):
            out[i] = best[1]; shift = best[1] - i
    return out


def spans(base, whole):
    """Rule 2 for a copy of ANOTHER setting: {base leaf: (from, to)} in its running tokens, by five-word runs each book has once."""
    ks = [key(t) for t in whole]
    def once(k):
        c = collections.Counter(tuple(k[i:i + 5]) for i in range(len(k) - 4))
        return {tuple(k[i:i + 5]): i for i in range(len(k) - 4) if c[tuple(k[i:i + 5])] == 1}
    where, seen = once(ks), []
    for leaf, toks in base.items():
        k = [key(t) for t in toks]
        hits = [(i, where[tuple(k[i:i + 5])]) for i in range(len(k) - 4) if tuple(k[i:i + 5]) in where]
        if len(hits) < 0.2 * len(k):
            continue
        mid = statistics.median(j - i for i, j in hits)
        hits = [(i, j) for i, j in hits if abs(j - i - mid) < 60]
        if hits:
            seen.append([leaf, hits[0], hits[-1], len(k)])
    out = {leaf: [max(0, a[1] - a[0]), min(len(ks), z[1] + n - z[0])] for leaf, a, z, n in seen}
    for (l1, _, z, n), (l2, a, _, _) in zip(seen, seen[1:]):    # the words between two pages' sure places, shared between them
        gap = a[1] - z[1] - 5
        if 0 <= gap < 250 and l2 - l1 < 3:
            tail = max(0, n - z[0] - 5)
            out[l1][1] = out[l2][0] = z[1] + 5 + round(gap * tail / max(1, tail + a[0]))
    return out


def indents(rows, lo, hi):
    """Which lines of a page start to the right of their neighbours' margin (a skewed page has a sloping one)."""
    flags = []
    width = statistics.median([l.x1 - l.x0 for l in rows]) if rows else 1
    for i, l in enumerate(rows):
        near = sorted(m.x0 for m in rows[max(0, i - 5):i + 6])
        margin = near[len(near) // 4]
        flags.append(lo * width < l.x0 - margin < hi * width)
    return flags


def small_type(rows):
    """The first line of the footnotes, or len(rows): the run of lines at the foot whose letters are narrower than the page's."""
    wide = [(l.x1 - l.x0) / max(1, len(" ".join(l.toks))) if len(" ".join(l.toks)) > 24 else None for l in rows]
    body = [w for w in wide if w]
    if len(body) < 6:
        return len(rows)
    top = statistics.median(body[:max(4, len(body) // 3)])
    at = len(rows)
    for i in range(len(rows) - 1, 2, -1):
        if wide[i] is not None:
            if wide[i] > 0.91 * top: break
            at = i
    return at


def flat_feet(rows, cfg, big):
    """A page whose notes are found by rule: the text and the foot laid out apart, the wreckage of the raised figures lifted out."""
    at = vn.cut(rows, big)
    top, low = flat(rows[:at], cfg), flat(rows[at:], cfg)
    toks, starts, ends, foot, marks = vn.lift(*(a + b for a, b in zip(top, low)), len(top[0]))
    return (toks, starts, ends), foot, marks


def flat(rows, cfg):
    toks, starts, ends = [], [], []
    ind = indents(rows, cfg.get("indent", 0.018), 0.6)
    right = statistics.quantiles([l.x1 for l in rows], n=4)[2] if len(rows) > 1 else 0
    for l, f in zip(rows, ind):
        short = l.x1 < right - 0.05 * max(1, right - min(r.x0 for r in rows))
        for k, t in enumerate(l.toks):
            toks.append(t); starts.append((k == 0, f and k == 0)); ends.append((k == len(l.toks) - 1, short))
    return soften(toks, starts, ends)


def soften(toks, starts, ends):
    """Rejoin the words a line's end cut in two, marking the place."""
    out = ([], [], [])
    for t, s, e in zip(toks, starts, ends):
        if out[0] and out[2][-1][0] and re.search(r"[^\W\d_]-$", out[0][-1]) and re.match(r"[^\W\d_]", t):
            out[0][-1] += SOFT + t; out[2][-1] = (e[0], e[1]) if e[0] else (False, False)
        else:
            out[0].append(t); out[1].append(s); out[2].append(e)
    return out


def hard(t):
    """A cut word as if it were never cut."""
    return t.replace("-" + SOFT, "")


def known(tok, lex):
    parts = [p for p in re.split(r"[-—]", re.sub(r"[^A-Za-zà-ÿ'\-—]", "", tok).strip("'")) if p]
    return all(p.lower() in lex or re.sub(r"(n't|'(s|ll|d|re|ve|t|m)?)$", "", p.lower()) in lex for p in parts)


def score(reading, lex):
    """How much a reading looks like print: all words known, no stray marks."""
    reading = [re.sub(r"…+", "", t) or "—" for t in reading]
    odd = sum(1 for t in reading if re.search(r"[^\w'\".,;:!?()\[\]—\-&$£*]", t) or re.search(r"[a-z][A-Z]|\w[\"!?;:]\w|[A-Za-z]\d|\d[A-Za-z]", t)
              or (len(t) == 1 and t not in "aAIO—&*" and not t.isdigit()))
    return (sum(known(t, lex) for t in reading) - len(reading) - odd, )


def vote_page(base, others, lex, log, loose=(), reset=()):
    """Rule 3. base/others: token lists. -> [(token, index in base or None)]."""
    kb = [key(t) for t in base]
    maps = []
    for o in others:
        m = {}
        for a, b, n in difflib.SequenceMatcher(None, kb, [key(t) for t in o], autojunk=False).get_matching_blocks():
            for k in range(n):
                m[a + k] = b + k
        maps.append(m)
    raw = base
    base, others = [hard(t) for t in base], [[hard(t) for t in o] for o in others]
    anchor = [i for i in range(len(base)) if all(i in m and o[m[i]] == base[i] for m, o in zip(maps, others))]
    out, prev = [], -1
    for a in anchor + [len(base)]:
        reads = [base[prev + 1:a]]
        for m, o in zip(maps, others):
            lo = m[prev] + 1 if prev >= 0 else 0
            hi = m[a] if a < len(base) else len(o)
            reads.append(o[lo:hi])
        if any(reads):
            for k in loose:                              # a copy that lost its points votes on the words only
                mine = [key(t) for t in reads[k] if re.search(r"\w", t)]
                twin = [r for j, r in enumerate(reads) if j not in loose and [key(t) for t in r if re.search(r"\w", t)] == mine]
                reads[k] = twin[0] if twin else None
            for k in reset:                              # another setting: its page breaks are not ours, so it may mend a
                n, r = len(reads[0]), reads[k]           # reading of about the same length and never add a run of words
                if prev < 0 and a < len(base):
                    r = r[max(0, len(r) - n):]
                elif a == len(base) and prev >= 0:
                    r = r[:n]
                reads[k] = r if n and abs(len(r) - n) <= max(1, n // 2) else None
            reads = [r for r in reads if r is not None]
            pick, how = settle([tuple(r) for r in reads], lex)
            log[how] += 1
            if how == "unsettled":
                log.setdefault("places", []).append([" ".join(r) for r in reads]) if isinstance(log, dict) else None
            same = len(pick) == len(reads[0])
            for k, t in enumerate(pick):
                idx = prev + 1 + k if same else (prev + 1 + difflib_index(reads[0], pick, k))
                out.append((t, idx))
        if a < len(base):
            out.append((base[a], a))
        prev = a
    return [(raw[i] if 0 <= i < len(raw) and hard(raw[i]) == t else t, i) for t, i in out]


def difflib_index(src, pick, k):
    for a, b, n in difflib.SequenceMatcher(None, [key(t) for t in src], [key(t) for t in pick], autojunk=False).get_matching_blocks():
        if b <= k < b + n:
            return a + k - b
    return min(k, max(0, len(src) - 1)) if src else -10 ** 6


def settle(reads, lex):
    longest = max(reads, key=len)
    if len(longest) >= 6 and sum(known(t, lex) for t in longest) > 0.8 * len(longest):
        reads = [r for r in reads if 2 * len(r) >= len(longest)]     # a copy that lost whole lines has no vote on them
    n = collections.Counter(reads)
    top = n.most_common()
    if len(top) == 1:
        return top[0][0], "agreed"
    if top[0][1] > top[1][1]:
        return top[0][0], "voted"
    tied = [r for r, c in top if c == top[0][1]]
    if top[0][1] == 1 and len(reads) > 2:                # no two copies agree on the whole: token by token
        size = collections.Counter(len(r) for r in reads).most_common(1)[0]
        same = [r for r in reads if len(r) == size[0]]
        if size[1] > 1 and size[0] > 1:
            got, how = [], "voted"
            for col in zip(*same):
                t, h = settle([(c,) for c in col], lex)
                got.append(t[0] if t else ""); how = h if h == "unsettled" else how
            return tuple(t for t in got if t), how
    best = max(score(r, lex) for r in tied)
    good = [r for r in tied if score(r, lex) == best]
    if len(good) == 1:
        return good[0], "word list"
    if len({tuple(key(t) for t in r) for r in good}) == 1:   # only points or case differ
        return min(good, key=lambda r: (len("".join(r)), good.index(r))), "points"
    stroke = [re.fullmatch(r"([ivxlc]+)([.,;:)]*)", " ".join(r)) for r in good]
    if all(stroke) and len({re.sub("i+", "i", m.group(1)) for m in stroke}) == 1:     # ii. against iii.: an OCR loses a stroke, it does not add one
        return good[max(range(len(good)), key=lambda k: len(stroke[k].group(1)))], "points"
    if getattr(lex, "seen", None) and len(good) == 2:
        pick = vn.likelier(good, lex.seen)
        if pick is not None: return good[pick], "word list"
    return good[0], "unsettled"


def curly(s):
    s = re.sub(r"(?<=\S)'\"(?=[\s,.;:!?)—]|$)", "’”", s)
    s = re.sub(r"(?<=[^\s(\[])\"(?=[\s,.;:!?)]|$)", "”", s)
    s = re.sub(r"(?<=[^\s(\[—])\"(?=—)", "”", s)
    s = re.sub(r'(^|[\s(\[—])(\'?)"', lambda m: m.group(1) + ("‘" if m.group(2) else "") + "“", s)
    s = re.sub(r'(“)\'', r"\1‘", s)
    s = s.replace('"', "”")
    s = re.sub(r"(^|[\s(\[—“])'(?=(?:tis|twas|twere|twill|em|til|cause|bout|round|neath|gainst)\b)", r"\1’", s, flags=re.I)
    s = re.sub(r"(^|[\s(\[—“])'(?=\w)", r"\1‘", s)
    return s.replace("'", "’")


class Lex(set):
    """The word list; `seen`, for a book of two copies, is how often each word stands in them."""
    seen = None


def load_lex():
    with open(os.path.join(COPIES, "words_alpha.txt"), encoding="utf-8") as f:
        return Lex({w.strip() for w in f} - {c for c in "bcdefghjklmnpqrstuvwxyz"})


def build(slug, cfg, lex=None, verbose=False):
    lex = lex or load_lex()
    if isinstance(cfg.get("shared"), str):               # the same author's words misread alike in several books
        cfg = {**cfg, "shared": json.load(open(CONFIG, encoding="utf-8"))["shared"][cfg["shared"]]}
    titles = [re.sub(r"[^a-z]", "", s.lower()) for s in [re.sub(r" *\(\d{4}\)", "", cfg["title"]), *cfg.get("heads", []),
              *(re.sub(r"^(Chapter|Part) [^:]*: ", "", c[1]) for c in cfg["chapters"])]]
    copies = []
    for ident, fn, sha in cfg["copies"]:
        p = os.path.join(COPIES, ident + ".xml")
        got = hashlib.sha256(open(p, "rb").read()).hexdigest()
        if sha and got != sha:
            raise SystemExit(f"{slug}: {ident} is not the pinned file ({got})")
        copies.append([strip_furniture(r, cfg.get("head"), titles, cfg.get("feet")) for r in read_copy(p, list(cfg.get("everywhere", {}).items()), cfg.get("rejoin", False))])
    if "columns" in cfg: copies = [vn.unfold(c, cfg["columns"]) for c in copies]
    first, last = cfg["leaves"]
    skip = set(cfg.get("skip", []))
    use = [l for l in range(first, last + 1) if l not in skip and len(copies[0][l]) > 3]
    feet, marked = {}, [collections.defaultdict(list) for _ in copies]     # leaf: where the notes begin; per copy, leaf: raised figures
    def lay(k, rows, leaf):
        if not cfg.get("feet"): return flat(rows, cfg)
        page, foot, marked[k][leaf] = flat_feet(rows, cfg, big[k])
        if k == 0: feet[leaf] = foot
        page = ([t if not re.search(r"[ivxlI]{2}", t) else vn.roman(t, lex) for t in page[0]], *page[1:])
        return page
    big = [vn.body_height(c) for c in copies] if cfg.get("feet") else []
    base = {l: lay(0, copies[0][l], l) for l in use}
    side = []                                            # per copy: {base leaf: (tokens, starts, ends)}
    for k, c in enumerate(copies[1:], 1):
        m = pair(copies[0], c)
        if sum(l in m for l in use) >= 0.8 * len(use):
            side.append({l: lay(k, c[m[l]], l) for l in use if l in m})
        else:
            allc = [flat(r, cfg) for r in c if r]
            run = [sum((f[k] for f in allc), []) for k in range(3)]
            side.append({l: tuple(r[a:b] for r in run) for l, (a, b) in spans({l: base[l][0] for l in use}, run[0]).items()})
    lex.seen = collections.Counter(key(hard(t)) for s in [base, *side] for p in s.values() for t in p[0]) if cfg.get("feet") else None
    log = {k: 0 for k in ("agreed", "voted", "word list", "points", "unsettled")}
    log["places"], log["lost"] = [], []
    notes, where = [], []
    under, raised, closing = [], {}, {}                  # feet: the notes' words by leaf; the raised figures; each page's last word
    stream, alone = [], []      # (token, leaf, line start, indent, line end, short, verse?)
    for leaf in range(first, last + 1):
        rows = copies[0][leaf]
        if leaf in skip or not rows:
            continue
        b, bs, be = base[leaf] if leaf in base else flat(rows, cfg)
        foot = feet.get(leaf, len(b))
        if str(leaf) in cfg.get("notes", {}):
            opens = cfg.get("foot", {}).get(str(leaf))        # the foot's first words as the OCR reads them, where the type's width does not tell it
            cut = small_type(rows) if opens is None else len(rows) if not opens else next((i for i, l in enumerate(rows) if " ".join(l.toks).startswith(opens)), None)
            if cut is None: raise SystemExit(f"{slug}: leaf {leaf} has no line opening {opens!r}")
            foot = sum(len(l.toks) for l in rows[:cut])
            foot -= sum(1 for t in b[:foot] if SOFT in t)
        here = [k for k, s in enumerate(side) if leaf in s]
        others = [side[k][leaf] for k in here]
        loose = [n + 1 for n, k in enumerate(here) if cfg["copies"][k + 1][0] in cfg.get("loose", [])]
        if not others:
            alone.append(leaf)
        figures = collections.defaultdict(lambda: [[], False])           # base word: the wreckage of the raised figure after it
        for i, w, sure in marked[0].get(leaf, []): figures[i][0].append(w); figures[i][1] |= sure
        votes = collections.defaultdict(list)
        for i, (st, ind) in enumerate(bs):
            if st: votes[i].append(ind)
        for c, (o, os_, _) in zip(here, others):
            onto = {}
            for a, j, n in difflib.SequenceMatcher(None, [key(t) for t in b], [key(t) for t in o], autojunk=False).get_matching_blocks():
                for k in range(n):
                    onto[j + k] = a + k
                    if bs[a + k][0] and os_[j + k][0]: votes[a + k].append(os_[j + k][1])
            for i, w, sure in marked[c + 1].get(leaf, []):
                i = onto.get(i, onto.get(i - 1, -2) + 1)
                if i >= 0: figures[i][0].append(w); figures[i][1] |= sure
        before = len(stream)
        reset = [n + 1 for n, k in enumerate(here) if cfg["copies"][k + 1][0] in cfg.get("reset", [])]
        res = vote_page(b, [o[0] for o in others], lex, log, loose, reset)
        seen, spots = set(), []
        for t, i in res:
            if not 0 <= i < len(b) or i in seen:
                stream.append([t, leaf, False, False, False, False]); continue
            seen.add(i)
            v = votes.get(i, [])
            stream.append([t, leaf, bs[i][0], bool(v) and sum(v) * 2 >= len(v), be[i][0], be[i][1]])
            if i < foot: body_end = len(stream)
            if i in figures: spots.append((len(stream) - 1, *figures[i]))
        if cfg.get("feet"):
            if foot < len(b):
                under.append((leaf, [(s[0], s[2], s[3]) for s in stream[body_end:]]))
            raised[leaf] = [(stream[i], w, sure) for i, w, sure in spots]
        notes += [[s[0] for s in stream[body_end:]]] if foot < len(b) else []
        where += [leaf] if foot < len(b) else []
        if foot < len(b): del stream[body_end:]
        if stream: closing[leaf] = stream[-1]
        # a run of three words two copies print and the page built from them does not
        made = {tuple(x) for x in threes([hard(s[0]) for s in stream[before:]] + (notes[-1] if foot < len(b) else []))}
        sets = [{tuple(x) for x in threes([hard(x) for x in toks])} for toks in [b] + [o[0] for o in others]]
        seen2 = collections.Counter(x for s in sets for x in s)
        lost = [x for x, c in seen2.items() if c * 2 > len(sets) and c > 1 and x not in made]
        if lost: log["lost"].append((leaf, len(lost), [" ".join(x) for x in lost[:6]]))
    numbered = number_notes(cfg, under, raised, closing, dict(groupby_leaf(stream)), log) if cfg.get("feet") else {}
    joined = []                                          # a word cut by the foot of a page
    for s in stream:
        if joined and joined[-1][1] != s[1] and re.search(r"[^\W\d_]-$", vn.bare(joined[-1][0])) and re.match(r"[a-z]", s[0]):
            joined[-1][0] = vn.bare(joined[-1][0]) + SOFT + s[0] + vn.only(joined[-1][0])
            s = None
        if s: joined.append(s)
    stream = joined
    often = collections.Counter(re.sub(r"\W", "", s[0]) for s in stream)
    for s in list(stream):                               # rule 7
        m = re.fullmatch(r"([\"'(]*)([A-Za-z']+?)([.,;:!?\"')]*)", s[0])
        if m and not known(m.group(2), lex) and m.group(2)[1:].islower() and often[m.group(2)] < 3:
            w = m.group(2)
            cuts = {(w[:k], w[k:]) for k in range(1, len(w)) if (w[:k].lower() in SMALL and len(w) - k > 1 and w[k:] in lex) or (w[k:] in SMALL and w[:k].lower() in lex and k > 1)}
            if len(cuts) == 1:
                a, b = cuts.pop(); i = stream.index(s)
                stream[i:i + 1] = [[m.group(1) + a, *s[1:4], False, False], [b + m.group(3), s[1], False, False, s[4], s[5]]]
                log["run together"] = log.get("run together", 0) + 1
    missing = []
    for leaf, wrong, right in cfg.get("fix", []):        # rule 6
        toks = wrong.split()
        at = [i for i in range(len(stream)) if stream[i][1] == leaf and [hard(s[0]) for s in stream[i:i + len(toks)]] == toks]
        if len(at) != 1:
            missing.append(f"fix {leaf} {wrong!r} found {len(at)} times"); continue
        new = right.split(); old = stream[at[0]:at[0] + len(toks)]
        stream[at[0]:at[0] + len(toks)] = [[t] + old[max(0, len(old) - len(new) + k)][1:] for k, t in enumerate(new)]
    if missing:
        raise SystemExit(f"{slug}: " + "; ".join(missing))
    for leaf, label, *opening in cfg["chapters"]:        # the ornamental first letter, which no OCR reads
        if opening:
            at = next(i for i, s in enumerate(stream) if s[1] == leaf)
            words = opening[0].split()
            end = next((i for i in range(at, at + 40) if key(stream[i][0]) == key(words[-1]) and i - at >= len(words) - 2), None)
            if end is None and key(stream[at][0]) == key(words[-1]):    # the line beside the initial was lost whole
                end = at
            if end is None:
                raise SystemExit(f"{slug}: leaf {leaf} does not open with {opening[0]!r}: {[s[0] for s in stream[at:at + 14]]}")
            stream[at:end + 1] = [[w, leaf, k == 0, k == 0, False, False] for k, w in enumerate(words)]
    log["odd"] = []
    for i, s in enumerate(stream):
        w = vn.bare(s[0])
        if score((hard(w),), lex)[0] < 0 and not (w[:1].isupper() and w.isalpha() and len(w) > 2) and not (SOFT in w) and not re.fullmatch(r"[\"'(]*\d+[.,;:?!)'\"]*|[A-Z][A-Za-z]+(-[A-Z]?[a-z]+)*('s)?[.,;:?!'\"]*", w):
            log["odd"].append((s[1], " ".join(hard(x[0]) for x in stream[max(0, i - 4):i + 5])))
    hyph = collections.Counter(re.sub(r"^\W+|\W+$", "", s[0]).lower() for s in stream if "-" in s[0].strip("-") and SOFT not in s[0])
    plain = collections.Counter(key(s[0]) for s in stream if "-" not in s[0])
    chapters = {c[0]: c[1] for c in cfg["chapters"]}
    units, label, n, cur, lines, counts = [], None, 0, [], [], collections.Counter()
    def close():
        nonlocal cur, n
        if not cur: return
        verse = len(cur) > 1 and (n or cfg.get("poems")) and all(l[1] for l in cur) and sum(l[2] for l in cur) >= len(cur) - 1
        text, glue = "", False
        for toks, _, _ in cur:
            if verse and text: text += " / "; glue = True
            for t in toks:
                if t == "—": text += "—"; glue = True; continue
                text += t if glue or not text else " " + t
                glue = False
        cur = []
        n += 1
        units.append({"id": f"{slug}:{counts['ch']}.{n}", "ref": f"{label}, par. {n}", "text": text})
    pos = 0
    for leaf, grp in groupby_leaf(stream):
        if leaf in chapters:
            close(); label = chapters[leaf]; counts["ch"] += 1; n = 0
        lines = []
        for s in grp:
            if s[2] or not lines: lines.append([[], s[3], False])
            lines[-1][0].append(s[0]); lines[-1][2] = s[5] if s[4] else lines[-1][2]
        for k, (toks, ind, short) in enumerate(lines):
            run = ind and cur and cur[-1][1] and cur[-1][2] and (short or len(cur) > 1) and len(cur[0][0]) > 1 and cfg.get("verse", True) \
                and not re.search(r"[.!?][\"']?$", vn.bare(cur[-1][0][-1]))
            # an indented line after one that runs on is a line set beside an ornamental initial, not a paragraph
            open_ = cur and not cur[-1][1 + 1] and not re.search(r"[.!?:;][\"')\]*]*$|^—$", vn.bare(cur[-1][0][-1]))
            if (ind and not run and not open_) or not cur: close()
            cur.append((toks, ind, short))
    close()
    def clean(s):                                         # rule 5
        def join(m):
            a, b = m.group(1), m.group(2)
            whole, solid = (a + "-" + b).lower(), (a + b).lower()
            keep = hyph[whole] > 0 and not plain[solid] or (solid not in lex and not plain[solid] and a.lower() in lex and b.lower() in lex)
            return a + "-\x00" + b if keep else a + b
        s = re.sub(r"([\wà-ÿ]+)-\x01([\wà-ÿ]+)", join, s).replace("\x00", "").replace(SOFT, "")
        if cfg.get("long_dash"):                         # speech broken off: the long dash no OCR saw leaves a gap before the quotation mark
            s = re.sub(r"(?<=[\w,]) \"(?=\s|$)", '—"', s)
        s = re.sub(r"\s+([,;:.!?])", r"\1", s)
        if cfg.get("feet"): s = vn.roman(s, lex)
        for bad_, good in {**cfg.get("shared", {}), **cfg.get("sweep", {})}.items(): s = re.sub(bad_, good, s)
        if cfg.get("feet"): s = vn.quotes(s)
        return s
    for u in units: u["text"] = vn.show(clean(u["text"]))
    numbered = {k: clean(" ".join(v).replace(" — ", "—")) for k, v in numbered.items()}
    for u in units:                                       # rule 8
        if u["text"].count('"') % 2:
            at = [m.start() for m in re.finditer(LONE, u["text"])]
            if len(at) == 1:
                u["text"] = u["text"][:at[0]] + '"' + u["text"][at[0] + 1:]
                log["quotes"] = log.get("quotes", 0) + 1
    units = mend(slug, units, cfg.get("mend", []), log)
    if numbered: log["notes"] = vn.hang(units, mend_notes(slug, numbered, cfg.get("mend_notes", [])), curly, log.get("titled", ()))
    printed = [n for leaf in sorted(cfg.get("notes", {}), key=int) for n in cfg["notes"][leaf]]
    for u in units:                                       # a footnote rides on the paragraph that holds its mark
        for _ in re.findall(r"[*†‡¹²³⁴](?!\s\*)", u["text"]) if printed else []:
            u.setdefault("notes", []).append(curly(printed.pop(0)))
        u["text"] = curly(u["text"])
    if printed and "--text" not in sys.argv: raise SystemExit(f"{slug}: no mark in the text for the footnotes {printed}")
    words = sum(len(u["text"].split()) for u in units)
    bad = collections.Counter(w for u in units for w in re.findall(r"[A-Za-zà-ÿ’]+", u["text"]) if w[0].islower() and not known(w.replace("’", "'"), lex))
    log.update(words=words, unknown=sum(bad.values()), one_copy_only=alone)
    return units, log, bad


# a single quotation mark standing where a double one would, and not an elision
LONE = (r"(?:(?<=^)|(?<=\s))'(?=\w)(?!'(?:n|em|t\w+|T\w+|most|bout|fore|round|cause|way|d|s|stead|gainst|cross|low|a|lowed|nother|cept|phone|bus|flu)\b)"
        r"|(?<=[\w][,.!?])'(?=\s|$)")


def mend(slug, units, rows, log):
    """Rule 6 on the finished text, straight quotation marks, a line to a paragraph: [words as they stand, words as printed].
    "\\n" makes or unmakes a paragraph. Each must be found exactly once."""
    heads = [(u["id"].split(":")[1].split(".")[0], u["ref"].rsplit(", par. ", 1)[0]) for u in units]
    page = {}
    chapters = []
    for h, u in zip(heads, units):
        if h not in page: page[h] = []; chapters.append(h)
        page[h].append(u["text"])
    text = {h: "\n".join(page[h]) for h in chapters}
    wrong = []
    for a, b in rows:
        at = [h for h in chapters for _ in range(text[h].count(a))]
        if not at:                                        # the place of a note no mark was read for may stand inside the words
            loose = "(%s*)" % vn.LOST
            at = [h for h in chapters for _ in re.findall(loose.join(map(re.escape, a)), text[h])]
            if len(at) == 1:
                hit = re.search(loose.join(map(re.escape, a)), text[at[0]]).group(0); b += "".join(re.findall(vn.LOST, hit)); a = hit
        if len(at) != 1: wrong.append(f"mend {a!r} found {len(at)} times"); continue
        text[at[0]] = text[at[0]].replace(a, b)
    if wrong: raise SystemExit(f"{slug}: " + "; ".join(wrong))
    out = []
    for h in chapters:
        for n, p in enumerate([p for p in text[h].split("\n") if p.strip()], 1):
            out.append({"id": f"{slug}:{h[0]}.{n}", "ref": f"{h[1]}, par. {n}", "text": p.strip()})
    log["straight"] = text
    return out


def number_notes(cfg, under, raised, closing, pages, log):
    """`feet`: rules 3 and 4 of vote_notes.py, chapter by chapter. Writes each mark on its word; -> {(chapter, number): words}"""
    out = {}
    heads = [c[0] for c in cfg["chapters"]] + [10 ** 9]
    log["counts"] = collections.Counter()
    for c, (lo, hi) in enumerate(zip(heads, heads[1:]), 1):
        notes = vn.split_notes([p for p in under if lo <= p[0] < hi])
        if notes and notes[0][1] == lo and notes[0][0] < 2:
            n, _, toks = notes.pop(0)
            if toks[0] in ("I", "l", "1"): toks = toks[1:]
            log.setdefault("titled", []).append((str(c), n)); out[(str(c), n)] = toks
        for leaf in sorted({n[1] for n in notes}):
            mine = [n[0] for n in notes if n[1] == leaf]
            words, orphan = raised.get(leaf, []), vn.orphans(pages.get(leaf, []))
            order = {id(s): i for i, s in enumerate(pages.get(leaf, []))}
            had = {id(w[0]) for w in words}
            words = sorted((w for w in [*words, *((s, ['"'], False) for s in orphan if id(s) not in had)] if id(w[0]) in order), key=lambda w: order[id(w[0])])
            byhand = {}
            for n, before in cfg.get("marks", {}).get(str(leaf), []):       # a figure no copy's OCR shows, read on the page image
                want, page = [key(w) for w in before.split()], pages[leaf]
                hit = [i for i in range(len(page)) if [key(hard(vn.bare(s[0]))) for s in page[i:i + len(want)]] == want]
                if len(hit) != 1 or n not in mine: raise SystemExit(f"marks: leaf {leaf} note {n}: {before!r} found {len(hit)} times")
                byhand[n] = page[hit[0] + len(want) - 1]
                if not before.endswith('"'): byhand[n][0] = re.sub(r"(?<=[.,;:\w])[\"']+$", "", byhand[n][0])
            got = {} if byhand else vn.place([n for n in mine if n], [(i, w, sure) for i, (_, w, sure) in enumerate(words)])
            for n in mine:
                log["counts"]["placed" if n in got or n in byhand else "unplaced"] += 1
                if n in byhand: byhand[n][0] += vn.mark(n)
                elif n in got:
                    s = words[got[n]][0]
                    if any(s is o for o in orphan): s[0] = re.sub(r"[\"']+$", "", s[0])
                    s[0] += vn.mark(n)
                else: closing[leaf][0] += vn.mark(n, lost=True); log.setdefault("loose_notes", []).append((leaf, n, [w for _, w, _ in words]))
        for n, leaf, toks in notes: out[(str(c), n)] = toks
        log.setdefault("numbers", []).append((lo, [n[0] for n in notes]))
    return out


def mend_notes(slug, notes, rows):
    """Like mend, in the footnotes."""
    wrong = []
    for a, b in rows:
        at = [k for k, v in notes.items() for _ in range(v.count(a))]
        if len(at) != 1: wrong.append(f"mend_notes {a!r} found {len(at)} times"); continue
        notes[at[0]] = notes[at[0]].replace(a, b)
    if wrong: raise SystemExit(f"{slug}: " + "; ".join(wrong))
    return notes


def threes(toks):
    k = [key(t) for t in toks if re.search(r"\w", t)]
    return [k[i:i + 3] for i in range(len(k) - 2)]


def groupby_leaf(stream):
    import itertools
    return [(k, list(g)) for k, g in itertools.groupby(stream, key=lambda s: s[1])]


def document(slug, cfg, units, log):
    how = (f"{len(cfg['copies'])} copies of the same printing voted word by word" if len(cfg["copies"]) > 1 else "ONE copy's OCR, with nothing to vote against")
    if cfg.get("reset"): how = "one copy's OCR, set against a later setting of the same book, which mends single readings and never adds words"
    if cfg.get("mend"): how += f", and {len(cfg['mend'])} damaged places put right against the page images"
    return {"slug": slug, "title": cfg["title"], "author": cfg["author"],
            "source": {"format": "voted-scans", "archive_id": cfg["copies"][0][0], "copies": [c[0] for c in cfg["copies"]],
                       "printing": cfg["printing"], "tool": "canon-corpus/pipeline/vote_scans.py"},
            "scheme": {"apparatus": f"{how}: {log['voted']} places settled by a majority, {log['word list']} by a word list, "
                                    f"{log['points']} differ only in points or capitals, {log['unsettled']} left as the first copy reads. "
                                    "Running heads and folios removed. " + cfg.get("left_out", "Pictures are not carried."),
                       "honesty": "Not proofread by eye against the page. " + cfg.get("honesty", "Chapter and paragraph are this printing's own.")},
            "rights": {"license": f"Public domain in the United States (first published {cfg.get('year', 1931)})",
                       "jurisdiction": "US. Outside the United States the author's life-plus term may still run.",
                       "redistribute_whole": True},
            "units": units}


def pack(doc):
    raw = (json.dumps(doc, ensure_ascii=False, indent=0) + "\n").encode("utf-8")
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0, filename="") as g:
        g.write(raw)
    return raw, buf.getvalue()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    books = json.load(open(CONFIG, encoding="utf-8"))["books"]
    if not args: sys.exit(__doc__)
    slugs = list(books) if args[0] == "all" else args
    os.makedirs(COPIES, exist_ok=True)
    if "--fetch" in sys.argv:
        get = lambda url, dest: os.path.exists(dest) or os.replace(urllib.request.urlretrieve(url, dest + ".part")[0], dest)
        get(WORDS_URL, os.path.join(COPIES, "words_alpha.txt"))
        for s in slugs:
            for ident, fn, sha in books[s]["copies"]:
                get("https://archive.org/download/" + ident + "/" + urllib.parse.quote(fn or ident + "_djvu.xml"), os.path.join(COPIES, ident + ".xml"))
                print(s, ident, hashlib.sha256(open(os.path.join(COPIES, ident + ".xml"), "rb").read()).hexdigest())
        return
    lex, bad = load_lex(), 0
    shipped = json.load(open(SHIPPED, encoding="utf-8")) if os.path.exists(SHIPPED) else {}
    for s in slugs:
        units, log, odd = build(s, books[s], lex)
        if "--text" in sys.argv: print("\n".join("## " + h[1] + "\n" + x for h, x in log["straight"].items())); continue
        raw, gz = pack(document(s, books[s], units, log))
        dest = os.path.join(OUT, s + ".unscanned.json.gz")
        print(f"{s}: {len(units)} units, {log['words']} words; " + ", ".join(f"{k} {log[k]}" for k in ("voted", "word list", "points", "unsettled", "unknown")),
              "one copy only:", log["one_copy_only"], hashlib.sha256(raw).hexdigest())
        if "--report" in sys.argv:
            for p in log["places"]: print("   ", p)
            for p in log["lost"]: print("  lost", *p)
            for p in log["odd"]: print("  odd", *p)
            for u in units:                              # quotation marks that do not pair
                q = re.sub(r"[^“”]", "", u["text"])
                if re.search(r"““|””|^”", q) or re.search(r"(?<=\w)“|”(?=\w)", u["text"]) or (q.endswith("“") and not re.match(r"“", next((v["text"] for v in units[units.index(u) + 1:]), "“"))): print("  quotes", u["id"], u["text"][:60], "|", u["text"][-60:])
        elif "--check" in sys.argv:
            same = os.path.exists(dest) and gzip.open(dest).read() == raw
            print("   ", "same" if same else "DIFFERS"); bad += not same
        else:
            open(dest, "wb").write(gz)
            shipped[s] = {"archive_id": books[s]["copies"][0][0], "sha256": hashlib.sha256(raw).hexdigest()}
            with open(SHIPPED, "w", encoding="utf-8") as f:
                json.dump(dict(sorted(shipped.items())), f, indent=1); f.write("\n")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
