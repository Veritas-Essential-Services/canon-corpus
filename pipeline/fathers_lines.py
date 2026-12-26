#!/usr/bin/env python3
"""
fathers_lines.py -- which unit a footnote's line number points at, for the
OGL fathers (First1KGreek, CSEL). Used by tag_fathers.scripture().

WHY. An edition's apparatus sits at the foot of its page and cites by LINE
("24 Psalm. 19, 5."). The converter keeps a footnote on the unit open where
the page ends, so a page holding the end of 2.3.1 and the start of 2.3.2
gave 2.3.1's quotation of Ps 19 to 2.3.2. Here the TEI is walked again:
every text line gets (page, line) -- from <lb n> anchors plus newlines in
First1KGreek, from counting <lb/> in CSEL -- and is found, by its letters,
in the built book's units in order. A reference whose note gives a line is
then filed under the unit holding that line on that page. A line not found
(a heading, a two-letter scrap) falls back to the nearest found line on the
page; none found, the reference stays where the note was.

walk() -> ([(page, line, text)], [(page, footnote text)]);
unit_of_lines(lines, units) -> {(page, line): [unit ids]}; locate().
"""
import re
import unicodedata
TOK=re.compile(r'<(/?)([A-Za-z:]+)([^>]*?)(/?)>|([^<]+)', re.S)
def norm(s):
    s=unicodedata.normalize('NFD',s.lower())
    return ''.join(c for c in s if c.isalpha() and not unicodedata.combining(c))
def walk(path):
    """[(page, line, text)] for the text, and [(page, note_text)] for footnotes, in order."""
    x=open(path,encoding='utf-8').read()
    b=x.find('<body'); x=x[b:] if b>=0 else x
    # First1KGreek marks every fifth line (<lb n="5"/>) and breaks the XML
    # at each printed line; CSEL closes every line with <lb/> (a stray
    # <lb n="25"/> here and there). Count by whichever the file does.
    with_n = len(re.findall(r'<lb\s+n=', x))
    numbered = with_n > len(re.findall(r'<lb\b', x)) / 2
    page=None; line=1; lines=[]; notes=[]; cur=[]; skip=0; nbuf=None; ndepth=0
    def flush():
        t=''.join(cur).strip()
        if t: lines.append((page,line,t))
        cur.clear()
    for m in TOK.finditer(x):
        close,tag,attrs,selfc,text=m.groups()
        if text is not None:
            if nbuf is not None: nbuf.append(text); continue
            if skip: continue
            if numbered:
                parts=text.split('\n')
                for i,p in enumerate(parts):
                    if i: 
                        if ''.join(cur).strip(): flush(); line+=1
                        else: cur.clear()
                    cur.append(p)
            else: cur.append(text)
            continue
        tag=tag.split(':')[-1]
        if tag=='note':
            if selfc: continue
            if not close:
                if nbuf is None: nbuf=[]; ntype=attrs
                ndepth+=1
            else:
                ndepth-=1
                if ndepth==0:
                    t=re.sub(r'\s+',' ',''.join(nbuf)).strip()
                    if 'footnote' in ntype: notes.append((page,t))
                    nbuf=None
            continue
        if nbuf is not None: continue
        if tag=='pb':
            flush(); n=re.search(r'n="([^"]*)"',attrs); page=n.group(1) if n else page; line=1; continue
        if tag=='lb':
            n=re.search(r'n="(\d+)"',attrs)
            if numbered and n:
                if ''.join(cur).strip(): flush(); line=int(n.group(1))   # at a line's end: the next line is n
                else: line=int(n.group(1))                              # at a line's start: this line is n
            elif not numbered:
                flush(); line+=1
            continue
        if tag in ('head','teiHeader','bibl') :
            skip += -1 if close else (0 if selfc else 1)
    flush()
    return lines, notes
def unit_of_lines(lines, units):
    """{(page, line): [unit ids]}: each line's text found, by its letters, in
    the units' text in order; a line where one unit ends and the next begins
    holds both. A page with far more lines than the book's usual page (a
    lost <pb>, two printed pages run together) is left out: its footnotes'
    line numbers cannot be trusted to point into it."""
    big = []
    owner = []
    for u in units:
        t = norm(u["text"])
        big.append(t)
        owner += [u["id"]] * len(t)
    big = "".join(big)
    cur = 0
    out = {}
    for page, line, t in lines:
        k = norm(t)
        if len(k) < 6:
            continue
        i = big.find(k[:24], cur)
        if i < 0 or i - cur > 4000:
            continue
        end = min(i + len(k) - 1, len(owner) - 1)
        cur = i
        ids = [owner[i]] + ([owner[end]] if owner[end] != owner[i] else [])
        out.setdefault((page, line), [])
        out[(page, line)] += [u for u in ids if u not in out[(page, line)]]
    most = {}
    for page, line in out:
        most[page] = max(most.get(page, 0), line)
    if most:
        usual = sorted(most.values())[len(most) // 2]
        bad = {p for p, n in most.items() if n > usual * 1.4 + 2}
        out = {k: v for k, v in out.items() if k[0] not in bad}
    return out


def locate(page, line, lmap, reach=3):
    """The units on `line` of `page`, else on the nearest mapped line within
    `reach` (a heading or scrap is not mapped), else []."""
    for d in range(reach + 1):
        for ln in ((line,) if d == 0 else (line - d, line + d)):
            u = lmap.get((page, ln))
            if u:
                return u
    return []
