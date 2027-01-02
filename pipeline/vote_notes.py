#!/usr/bin/env python3
"""Numbered footnotes for pipeline/vote_scans.py: a book with hundreds of them, set in smaller type, read by rule ("feet": true).

1. The foot of a page is its run of last lines in the smaller type: the one cut that puts fewest lines on the wrong side.
2. The small raised figure in the text is the one thing no OCR reads ("God.*", "words.\\" *°"). Each copy's wreckage of it is lifted
   out before the vote, so it is never printed as a letter, and its place is kept.
3. The notes of a chapter are numbered 1, 2, 3 ... without a gap, so a number the OCR misread is known from its neighbours. Short
   notes set two or three to a line are put back in their order.
4. A mark goes to a note when its figure reads as that number, or when the marks between two such are as many as the notes between
   them. Any other note stands with the page's paragraph, unmarked in the text, and is counted (`unplaced`).
prov: 2027-01-02 claude-opus-5-6 drafted; fable_review: pending.
"""
import itertools, re, statistics

SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
JUNK = r"°®™*¢¥^+>»›«<©#~"
PLACED, GONE = 0xE000, 0xE010                            # private figures while the text is being worked: read by no other rule
LOST = "[\ue010-\ue01f]"
CITE = r"(?:\b(?:[Pp]p?|cit|[ICT]?[bh]id|ibid|Do|Cf|ed|sqq?|ff?|Opp|vols?)\b[.,]?|\b1[5-9]\d\d\b|\d+-\d+|^\W?\d{1,3} [A-Z§])"   # what a line of references holds
CORE = re.compile(r"^(.*?[\w)\]…][.,;:!?…]*[\"']{0,2})([%s?!'\"|:\\\d]+)$" % re.escape(JUNK))


def body_height(pages):
    return statistics.median(l.h for r in pages for l in r if len(l.toks) > 5)


def cut(rows, big, small=0.87):
    """Rule 1. `big` is the book's usual height of line."""
    mark = []
    for l in rows:
        s = " ".join(l.toks)
        mark.append(0 if len(s) < 4 else 1 if l.h > small * big else -1)     # 1: a line of the text, -1: of the notes
    best, at, run = None, len(rows), 0
    after = sum(1 for m in mark if m > 0)                                     # text lines standing below the cut
    before = 0
    for i in range(len(rows) + 1):
        bad = before + after
        if best is None or bad <= best: best, at = bad, i
        if i < len(rows):
            before += mark[i] < 0
            after -= mark[i] > 0
    mid = lambda l: (l.y0 + l.y1) / 2
    while 1 < at < len(rows) and min(len(rows[at - 1].toks), len(rows[at].toks)) > 2 and 0.6 * big < mid(rows[at]) - mid(rows[at - 1]) < 1.38 * big:
        at -= 1                                                               # set as close as the notes are: a tall line of theirs
    return at


def lift(toks, starts, ends, foot):
    """Rule 2 on one page. -> (toks, starts, ends, foot, [(index of the word it follows, wreckage, sure?)])."""
    out, marks = ([], [], []), []
    nfoot = foot
    for i, t in enumerate(toks):
        keep = t
        if i < foot and out[0]:
            m = CORE.match(t)
            if not re.search(r"[^\W\d_]", t) and re.search("[%s]" % re.escape(JUNK), t) and not re.search(r"[§$£=]", t):
                marks.append((len(out[0]) - 1, t, True)); nfoot -= 1
                if ends[i][0]: out[2][-1] = ends[i]
                continue
            if re.fullmatch(r"\d{1,3}[\"'?]?|[\"'?]{2,}", t) and re.search(r"[.,;:!?][\"']?$", out[0][-1]) and not re.match(r"\d{1,3}$", t):
                marks.append((len(out[0]) - 1, t, bool(re.search(r"\d", t)))); nfoot -= 1
                if ends[i][0]: out[2][-1] = ends[i]
                continue
            if m and re.search(r"[^\W\d_]|\)", m.group(1)):
                core, bad = m.groups()
                sure = bool(re.search("[%s\\d]" % re.escape(JUNK), bad)) or bool(re.search(r"[.,;:][\"']?$", core) and re.search(r"[?!]", bad))
                if sure and not re.search(r"[A-Za-z]\d+$", t):
                    marks.append((len(out[0]), bad, True)); keep = core
                elif re.fullmatch(r"['\"]+", bad) and re.search(r"[.,;:!?][\"']$", core):
                    marks.append((len(out[0]), bad, False))
        out[0].append(keep); out[1].append(starts[i]); out[2].append(ends[i])
    return out[0], out[1], out[2], nfoot, marks


def split_notes(pages):
    """Rule 3. pages: [(leaf, [(token, line start, indented)])] of one chapter -> [[number, leaf, [tokens]]]. The openings are chosen
    together: the rising run of numbers that agrees best with the figures as read, a gap or a misread figure costing a little."""
    cand = []                                                                 # (page, token, figure as read or 0, line start, indented)
    for p, (_, toks) in enumerate(pages):
        for i, (t, start, ind) in enumerate(toks[:-1]):
            nxt = toks[i + 1][0]
            if start and ind and re.fullmatch("[%s]{1,2}" % re.escape(JUNK), t): cand.append((p, i, 0, True, True)); continue
            m = re.fullmatch(r"[\"'*(°#~]*(\d{1,4}|[Il])[\"'*.,]?", t)
            if not m or len(m.group(1)) > 3 and not (start and ind and m.group(1)[:1] == "1" and not 1500 < int(m.group(1)) < 1932) or re.match(r"[,;.)]", nxt): continue
            v = 1 if m.group(1) in "Il" else int(m.group(1))
            if start and (ind or m.group(1) not in "Il"): cand.append((p, i, v, True, ind))
            elif i and re.search(r"[.)\"'\],]$", toks[i - 1][0]) and re.match(r"[\"'(\[]?[A-Z]", nxt) and m.group(1) not in "Il": cand.append((p, i, v, False, False))
    def alike(a, b):                                                          # one figure misread, lost or added
        a, b = str(a), str(b)
        if len(a) == len(b): return sum(x != y for x, y in zip(a, b)) == 1
        a, b = sorted((a, b), key=len)
        return len(b) - len(a) == 1 and any(b[:k] + b[k + 1:] == a for k in range(len(b)))
    def worth(c, n):
        _, _, v, start, ind = c
        if v == n: return 3 if start and ind else 2 if start else 1.5
        if start and ind: return 1 if v and alike(v, n) else 0.2 if not v else -2
        return None
    passed = [1.0 if c[2] and c[3] and c[4] else 0 for c in cand]             # a numbered, indented line left out costs this
    best = {(-1, 0): (0.0, None)}                                             # (candidate, its number): (score, before)
    for i, c in enumerate(cand):
        for n in range(1, i + 9):
            w = worth(c, n)
            if w is None: continue
            top = None
            for j in range(i - 1, max(-2, i - 10), -1):
                for gap in range(0, 7):
                    if (j, n - 1 - gap) in best and (j < 0) == (n - 1 - gap == 0):
                        s = best[j, n - 1 - gap][0] + w - gap - sum(passed[j + 1:i])
                        if top is None or s > top[0]: top = (s, (j, n - 1 - gap))
            if top: best[i, n] = top
    at = max(best, key=lambda k: best[k][0] - sum(passed[k[0] + 1:]))
    got = {}
    while at and at[0] >= 0: got[at[1]] = cand[at[0]]; at = best[at][1]
    for n in range(1, max(got, default=0)):                                   # short notes set side by side, read across in the wrong order
        if n in got: continue
        near = {got[k][0] for k in (n - 1, n + 1, n - 2, n + 2) if k in got}
        hit = [c for c in cand if c[2] == n and c[0] in near and c not in got.values()]
        if len(hit) == 1: got[n] = hit[0]
    notes = []
    for p, (leaf, toks) in enumerate(pages):
        cuts = sorted((c[1], n) for n, c in got.items() if c[0] == p)
        lead = [t for t, _, _ in (toks[:cuts[0][0]] if cuts else toks)]
        if notes and lead and re.search(r"[^\W\d_]-$", notes[-1][2][-1] if notes[-1][2] else "") and re.match(r"[a-zà-ÿ]", lead[0]):
            notes[-1][2][-1] += "\x01" + lead.pop(0)                           # a word cut by the foot of the page
        if notes: notes[-1][2] += lead
        elif lead: notes.append([0, leaf, lead])
        new = [[n, leaf, [t for t, _, _ in toks[i + 1:(cuts[k + 1][0] if k + 1 < len(cuts) else len(toks))]]] for k, (i, n) in enumerate(cuts)]
        notes += sorted(new, key=lambda x: x[0])
    return notes


def orphans(page):
    """Words that end in a quotation mark no quotation opened: as often as not the raised figure of a note, read as one.
    page: the stream's rows, [token, leaf, line start, indented, ...]."""
    out, on = [], None                                          # None: the paragraph began on the page before
    for s in page:
        t = bare(s[0])
        if s[2] and s[3]: on = False
        if re.match(r"[(\['—]*\"", t): on = True
        if re.search(r"\w.*\"[^\w\"]*$", t):
            if on is False: out.append(s)
            on = False
        elif t == '"': on = not on
    return out


def place(numbers, marks):
    """Rule 4 on one page. numbers: the notes that open there; marks: [(position, [wreckages], sure?)] -> {number: position}"""
    got, lo = {}, -1
    marks = sorted(marks)
    for n in numbers:                                                         # figures that read as the number itself
        hit = [p for p, w, s in marks if p > lo and any(re.sub(r"\D", "", x) == str(n) for x in w)]
        if hit and (n > 9 or len(hit) == 1 and sum(s for _, _, s in marks) != len(numbers)): got[n] = lo = hit[0]
    edge = [(None, -1)] + sorted(got.items(), key=lambda x: x[1]) + [(None, 10 ** 9)]
    for (a, pa), (b, pb) in zip(edge, edge[1:]):
        todo = [n for n in numbers if n not in got and (a is None or n > a) and (b is None or n < b)]
        room = [(p, s) for p, _, s in marks if pa < p < pb]
        sure = [p for p, s in room if s]
        pick = sure if len(sure) == len(todo) else [p for p, _ in room] if len(room) == len(todo) else []
        if not pick and len(room) > len(todo) > 0:                            # more figures than notes: those most copies show, if that settles it
            heft = {p: sum(bool(re.search("[%s\\d]" % re.escape(JUNK), x)) for x in w) for p, w, _ in marks if pa < p < pb}
            best = sorted(heft, key=lambda p: -heft[p])
            if heft[best[len(todo) - 1]] > heft[best[len(todo)]]: pick = sorted(best[:len(todo)])
        got.update(zip(todo, pick))
    return got


def mark(n, lost=False):
    return "".join(chr((GONE if lost else PLACED) + int(d)) for d in str(n)) + ("\ue01f" if lost else "")


def bare(s): return re.sub("[\ue000-\ue01f]", "", s)
def only(s): return re.sub("[^\ue000-\ue01f]", "", s)


def show(s):
    """The placed marks as raised figures."""
    return re.sub("[\ue000-\ue009]", lambda m: "⁰¹²³⁴⁵⁶⁷⁸⁹"[ord(m.group(0)) - PLACED], s)


def hang(units, notes, curly, titled=()):
    """Each note on the paragraph that holds its mark, or on the last paragraph of the page where no mark was read."""
    done = set()
    for u in units:
        ch = u["id"].split(":")[1].split(".")[0]
        for k in titled:                                                      # the note on the chapter's title stands on its first paragraph
            if k[0] == ch and k not in done: done.add(k); u["notes"] = [curly(notes[k])]
        hits = []
        for m in re.finditer("([⁰¹²³⁴⁵⁶⁷⁸⁹]+)|([\ue010-\ue019]+)\ue01f", u["text"]):
            n = int(m.group(1).translate({ord(c): str(i) for i, c in enumerate("⁰¹²³⁴⁵⁶⁷⁸⁹")})) if m.group(1) else int("".join(str(ord(c) - GONE) for c in m.group(2)))
            hits.append((n, bool(m.group(1))))
        for n, seen in sorted(hits):
            if (ch, n) not in notes: raise SystemExit(f"{u['id']}: no note {n}")
            done.add((ch, n))
            u.setdefault("notes", []).append((f"{n}. " if n else "") + curly(notes[(ch, n)]) )
        u["text"] = re.sub("[\ue010-\ue01f]", "", u["text"])
    left = [k for k in notes if k not in done]
    if left: raise SystemExit(f"footnotes with no place: {left[:9]}")
    return len(notes)


def quotes(s):
    """Double quotation marks the old types set loose (" Institutes" / the law " ( ): each put to its word. Every mark is read as opening
    or closing at a cost (how it stands to the words beside it), the whole paragraph at once, so that one lost mark does not turn the rest
    about. A single mark may stand for a double one the scan dropped half of, where that mends a pair."""
    s = re.sub(r"(?<=\S)\"'(?=[\s\ue000-\ue01f,.;:)—]|$)", '"', re.sub(r"(^|(?<=[\s(]))'\"(?=\w)", '"', s))
    s = re.sub(r"\s[\"']{2}(?=[\ue000-\ue01f]?[—.:;,)])", '"', s)
    s = re.sub(r"(^|\s)(?:'\"|\"')(?=\s|$)", r'\1"', s)
    marks = []
    for m in re.finditer(r'"|(?<![^\s(—])\'(?= ?[\w])(?!(?:tis|twas|em|til)\b)|(?<=[\w.,?!])\'(?=[\s—;:,.)]|$)(?<!s\')', s):
        left, right = s[:m.start()], s[m.end():]
        a, z = not left or left[-1].isspace(), not right or right[0].isspace()
        before, after = re.sub(r"[\s\ue000-\ue01f]+$", "", left)[-1:], right.lstrip()[:1]
        opens = 0 if a and not z else .5 if a else 0 if before in "([—" else 1.2 if not z else 3
        shuts = 0 if z and not a else .5 if z else 1.2 if not a else 3
        if after and after in ",;:.!?)]": opens, shuts = opens + 3, min(shuts, .3)
        if after == "—": opens, shuts = opens + 1.5, min(shuts, .6)
        if before == "—" and not z: shuts += 1
        marks.append((m.start(), m.group(0) == "'", opens, shuts))
    best = {False: (0, ()), True: (9, ())}
    for _, single, opens, shuts in marks:
        new = {}
        for now, (cost, way) in best.items():
            turns = [(True, cost + opens + (2.5 if now else 0) + (1 if single else 0), "o"), (False, cost + shuts + (0 if now else 2.5) + (1 if single else 0), "c")]
            if single: turns.append((now, cost, "-"))
            for to, c, how in turns:
                if to not in new or c < new[to][0]: new[to] = (c, (way, how))
        best = new
    way, hows = min((c + (1 if on else 0), on, w) for on, (c, w) in best.items())[2], []
    while way: way, how = way; hows.append(how)
    for (at, _, _, _), how in reversed(list(zip(marks, reversed(hows)))):
        left, right = s[:at], s[at + 1:]
        if how == "o": s = (left if not left or left[-1] in " ([—\n'" else left + " ") + '"' + right.lstrip(" ")
        elif how == "c": s = left.rstrip(" ") + '"' + (right if not right[:1].isalnum() else " " + right)
    return s


ROMAN = re.compile(r"(?=[ivxlc])c{0,3}(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})")


def roman(s, lex):
    """Small roman numerals the OCR misspelled (ili, xill, Ixxx, exlviii): put right where one change of l/i, I/l or e/c makes a numeral."""
    def one(m):
        w = m.group(0)
        if ROMAN.fullmatch(w) or w.isupper(): return w
        if (w.lower() in lex or w == "il") and not re.match(r"[.,]\s?(?:\d|[ivxl]+\b)", s[m.end():]) and w not in ("ili", "xil"): return w
        spots = [i for i, c in enumerate(w) if c in "liIe"]
        for k in range(1, len(spots) + 1):
            for pick in itertools.combinations(reversed(spots), k):
                x = "".join({"l": "i", "i": "l", "I": "l", "e": "c"}[c] if i in pick else c for i, c in enumerate(w))
                if ROMAN.fullmatch(x): return x
        return w
    return re.sub(r"(?<![\w'])[Ie]?[ivxlc]{1,7}(?![\w'])", one, s)


def unfold(pages, spec):
    """Texts printed side by side across a page and the next, each set down whole, one after another. spec: `heads`, the pattern each
    column opens with; `after`, the pattern of the first line below the columns; `drop`, a running head caught among them."""
    def parts(rows):
        at = [next((i for i, l in enumerate(rows) if re.search(h, " ".join(l.toks))), None) for h in spec["heads"]]
        return at if None not in at and at == sorted(at) else None
    for i in range(len(pages) - 1):
        a, b = parts(pages[i]), parts(pages[i + 1])
        if not a or not b: continue
        one, two = pages[i], [l for l in pages[i + 1]]
        end = next((k for k, l in enumerate(two) if k > b[-1] and re.search(spec["after"], " ".join(l.toks))), len(two))
        big = statistics.median(l.h for l in one[:a[0]])
        x0, x1 = min(l.x0 for l in one[:a[0]]), max(l.x1 for l in one[:a[0]])
        def column(rows, first):
            rows = [l for l in rows if not re.search(spec["drop"], " ".join(l.toks))]
            return [l._replace(x0=x0 + (0.05 * (x1 - x0) if first and k < 2 else 0), x1=x1, h=big) for k, l in enumerate(rows)]
        whole = [column(one[p:q], True) + column(two[r + 1:s], False)
                 for p, q, r, s in zip(a, a[1:] + [len(one)], b, b[1:] + [end])]
        pages = list(pages)
        pages[i], pages[i + 1] = one[:a[0]] + sum(whole[:-1], []), whole[-1] + two[end:]
        return pages
    raise SystemExit(f"columns {spec['heads']}: not found side by side on two pages")


def likelier(two, seen):
    """Of two readings the word list cannot choose between: a 3 is what these scans read as 8; a word the book uses often stands
    against one it does not; and a word an underline ate is the shorter. -> 0, 1 or None."""
    a, b = (" ".join(r) for r in two)
    if len(a) == len(b) and a != b and all(x == y or {x, y} == {"3", "8"} for x, y in zip(a, b)): return int(b.count("3") > a.count("3"))
    k = [[re.sub(r"[^a-zà-ÿ]", "", w.lower()) for w in r] for r in two]
    if k[0] == k[1] or not all(k[0]) or not all(k[1]): return None
    n = [min((seen[w] for w in x), default=0) for x in k]
    if max(n) >= 3 * max(1, min(n)): return n.index(max(n))
    size = [len("".join(x)) for x in k]
    return size.index(max(size)) if min(size) < 0.7 * max(size) else None
