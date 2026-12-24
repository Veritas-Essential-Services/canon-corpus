#!/usr/bin/env python3
"""Pin the Standard Ebooks books of a Public Domain Day, on the day.

    python3 pipeline/pin_se.py pd2027            # pin every `standard_ebooks` row whose day has come
    python3 pipeline/pin_se.py pd2027 --plan     # what it would do; asks nothing of the network

Standard Ebooks releases its edition of a book on the day the book enters the US public domain, in its own
GitHub repository. For each row of pipeline/<shelf>_shelf.json this finds that repository's newest commit,
joins the book from it exactly as fetch_sources.fetch_se will, puts it through the same rights gate (SE's
CC0 and US-public-domain lines), and writes {repo, commit, title, year, author, sha256} under `_se_pins`.
The book is also fetched into data/corpus/ (gitignored), so `structure_texts.py` straight afterwards builds it
and writes its manifest entry, with no need to fetch the whole collection. Commit the shelf and the manifest,
and the hosted Armarium has the book at its next rebuild. The text itself is never committed.

A row is left alone until its `_opens` day (reckoned as fetch_shelf.us_today does, at UTC-10); a row with no
`_opens` day is refused. Pinned rows are not pinned again. A repository not yet public is reported, and the
run can simply be repeated. prov: 2026-12-24 claude-opus-5-6 drafted; fable_review: pending.
"""
import hashlib, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fetch_shelf as sh
import fetch_sources as fs


def head_of(repo):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    p = subprocess.run(["git", "ls-remote", f"https://github.com/standardebooks/{repo}", "HEAD"],
                       capture_output=True, text=True, env=env, timeout=60)
    m = re.match(r"([0-9a-f]{40})\s", p.stdout)
    if not m:
        raise RuntimeError(f"no public repository standardebooks/{repo} yet")
    return m.group(1)


def pin(shelf, slug, today=None, head=head_of, get=None):
    """The pin for one row, or a RuntimeError saying why not."""
    path, title = shelf["standard_ebooks"][slug][:2]
    if slug not in shelf.get("_opens", {}):
        raise RuntimeError("no `_opens` day: refused")
    day = sh.waits(shelf, slug, today)
    if day:
        raise RuntimeError(f"waits until {day}")
    row = {"repo": path.replace("/", "_"), "title": re.sub(r"\s*\(.*\)$", "", title),
           "year": int(shelf["_opens"][slug][:4]) - 96, "author": shelf["_se_authors"][slug]}
    row["commit"] = head(row["repo"])
    joined, _ = fs.se_join(row, get)
    row["sha256"] = hashlib.sha256(joined.encode("utf-8")).hexdigest()
    return row


def main():
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    path = os.path.join(HERE, sys.argv[1] + "_shelf.json")
    shelf = json.load(open(path, encoding="utf-8"))
    pins, failed = shelf.setdefault("_se_pins", {}), []
    for slug in shelf.get("standard_ebooks", {}):
        if slug in pins:
            print(slug, "pinned already"); continue
        day = sh.waits(shelf, slug)
        if day or "--plan" in sys.argv:
            print(slug, f"waits until {day}" if day else "would be pinned"); continue
        try:
            pins[slug] = pin(shelf, slug)
            print(slug, "pinned at", pins[slug]["commit"][:12], "-", fs.fetch_se(slug, pins[slug]))
        except Exception as e:
            failed.append(slug)
            print(slug, "NOT PINNED:", e)
    if "--plan" not in sys.argv:
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            f.write(json.dumps(shelf, ensure_ascii=False, indent=1) + "\n")
        os.replace(path + ".tmp", path)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
