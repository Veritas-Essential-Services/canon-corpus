# Short-pieces tools

These are the scratch tools that cut the rows in `docs/short-pieces/SHORT-PIECES.tsv` during the 2026-12 batches, kept for reuse. They are **not part of the build**. The TSV is the record, and `pipeline/extract_short_pieces.py --check` is the test. Every script works in a scratch folder given by `$SP_WORK` (default `/tmp/short-pieces`), and the shelf and TSV files they write live in this repo.

You run them in this order:

1. `build_held.py` writes `held_pg.json`, which maps every Gutenberg number already on a shelf to that shelf. Cuts from a book that is already shelved point at the existing shelf.
2. Put Gutenberg's `pg_catalog.csv` (gutenberg.org/cache/epub/feeds/) and the plain-text books you want to search (`pg/<number>.txt`) in `$SP_WORK`.
3. `locate.py <kind>...` finds each todo title as a standalone line in those books, gated by the author's surname. It writes `hits_<kinds>.json`. Read every hit before you use it.
4. Write a specs file, `{piece: {"tid": "<pg number>", "start": <0-based line>, "end": <0-based line> | "re:<regex>" | null}}`. When `end` is null, `locate.find_end` guesses where the piece ends from the next heading in the same style.
5. `mkloc.py specs.json locs.json` turns each spec into a `lines:` locator. It asserts that `extract_short_pieces.cut_lines` gives back exactly those lines. A regex never contains `|`, because the locator is split on it.
6. `mkshelf.py <shelf> locs.json "<about>"` adds any book that isn't held yet to `pipeline/<shelf>_shelf.json`. Then run `fetch_shelf.py <shelf>` and `--verify --record`. The surname gate may need multi-word forms for common-word surnames.
7. `apply.py locs.json <shelf> [notes.json]` sets those rows to `ok` and copies the texts into `data/corpus/`. In notes, a string is the row's note, and `[status, note]` sets a row that has no locator (for example `held`).

`hymns.py` is the hymnal variant of steps 3 to 5. It matches each hymn by its first line in `firstlines.json`, then cuts from hymn number n to n+1.
