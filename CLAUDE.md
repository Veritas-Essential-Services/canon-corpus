---
model_log:
  - 2026-07-22 claude-fable-5 drafted (from git trailer; backfilled 2026-09-30)
  - 2026-09-06 claude-opus-5 edited (from git trailer; backfilled 2026-09-30)
  - 2026-09-07 claude-opus-5 edited (from git trailer; backfilled 2026-09-30)
  - 2026-09-26 claude-opus-5-5 edited (from git trailer; backfilled 2026-09-30)
  - 2026-09-27 claude-opus-5-5 edited (from git trailer; backfilled 2026-09-30)
  - 2026-10-19 claude-opus-5-5 edited
  - 2026-10-20 claude-opus-5-5 edited (Aphthonius commands)
  - 2026-11-03 claude-opus-5-5 edited (Bible dictionaries: Easton, Nave, Hurlbut's atlas)
  - 2026-11-03 claude-opus-5-5 edited (Church Homer collation command)
  - 2026-11-03 claude-opus-5-5 edited (declamations commands)
fable_review: pending
---
# canon-corpus — rules for AI sessions

<!-- board-protocol -->
## 🔴 Before working this repo — read the board

This repo is one project in a larger estate, and work here has been duplicated
elsewhere before. **Read these in order, before writing code:**

1. **`MindCastleintheCloud/4 - Indexes/MOC — Project Status.md`** — every project's
   declared state against its observed activity, plus the cross-project overlap
   section. **If this project appears in that overlap section, read the project it
   collides with first.**
2. **This project's `_STATUS` note** in the vault, if it has one.
3. **The rest of this file.**

The board is generated from `Claude/Projects/overwatch/seed.yml`. To change what it
says about this project, edit the seed and run:

```
cd ../overwatch && python bin/verify_disk.py --write && python bin/build.py
```

**Before ending a session:** commit here, then update the project's `_STATUS` note
and **bump its `updated:` date** — the board compares that date against what git
actually saw, and an unbumped date surfaces as a contradiction within a fortnight.

## What this is
The shared source + structure layer of the Canon OS (Rings 1–2): manifest-
driven fetchers and the structure_texts converters that turn public-domain
texts into unit-id JSON. Extracted from `patrimonium` 2026-07-22 (its
history up to commit `d33503e` is the pre-extraction acquisitions ledger).
Consumers: **armarium** (sibling repo), patrimonium, and later Memoria and
the Resolver. Owner: Adam — hobbyist; beginner-friendly explanations
appreciated.

The living truth for project state is the Obsidian vault:
`9 - Projects/Armarium/_STATUS — Armarium.md`. Read it first.

## Golden rules
1. **Manifests ARE the collection.** PERSEUS/CCEL/GUTENBERG_EXTRA dicts in
   `pipeline/fetch_sources.py` + `data/books/manifest.json` are committed;
   corpus texts and built JSON are gitignored and rebuildable. Commit
   history is the acquisitions ledger — one commit per acquisition wave.
2. **Never hand-edit a source text.** Fixes live in per-book rules in
   `structure_texts.py` so they rerun on refetch.
3. **The unit id is the CITATION spine** of the whole suite: canonical
   citation ↔ unit id ↔ any edition's page. Do not change existing id
   schemes without a vault ruling; CTS-URN alignment is pending (ids stay
   short, manifest records the URN per edition).
3b. **Identity is separate from the citation, and is the `uid`.**
   `pipeline/wh_uid.py`; the map is `data/uids/wordhoard.uids.json` and is
   COMMITTED — losing it silently renames every identifier in the Word
   Hoard. 🔴 **This repo is PUBLIC.** Private citations (vault note paths,
   Adam's own maxims) never go in it: they live in the house's private
   registry, `wordhoard/data/uids/house.uids.json`, which shares this one id
   space (`WhUidRegistry(..., shared_space=<this file>)`) and lists its uids
   here, bare, under `reserved`. Never delete a `reserved` entry, and never
   save this file with a `wh_uid.py` older than 2026-09-27 — an old one drops
   `reserved` on save. Ruled 2026-09-27. A citation says where to look; a uid says what you will find.
   Citations are unchanged and are not deprecated. A rebuild of existing
   content must mint ZERO (`build_witnesses.py --check`).
   🔴 Normative rules, all of them, in the vault:
   `9 - Projects/Canon OS/HOUSE STYLE — Addressing and Identity (2026-09-18).md`
3c. **A passage may have many WITNESSES; a witness has no identity of its
   own.** `<uid>/<witness>`, e.g. `wh-FXPPV85VPA/kjv.italic`. Two editions
   of one verse are two witnesses, never two passages. Every book declares
   its `reading_of_record`.
4. **Honesty fields are load-bearing.** Every book's `scheme.honesty`
   states its real citation resolution; never pretend precision.
5. **Builds are resumable + atomic** (temp-file + rename; skip finished
   books). Keep it that way — a killed run must never corrupt output.
6. IP posture: host/structure/publish public-domain freely; map facts
   about copyrighted translations, never copy. CCEL asks non-commercial
   use of some prepared editions — check per work before republishing.

## Commands
    python3 pipeline/fetch_sources.py        # fetch everything missing (resumable)
    python3 pipeline/fetch_sources.py --list # show the manifests
    python3 pipeline/structure_texts.py      # build data/books/*.json + manifest
    python3 tests/perseus_pin_test.py        # every Perseus file is asked for at a pinned commit (offline)
    python3 tests/perseus_pin_test.py --net  # ...and all 317 have the sha256 the manifest records
    python3 tests/structure_test.py          # 270 offline checks (no corpus needed)
    python3 tests/json_duplicate_keys_test.py # no committed JSON repeats a key (a git merge can)
    python3 tests/queue_books_test.py         # the illustrated-classics queue converter (QUEUE_BOOKS), synthetic
    python3 pipeline/extract_brewer.py --pdf P   # Brewer's 1894, from Adam's pinned PDF -> corpus
    python3 tests/wh_uid_test.py             # 73 identity-layer checks
    python3 pipeline/renewal_check.py --fetch           # NYPL's CCE renewals 1950-1991, pinned (gitignored)
    python3 pipeline/renewal_check.py "<author>" "<title>"  # was a 1931-63 US book renewed? (docs/NONRENEWAL-SWEEP.md)
    python3 tests/renewal_check_test.py                # its matching rules, offline
    python3 pipeline/bank_uids.py [--check] FILE...  # bank uids a room minted itself (Armarium plates) into the registry; mints 0
    python3 tests/latin_shelf_uid_test.py    # wave-1 Latin shelf uids (vault; skips when unreachable)
    python3 pipeline/build_versification.py --fetch    # TVTMS + WLC, pinned
    python3 pipeline/build_versification.py --check    # Hebrew->KJV map byte-identical; WLC invariants
    python3 pipeline/build_versification.py --measure  # BDB cites in Hebrew numbering: the evidence
    python3 tests/versification_test.py      # the map, offline
    python3 pipeline/build_vulgate_versification.py --fetch    # TVTMS + the Clementine, pinned
    python3 pipeline/build_vulgate_versification.py --check    # Vulgate->KJV map byte-identical; invariants
    python3 pipeline/build_vulgate_versification.py --measure  # the map vs proper names in both texts
    python3 pipeline/build_vulgate_versification.py --audit-douay  # the map vs the Douay's English
    python3 tests/vulgate_versification_test.py  # the Vulgate map, offline
    python3 pipeline/build_brenton_versification.py --fetch  # TVTMS + Brenton's USFM, pinned
    python3 pipeline/build_brenton_versification.py --check  # Brenton->KJV map byte-identical; invariants
    python3 pipeline/build_brenton_versification.py --audit  # the map vs Brenton's English aligned to the KJV's
    python3 tests/brenton_versification_test.py  # the Brenton map, offline
    python3 pipeline/build_english_versification.py --fetch  # Geneva, Tyndale, YLT, Darby, ASV, Coverdale, Bishops', pinned
    python3 pipeline/build_english_versification.py --check  # their KJV maps byte-identical; invariants
    python3 pipeline/build_english_versification.py --audit geneva  # verses a nearby KJV verse fits better
    python3 tests/english_versification_test.py  # the seven maps, offline
    python3 pipeline/build_parallel_index.py          # data/parallel/kjv-parallel.tsv (needs the built books)
    python3 pipeline/build_parallel_index.py --check  # the index byte-identical
    python3 tests/parallel_index_test.py      # the index vs the committed maps, offline
    python3 pipeline/build_deuterocanon.py          # the deuterocanon's shared key (needs the built books)
    python3 pipeline/build_deuterocanon.py --check  # map + index byte-identical
    python3 pipeline/build_deuterocanon.py --audit  # the weakest pairings, to read
    python3 tests/deuterocanon_test.py        # the deuterocanon map and index, offline
    python3 pipeline/contents_key_diff.py --write  # ids the Contents-reader fix moves (accepted 2026-11-01)
    python3 pipeline/adjudicate_kjv.py       # KJV census + disagreement classes
    python3 pipeline/build_kjv_italic.py     # kjv.complete.json (kjv.italic) from the committed kjv.tsv
    python3 pipeline/build_witnesses.py --check   # THE GATE: must mint 0
    python3 pipeline/build_progym.py --check      # Aphthonius, 3 editions: must mint 0
    python3 pipeline/place_catena.py --fetch # RP2018 books for the catenae, pinned
    python3 pipeline/place_catena.py --check # catena verse placements byte-identical
    python3 pipeline/tag_fathers.py          # fathers: Strong's / Lewis & Short tags + scripture links
    python3 pipeline/tag_fathers.py --check  # data/fathers/ byte-identical
    python3 pipeline/fathers_numbering.py    # each edition's OT numbering, measured (after tag_fathers)
    python3 pipeline/fathers_numbering.py --check  # data/fathers/numbering.json byte-identical
    python3 tests/fathers_scripture_test.py  # the editors' scripture references, read and resolved
    python3 pipeline/build_hymn_corpus.py --check # hymns JSONL: mint 0, byte-identical
    python3 tests/hymn_corpus_test.py        # validator for data/hymns/*.jsonl
    python3 pipeline/build_lemma_spine.py --fetch  # Whitaker's WORDS, pinned (D3)
    python3 pipeline/build_lemma_spine.py --check  # lemma files byte-identical
    python3 tests/lemma_spine_test.py        # the Latin lemma spine
    python3 tests/whitaker_tricks_test.py    # WORDS syncope/slury/fixes/tricks/roman/tackons/packons, rule by rule
    python3 pipeline/benchmark_whitaker.py --fetch  # WORDS vs the Clementine Vulgate (text gitignored)
    python3 pipeline/proper_names.py --fetch  # the house proper-names table (Vulgate + Hitchcock, PD)
    python3 pipeline/proper_names.py --check  # names table byte-identical
    python3 tests/proper_names_test.py        # the names table; the house supplement's attestation
    python3 pipeline/build_nt_corpus.py --fetch   # Greek NT (all 27 books): RP2018 + Strong's, pinned
    python3 pipeline/build_nt_corpus.py --check   # NT JSONL: mint 0, byte-identical
    python3 tests/nt_corpus_test.py          # validator for data/nt/<Book>/*.jsonl
    python3 pipeline/build_nt_corpus.py --survey  # the whole NT measured; writes nothing
    python3 pipeline/build_ot_corpus.py --check   # Hebrew OT (WLC): mint 0, byte-identical
    python3 tests/ot_corpus_test.py          # validator for data/ot/<Book>/*.jsonl
    python3 pipeline/rebuild_bible.py        # NT + OT from the pins (one git fetch each), timed, then --check
    python3 pipeline/rebuild_bible.py --verify  # same, in memory: proves = the manifests, writes nothing
    python3 pipeline/build_strongs.py --fetch # the Strong's-tagged KJV (eBible) into data/corpus/
    python3 pipeline/build_strongs.py        # Strong's table + proposed word uids + concordance
    python3 pipeline/build_strongs.py --check # data/strongs byte-identical, 0 newly proposed
    python3 tests/strongs_test.py            # the table, the proposals vs the registry, the links
    python3 pipeline/strongs_coverage.py     # Strong's vs BDB/Thayer -> docs/strongs-coverage/ (--check)
    python3 pipeline/build_latin_key.py --fetch  # Lewis & Short (Perseus TEI, CC BY-SA), pinned
    python3 pipeline/build_latin_key.py      # L&S key <- Whitaker lemma <- every Vulgate word
    python3 pipeline/build_latin_key.py --check  # manifest byte-identical; build/latin-key = its sha256
    python3 tests/latin_key_test.py          # the Latin key, its links, the Vulgate concordance
    python3 pipeline/build_apostolic_fathers.py --fetch  # Lake's Greek (First1KGreek TEI, pinned) -> data/books/
    python3 pipeline/build_apostolic_fathers.py --check  # rebuild = the committed manifest entries
    python3 tests/apostolic_fathers_test.py  # the Apostolic Fathers books, rules on fixtures
    python3 pipeline/build_lightfoot.py --fetch  # Lightfoot's English AF (CCEL ThML, pinned), aligned to Lake
    python3 pipeline/build_lightfoot.py --check  # rebuild = the committed manifest entries
    python3 pipeline/build_lightfoot.py --survey # every chapter: CCEL paragraphs vs Lake sections, units
    python3 tests/lightfoot_test.py          # Lightfoot: rights, alignment rules on fixtures, measurements
    python3 pipeline/build_charles.py --fetch    # Charles 1913 Apocrypha & Pseudepigrapha: archive.org hOCR, pinned
    python3 pipeline/build_charles.py            # 32 books read from the OCR -> data/books/charles-*.json
    python3 pipeline/build_charles.py --check    # rebuild = the committed manifest entries
    python3 pipeline/build_charles.py --report   # per book: numbers read, running heads, KJV verse coverage
    python3 tests/charles_test.py            # the scan reader on fixtures; the manifest's measures
    python3 pipeline/proof_charles.py --fetch    # the pinned English word list (dwyl, Unlicense)
    python3 pipeline/proof_charles.py            # likely OCR errors -> docs/review/charles-ocr-flags.{tsv,md}
    python3 pipeline/proof_charles.py --check    # the committed flags = a fresh pass
    python3 pipeline/build_josephus.py --fetch   # Niese Greek + Whiston English (Perseus TEI, pinned) -> data/books/
    python3 pipeline/build_josephus.py --check   # rebuild = the committed manifest entries
    python3 tests/josephus_test.py           # Josephus: alignment, Niese cross-check, famous passages
    python3 pipeline/build_nt_variants.py --fetch    # NT variant apparatus: STEPBible TAGNT (CC BY), pinned
    python3 pipeline/build_nt_variants.py --check    # rebuild = the committed manifest entry
    python3 pipeline/build_nt_variants.py --measure  # TAGNT's Byz (RP2005) vs data/nt (RP2018), word by word
    python3 tests/nt_variants_test.py        # the apparatus: parsing rules, famous variants
    python3 pipeline/build_philo.py --fetch      # Philo: Cohn-Wendland Greek + Yonge English (First1KGreek, pinned)
    python3 pipeline/build_philo.py --check      # rebuild = the committed manifest entries
    python3 pipeline/build_philo.py --measure    # how Cohn-Wendland number scripture: the evidence
    python3 tests/philo_test.py              # Philo: alignment, scripture refs, OCR cruft
    python3 pipeline/build_schaff.py --fetch     # ANF + NPNF1/2 (Schaff, CCEL ThML, 38 vols pinned) -> data/books/
    python3 pipeline/build_schaff.py --check     # rebuild = the committed manifest entries
    python3 pipeline/build_schaff.py --report    # volume stats + every work's alignment measure; writes nothing
    python3 tests/schaff_test.py                 # Schaff: ThML rules on fixtures, rights, alignment gate
    python3 pipeline/export_mnemonicon_pack.py         # hymns -> Mnemonicon import files (C5)
    python3 pipeline/export_mnemonicon_pack.py --check # packs byte-identical
    python3 tests/mnemonicon_pack_test.py              # the packs vs the app's import; the PD gate
    node tests/mnemonicon_pack_browser_test.js         # import into the real page (Playwright, temp copy)
    python3 pipeline/build_poetry.py --fetch           # poetry: fetch the pinned Gutenberg books (GITenberg mirror)
    python3 pipeline/select_treasury.py --fetch        # poetry: the candidate pool -> selections/treasury.jsonl (run before the build)
    python3 pipeline/select_declamations.py --fetch    # poetry: the pool's prose -> selections/declamations.jsonl (mirror-pinned books)
    python3 pipeline/build_poetry.py --layer declamations --check  # one layer only, when the other layers' books are absent
    python3 pipeline/build_poetry.py                   # AO + heroic addendum + treasury -> catalogs, texts, Mnemonicon packs
    python3 pipeline/build_poetry.py --check           # poetry: mint 0, byte-identical
    python3 tests/poetry_test.py                       # the poetry section: rights gate, ids, packs, cutter
    python3 pipeline/review.py status                  # Adam's review sheets: answered / open
    python3 pipeline/review.py apply docs/review/<sheet>.md   # answers -> override rows, rebuild, --check
    python3 pipeline/review.py render --check          # the sheets are what the data renders
    python3 tests/review_test.py                       # review.py end to end, on a temp copy
    python3 -m unscanner run <slug> [--archive ID | --pdf P --rights WHY]  # a scan re-set (unscanner/README.md)
    python3 -m unscanner run church-odyssey-boys --to-corpus  # ...and structure_texts.py builds from it
    python3 tests/unscanner_test.py                    # 36 offline checks (tesseract optional)
    python3 pipeline/collate_church_homer.py [--fetch|--check]  # Church's Iliad/Odyssey for Boys and Girls: the working text collated against other pre-1931 scans -> data/unscanned/*.collated.json (data/unscanned/README.md)
    python3 -m unscanner.restore page*.jp2 --out DIR [--pdf book.pdf]   # paper to white, pictures kept, text layer (pilot)
    python3 -m unscanner.gutenberg HOCR_DIR pg.txt OUT [decisions.json]  # Gutenberg's proofread words onto the OCR boxes
    python3 tests/restore_test.py                      # 14 offline checks (PDF part needs tesseract + pikepdf)
    python3 tests/gutenberg_layer_test.py              # 13 offline checks
    python3 -m unscanner editions collate --scan a=DIR --scan b=DIR --djvu a=XML --djvu b=XML --base a --volume N --out OUT  # several scans -> Proof Desk
    python3 -m unscanner editions merge --collation OUT/collation.json --base-dir DIR --base a --volume N --answers R.json C.json A.json --out OUT  # -> merged text
    python3 tests/editions_test.py                     # columns, running heads, signature marks, margin breaks, dashes (28)
    python3 tests/smallcaps_test.py                    # small caps reread, abbreviations, ll/U, æ (21)
    python3 -m unscanner fixes fetch && python3 -m unscanner fixes build   # the fix library (Guiguts GPL-2, Underwood unlicensed, ICDAR CC BY): local only, gitignored
    python3 -m unscanner fixes profile --book data/unscanner/<slug>      # which fixes this typesetting has in play
    python3 tests/fixes_test.py                        # the fix library's profile on a made-up book (13)
    python3 pipeline/brewer_plates.py --fetch          # Brewer's Character Sketches: 8 vols' manifests, OCR, PDFs (gitignored)
    python3 pipeline/brewer_plates.py [--check]        # -> data/art/brewer-sketches/plates.jsonl, 283 plates with uids (mint 0)
    python3 tests/brewer_plates_test.py                # the plates catalog, offline
    python3 pipeline/art_harvest.py --fetch <shelf>... # page art from Gutenberg's illustrated HTML -> data/art/drafts/ (no uids; docs/ART-PLAN.md)
    python3 pipeline/art_harvest.py --check <shelf>... # drafts byte-identical
    python3 pipeline/art_gallery.py                    # the drafts' review page -> build/art-gallery/
    python3 tests/art_harvest_test.py                  # 26 offline checks
    python3 pipeline/build_stories.py [--check]        # Illustrated Classics story layer: scenes + figures -> uids (mint 0)
    python3 tests/stories_test.py                      # data/stories/ and data/art/illustrated-classics/, offline
    python3 pipeline/fetch_shelf.py pd2027 --plan [--today 2027-01-01]  # the 1931 books: what a run would take (docs/PUBLIC-DOMAIN-DAY-2027.md)
    python3 pipeline/pin_se.py pd2027                  # on the day: pin + fetch the Standard Ebooks ones, then structure_texts.py
    python3 tests/pd_day_test.py                       # the lock: nothing is asked for before its day (offline)
    python3 pipeline/vote_scans.py --fetch <slug>      # several scans of one printing voted word by word -> data/unscanned/ (also --text, --report, --check)
    python3 tests/vote_scans_test.py                   # the vote's rules and the shipped texts, offline
    python3 pipeline/build_kipling_shelf.py [--check]  # the Kipling shelf's work uids (kipling:<work>); --check mints 0
    python3 tests/kipling_shelf_test.py                # the Kipling ledger, offline
    python3 tests/author_shelves_test.py               # the Tolkien/Lewis/Sayers/Chesterton shelves: SE fetcher, gate, converters, offline
    python3 pipeline/build_dictionary_links.py --fetch # the dictionaries' edges (+ Character Sketches scans)
    python3 pipeline/build_dictionary_links.py --check # data/dictionaries/ byte-identical
    python3 tests/dictionary_links_test.py             # the edge parsers, offline
    python3 pipeline/build_lemma_bridge.py             # KJV archaic forms -> modern lemmas (needs ../vocabularium)
    python3 pipeline/build_lemma_bridge.py --check     # bridge files byte-identical
    python3 tests/lemma_bridge_test.py                 # the bridge: FTS5 bug, the fix, JS/Python parity
    python3 tests/lexicon_test.py                      # data/lexicons/webster1913.json.gz: hash + shape
    python3 pipeline/build_wycliffe.py --fetch   # Forshall & Madden 1850 hOCR (4 vols, pinned) + eBible's Wycliffe
    python3 pipeline/build_wycliffe.py           # wycliffe-{earlier,later}: verses from the scans' OCR (~5 min)
    python3 pipeline/build_wycliffe.py --check   # rebuild = the committed manifest entries
    python3 pipeline/build_wycliffe.py --report  # per book: Clementine coverage, numbers read, eBible agreement
    python3 tests/wycliffe_test.py           # the F&M reader, rules on fixtures
    python3 pipeline/build_commentaries.py --fetch   # 60 commentary volumes: IA hOCR scans + PG #50857, pinned
    python3 pipeline/build_commentaries.py           # notes keyed by verse -> data/books/<slug>.json + manifest
    python3 pipeline/build_commentaries.py --check   # rebuild = the committed manifest entries
    python3 pipeline/build_commentaries.py --report  # per book: openers, coverage, Greek (and Hebrew) measures
    python3 tests/commentaries_test.py       # the note readers on fixtures; the manifest's measures
    python3 pipeline/build_commentaries.py --report delitzsch-psalms-2  # one volume (Alford, Bengel, K&D, Meyer read by build_book_2b)
    python3 pipeline/build_xrefs.py --fetch            # the Treasury's two archive.org scans, pinned (~1.2 GB)
    python3 pipeline/build_xrefs.py                    # cross-reference layer -> data/xrefs/ + build/xrefs/
    python3 pipeline/build_xrefs.py --check            # tsk.jsonl byte-identical
    python3 pipeline/xrefs.py kjv:John.1.1             # a verse's Treasury refs and its citers
    python3 tests/xrefs_test.py                        # the Treasury reader rule by rule; the committed layer
    python3 pipeline/build_commentary.py --fetch       # CCEL Henry/JFB/Barnes/Wesley/Calvin, Poole (EEBO-TCP), scans (Clarke, Spurgeon, Hodge, Haldane, Brown), pinned
    python3 pipeline/build_commentary.py               # commentary layer -> data/commentary/ + build/commentary/
    python3 pipeline/build_commentary.py --check       # byte-identical
    python3 pipeline/build_commentary.py --collate     # CCEL's wording vs 1828/1840/1873 printings -> collation.json
    python3 pipeline/commentary.py kjv:John.3.16       # the comments on a verse, and those citing it
    python3 tests/commentary_test.py                   # the reader's commentary rules; fixtures; the committed layer
    python3 pipeline/build_topical.py --fetch          # Nave, Torrey, Easton, Smith (CCEL) + their scans' OCR, pinned
    python3 pipeline/build_topical.py                  # topical/dictionary layer -> data/topical/ (2-of-3 vote with print)
    python3 pipeline/build_topical.py --check          # data/topical byte-identical
    python3 pipeline/topical.py kjv:John.3.16          # every topic and article citing a verse
    python3 tests/topical_test.py                      # the reference reader rule by rule; the committed layer
    python3 pipeline/extract_short_pieces.py           # short pieces -> data/shorts/ (docs/short-pieces/SHORT-PIECES.tsv)
    python3 pipeline/extract_short_pieces.py --check   # every ok piece resolves exactly once
    python3 tests/short_pieces_test.py                 # the extractor, fixtures inline
    python3 tests/bible_dictionaries_test.py           # Easton's, Nave's, Hurlbut's atlas: converters, pins, offline (35)
    python3 pipeline/build_sks.py --fetch              # Kierkegaard in Danish: SKS 1-16 TEI (kb-dk/SKS_tei, CC0), pinned
    python3 pipeline/build_sks.py [--check]            # -> data/books/sks-<code>.json, 87 books, cited by SKS page
    python3 tests/sks_test.py                          # the SKS reader on a fixture; the pins

## Layout
- pipeline/fetch_sources.py — PERSEUS (TEI) + CCEL (ThML) + GUTENBERG (.txt)
  manifests and fetcher; downloads land in data/corpus/ (gitignored)
- pipeline/structure_texts.py — the converters: TEI / ThML / KJV /
  Gutenberg verse–prose–drama → data/books/<slug>.json (gitignored) +
  data/books/manifest.json (committed: checksums, schemes, provenance)
- tests/structure_test.py — offline converter checks, fixtures inline
- Perseus DRAMA (2026-10-02): Sophocles 7 (Jebb), Aeschylus 7 (Smyth), Euripides
  19 (Coleridge; Bacchae Buckley), Aristophanes' Clouds (Hickie) -- 34 plays,
  18,600 units. convert_tei_drama: one unit per <l> segment keyed to the GREEK
  line number (`sophocles-antigone-jebb:450`, ref "Soph. Ant. 450"). Under each
  unit's `drama`: speaker, choral section, stage directions, translator's
  footnotes (`notes`), and the printed form wherever Perseus corrected or
  modernized it (`sic`) -- none of them mixed into the spoken text, none
  dropped. Cast list at book level (`dramatis_personae`). Slug -> abbreviation
  in TEI_DRAMA; Perseus line-number typos fixed in TEI_DRAMA_N_FIX. 🔴 Rights:
  the translations are PD but Perseus's TEI and "modernized" wording are CC
  BY-SA 4.0 (share-alike) -- each book carries a `rights` block saying so.
  Birds is NOT taken: Perseus's English is a 1938 Random House compilation.
- Perseus PROSE (2026-10-02): Herodotus (Godley), Thucydides (Crawley),
  Xenophon's Anabasis, Hellenica (Brownson) and Cyropaedia (Miller), and
  Plutarch's Parallel Lives, all 66 pieces (Perrin), one book per Life;
  Polybius (Shuckburgh), Strabo (Hamilton & Falconer). Where a unit is a
  RUN of numbered sections the scheme says "section (span)" -- measured from
  the numbering, not assumed. (Josephus in Whiston is PR #8's
  build_josephus.py, aligned to Niese: one owner per slug.)
  Also Apollodorus (Frazer), Diogenes Laertius (Hicks), Epictetus
  (Higginson), Aeschines' three speeches (C. D. Adams).
  Latin, from canonical-latinLit: Caesar's Gallic War (McDevitte & Bohn)
  and Civil War (Peskett), Tacitus' five works (Church & Brodribb),
  Suetonius' twelve Caesars (Thomson, rev. Reed 1883). Tacitus is TEI P4
  (`<TEI.2>`, no namespace, `<div1>`/`<div2>`, DTD-only entities like
  `&aelig;`): `tei_load()` lifts P4 into the P5 shape in memory, source
  untouched. Perseus keyed Tacitus from a 1942 Modern Library reprint, so
  its marginal headings (apparatus only) carry an unverified-provenance
  line in the rights note (`TEI_RIGHTS_NOTE`).
  Cicero's speeches (Yonge), De Senectute, De Amicitia, De Divinatione
  (Falconer), De Officiis (Walter Miller); Sallust (Watson), Vitruvius
  (Morgan), Quintilian (Butler), Seneca's Apocolocyntosis (Rouse). Cicero's
  essays mark sections as `<milestone unit="section"/>` inside paragraphs:
  `TEI_PROSE_CUT` opts a book in and `tei_slice()` cuts it there (the
  chapter rides on each unit as `milestones.chapter`). Numbering slips are
  fixed by rule in `TEI_PROSE_N_FIX`. Beta-code Greek ("filo/sofos") inside
  a Greek `<foreign>` is converted to Unicode (`beta_to_unicode`).
  Cicero's letters (Shuckburgh, Att./Fam./Q. fr./ad Brut., 926 letters):
  `convert_tei_letters`, one unit per letter at its canonical book.letter
  (`cicero-letters-atticus-shuckburgh:4.1~s89`). Shuckburgh's number rides
  as `edition.shuckburgh`; a split letter keeps its section range in the id
  (12.5.1-2); a citation his heads print twice gets `~s<number>`; the
  Quintus letters, copied three times across the files, are built once.
  Lucian, 63 pieces (H. W. & F. G. Fowler, 1905), one book per piece
  (`lucian-verae-historiae-fowler`, ref "Lucian Verae historiae 1.1").
  Isocrates (Norlin), Isaeus (Forster), Appian (Horace White), Athenaeus
  (Yonge). Where a source's divisions are exact but are not the standard
  citation, `TEI_PROSE_HONESTY` says so (Athenaeus: Yonge's chapters, not
  Casaubon pages; Appian: White's chapter before the standard section;
  Appian's fragment books), and `TEI_PROSE_LEVELS` renames a level the
  source misnames.
- Roman comedy (2026-10-02): Plautus' 20 plays and Terence's 6, H. T. Riley's
  prose, through convert_tei_drama: one unit per segment at the LATIN line
  ("Pl. Am. 153"), with act, scene and scene heads under `drama`. Every
  drama book's honesty now states its measured segment lengths.
- Also Latin: Livy (Bohn: Spillan, Edmonds, McDevitte), Gellius (Rolfe),
  Horace's Satires and Ars Poetica (Smart's prose, cards: span), and a
  second Civil War (Duncan) beside Peskett.
  convert_tei_prose: one unit per innermost textpart div, id = born-in
  book.chapter.section (`herodotus-histories-godley:1.1.1`, ref "Hdt. 1.1.1").
  Footnotes under `apparatus.notes`, headings between divisions under
  `apparatus.head`, places as TGN links; Perseus's gazetteer <reg> glosses are
  NOT text (tei_pieces drops them). Slug -> abbreviation in TEI_PROSE.
  perseus_rights() gives every Perseus book (epic, drama, prose) its CC BY-SA
  rights block.
- The Greek FATHERS (2026-10-02): the Greek text itself, not a translation,
  from First1KGreek (OpenGreekAndLatin/First1KGreek, raw.githubusercontent
  only). `FIRST1K` in fetch_sources.py -> data/corpus/first1k/ -> the same
  convert_tei_prose, slug suffix `-grc` (`origen-contra-celsum-grc:1.1`).
  Rights: the TEI is CC BY-SA; the printed edition must be dated before 1931
  (the sourceDesc is read; editor and date ride in `source.edition` and the
  rights note). What is only true of these files: a section milestone may sit
  OUTSIDE the chapter it opens (Stählin's Clement); OCR damage is real, so a
  unit with Latin-letter words carries `apparatus.latin_letters` (a Latin
  passage, or OCR residue: never silently clean); Archambault's Justin
  printed references and folios inside the Greek in brackets, lifted into
  `apparatus.refs` / `apparatus.folio` (TEI_PROSE_BRACKETS), unresolved.
  Wave 2 adds Eusebius, Athanasius, Gregory Nazianzen's Theological
  Orations, Epiphanius' Ancoratus, Cyril on the Twelve Prophets. Honesty
  names the edition whose numbering the ids are ("numbered as the printed
  edition numbers it (Dindorf, 1871)"): never claim the standard numbering.
  Wave 3: the church historians after Eusebius (Socrates, Sozomen,
  Theodoret, Evagrius, Gelasius), Theodoret's Religious History, Mark the
  Deacon's Porphyry, the Greek Perpetua.
  Wave 4: apocrypha and pseudepigrapha in Greek (Acts of Thomas, Philip,
  Barnabas; Testament of Abraham; Lives of the Prophets; Swete's Greek
  Enoch) and M. R. James's English (1924) for Thomas and Philip, on
  Bonnet's sections, so a citation reaches both. A First1KGreek translation
  is recognised by its type="translation" div; its translator is the
  printed book's author.
  Cramer's catenae (convert_catena, table CATENA): the fathers' comments
  verse by verse. The files divide only by kephalaia and print the verse
  number (a margin note, or a bare <lb n> mixed with page-line numbers),
  never the chapter. pipeline/place_catena.py MEASURES which marks are
  verses and in which chapter, against the Robinson-Pierpont NT (pinned),
  and commits the decision per mark in data/catenae/<slug>.json (reviewable;
  --check must be byte-identical). convert_catena only reads that file, and
  every placed mark names the kephalaion and printed number it expects, so
  a changed source fails loudly. All 25 catenae with verse marks (Matthew to
  3 John, 3,010 units, 2,872 linked to a KJV verse). Not taken: the three
  variant-reading supplements. Running commentary (Luke, John) places by
  printed number with weak lemma evidence; it says so. The Munich-type
  Romans (7-16) and Jude are verse-divided in the file, so
  convert_catena_verses (table CATENA_VERSES) READS the passage urn instead
  of measuring; Munich Romans names the father of each comment, one unit
  each (7.9-12.c1, field `by`; "of the same" takes the father before it).
  Every link is checked against the KJV's units: the Byzantine Romans
  doxology (14:24-26) links to the KJV's 16:25-27 (CATENA_KJV_MOVED). A
  placement whose lemma shares under 10% of its words with the verse is
  dropped (MIN_PLACE); a second section on one verse is id + b (9.20b).
  The LATIN fathers (2026-10-02): 82 CSEL volumes (Vienna, 1867-1922) from
  OpenGreekAndLatin/csel-dev, slug suffix `-lat`, data/corpus/csel/, table
  CSEL in fetch_sources.py, through the same prose converter (OGL in
  structure_texts.py names the corpus by directory). Augustine, Jerome
  (Letters, Jeremiah), Tertullian, Ambrose, Lactantius, Arnobius, Minucius
  Felix: 25,547 units, 3.1M words. Unproofread machine-corrected OCR, and
  every book's honesty says so. An unnumbered part is named by its subtype
  (1.preface) in CSEL books only -- older books keep "?". Cyprian is not in
  csel-dev. Wave 2 (16 books, 3,303 units): Egeria, the Bordeaux pilgrim,
  Adamnan, Eucherius, Eugippius, Paulinus of Nola's letters, Sedulius'
  Opus paschale, Sulpicius Severus. Exclusions and why are in the CSEL
  comment.
  Tertullian's works CSEL lacks come from Perseus (Oehler, Leipzig, 1853 or 1854 by volume, as each rights note says): 14
  books in PERSEUS, listed in TEI_ORIGINAL so the converter records the
  edition and the rights say "Latin text", never "translation".
  Exclusions and why are in the FIRST1K comment.
- The Clementine Vulgate (1592, PD) — `VULGATE` in fetch_sources.py, pinned
  to a commit of github.com/BibleGet-I-O/Clementine-Vulgate (73 books, one
  sha256 over the files); `convert_vulgate` -> data/books/vulgate.json,
  35,809 verses. Ids are `vulgate:Ps.50.3` in the VULGATE's own numbering
  (Greek Psalm count, titles in verse 1, Greek additions in Dan/Esth): not
  linked to kjv: units, no uids minted. Each verse keeps the project's
  marked-up line as `marked` beside the plain `text`.
- Perseus DRAMA (2026-10-02): Sophocles 7 (Jebb), Aeschylus 7 (Smyth), Euripides
  19 (Coleridge; Bacchae Buckley), Aristophanes' Clouds (Hickie) -- 34 plays,
  18,600 units. convert_tei_drama: one unit per <l> segment keyed to the GREEK
  line number (`sophocles-antigone-jebb:450`, ref "Soph. Ant. 450"). Under each
  unit's `drama`: speaker, choral section, stage directions, translator's
  footnotes (`notes`), and the printed form wherever Perseus corrected or
  modernized it (`sic`) -- none of them mixed into the spoken text, none
  dropped. Cast list at book level (`dramatis_personae`). Slug -> abbreviation
  in TEI_DRAMA; Perseus line-number typos fixed in TEI_DRAMA_N_FIX. 🔴 Rights:
  the translations are PD but Perseus's TEI and "modernized" wording are CC
  BY-SA 4.0 (share-alike) -- each book carries a `rights` block saying so.
  Birds is NOT taken: Perseus's English is a 1938 Random House compilation.
- Perseus PROSE (2026-10-02): Herodotus (Godley), Thucydides (Crawley),
  Xenophon's Anabasis, Hellenica (Brownson) and Cyropaedia (Miller), and
  Plutarch's Parallel Lives, all 66 pieces (Perrin), one book per Life;
  Polybius (Shuckburgh), Strabo (Hamilton & Falconer). Where a unit is a
  RUN of numbered sections the scheme says "section (span)" -- measured from
  the numbering, not assumed. (Josephus in Whiston is PR #8's
  build_josephus.py, aligned to Niese: one owner per slug.)
  Also Apollodorus (Frazer), Diogenes Laertius (Hicks), Epictetus
  (Higginson), Aeschines' three speeches (C. D. Adams).
  Latin, from canonical-latinLit: Caesar's Gallic War (McDevitte & Bohn)
  and Civil War (Peskett), Tacitus' five works (Church & Brodribb),
  Suetonius' twelve Caesars (Thomson, rev. Reed 1883). Tacitus is TEI P4
  (`<TEI.2>`, no namespace, `<div1>`/`<div2>`, DTD-only entities like
  `&aelig;`): `tei_load()` lifts P4 into the P5 shape in memory, source
  untouched. Perseus keyed Tacitus from a 1942 Modern Library reprint, so
  its marginal headings (apparatus only) carry an unverified-provenance
  line in the rights note (`TEI_RIGHTS_NOTE`).
  Cicero's speeches (Yonge), De Senectute, De Amicitia, De Divinatione
  (Falconer), De Officiis (Walter Miller); Sallust (Watson), Vitruvius
  (Morgan), Quintilian (Butler), Seneca's Apocolocyntosis (Rouse). Cicero's
  essays mark sections as `<milestone unit="section"/>` inside paragraphs:
  `TEI_PROSE_CUT` opts a book in and `tei_slice()` cuts it there (the
  chapter rides on each unit as `milestones.chapter`). Numbering slips are
  fixed by rule in `TEI_PROSE_N_FIX`. Beta-code Greek ("filo/sofos") inside
  a Greek `<foreign>` is converted to Unicode (`beta_to_unicode`).
  Cicero's letters (Shuckburgh, Att./Fam./Q. fr./ad Brut., 926 letters):
  `convert_tei_letters`, one unit per letter at its canonical book.letter
  (`cicero-letters-atticus-shuckburgh:4.1~s89`). Shuckburgh's number rides
  as `edition.shuckburgh`; a split letter keeps its section range in the id
  (12.5.1-2); a citation his heads print twice gets `~s<number>`; the
  Quintus letters, copied three times across the files, are built once.
  Lucian, 63 pieces (H. W. & F. G. Fowler, 1905), one book per piece
  (`lucian-verae-historiae-fowler`, ref "Lucian Verae historiae 1.1").
  Isocrates (Norlin), Isaeus (Forster), Appian (Horace White), Athenaeus
  (Yonge). Where a source's divisions are exact but are not the standard
  citation, `TEI_PROSE_HONESTY` says so (Athenaeus: Yonge's chapters, not
  Casaubon pages; Appian: White's chapter before the standard section;
  Appian's fragment books), and `TEI_PROSE_LEVELS` renames a level the
  source misnames.
- Roman comedy (2026-10-02): Plautus' 20 plays and Terence's 6, H. T. Riley's
  prose, through convert_tei_drama: one unit per segment at the LATIN line
  ("Pl. Am. 153"), with act, scene and scene heads under `drama`. Every
  drama book's honesty now states its measured segment lengths.
- Also Latin: Livy (Bohn: Spillan, Edmonds, McDevitte), Gellius (Rolfe),
  Horace's Satires and Ars Poetica (Smart's prose, cards: span), and a
  second Civil War (Duncan) beside Peskett.
  convert_tei_prose: one unit per innermost textpart div, id = born-in
  book.chapter.section (`herodotus-histories-godley:1.1.1`, ref "Hdt. 1.1.1").
  Footnotes under `apparatus.notes`, headings between divisions under
  `apparatus.head`, places as TGN links; Perseus's gazetteer <reg> glosses are
  NOT text (tei_pieces drops them). Slug -> abbreviation in TEI_PROSE.
  perseus_rights() gives every Perseus book (epic, drama, prose) its CC BY-SA
  rights block.
- The Greek FATHERS (2026-10-02): the Greek text itself, not a translation,
  from First1KGreek (OpenGreekAndLatin/First1KGreek, raw.githubusercontent
  only). `FIRST1K` in fetch_sources.py -> data/corpus/first1k/ -> the same
  convert_tei_prose, slug suffix `-grc` (`origen-contra-celsum-grc:1.1`).
  Rights: the TEI is CC BY-SA; the printed edition must be dated before 1931
  (the sourceDesc is read; editor and date ride in `source.edition` and the
  rights note). What is only true of these files: a section milestone may sit
  OUTSIDE the chapter it opens (Stählin's Clement); OCR damage is real, so a
  unit with Latin-letter words carries `apparatus.latin_letters` (a Latin
  passage, or OCR residue: never silently clean); Archambault's Justin
  printed references and folios inside the Greek in brackets, lifted into
  `apparatus.refs` / `apparatus.folio` (TEI_PROSE_BRACKETS), unresolved.
  Wave 2 adds Eusebius, Athanasius, Gregory Nazianzen's Theological
  Orations, Epiphanius' Ancoratus, Cyril on the Twelve Prophets. Honesty
  names the edition whose numbering the ids are ("numbered as the printed
  edition numbers it (Dindorf, 1871)"): never claim the standard numbering.
  Wave 3: the church historians after Eusebius (Socrates, Sozomen,
  Theodoret, Evagrius, Gelasius), Theodoret's Religious History, Mark the
  Deacon's Porphyry, the Greek Perpetua.
  Wave 4: apocrypha and pseudepigrapha in Greek (Acts of Thomas, Philip,
  Barnabas; Testament of Abraham; Lives of the Prophets; Swete's Greek
  Enoch) and M. R. James's English (1924) for Thomas and Philip, on
  Bonnet's sections, so a citation reaches both. A First1KGreek translation
  is recognised by its type="translation" div; its translator is the
  printed book's author.
  Cramer's catenae (convert_catena, table CATENA): the fathers' comments
  verse by verse. The files divide only by kephalaia and print the verse
  number (a margin note, or a bare <lb n> mixed with page-line numbers),
  never the chapter. pipeline/place_catena.py MEASURES which marks are
  verses and in which chapter, against the Robinson-Pierpont NT (pinned),
  and commits the decision per mark in data/catenae/<slug>.json (reviewable;
  --check must be byte-identical). convert_catena only reads that file, and
  every placed mark names the kephalaion and printed number it expects, so
  a changed source fails loudly. All 25 catenae with verse marks (Matthew to
  3 John, 3,010 units, 2,872 linked to a KJV verse). Not taken: the three
  variant-reading supplements. Running commentary (Luke, John) places by
  printed number with weak lemma evidence; it says so. The Munich-type
  Romans (7-16) and Jude are verse-divided in the file, so
  convert_catena_verses (table CATENA_VERSES) READS the passage urn instead
  of measuring; Munich Romans names the father of each comment, one unit
  each (7.9-12.c1, field `by`; "of the same" takes the father before it).
  Every link is checked against the KJV's units: the Byzantine Romans
  doxology (14:24-26) links to the KJV's 16:25-27 (CATENA_KJV_MOVED). A
  placement whose lemma shares under 10% of its words with the verse is
  dropped (MIN_PLACE); a second section on one verse is id + b (9.20b).
  The LATIN fathers (2026-10-02): 82 CSEL volumes (Vienna, 1867-1922) from
  OpenGreekAndLatin/csel-dev, slug suffix `-lat`, data/corpus/csel/, table
  CSEL in fetch_sources.py, through the same prose converter (OGL in
  structure_texts.py names the corpus by directory). Augustine, Jerome
  (Letters, Jeremiah), Tertullian, Ambrose, Lactantius, Arnobius, Minucius
  Felix: 25,547 units, 3.1M words. Unproofread machine-corrected OCR, and
  every book's honesty says so. An unnumbered part is named by its subtype
  (1.preface) in CSEL books only -- older books keep "?". Cyprian is not in
  csel-dev. Wave 2 (16 books, 3,303 units): Egeria, the Bordeaux pilgrim,
  Adamnan, Eucherius, Eugippius, Paulinus of Nola's letters, Sedulius'
  Opus paschale, Sulpicius Severus. Exclusions and why are in the CSEL
  comment.
  Tertullian's works CSEL lacks come from Perseus (Oehler, Leipzig, 1853 or 1854 by volume, as each rights note says): 14
  books in PERSEUS, listed in TEI_ORIGINAL so the converter records the
  edition and the rights say "Latin text", never "translation".
  Exclusions and why are in the FIRST1K comment.
- pipeline/build_hymn_corpus.py — Latin hymns → data/hymns/{passages,
  witnesses,tokens,alignments}.jsonl (COMMITTED: the JSONL is the source of
  truth). One row per CLAUSE, joined by uid. Schema:
  pipeline/README-hymn-jsonl.md
- data/hymn-sources/ -- hymns from a printed PD edition (Lauda Sion, Sacris
  solemniis, Verbum supernum, from Britt 1922, every line checked against the
  scan image). No house draft: no prose_order, lemmas only where
  Whitaker leaves no choice, and glosses are Whitaker DICTIONARY glosses by a
  fixed rule (pipeline/whitaker_gloss.py, README s.11; override layer
  data/hymns/gloss-overrides.jsonl). README-hymn-jsonl.md s.9; their cuts and
  lemma flags await Adam in docs/review/2026-09-26-thomas-{cuts,lemma-flags}.md.
  Also here: britt-1922-adoro-te.json, Britt's Adoro te, which the build
  COLLATES against the received text (never replaces it); every difference
  awaits Adam in docs/review/2026-09-26-adoro-collation.md (README s.10)
- pipeline/whitaker.py (+ whitaker_tricks.py) + build_lemma_spine.py — Whitaker's WORDS (Latin
  lemmas, licence `free-grant`, NOT PD) → data/lemmas/whitaker-la/ (hymn
  slice committed; full table gitignored). Rules:
  pipeline/README-lemma-spine.md
- pipeline/build_nt_corpus.py — the Greek NT (Robinson-Pierpont 2018, PD;
  lemmas = Strong's 1890 headword by Robinson's number) → data/nt/<Book>/
  (one folder per book, one manifest; read via load_nt()). COMMITTED: the
  manifest, the house inputs, and John; the other books' shards are
  gitignored and rebuilt by pipeline/rebuild_bible.py (byte-identical, the
  manifest holds their sha256).
  One row per VERSE on the KJV verse's EXISTING uid: registry opened frozen,
  mints 0. Whole NT since 2026-10-02 (7,953 verses); the drafts and the
  reader cover the John 1:1-18 pilot. Doxology placement and sharding are
  house defaults awaiting Adam (README-nt-jsonl s.16). Schema + differences from the hymns:
  pipeline/README-nt-jsonl.md. Glosses: Strong's DICTIONARY glosses by a
  fixed rule (pipeline/strongs_gloss.py, README s.12), not a translation;
  data/nt/gloss-overrides.jsonl is the contextual layer and
  data/nt/prose-order.jsonl the plain line's word order (README s.14). Both
  hold a house DRAFT awaiting Adam's review (docs/review/2026-09-26-john1-drafts.md);
  the reader badges every column built on one.
- pipeline/build_ot_corpus.py — the Hebrew OT (Westminster Leningrad Codex via
  OSHB at 3d15126; the TEXT is PD) → data/ot/<Book>/ (one folder per
  book, one manifest; read via load_ot(); only the manifest is COMMITTED, the
  shards are rebuilt by pipeline/rebuild_bible.py). One row per KJV verse on its EXISTING
  uid, mapped through data/versification/bhs-kjv.json; mints 0. 🔴 OSHB's
  lemmas/morphology are CC BY 4.0 and are NOT in these files: lemma, parsing,
  gloss are null until ADR 0019. Psalm titles, spans, joined verses: house
  defaults awaiting Adam. pipeline/README-ot-jsonl.md
- pipeline/build_apostolic_fathers.py — the Apostolic Fathers in Greek (Kirsopp
  Lake's Loeb, 1912-13, PD; First1KGreek's TEI of it is CC BY-SA 4.0) → nine
  books in data/books/ (gitignored; manifest entries committed with a rights
  block, redistribute_whole false). Cited chapter.section (Ign. Eph. 1.1, Herm.
  Sim. 9.1.1); unit ids are citations, nothing minted. Words carry Strong's
  numbers by fixed rules against data/nt (85% of the Greek), never guessed.
  Pol. Phil. 10-14 and Herm. Sim. 9.30-10.4 survive in Latin, which
  First1KGreek garbled into Greek letters; a per-book rule restores it.
  Lightfoot's English: pipeline/build_lightfoot.py (next).
- pipeline/build_lightfoot.py — Lightfoot & Harmer's English Apostolic Fathers
  (1891, PD; CCEL ThML pinned in fetch_sources.LIGHTFOOT, kept out of
  data/corpus/ccel/ so structure_texts.py does not build it too) → nine
  books `<work>-lightfoot`, each unit keyed by the Lake section(s) it
  translates. Chapters by rule (Hermas: Lake's chapter starts where CCEL's
  indents corroborate them); sections by a length alignment whose boundaries
  every near-best alignment must agree on; else a run, else the chapter.
  Links run English -> Greek only (Lake's books are not rewritten). The
  Moscow epilogue in Mart. Pol. 22 is a SPLIT row.
- pipeline/build_charles.py + charles_ocr.py — R. H. Charles, *Apocrypha and
  Pseudepigrapha of the OT* (1913, US PD; one contributor, Gregg on the
  Additions to Esther, d. 1961, so that book is flagged redistribute_whole
  false). No machine-readable edition exists: read from the Internet Archive's
  hOCR of the Toronto scans (pinned by sha256; the BYU scans were OCR'd as
  Greek). 32 books `charles-<book>`, ids `charles-tob:5.16`,
  `charles-testxii:Jos.3.7`, `charles-sib:3.101` (Sibyllines by line). Verse
  numbers come off the margin by a decoder checked against the running heads;
  every unit says how its number was got and where its first words were put
  (`scan`). Two-column pages keep the left column (counted). Parallel-column
  books and any book under MODE_BAR are built by page (`leaf.N` ids, the
  folio in scan.printed_page). Unproofread OCR, and the honesty field says so;
  pipeline/proof_charles.py writes an OCR flag list to docs/review/.
- pipeline/build_josephus.py — Josephus (Ant., J.W., Life, Ag. Ap.): Niese's
  Greek and Whiston's English (both PD; Perseus TEI CC BY-SA 4.0, so books
  gitignored, labelled manifest entries committed). Units are Whiston's
  book.chapter.section in both languages, linked to each other; each Greek
  unit lists its Niese sections (lex.niese). Perseus's Whiston milestones have
  four slips and two slid runs (Ant. 4.8.32-41, 8.6.1-8.10.3: the Greek's
  milestones one section off, the English's Niese numbers copied from them),
  corrected by FIXES rows; the build stops on any new slip, and on any run of
  units whose Greek-to-English length fits a neighbour better (shift_runs).
- pipeline/build_philo.py — Philo, 31 treatises: Cohn-Wendland's Greek and
  Yonge's English (both PD; First1KGreek TEI CC BY-SA 4.0, so books gitignored,
  labelled manifest entries committed), aligned by Cohn-Wendland section.
  The editors' scripture references leave the Greek text for links[]; they
  number Psalms and Exod 35-40 as the LXX, the rest as the KJV (measured,
  `--measure`). Bohn's running heads in the English are CRUFT rows.
- pipeline/build_schaff.py — Schaff's Ante-Nicene and Nicene & Post-Nicene
  Fathers in English (38 vols, 1885-1900, PD; CCEL ThML pinned by sha256 in
  schaff_pins.json, kept in data/corpus/schaff/ so structure_texts.py does not
  build it too). Each file's DC.Rights is read ("Public Domain" in all 38) and
  CCEL's copyright page asks personal/educational/non-profit use: rights block,
  redistribute_whole false, commercial "ask CCEL". Volume books
  `schaff-<vol>`: one unit per CCEL paragraph (its id is CCEL's anchor), print
  page from <pb>, footnotes in `notes`, scripture by convert_thml's regexes.
  ANF 10 is a page-image facsimile: 0 units. Work books `<work>-schaff` cut
  from the volumes, keyed in the PR #7 Greek/Latin book's numbering and linked
  to it, but only where a MEASURE (chapter-length r and shared names, on vs
  one off the diagonal) passes; else refused, no links. Cyprian (ANF 5) as
  five work books with no counterpart (no Latin Cyprian on GitHub).
- pipeline/build_nt_variants.py — a variant apparatus for the NT from
  STEPBible's TAGNT (CC BY 4.0; STEPBible asks it not be redistributed, so
  the book is gitignored and only the manifest entry is committed): per KJV
  verse, which of eight editions (NA28/27, THGNT, SBLGNT, WH, Tregelles, TR,
  Byz) print which words. TAGNT's English (Berean, by permission) and Spanish
  are never read in. MorphGNT/SBLGNT (EULA) and OpenGNT (Berean/NET content)
  were turned down on their licences.
- pipeline/build_versification.py + versification.py — the OT Hebrew (BHS/WLC)
  -> KJV verse map → data/versification/bhs-kjv.json (COMMITTED; TVTMS CC BY
  4.0, derived subset, checked against the pinned WLC). convert_bdb resolves
  BDB's scripture citations through it.
- pipeline/build_vulgate_versification.py — the Clementine Vulgate -> KJV verse
  map → data/versification/vulgate-kjv.json (COMMITTED; same TVTMS file and
  rights block). TVTMS's tests are RUN against the Clementine to pick the
  column each block follows; HOUSE_ROWS holds the 55 verses no column fits,
  each checked against the Latin (most found by --audit-douay). convert_vulgate
  gives every unit `kjv` (resolved target, or why not); ids stay in Vulgate
  numbering.
- convert_douay — the Douay-Rheims (Challoner; fetch_sources.DOUAY, PD, pinned
  GitHub mirror) → data/books/douay.json (gitignored): the Vulgate's English,
  in its numbering; each unit's `vulgate` and `kjv`. DOUAY_ROWS holds the 49
  verses where this edition breaks verses off the Clementine's (Bar 6:7: it
  prints 6:37 in that slot; Sir 29:16-34 run one behind; Isa 46:11, 2 Sam
  13:38, Ps 150:5 hold the next verse's words); empty padding
  verses in the file are dropped, never given ids.
- pipeline/build_strongs.py — Strong's numbers (H1–H8674, G1–G5624, 1890, PD)
  as THE key for every Hebrew and Greek word → data/strongs/ (COMMITTED): the
  table, one PROPOSED uid per word (citation `strongs:G26`, kind lexeme; NOT
  in data/uids/ until Adam rules, then `--adopt`), the BDB/TBESG/LSJ/Thayer
  entries for each number (citations only), number → NT passage uids, and
  KJV verse ids in the Vulgate/Douay/Brenton where the numbering differs.
  🔴 The KJV's English words tagged with their numbers (eBible says PD,
  CrossWire's conf says GPL; Adam's call) and everything built from them
  (renderings, the kjv concordance, concordance-view.jsonl) build to
  build/strongs/ only, sha256 in manifest.local, until he rules; removed from
  the branch tip 2026-10-02 (still in its earlier commits: squash-merge). OSHB's CC BY tags for data/ot/ build to
  the branch history 2026-10-02. OSHB's CC BY tags for data/ot/ build to
  build/ only, never committed. Rules: pipeline/README-strongs.md
- pipeline/build_latin_key.py — Lewis & Short (1879, PD; Perseus's TEI is
  CC BY-SA 4.0) as THE key for Latin words, `lewis-short:<key>` (Perseus's
  entry key, homographs numbered: malus1) → build/latin-key/ (gitignored;
  only data/lemmas/latin-key/manifest.json is committed, with each file's
  sha256. Entry keys and printed facts only, never definitions; whether even
  that may be committed is Adam's call; removed from the branch tip
  2026-10-02, still in earlier commits: squash-merge). Whitaker lemmas link to L&S by spelling and
  class (whitaker-ls.jsonl); every Vulgate word (612,029) gets its L&S key:
  sure by form (69.5%), or resolved in its verse by a named context rule
  (8.0%: 3.6% with a grammar rule, 4.4% by frequency priors alone, counted
  apart; every rule id tagged), else null and listed `possible` (19.3%). A
  prior never swaps a noun for a verb (peccata is not pecco). A verb never links to a noun-only entry
  that may be committed is Adam's call; removed from the branch history
  2026-10-02). Whitaker lemmas link to L&S by spelling and
  class (whitaker-ls.jsonl); every Vulgate word (612,029) gets its L&S key:
  sure by form (69%), or resolved in its verse by a named context rule
  (12.6%; idem-dem, possessive-agrees, rare-entry ... each tagged), else null
  and listed `possible` (15.1%). A verb never links to a noun-only entry
  (status clash: WORDS's vis "you want" is not L&S's vis "force"). Rules only remove readings (README s.4b).
  strongs-latin.jsonl: each Strong's number's Vulgate words (G26 -> caritas,
  dilectio), by verse co-occurrence: statistical evidence, never a reading.
  Mints nothing. Rules: pipeline/README-latin-key.md
- Brenton's English Septuagint (1851, PD; fetch_sources.BRENTON: eBible.org's
  USFM zip, pinned in a GitHub mirror) → convert_brenton → data/books/brenton.json
  (gitignored), 28,617 verses in the Greek's OWN numbering: Psalms by the Greek
  count (title = v.1), Jeremiah's chapters in the Greek's order, Nehemiah as
  Ezra 11-23, the Greek's additions lettered (1Kgs.12.24a), text before v.1 as
  v.0. eBible's KJV-numbered NEH duplicate is skipped.
  pipeline/build_brenton_versification.py → data/versification/brenton-kjv.json
  (COMMITTED; same TVTMS file and rights block). Columns are picked by TVTMS's
  hard tests, then by how well Brenton's English agrees with the KJV's (word
  counts are only approximate on a translation). HOUSE_ROWS holds what no
  column fits, each read in both texts (most found by --audit). A lettered
  verse standing in a gap of Brenton's numbers is the KJV verse there only if
  the words agree (Jer 10:9a is NOT 10:10). versification.resolve_brenton.
  No Greek LXX: Rahlfs and CATSS are restricted; Swete awaits a ruling (its
  only machine-readable text is CC BY-SA markup over the PD edition).
- The historic English Bibles: Geneva 1599, Tyndale, Young's (1898), Darby
  (1889), ASV (1901) — fetch_sources.ENGLISH, scrollmapper's JSON of CrossWire
  modules at the Douay's pin, each README read ("License: Public Domain") →
  convert_english → data/books/<slug>.json (gitignored). A CrossWire module sits
  on the KJV's verse GRID: ids are its slots, the Bible's own numbers except
  where it numbers otherwise (the Geneva follows the Hebrew in Num 13, Dan 4,
  Job 39-41...) and the chapter's overflow is merged into its last slot.
  build_english_versification.py → data/versification/<slug>-kjv.json
  (COMMITTED; the house's own reading, PD): each chapter aligned against the
  KJV's English, followed only where it reads clearly better; HOUSE_ROWS for
  swaps (Phil 1:16-17) and what old spelling hides. Darby's "beginningGod"
  is mended by a per-book rule (ENGLISH_RULES). versification.resolve_english.
  Coverdale (1535), the Bishops' (1568) and Tyndale (33 books) come from
  Bible SuperSearch (ENGLISH_BSS: "source": "bss", module_version + sha256
  pinned, "(Omitted Text)" read as an empty slot) on the same KJV grid, and
  are compared in folded spelling (OLD_SPELLING). Coverdale's Latin-based
  Psalter is where the alignment and the house rows do most of the work.
  BSS names no transcription, and the same text is on a site whose terms
  restrict reuse: a finding for Adam in docs/pending-sources.md. NOT here:
  Wycliffe (the one reachable PD copy, BibleNLP's eBible extract, drops
  verses where the Vulgate's chapters run longer than the Hebrew's).
- pipeline/build_parallel_index.py → data/parallel/kjv-parallel.tsv (COMMITTED,
  generated): one row per KJV verse (with its uid), naming the verse(s) that
  hold its text in the Hebrew (bhs-kjv), the Greek NT (data/nt, the whole
  NT), and each shelf version, in that version's own
  hold its text in the Hebrew (bhs-kjv), the Greek NT (data/nt/<Book>/, the
  whole NT; its shards are gitignored, so pipeline/rebuild_bible.py runs
  first), and each shelf version, in that version's own
  numbering. Read off the committed maps and the built books' `kjv`; no new
  judgement. A version's verse with no KJV verse is in no row. Its rights
  note is data/parallel/README.md: the hebrew, vulgate, douay and brenton
  columns are TVTMS-derived (CC BY 4.0), and so is every Vulgate, Douay and
  Brenton unit's `kjv` (the manifest's `rights.kjv_field` says so). A built
  Bible records its map's sha256 (`scheme.kjv_map_sha256`); structure_texts.py
  rebuilds it when the map changes, so `kjv` never goes stale.
- The deuterocanon's shared key: the KJV's own Apocrypha (fetch_sources.KJVA,
  eBible's Cambridge Paragraph Bible USFM, pinned in a GitHub mirror, rights
  line "Public Domain") → convert_kjva → data/books/kjva.json (gitignored),
  `kjva:Book.c.v`, 5,722 verses; the Rest of Esther renumbered into the KJV's
  10:4-16:24 from eBible's Greek order. pipeline/build_deuterocanon.py aligns
  Brenton and the Douay to it by their English (the Vulgate keyed through the
  Douay, which keeps its numbers) → data/versification/deuterocanon.json +
  data/parallel/deuterocanon-parallel.tsv (COMMITTED; PD, the house's
  reading). HOUSE_ROWS for what the alignment misses (found by --audit
  and by scanning for keys far from their neighbours'). Each unit of those
  books carries `kjva` (versification.resolve_dc). Jerome's Tobit and Judith
  are another recension: keyed only where the words agree. R. H. Charles's
  1913 Apocrypha is the fourth witness, `charles` (fifteen charles-* books read
  as one; refs are the KJV book name before his own number): see
  docs/pending-sources.md.
- pipeline/render_reader.py — the reverse-interlinear reader (D5) →
  build/reader/reader.html; test tests/reader_test.py. John's KJV column
  reads the gitignored data/books/kjv.witnesses.json (README-nt-jsonl s.13).
- pipeline/tag_fathers.py (2026-10-02) -- every word of the fathers keyed, every
  scripture reference in their editors' notes resolved; each tag and link
  carries its RULE id. Greek (-grc, catenae included): Strong's number by
  build_apostolic_fathers.tag_word's rules against data/nt (rebuild_bible.py
  first). Latin (-lat): Lewis & Short key by build_latin_key's machinery (L&S
  and WORDS fetched locally; the L&S data is not committed): `sure`, the
  context rules that settled it, or null with `several` / `no-ls` / `unread`.
  Scripture: pipeline/fathers_scripture.py reads CSEL's Latin, GCS's German,
  Archambault's French and the English editors' notes; the OT goes through
  the Vulgate map in a Latin book and Brenton's in a Greek one (the edition
  family's convention, with the English numbering kept as `alt_target`).
  The apparatus's own numbers are not verses: a line number before a book,
  a "N]" line marker, a GCS spaced em-dash between entries (" — 8 Esth."),
  and in a note that never writes "chapter, verse" (Sulpicius) the number
  after "Gen. 1."; "12 et 13" is two verses; a range into another chapter
  keeps its start. A bracketed pair ("III Reg. 20 (21), 13") is read by both
  numbers, in the one order that lands, else in the order the edition's
  other brackets measure (+bracket). The Septuagint is Swete's numbering
  (Isa 9, Jer 32:1-24, Mal 4 differ from Rahlfs', which Brenton's map
  follows). A range's end is read in its start's numbering. Not every editor
  family's convention, with the English numbering kept as `alt_target`), and
  an apparatus line number is never read as a verse. Not every editor
  numbers the same way, so pipeline/fathers_numbering.py MEASURES it per
  editor and class of book (Psalms, Jeremiah, the rest) and commits the
  decision with its evidence in data/fathers/numbering.json. Three numberings
  are candidates per family: the Septuagint's (Brenton map) or the Vulgate's,
  the Hebrew's (bhs-kjv.json, a psalm title is v.1: Ps 7:16 there is the
  the Hebrew's (bhs-kjv.json, a psalm title is v.1: Heikel's Ps 7:16 is the
  KJV's 7:15), and the English. Existence votes
  (only the numberings that have the verse) and, in Greek, content votes (the
  father's Strong's-glossed words against Brenton's English of each
  candidate; calibrated 89% right between chapters, 75% between verses). An
  edition leans as its calibrated log-odds over a pooled prior say (the prior a
  mixture estimate, to a fixed point: a vote two numberings share is split by
  their shares). It leaves a pool holding 70% of the class only on 2+ votes of
  its own that tell them apart (a near-even pool can't outvote one vote), and
  a rival its own votes don't rule out stays `undecided`: the link says
  numbering_undecided, with every open reading in undecided_targets and the
  first as alt_target (Heikel's Psalms: English, Hebrew undecided). An editor
  with no votes in a class, listed or not, gets the pool's verdict and its
  undecided rivals. In a mixed one, each
  mixture estimate: a vote two numberings share is split by their shares). It
  leaves the pool's numbering only on 2+ votes of its own that tell them apart,
  and a rival its own votes don't rule out stays `undecided`: the link says
  numbering_undecided, with that reading as alt_target (Heikel's Psalms:
  Hebrew or English). In a mixed one, each
  note's run of references to one chapter is one quotation, read by one
  content vote where the numberings put it in different chapters (+content). Greek 1 Esdras is the apocryphal book,
  2 Esdras is Ezra-Nehemiah (Brenton's map). Tokens are the text
  (CC BY-SA TEI), so they and the links go to build/fathers/ (gitignored);
  committed: data/fathers/manifest.json (counts by rule, sha256 of every
  input book and every output).
- pipeline/build_wycliffe.py — the Wycliffite Bible, Forshall & Madden (Oxford
  1850, PD), read from the Internet Archive's ABBYY hOCR of the Toronto scans
  (holybiblecontain0{1-4}wycluoft, pinned) → data/books/wycliffe-earlier.json
  (left column) and wycliffe-later.json (right column), gitignored; manifest
  entries committed with per-book measures. Ids in the Clementine's numbering
  (`wycliffe-later:Ps.50.3`), each unit's `kjv` via vulgate-kjv.json; verse
  numbers decoded from the margin OCR (Viterbi, as Charles), each unit says
  how its number was got. Unproofread OCR; collation letters stay glued to
  words. The later version is checked against eBible's nine books (measure
  only). Status and the other Wycliffe sources: docs/pending-sources.md.
- pipeline/build_commentaries.py — verse-keyed commentaries, drafts, all
  printed before 1929: Lightfoot (Galatians, Philippians, Colossians-Philemon
  from PG #50857), Westcott (Hebrews, the Epistles of John, the Gospel of
  John in 2 vols, 1908), Hort's Ante-Nicene lectures (by page), John
  Lightfoot's Horae Hebraicae (Gandell, 1859, 4 vols, Matthew to 1 Cor.) and
  Ellicott's five volumes on St Paul. Read from the Internet Archive's hOCR,
  each scan chosen by measuring its text layer (the measures are above
  CANDIDATES; many scans lost their Greek or read English as Greek) and
  pinned by sha256; the item's possible-copyright-status and date
  (`ia_date`, tested < 1929) are re-read on --fetch, which stops if either
  changed. "c. iii. 13" / "ver. 8" are the commentary's own epistle in note
  units only, never after another work's abbreviation. A note is cited by the verse it comments on
  (`ellicott-pastorals:Titus.3.5`, a run `1.6-9`), accepted only where the
  verse sequence and the running head allow it, and links `comments-on` its
  KJV verse(s). Everything else is kept by scan leaf (`leaf.N`, or
  `v2.leaf.N` in a book of several volumes). Books gitignored; manifest
  entries committed with each book's measures. Unproofread OCR, and every
  honesty field says so. Westcott's Ephesians (1906) refused: no scan kept
  its Greek. README "Commentaries".
- pipeline/export_mnemonicon_pack.py — the hymn JSONL as Mnemonicon import
  files, one per hymn → exports/mnemonicon/ (COMMITTED; PD only, the gate
  refuses anything else). One piece per stanza, a line per clause; ids are
  uuid5 of the passage uid, so a re-import adds nothing. Launch plan C5.
- pipeline/build_poetry.py — the poetry section (2026-10-06): AmblesideOnline's
  poetry schedule (tag `ao`) and the house's heroic/adventurous/vocational
  addendum (tag `addendum-heroic`, proposals), one row shape, in
  data/poetry/ (COMMITTED: selections, catalogs, texts). Texts are CUT by the
  script from pinned Gutenberg books, never typed; hosted only when US public
  domain, with the reason per poem; everything else links out. Packs in
  exports/mnemonicon/poetry/, ids uuid5 of the poem's wh-uid. Rules and
  schema: data/poetry/README.md.

- The Year 0 shelf (2026-11-02): `YEAR0_GUTENBERG` in fetch_sources.py, twenty public-domain picture
  books and read-alouds from AmblesideOnline's Year 0 list (Potter, Burgess, Uncle Remus, Stevenson,
  Jacobs, Milo Winter's Aesop, The Real Mother Goose, Childhood's Favorites), built like the Chesterton
  shelf with one body rule for all (`YEAR0_BODY_RULE`). The Word Hoard's My Reading page links a
  child's Year 0 books to them (wordhoard `data/ao/year0-armarium.json`). Milne's four are PD but were
  not reachable to check: the completeness note is beside the dict.

  What one book needs beyond the shared rule is in `YEAR0_SHAPE` (structure_texts.py, 2026-12-26): where the
  work starts, headings the Contents words otherwise, capitals that are NOT headings (bylines, speakers), and a
  tale with no chapters (`potter-jemima:tale.12`). A changed heading moves ids: move the wordhoard plates'
  `at` with it (`apps/armarium/data/plates/<slug>.json`). All twenty are in the manifest since that day.

- The Kipling shelf (2026-11-03): `pipeline/kipling_shelf.json` is the ledger. 43 prose books from the
  GITenberg mirror of Project Gutenberg, PINNED to a commit and a sha256 (fetch_sources.kipling_books /
  fetch_kipling; a latin-1 file is transcoded after its sha256 is checked), built by the Chesterton
  converter into data/books/kipling-*.json; Kim and The Light That Failed name their chapter heading in
  the ledger (`chapters`). His seven books of verse are NOT built here: they are Poetry Hoard volumes
  (wordhoard apps/poetryhoard/data/volumes.json, shelf "kipling"), listed under `poetry_hoard`. Every
  book has a work uid, cited `kipling:<work>` (build_kipling_shelf.py), and an `edition_check` against an
  archive.org scan. `_waiting` (1932-1940 books, on the house release queue), `_pending` and `_excluded`
  are the completeness note.

- The children's classics (2026-12-24): six more `QUEUE_BOOKS` from the GITenberg mirror, pinned by commit, brought in so
  their pictures have a text to stand in (plates: wordhoard `apps/armarium/data/plates/`): `carroll-alice-wonderland`,
  `carroll-looking-glass`, `baum-wonderful-wizard-of-oz`, `pyle-king-arthur` (two books, `2.1.3.5` = book.part.chapter.par),
  `stevenson-kidnapped`, `defoe-robinson-crusoe`. New options of `convert_divided`: `verse`, `title_case`.

- The author shelves (2026-11-03): `pipeline/author_shelves.json` is the ledger for Tolkien, Lewis, Sayers and
  Chesterton. Fetched here: ten Standard Ebooks productions read from SE's GitHub repositories PINNED to a commit
  and to the sha256 of the joined spine (`fetch_se`; SE's CC0 and US-public-domain lines are a gate), and
  Tolkien's Middle English Vocabulary (1922) from the Internet Archive's Gutenberg mirror. Built by
  `convert_se_book` (SE's marked sections, verse lines joined " / ", a numbered stanza at its own number:
  `lewis-dymer:1.3`) and `convert_middle_english_vocabulary` (one unit per entry, `A.12`). Every title still in
  US copyright is on wordhoard's apps/thewordhoard/data/author-shelves.json and its release queue, never here.
- Public Domain Day shelves (2026-12-24): `pipeline/pd<year>_shelf.json`, the books that open on 1 January of that
  year. Each row is a recipe, never a text; `_opens` is a lock in fetch_shelf.py and pin_se.py (reckoned in Hawaii),
  so nothing is asked of the network before the day. 🔴 Never take a row out of `_opens` to get past it. Pinned
  Standard Ebooks books sit in `_se_pins` and fetch_sources.se_books() reads them. The day's steps:
  docs/PUBLIC-DOMAIN-DAY-2027.md.

- unscanner/ — the Unscanner, Phase A (2026-10-16): a scanned PD book -> tesseract hOCR -> layout
  (indent = paragraph, folios and running heads by position, plates from the ink) -> reflowed HTML,
  faithful page HTML in the closest open typeface, EPUB, corpus units, and a review sheet. Rights
  gate first. Working files in data/unscanner/ (gitignored). `--to-corpus` writes
  data/corpus/archive/<slug>.unscanned.json, which structure_texts.py PREFERS over the Archive's djvu
  text for ARCHIVE_PROSE books. Both Church Homers are built from it. Rules: unscanner/README.md.
  Their working text SHIPS (2026-10-19, Adam: commit the working text of PD books built from
  his own files): data/unscanned/<slug>.unscanned.json.gz, declared in SHIPPED_WORKING_TEXT in
  fetch_sources.py, unpacked into data/corpus/archive/ after a sha256 check, so the hosted
  rebuild reads the Unscanner's text, not the djvu. Regenerated 2026-10-19 byte-identical to the
  2026-10-17 build. A new Unscanner book that should reach the host needs an entry there too.
- pipeline/review.py — Adam's review sheets (docs/review/*.md): status /
  apply / render. `render` keeps whatever front matter the sheet on disk
  starts with (the provenance `model_log` block), so `render --check`
  compares only the body the data renders (fixed 2026-10-02, PR #3).
- pipeline/build_lemma_bridge.py + lemma_bridge.py — the English lemma
  bridge (Word Hoard ADR 0012; merged 2026-10-02, PR #1): archaic KJV forms
  (sheweth, holpen, spake) -> the modern headword a search uses, so FTS5's
  modern stemmer stops missing them. Every mapping cites a stated rule or a
  quoted Webster 1828/1913 line; uncertain ones go to needs_review.csv and
  stay out of search. Output data/lemma_bridge/ (COMMITTED); browser twin
  exports/lemma-bridge/lemma-bridge.js. Rebuilding needs a Vocabularium
  checkout (--vocabularium, $VOCABULARIUM_DIR, or ../vocabularium); the
  built table does not.
- data/lexicons/webster1913.json.gz — Webster 1913 (PD), headword -> short
  senses, for Armarium word lookups. COMMITTED; sha256 and refresh recipe
  in data/lexicons/README.md.
- The commentaries' second shelf (2026-10-03, pipeline/build_commentaries.py,
  table SECOND, reader build_book_2b): Alford's Greek Testament vols II-IV,
  Bengel's Gnomon (T&T Clark English) vols II-IV, Keil & Delitzsch's
  Pentateuch (3 vols) and Delitzsch's Psalms (3 vols), one book per volume
  (`alford-commentary-3:Gal.2.20`, `delitzsch-psalms-2:51.5-6`), drafts from
  IA hOCR, every scan chosen by measuring its text layer (comment above
  SECOND). Not Lane A's slugs (alford-greek-testament-*, branch
  claude/armarium-divines); where the scan is Lane A's the manifest says so
  (scheme.same_scan_as, scan_choice). K&D: the numbering each volume prints
  is MEASURED per book (existence votes, `decide`) and links go through
  bhs-kjv.json where it is the Hebrew's (Delitzsch's Psalms: Hebrew; psalm
  titles stay unresolved with why); their Hebrew is lost in every scan
  (OCR'd as Latin debris), and the honesty says so. Not shelved, and why:
  Alford vol. I and Bengel vols I and V (no scan keeps the Greek).
- The commentaries' third shelf (2026-10-03, pipeline/build_commentaries.py,
  table MEYER, reader build_scan_meyer, hooked into build_book_2b by
  SCAN_READERS/READER_TEXTS): H. A. W. Meyer's Critical and Exegetical
  Handbook in the T&T Clark translation, Matthew (2 vols, 1880/1879), Mark &
  Luke (2 vols, 1880), Acts (2 vols, 1877), Corinthians (2 vols, 1877/1879:
  vol. II holds 1 Cor 14-16 and 2 Cor), Galatians (1873), Ephesians-Philemon
  (1880), Philippians-Colossians (1875), and the volumes Huther and Lünemann
  wrote for the series (`huther-pastorals`, `lunemann-hebrews`,
  `huther-james-john`, `huther-peter-jude`, 1881-82; their names as author),
  and John and Romans in the Funk & Wagnalls 1884 issue
  of the same translation (every T&T Clark scan of those two lost its Greek).
  `meyer-mark-luke-1:Mark.4.3`, `meyer-romans:8.28`. Each chapter's heading
  and critical notes are `<c>.intro`; the American editor's notes (Kendrick,
  Dwight) are `<c>.american`, kind editor-notes, never mixed into Meyer's.
  Openers 'Ver. 3.' / 'Vv. 2-6.' at an indented paragraph, and after a dash
  where measured better (all but Romans: `inline`). Hebrew lost in every
  scan. Godet (John, Luke, Romans, 1 Cor.) NOT shelved: all 50 scans have
  0.0% Greek (comment above MEYER). Thessalonians (Lünemann) NOT shelved:
  its one scan has 0.0% Greek.
- Keil & Delitzsch, continued (second shelf): not shelved,
  Ecclesiastes/Song (no pre-1929 scan; BYU's is Eerdmans' 1986 reprint).
  4c (2026-10-03, table KD4C): the rest of K&D's OT, 12 volumes, Joshua-Ruth
  to the Minor Prophets, scans chosen by measure (comment above KD4C). Two
  rules gated to KD4C: monotone_heads (a running head out of order against
  its neighbours' median is a misread, counted) and reopen (an exposition's
  'Ver. 20.' after the translation's 'Ver. 25.' rejoins verse 20's unit,
  measure.notes_reopened). Jer II and Ezek II start at their chapter
  (first_chapter).
  An undecided numbering (in-text refs or a volume's own) falls back to
  work_numbering: the book's own-id votes pooled over every kd volume
  (measure.numbering_work; a volume whose scan is absent lends the votes
  its committed manifest entry records, measure.numbering_own, so one
  volume checks with only its own scan); still undecided, a verse the
  Hebrew and the KJV read differently is resolved:false with both
  `candidates`.
  4d (2026-10-03, table KD4D, reader kdh = build_scan_kdh): Delitzsch's Job
  (2 vols, Bolton 1866), Proverbs (2 vols, Easton 1874-75), Isaiah (2 vols,
  4th ed. tr., 1890), which rarely print 'Ver.'. Keyed by the RUNNING HEADS
  ('CHAP. III. 10-12.'): read with the OCR's confusions undone (kdh_head),
  decoded as a sequence by shortest path (kdh_decode; a head that does not
  fit is dropped, measure.running_heads_out_of_order); a leaf with no head is
  the run between its neighbours' heads (inferred), over 40 verses a leaf.N
  page unit. Inside a leaf, 'Ver.' openers and numbered translation lines
  open finer units. Every note says how in `keyed_by` (opener, translation,
  running-head, inferred, *-to-head). A unit is the verses the PAGE heads
  name, not the note's own bounds; the honesty says so. Scans chosen by
  measure with this reader (scheme.scan_choice names the losers).
  A run that crosses a chapter fills to that chapter's length in the book's
  decided numbering; undecided, the shorter count, marked run_approximate
  (review c13). The K&D harvest reads verse lists through verse_lists too.
  Wave 8 (2026-11-03, tables EGT, ICC, ICC_OT; every new line in the
  readers marked # WAVE8): the Expositor's Greek Testament (5 vols,
  `expositors-greek-testament-N`, reader egt: Alford's page through
  alford_layout(prose_ok), 'Ver. 4.' openers at an indented line, after a
  sentence's end or after a dash, 'CHAPTER IV.' headings forward only, a
  running head behind the sequence not followed: running_heads_behind) and
  20 ICC volumes (`icc-<author>-<book>`, reader icc: Bengel's paragraph
  openers, plus `inline` dash openers and `line_start` openers where
  measured better). ICC OT volumes are `numbered` (K&D's numbering
  machinery), pooled within `series` "icc" only (work_numbering). A volume
  under BY_PAGE_FLOOR (60%) is `by_page` (Briggs's Psalms). `lost` names the
  script the scan lost (Hebrew; Greek for Samuel and Psalms); `superscripts`
  marks the volumes whose verse superscripts the OCR fused ('Gal 14'): their
  refs stay unresolved, never split by guess. EGT II/III are undated Doran
  issues (printed_label, 1908-27). Lane A's Luke is the same scan
  (same_scan_as); its 2 Cor., Peter-Jude and Philippians are twins in
  scan_choice. Slugs never end in -icc (Lane A's form).
- pipeline/build_xrefs.py (+ tsk_layout.py, tsk_read.py, tsk_glyphs.py, xrefs.py)
  — the cross-reference layer on KJV verse ids. The Treasury of Scripture
  Knowledge (PD) read from two archive.org scans: OCR re-laid in columns,
  entries ALIGNED to KJV verses (not walked), every 3/8 re-read from the page
  image (the face's 3 OCRs as 8), only references both scans attest committed
  -> data/xrefs/tsk.jsonl. The fathers' notes (PR #7) and every book link to
  a verse join it in build/xrefs/cited-by.jsonl (gitignored: CC BY-SA
  inputs). OpenBible.info (CC BY) measures it and is never an input. Rules
  and measurements: pipeline/README-xrefs.md
- pipeline/build_topical.py (+ topical_read.py, topical.py) — Nave's, Torrey's,
  Easton's and Smith's (Peloubet 1884, not the 1863 work) from CCEL's ThML,
  keyed to KJV verse ids -> data/topical/*.jsonl (COMMITTED: headings, outline,
  references; the dictionaries' prose only in build/topical/). A reference is
  committed when 2 of 3 readings agree: CCEL's tag, an independent reader of
  the displayed text, and the open archive.org scans' OCR aligned in order.
  CCEL's Nave carries modern glosses (DONKEY, bronze): rows flag such wording
  (`wording_not_in_print`). Hitchcock (no references) joins by headword.
  pipeline/README-topical.md
  Easton's and Nave's are also BOOKS (`easton`, `nave`, from the same pinned CCEL
  files): see "Bible dictionaries" below. Keep both: book = the entries, layer = the verse index.
- pipeline/build_commentary.py (+ commentary.py, clarke_read.py) — Henry, JFB, Barnes, Wesley,
  Calvin, Hodge (Ephesians), Manton (James, Jude) (CCEL ThML; Calvin's CTS translators'
  footnotes dropped as the editors'), Poole and Trapp (EEBO-TCP's hand-keyed first
  editions; Trapp's place read by his "Verse N." head and lemma) and Clarke (scans) keyed to KJV
  verse ids -> data/commentary/*.jsonl (COMMITTED: which verses each comment
  is on, which it cites, Poole's margin parallels; the prose only in
  build/commentary/). Each comment's place is read twice (CCEL's mark and the
  comment's own verse numbers; Poole's inline verse numbers in order). CCEL
  citations are voted as in the topical layer, with period scans (Henry 1828,
  JFB 1873/79, Barnes 1840 Gospels). 🔴 CCEL's Barnes is keyed from Baker's
  1949 reprint (flagged `ccel_print_source_check`) and is British-spelled;
  CCEL's JFB and Henry are lightly edited (viz.->namely, spake->spoke):
  measured in data/commentary/collation.json (`--collate`). Clarke is on
  no keyed site: pipeline/clarke_read.py reads him from the archive.org OCR
  of two printings of each Testament (1843/1846 OT, 1846/1835 NT), notes
  placed by their "Verse N." heads and lemmas, chapters by alignment; a
  citation is committed only when both printings read it. The 1843/1846 OT
  share plates, so there the vote removes OCR error, not margin leakage.
  Spurgeon's Treasury of David (Exposition only; CCEL has page images only)
  is read the same way by pipeline/spurgeon_read.py, from the London
  (Marshall) and New York (Funk & Wagnalls) printings: comments by
  Spurgeon's numbered heads inside each printed verse group.
  Hodge (Romans 1864, 1 and 2 Corinthians), Haldane (Romans) and John Brown
  (Hebrews, 1 Peter) are read the same way by pipeline/single_read.py: verse
  heads placed by lemma (Hodge, Haldane), printed passages (Brown's 1 Peter
  discourses), or heads placed by lemma alone (Brown's Hebrews, whose CHAPTERs
  are not the Bible's).
  pipeline/README-commentary.md

## Sandbox mechanics (inherited from patrimonium — they apply here)
- Do NOT run live git in a mounted/synced folder — copy to /tmp, run git
  there, copy the .git back. `git config core.fileMode false` in fresh copies.
- No detached background jobs; chunk long work into <45 s foreground calls;
  keep scripts resumable.
- Big builds: build to /tmp then copy in (mounted disks are slow; Adam's
  native Windows disk is fast).

## Scaling (decided, don't re-litigate — see vault "Armarium at scale")
Before thousands of books: manifests become CSV, parallel structure
conversion, throttled bulk fetch. The data model itself already scales.

## End every working session
Update the vault _STATUS note (state, one dated log line, next actions)
and commit. A session that doesn't update the status note didn't happen.

## Lexicons — a fourth door (2026-09-06)

Three reference works now ingest through the same converters and the same
output shape: **Strong's Hebrew** (H1–H8674), **Strong's Greek** (G1–G5624),
and the **unabridged Brown-Driver-Briggs** (10,022 entries). Sources are in
`LEXICONS` in `fetch_sources.py`; converters are `convert_strongs_hebrew`,
`convert_strongs_greek`, `convert_bdb`.

**Why they needed no schema change.** A lexicon is not a linear text, but the
unit id was always the citation hub, and for a lexicon the canonical citation
IS the entry number — `strongs-hebrew:H2617`. Cross-references go in
`links[]`, the field the ThML scripRef harvest already fills. Result:
**25,609 cross-references, zero dangling**, and the three books are one
connected graph. Extra lexical fields (lemma, translit, pos, KJV usage) hang
off each unit under `lex` so the `{id, ref, text, links[]}` contract every
other converter emits is untouched.

**Rights (rule 6 / the 2026-07-26 gate).** All three underlying works are
public domain and the rights line of each exact edition was read, not assumed.
The OpenScriptures markup is CC BY 4.0 over PD dictionary text; the BDB repo
states "Public domain document". Recorded per entry in `LEXICONS`.

**What is deliberately NOT claimed (rule 4).** BDB cites scripture in Hebrew
versification, which parts company with the KJV's — most visibly in Psalms,
where a superscription counts as verse 1 and shifts every later verse. So its
**139,125 scripture citations are recorded as the source stated them**
(`{osis, ref, versification: "bhs"}`), and since 2026-10-02 each is resolved
through a Hebrew->KJV map, `data/versification/bhs-kjv.json`
(`pipeline/build_versification.py`): **137,780 carry `target: "kjv:..."`**;
1,345 stay `resolved: false` with a `why` (psalm titles, which the KJV does
not number; references that name no Hebrew verse; NT references). The map is
STEPBible's TVTMS (CC BY 4.0; only the derived OT Hebrew/KJV subset is
committed, `redistribute_whole: false`), and the build refuses to write
unless every one of the WLC's 23,213 verses lands on a KJV unit id. That BDB
really numbers in Hebrew is measured, not assumed (`--measure`): where the
schemes differ, the entry's own word is in the cited Hebrew verse 72% of the
time and in the same-numbered KJV verse 5.5%.

**Thayer's (added 2026-09-06) is the one book here that was OCR'd, not
fetched.** It is PD and scanned (archive.org `greekenglishlexi00grimuoft`,
760pp), but **no machine-readable edition exists** — that scan's own text layer
has **zero Greek codepoints**, every Greek word mangled into Latin (`édris` for
ἐλπίς). Abbott-Smith 1922 fails the same way. Re-OCR'd with `tesseract grc+eng`
at 300 dpi: **552,594 Greek characters recovered**. 744 of 760 pages carry text;
the other 16 were each checked and are the two cloth covers plus 14 blank leaves.

Recipe, if it ever needs redoing (~70 min on 2 cores):

```bash
curl -sL -o thayer.pdf https://archive.org/download/greekenglishlexi00grimuoft/greekenglishlexi00grimuoft.pdf
# grc.traineddata from tesseract-ocr/tessdata_best into your tessdata dir, then per page:
OMP_THREAD_LIMIT=1 tesseract page.png out -l grc+eng --psm 3
```

🔴 **`OMP_THREAD_LIMIT=1` is not optional.** Without it, tesseract's OpenMP
oversubscribes a 2-core box and the same page takes **62 s instead of 10 s** —
for byte-identical output. That one variable is the difference between a
70-minute job and a 4.5-hour one.

**Its unit is the printed page, and that is a deliberate refusal.** Entry
boundaries have to be inferred from OCR and cannot be inferred reliably:
requiring a paragraph break before a Greek headword finds 4,532 entries,
dropping that requirement finds 7,983, and Thayer's really has about 5,600.
Neither is the entry list. So `thayer:p.300` is the unit — exact, checkable
against the scan — with detected headwords carried under `lex.headwords`,
flagged heuristic. Entry segmentation can be refined later against a stable
page-anchored base without re-running the OCR. The text is unproofread OCR and
says so in its honesty field; Greek diacritics are where it errs most.

## Kierkegaard (2026-11-03)

`pipeline/build_sks.py`: Søren Kierkegaards Skrifter vols 1-16 (every published and posthumous
work) in Danish, from the Royal Danish Library's TEI (github.com/kb-dk/SKS_tei, CC0 1.0), pinned in
`pipeline/sks_pins.json` (commit + sha256 per file). 87 books `sks-<code>` (`sks-kg`, `sks-ee1`),
one unit per paragraph, id = SKS page it begins on + nth paragraph there (`sks-kg:23.2`, ref
"SKS 9, 23 (KG)"); first-edition (SV1) pages under `pages.sv1`; Kierkegaard's footnotes in `notes`.
Each file's teiHeader still says "copyright, restricted" (2004); the LICENSE and tekster.kb.dk say
CC0: recorded in every rights note. Journals and letters (SKS 17-28) are the next wave. The English
shelves are `hollander` and `swenson-lowrie`; the whole plan, renewals, PD dates and the Hong
permission draft (Postscript, Inc. holds the Hong copyrights): `docs/kierkegaard/`.

## Dictionaries of names — the classical and the literary (2026-10-19)

Adam asked for "a classical dictionary and a literary dictionary that are public
domain". Both ingest through `LEXICONS` and `structure_texts.py`, keyed at ENTRY
level, same `{id, ref, text, links[]}` contract, extras under `lex`:

- **`smith-dgrbm`** — Smith, *Dictionary of Greek and Roman Biography and
  Mythology* (London 1848, 1873 printing), Perseus TEI pinned to commit
  `02768b0`. 19,893 entries + 8 sub-entries. The key is **Perseus's xml:id**
  (`smith-dgrbm:abaris-bio-1`), not the headword: Smith has 19 Apolloniuses,
  and Perseus already encoded Smith's cross-references against those ids, so
  they resolve exactly. Printed `[NAME.]` cross-references are resolved by
  headword only when one entry has it (`[X, No. 2]` picks the homonym); the
  rest keep their candidates, `resolved: false`. 43,867 ancient-author
  citations recorded as Perseus normalised them, NOT resolved to passages.
  Text PD; **markup CC BY-SA 4.0 → `redistribute_whole: false`** like every
  Perseus text here, pending Adam's ruling on CC BY-SA wholes.
  Why not Lemprière: Smith is fuller, and the only machine-readable Lemprière
  (PG 68769) expands the printed abbreviations, which lane B holds for Adam.
- **`brewer-character-sketches`** — Brewer, *Character Sketches of Romance,
  Fiction and the Drama*, the revised American edition of **The Reader's
  Handbook**, ed. Marion Harland (Selmar Hess, 1892), PG 11431/58596/20851/58988.
  ~10,200 entries A–Z plus ~4,200 appendix items (authors' works; foreign poems;
  dramas and operas). Vol. I marks headwords in CAPITALS, II–IV in `=bold=`, and
  vol. IV indents every paragraph two spaces from `=Theresa=` on. Brewer's list
  entries (Dying Sayings, Errors of Authors) print their items like headwords;
  they are told apart by the dictionary's own alphabetical order (a longest
  non-decreasing run) and kept in `lex.list_items`. Brewer's *Dictionary of
  Phrase and Fable* has no Gutenberg edition; it came from Adam's PDF as
  `brewer`, below.

**The edges (`pipeline/build_dictionary_links.py` → `data/dictionaries/`, COMMITTED):**
`names.jsonl` (a headword two or more of the three share — a lead, not an
identity), `scripture.jsonl` (Brewer's Bible refs → `kjv:` ids, each verified
against kjv.json), `shakespeare.jsonl` (→ play.act.scene, verified),
`classical.jsonl` (Smith's citations → CTS URNs through `cts-works.json`, whose
every row was read from Perseus's own `__cts__.xml`; the rest are counted in
`summary.json`, not guessed), `pages-brewer-cs.jsonl` (each Character Sketches
entry → printed page and leaf of the 1892 Hess scans at archive.org,
`charactersketche0{1-8}brewuoft`, by aligning headwords with the scans' text
layer). Needs the built books, so run `structure_texts.py` first.

The lane-B shelves `william-smith` and `anthon` hold Smith's other dictionaries
and Anthon as raw IA OCR books; this is the entry-keyed layer, not a duplicate
acquisition.

**Brewer's Dictionary of Phrase and Fable (1894), added 2026-10-19, is the
first lexicon from a file Adam supplied.** No fetchable machine-readable
edition beat it: the archive.org scans of the 1894-95 printings carry OCR
text, while Adam's PDF is a born-digital typeset (2,971pp, htmldoc 2003) —
exact text, no OCR. So it is declared in `LOCAL_SOURCES` in
`fetch_sources.py`, **pinned by sha256**, and `pipeline/extract_brewer.py`
is the recipe from that one file to `data/corpus/lexicons/brewer-1894.paras.json`.
A different PDF is refused. **Its working text is committed** (Adam's ruling
2026-10-19: commit the working text of public-domain books built from his own
files): `data/lexicons/brewer-1894.paras.json.gz`, reproducible byte for byte,
and `fetch_sources.py` unpacks it into `data/corpus/` after checking its pinned
sha256. So a fresh clone — the hosted Armarium's rebuild — builds Brewer's
without the PDF. The PDF itself is kept in the vault,
`9 - Projects/Armarium/sources/`.

**Unlike Thayer's, it is segmented by entry — 17,240 units,
`brewer:<headword-slug>`** (repeats `~2`, `~3` in page order; `ref` is
"Brewer, s.v. X"). The text carries no bold, so a headword is found by rule
(converter docstring): a one-line paragraph, no closing full stop, in its
letter's section, AND on the longest alphabetical run through that section.
The alphabet is what Thayer's OCR could not give: a one-line verse quotation
looks exactly like a headword until it breaks Brewer's order. A line the rule
misses is never dropped — it stays in the entry before it (149 such, counted
in the honesty note). Headwords run into their own first sentence ("Agnus-castus
A shrub…") are split out by `_brewer_run_in` when they fall alphabetically
between their neighbours (490, `lex.run_in`, added 2026-10-22, 17,240 units);
19 that share a found headword's name are left in place so no id moves.

Edges: **2,125 "See" cross-references resolved, zero dangling**; 1,493 more
name nothing that is a headword ("see above", *Notes and Queries*, years) and
are left unlinked. **680 scripture citations** ("Rev. ix. 11") parsed to
`kjv:` ids, ranges kept as `end`, chapters checked against KJV chapter counts
(Psalm 154 and the like refused). Not proofread against the scan; italics
not carried; compound hyphens print as em dashes in this transcription
(first—rate) and are left as printed.
**Thayer's by entry (2026-10-02): a second book, `thayer-entries`.** Built by
`convert_thayer_entries` from the same `thayer-pages.json`; the page book
`thayer` is untouched, byte for byte, and stays the checkable citation. The
fact both line rules ignored is that **a lexicon is alphabetical**: every line
opening with a Greek word is a candidate, weighted +1 if paragraph-initial and
+1 if it is a Strong's Greek lemma (accents ignored), and only the max-weight
strictly-increasing alphabetical chain survives — and of that, only members
that are paragraph-initial or a Strong's lemma. Two exceptions, both from
review: a one-letter headword (ὁ, ἤ, ὦ) counts only with a paragraph break AND
a Strong's match, and two headwords that differ only by accent (εἰμί / εἶμι)
may share a key when both open paragraphs and match Strong's exactly. Ids are page + transliterated
headword (`thayer-entries:p.300.hedone`), **provisional** until segmentation
is ruled on; each unit links to its `thayer:p.N` page(s) and, when the
headword matches exactly one, its `strongs-greek:G…` entry. A real entry the
rule misses is not lost — its text sits inside the entry before it. The
manifest note reports the count against ~5,600. Strong's Greek is a plain
GitHub fetch; without it the build runs and says the lemma evidence is absent.

**Rebuild of 2026-10-02 evening: 3,567 → 5,333 entries, 4,940 linked to
Strong's.** Three measured causes of missed entries, each fixed and tested:
(1) the headword pattern took only `,` or `.` after the word, but verbs take
`;` or `:` (`γυμνάζω; [pf. …`) and some nouns `[` or `(` — that alone was
~1,500 entries; (2) OCR misreads of the headword itself, now READ back to a
Strong's lemma only when exactly one fits: a Greek word one letter off
(Τεθσημανῆ → Γεθσημανῆ, ≥5 letters), or a headword OCR'd in Latin lookalikes
at a paragraph start (`épeOltw` → ἐρεθίζω, map `_THAYER_LOOK`); never to a
lemma the OCR already spells right at a paragraph start (so ἄγαμος is not
"read" as ἀγαθός). 335 entries carry `lex.headword_read` and evidence
`ocr-read`; `lex.headword` keeps the OCR. (3) The body now stops at the
APPENDIX running head (p. 709): the appendix pages have Greek running heads
too, so the last entry, ὠφέλιμος, had swallowed all 40 of them. Tried and
dropped: STEPBible headwords as extra evidence (+45 entries, not worth a
CC BY dependency in a PD build). ~13 entries the old cut had now fall off the
chain (e.g. ἄρνας, σιτίον); their text sits in the entry before, as always.

**Second OCR (2026-10-02 night): 5,333 → 5,486 entries, 5,092 linked to
Strong's.** `pipeline/ocr_thayer2.py` re-reads the 699 lexicon pages from
archive.org's ORIGINAL JP2 scans (`greekenglishlexi00grimuoft_jp2.zip`, 552 MB;
leaf N = page key N) with tessdata_best grc+eng, one tesseract per page,
`OMP_THREAD_LIMIT=1`, 18 in parallel: ~35 min on Adam's 20-core PC. Output
`data/corpus/lexicons/thayer-pages-2.json` (gitignored); `thayer-pages.json`
is untouched and stays the text of record. `convert_thayer_entries(second_path=)`
uses it for boundaries only: a paragraph-initial Strong's headword in the
second reading, aligned to the first reading's line by the text after the
headword (ratio ≥ 0.6, runner-up ≥ 0.1 behind), opens an entry where the
first found no Strong's headword (157 entries, evidence `second-ocr`).
Known residue: the first OCR sometimes reads part of a right-hand column
before the end of the left (p. 580), and the alphabetical chain then has to
drop one run or the other (πτέρυξ…πτόησις, 6 entries lost vs 153 gained).
And three pages (305, 397, 657) were OCR'd straight across both columns, the
halves joined by " | " on only some lines; ~25 entries there stay folded.
Splitting at the bar was tried and recovered 1 (too many lines lack it), so
it was not kept. Where the remaining gap to ~5,600 sits: of Strong's 5,494
headword keys, 5,100 are found; most of the 394 others are inflected forms
Strong's numbers separately (ἐμέ, ὑμῖν, μία) that Thayer does not head. The
next real gain is proofreading those three pages, not another rule.

## Bible dictionaries — Easton's, Nave's, Hurlbut's atlas (2026-11-03)

For the Armarium's hub pages (vision map item 37). All three are in `LEXICONS`, pinned by
URL and by sha256 (`LEXICON_SHA256`: a fetched file that differs is refused, kept as
`*.refused`). Same `{id, ref, text, links[]}` contract; `ref` is the headword AS PRINTED, so a
hub page finds an entry by its name (Brewer's `Brewer, s.v. X` refs do not match a hub; these do).

- **`easton`** — Easton's Bible Dictionary (3rd ed., 1897), CCEL ThML `ebd2` v2.0, DC.Rights
  "Public Domain". 3,964 entries, `easton:<headword-slug>`.
- **`nave`** — Nave's Topical Bible (1896), CCEL ThML `nave/bible`: the reference edition
  (topics, sub-topics, references; no quoted verses). 5,322 topics; sub-topic depth in
  `lex.levels`. **DC.Rights is empty** in this file, so `redistribute_whole: false` until Adam
  reads CCEL's page for it (rule 6).
- **`hurlbut-bible-atlas`** — Hurlbut, The Rand-McNally Bible Atlas (1884; 1910 printing), PG
  41140 from the Internet Archive's Gutenberg mirror. 1,378 gazetteer names from the book's three
  printed indexes (map of Palestine, map of the OT World with modern names, descriptive matter
  with pages) + 978 prose paragraphs (`text.<chapter>.<para>`). The maps are pictures and are
  NOT carried; a name's unit is its index lines in words and links the paragraphs that print
  it in bold. One unit per printed name, not per place. Printed pages are not in the
  transcription, so "described on pp." is carried, not linked.

ccel.org and gutenberg.org were not reachable from the session that added these. Easton's and
Nave's are CCEL's own ThML files as kept (header and all) in `neuu-org/bible-dictionary-dataset`
and `neuu-org/bible-topics-dataset` on GitHub, pinned to a commit; the host fetches those same
bytes. Scripture: CCEL's `<scripRef parsed=...>` is read, never re-parsed, and every target is
CHECKED against the KJV's verse list (`data/parallel/kjv-parallel.tsv`, `kjv_verse_index`):
a verse or chapter the KJV lacks, or an Apocrypha book, stays `resolved: false` with `why`. A
whole-chapter reference links verse 1 with `end` the last verse and `chapter: true`. Easton's
23,643 references: 23,615 resolve (23,026 links after merging repeats per entry); Nave's 77,934:
77,908 (72,193 links). See-references: Easton 651 resolved / 36 not; Nave 4,043 / 322 (a
`PRIEST, HIGH` sub-topic links its topic, `match: "topic"`; `match` also marks `number` and
`prefix` matches). Hurlbut: 483 scripture citations parsed from the prose, all checked.
Wordhoard's hub finds dictionaries by title or slug (`LEXICON_TITLE`, `LEXICON_SLUG` in
apps/armarium/pipeline/armarium.py): Easton's and Nave's match; the atlas needs `atlas` (or
`hurlbut`) added there.

**Same files as the topical layer, two jobs (ruled 2026-11-03, Adam's "merge what you can";
keep both).** `easton` and `nave` here are the SAME CCEL bytes `build_topical.py` reads (one
sha256 each, pinned in both places). The two are kept on purpose: these books are the
readable entries a hub page shows (`easton:<slug>`, `ref` = headword), while
`data/topical/` is the verse-keyed index (which topics cite a verse, voted 2-of-3 against the
scans). Neither is rebuilt from the other. If one pin moves, move the other with it.

## STEPBible Greek — the one non-PD source, and how the limit is enforced (2026-09-06)

`tbesg-greek` (Abbott-Smith-based brief lexicon, 9,550 entries) and `lsj-greek`
(the **full Liddell-Scott-Jones**, 9,549 entries, 2.8M Greek characters) are
**CC BY 4.0, not public domain** — the only non-PD material in this repo.

**Adam's call, 2026-09-06: collect and use, do not redistribute in whole.** That
is the correct reading of the terms. CC BY *permits* redistribution outright;
STEPBible additionally *asks* that people be pointed at
`github.com/STEPBible` rather than served a mirror, so corrections flow from one
source. The request is not a legal restriction — honoring it is a courtesy that
costs nothing.

**The limit is enforced structurally, not by remembering it.** The source TSVs
land in `data/corpus/` and build to `data/books/*.json`; both are gitignored, so
nothing but the manifest pointer is ever committed. Each built book carries a
`rights` block — `license`, `attribution`, `source_url`,
`redistribute_whole: false` — and `main()` copies it into the committed
manifest, so **a consumer sees the limit without opening the book**. 🔴 Armarium
may quote, cite and link with attribution; it must not serve or ship the whole
lexicon. A test asserts the block survives.

### Three ways to read this file that lose text, and all three are wrong

Measured against the live files; frozen as tests:

- **Column 2 looks like the key. It is a cross-reference TARGET.** Keying on it
  merges Ἀπολλύων (G0623) into Ἀβαδδών (G0003), because Apollyon is "a Name of"
  Abaddon.
- **Column 0 looks like the key. It is not either.** G0001 holds *two different
  words* — the letter α and the interjection ἆ — told apart only by the extended
  suffix (`G0001G` / `G0001H`). Keying on column 0 drops one definition of every
  such pair. The real key is the extended Strong's number opening column 1;
  grouping on it gives one unit per row with zero collisions.
- 🔴 **Stripping HTML tags first throws away 44% of the Greek.** LSJ's hover
  citations live in `title=` attributes and contain the actual quoted ancient
  authors (`ἐπίσταται δ᾽ οὐδ᾽ ἄλφα συλλαβὴν γνῶναι`) — **973,610 Greek
  characters**, the lexicon's evidence base, deleted silently by a one-line
  regex. `_step_body()` pulls them inline first. Retention went 55.9% → 96.1%.

A compound target (`G0473 (G0473+G3739)`) is a key *plus its parts*; reading the
cell as one string manufactured 104 dangling links and lost the parts, which are
the interesting half. 1,318 cross-references now resolve, zero dangling.

### 🔴 A partial build used to delete the ledger

`structure_texts.py`'s `main()` started `manifest = {}` and wrote whatever it
built. A run only sees the sources fetched locally, so **a lexicons-only build
rewrote a 66-book manifest with 3 entries** (caught 2026-09-06 before it was
committed). The manifest IS the collection — rule 1 — so `main()` now seeds
from the committed manifest and updates it. Never let it start empty again.

## Rights check — the gate that was missing (2026-07-26)

`kafka-metamorphosis` (PG 5200) was removed from `pipeline/adler_shelf.json`.
It is the **David Wyllie translation**, whose Gutenberg header reads
`*** This is a COPYRIGHTED Project Gutenberg eBook. ***`. Armarium was serving
it whole and offering it for download with the PG notice stripped.

**Why it got through:** the acquisition run verified AUTHOR and TITLE against the
live PG header. It never read the rights line. An author dead in 1924 tells you
nothing about the person who Englished him in 2002.

**All 68 were re-checked on 2026-07-26** by fetching each PG header and grepping
for the copyright marker. Twelve entries were foreign-language works with no
translator recorded; **eleven are genuinely public domain, and Kafka was the only
copyrighted one.** The translator is now recorded in the `author` field for the
six where PG names one and the shelf did not.

**The standing rule from here:** a title does not enter this shelf until someone
has read the rights line of the exact edition, not the author's dates. Translations
carry their own copyright. When adding a book, check for
`COPYRIGHTED Project Gutenberg` in the header and record the translator in `author`.
