---
title: "Public Domain Day, 1 January 2027: what to do, in order"
date: 2026-12-24
model_log:
  - 2026-12-24 claude-opus-5-6 drafted
fable_review: pending
---

# Public Domain Day, 1 January 2027

Everything first published in 1931 leaves US copyright on 1 January 2027. The house has 46 such books on its
release queue (wordhoard `apps/thewordhoard/data/release-queue.json`). This page is the day's work, in order.
**US status only**: in Britain, Canada and Europe the author's own term may still run.

## What happened on the day

- The Acer opened the issue at 06:41 Central: wordhoard #421, 46 books.
- Standard Ebooks had released both novels. *Swallowdale* (3,714 units) and *The Five Red Herrings* (3,053 units) are
  pinned and built. GitHub's raw host first answered "too many requests"; `fetch_sources._se_get` now waits and asks again.
- All six ready scans were fetched, and five of the eight doubtful ones passed once their title pages were read
  (`_rights_checked` says what each showed). Three stay held: *All Is Grist*, *The Floating Admiral*, and Shepard's
  *Wind in the Willows*; `_read_first` says why. No scan is proofread, so no room serves one yet.

### 2 January

- Standard Ebooks published seventeen books of 1931, not two. Nine more are pinned and built: *Shadows on the Rock* and
  *The Floating Admiral* (both on the house's list; they replace the raw scans), and, not on the list, *The Sittaford
  Mystery*, *The Waves*, *The Glass Key*, *If I Were You*, *Tarzan the Invincible*, *The Secret at Shadow Ranch*, *What Happened
  at Midnight*. The seventeenth, Faulkner's *Sanctuary*, is left out until Adam says: it turns on a rape, and children use the Armarium.
- Held by Adam's rule of 2 January ("Nothing sexual or pornographic in the Armarium please"), not pinned until he says:
  *The Good Earth* (Wang Lung's concubine from the tea house, the old lord's lust for a slave girl), *The Road Back* (the
  soldiers' brothel), *Without My Cloak* (an affair with a harlot in Amsterdam), *Dawn's Left Hand* (Miriam's affair with
  Hypo Wilson), *Brothers in the West* (Karin and David's affair). None is explicit; each has a sexual strand. Their Standard
  Ebooks repositories are in git history (this branch's first commit of 2 January) if he wants any back.
- archive.org unlocked most of its 1931 lending scans. Where several copies of one book are open, their OCR can be voted
  against each other (`pipeline/vote_scans.py`, books and copies in `pipeline/vote_scans.json`). Built that way, with the damaged
  lines read on the page images: *Waterless Mountain* (4 copies), *Calico Bush* (3), *Many Dimensions* and Belloc's *Essays of a
  Catholic* (3 each), *The Whig Interpretation of History* (1, collated against the 1973 Pelican),
  Aulén's *Christus Victor* (1 copy, read through once, its footnotes and headings taken from the page images). The working texts ship in
  `data/unscanned/`, pinned in `voted.json`.
- *The Place of the Lion*: the only open scan (Faber, 1952) lost its full stops. Held until another copy opens.
- Warfield's *Perfectionism*, vol. II, is a book of 1932: 1 January 2028.

## What happens without anyone

- **The page.** `thewordhoard.com/opening.html` moves the 46 from "Opening next" to "Opened in 2027" by the
  reader's own clock.
- **The issue.** The Acer's daily job (06:41 Central) opens one GitHub issue in wordhoard, "Releases for
  2027-01-01 (46)", with each book's sources and recipe as a checklist.
- **The lock.** Until the day has come in Hawaii (10:00 UTC, 04:00 Central) `fetch_shelf.py` and `pin_se.py` refuse every
  book on `pipeline/pd2027_shelf.json` without asking the network for anything.

## What a person or a Claude session does

### 1. The two that can be read the same day

Standard Ebooks' own pages for *Swallowdale* and *The Five Red Herrings* name 1 January 2027 as their release.
Its repositories were not public on 24 December. From a canon-corpus checkout:

```
python3 pipeline/pin_se.py pd2027          # finds each repository, checks its rights lines, pins it, fetches it
python3 pipeline/structure_texts.py        # builds what was fetched, writes the manifest entries
python3 tests/pd_day_test.py
git add pipeline/pd2027_shelf.json data/books/manifest.json
```

Commit, open a pull request, merge. The hosted Armarium notices the changed manifest within six hours and rebuilds
itself. If a repository is "not public yet", run the same commands again later: a book already pinned is left alone.
This whole path was rehearsed on 24 December with *Swallows and Amazons* (`pipeline/pd2026_shelf.json`).

### 2. The scans that can be fetched the same day

```
python3 pipeline/fetch_shelf.py pd2027 --plan      # what would be taken; no network
python3 pipeline/fetch_shelf.py pd2027             # the texts (raw OCR)
python3 pipeline/fetch_shelf.py pd2027 --pictures  # the page images
```

| Book | Slug | What comes |
|---|---|---|
| The Works of Aristotle, vol. III | `aristotle-ross-v3` | OCR text |
| The Imperial Theme (Wilson Knight) | `knight-imperial-theme` | OCR text |
| Shadows on the Rock (Cather) | `cather-shadows-on-the-rock` | OCR text |
| Histoire de Babar | `brunhoff-histoire-de-babar` | page images |
| The Chimes (Rackham) | `rackham-the-chimes` | page images |
| Mother Goose Fun | `byington-mother-goose-fun` | page images |

They land in `data/corpus/pd2027/`, which git ignores. **Raw OCR is not a book.** It goes through the Unscanner or the
Proof Desk before any room serves it. A lending copy or a file whose checksum has changed is refused.

### 3. The eight whose title page must be read first

The catalogue does not settle which printing these are, and a later foreword or added essay is not free. Look at the
title page and its back on archive.org, then add `"slug": "what you saw"` to `_rights_checked` in the shelf and run
step 2 again. `_read_first` in the shelf says what to look for in each.

`williams-many-dimensions`, `williams-place-of-the-lion`, `chesterton-all-is-grist`,
`detection-club-floating-admiral`, `butterfield-whig-interpretation`, `songs-of-praise-enlarged`,
`shepard-wind-in-the-willows`, `gag-snippy-and-snappy`.

### 4. When a book can really be read in the house (wordhoard)

Do these in this order: the search list refuses a title that is still marked waiting.

1. The room's own ledger, if it has one. A Sayers or Chesterton title: `apps/thewordhoard/data/author-shelves.json`,
   `state` to `open` and `armarium` to its slug. An Untermeyer volume: `apps/poetryhoard/data/volumes.json`.
2. `node tools/release/queue.js --done children-swallowdale --door <its page in the house>`. The page then links it.
   A door outside the house is refused.
3. `node tools/build/armarium-shelf.js --ref origin/main`, then `node tools/build/house-search.js`, so the front
   door's search finds it.
4. `node tools/test/poetryhoard/volumes.js` and `node tools/test/thewordhoard/opening.test.js`.

## The other thirty

No open copy was found for these on 24 December: most are lending scans, which archive.org usually opens some time
after the day. `_no_open_copy` in the shelf names the scan or HathiTrust record to look at again for each. Not
searched, because this session could not reach them: Gallica (for *La Mère Oie* and Franc-Nohain's *Fables*), HathiTrust's own
search, Faded Page.

Five American books for the rhyme and riddle rooms (*Mother Goose Fun*, *Runaway Rhymes*, *Weather Signs and Rhymes*,
*La Mère Oie*, *Can You Answer It?*) show no renewal in two searches, so they are most likely free already. A missed
entry would be costly and the wait is short, so they keep their day.

## Next year

`pipeline/pd2028_shelf.json`, same shape, for the books of 1932 (*Peter Duck* among them). `tests/pd_day_test.py` and
`fetch_sources.se_books()` pick it up by its name.
