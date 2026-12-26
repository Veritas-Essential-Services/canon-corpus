# Non-renewal sweep: US books of 1931-1963 that were never renewed

Started 2026-11-03 on Adam's word: **"I want everything that was not renewed."**

A US book published 1931-1963 with a copyright notice had to be renewed in its
28th year. If it was not, it has been US public domain since. That is the whole
test here, with one exception: a book first published abroad by a foreign
author can have been restored by the URAA (1996) whatever its renewal says, so
every item records who wrote it and where it first appeared.

## How each book is checked

1. `python3 pipeline/renewal_check.py --fetch` once (NYPL's `cce-renewals`,
   CC0, pinned by commit: every renewal 1950-1991, the records Stanford's
   Copyright Renewal Database searches).
2. `python3 pipeline/renewal_check.py "<author>" "<title>"`, then `--title-only`
   (a misspelt surname in the record hides a renewal from the first), and
   where a series or a pen name could hide it, `--surname <name>`. Every candidate is read;
   "no renewal found" is written only when none of them is this book.
3. URAA: American author or first published in the US? Say which, per book.
4. A text: Project Gutenberg (which clears 1931-1963 books the same way), or
   an archive.org scan that is not a lending-library copy.
5. The evidence goes into the shelf, per slug, under `_nonrenewal` (and in
   `_rights_checked` for an archive.org item, which the fetch gate needs), then
   `fetch_shelf.py <shelf>` and `--verify --record`.

## Batch 1 (2026-11-03): Lane D's holds, released

Lane D's renewal search of 2026-11-03 (Stanford) found 45 held storyteller
books unrenewed and left them held for Adam's word. Re-checked with
`renewal_check.py` (second, independent source) plus PG 43677, which that
search had skipped. All 46 fetched, identity and rights gates passed, `_checks`
recorded. 12 shelves: burroughs-works (8), roy-j-snell (22), madeline-brandeis
(4), percy-keese-fitzhugh (3), arthur-train, jackson-gregory, nell-speed,
wodehouse-works (Right Ho, Jeeves: first published in the US), and the
storytellers-tail shelves 29, 32, 38, 50 (Fauley, Edwin Green, McIntosh,
Gadsby).

Still held, and why: Lost on Venus (book renewed, R305497); Watson's Mark of
the Beast (renewed, R271289); Buchan's Days to Remember (British, possible
URAA); Pinkerton (1989 reprint text); Anstey (1986 reprint text); the 1966
Kindergarten book (automatic renewal era).

### URAA review of batches 1-2 (2026-11-03, coordinator's request)

Every book was re-read for foreign origin. All but one are by American
authors and were first published in the US (New York, Boston, Chicago
imprints read in the fetched texts or scan records; Emerton and Taylor are
American scholars published by Columbia University Press). The one foreign
author is Wodehouse: *Right Ho, Jeeves* ran first in *The Saturday Evening
Post* (Dec. 1933 - Jan. 1934), and the book came out in London (5 Oct. 1934)
and Boston as *Brinkley Manor* (15 Oct. 1934) within 30 days of each other,
so it was never a restorable work. Kept. Every title was also searched
without the surname (a misspelt name, e.g. "WODEHODSE", can hide a renewal);
the only full-title hits were other works (Sgroi's 1954 Tarzan, a 1950 comic
strip, Phillpotts's *A Shadow Passes*, MacDonald's *Galloping Ghost*).

## Batch 2 (2026-11-03): theology

On the shelves now:

| shelf | book | why it is free |
|---|---|---|
| boniface-of-mainz | Emerton, *The Letters of Saint Boniface* (Columbia, 1940) | no renewal; American translator, US first edition |
| hugh-of-saint-victor | Taylor, *The Didascalicon* (Columbia, 1961) | no renewal; the scan's library (UF) reviewed it out of copyright |
| a-t-robertson | *Word Pictures in the NT* vols. I-III (1930) | 1930 books are PD since 2026 (the old shelf note said "after 1929") |
| a-w-tozer (new) | Tozer, *The Pursuit of God* (1948), PG 25141 | no renewal, while his five later books all show theirs |

Unrenewed, waiting for a scan (`_pending`): Robertson's Word Pictures vol. IV
(1931); Deferrari's Hugh *On the Sacraments* (1951).

Checked and **renewed** (do not chase): Machen's *Christian Faith in the
Modern World* (1936) and *Christian View of Man* (1937); Chafer's Systematic
Theology (1947-48); Vos's Biblical Theology (1948); Lenski's commentaries
(1934-); Warfield's Oxford volumes of 1931-32 (Calvin and Calvinism,
Perfectionism I-II, Westminster Assembly); Berkhof's Reformed Dogmatics
(1932); Robertson's Word Pictures V-VI; McGiffert's History of Christian
Thought (1932-33); Ryan and Ripperger's Golden Legend (1941); Hersholt's
Andersen (1942, 1949); Hendriksen's More than Conquerors (1939); Tozer's books
of 1950-61; Ironside's Expository Notes (1948-52); the Fathers of the Church
volumes of 1947-58 that were searched.

Unrenewed but NOT taken, and why: Berkhof's *Systematic Theology* (1938/41) is
a revision of the renewed *Reformed Dogmatics* (1932), so only its new matter
is free until 2028; his *History of Christian Doctrines* (1937), *Summary*
(1938) and *Principles of Biblical Interpretation* (1950) show no renewal but
no open scan was found. Warfield's *Critical Reviews* and *Studies in
Theology* (1932) show no renewal; no open scan found.

## Batch 3 (2026-11-03): other shelves' "after 1930" exclusions

On the shelves now (all American, first published in the US, no renewal):

| shelf | book |
|---|---|
| philip-schaff | *The Creeds of Christendom* vols. I-II, sixth edition rev. David S. Schaff (Harper, 1931), CCEL |
| martin-luther | Luther on Galatians, Theodore Graebner's abridgment (Zondervan, 1939), CCEL |
| paul-rader | *Round the World* (Revell, 1932) |
| singles-nonfiction-2 | Nicole's *Essay on True and Apparent Beauty*, tr. J. V. Cunningham (Augustan Reprint Society, 1950), PG 28921 |

Renewed: Lofting's *Gub Gub's Book* (1932, R248269).

Left alone, and why: British translators of the 1930s (Atherton's Bondage of
the Will, Evans's Eckhart II, Sutro's Maeterlinck, Rawson's Strindberg,
Duff's Silius II) are foreign works the URAA likely restored; Kipling and
Ransome likewise. Lowrie's four Oxford (London) Kierkegaard volumes are held
for Adam's ruling already written on the swenson-lowrie shelf (an American
translator, first published abroad: a URAA question, not a renewal one).

For Lane B (Loebs, Harvard and London at once): no renewal of Shorey's
*Republic* vol. II (1935) or Nixon's *Plautus* vols. IV-V (1932, 1938); both
are American translators. Lane B owns those shelves.

## Batch 4 (2026-11-15): Gutenberg books by shelved authors

Method: every English Gutenberg text (PG's `pg_catalog.csv`, fetched
2026-11-15) whose author is named on a shelf, whose number no shelf lists
anywhere, and whose author died 1955 or later (so could have published in
1931-1963). About 30 shelves match; most hits are pre-1931 books (PD by date,
and not this sweep's business) or British authors (URAA).

On the shelves now:

| shelf | book | renewal |
|---|---|---|
| ca-manning | *Ukrainian Literature* (Ukrainian National Association, 1944), PG 77771 | none |
| ca-manning | *Taras Shevchenko, the Poet of Ukraine* (UNA, 1945), PG 78316 (was `_excluded` on the old "after 1930" rule) | none |
| ca-manning | *The Story of the Ukraine* (Philosophical Library, 1947), PG 78161 | none |
| ca-manning | *Ukraine under the Soviets* (Bookman Associates, 1953), PG 79579 | none |
| ca-manning | *A History of Slavic Studies in the United States* (Marquette, 1957), PG 75446 | none |

Manning was American and every imprint is American. His *Marko, the King's
Son* (1932, R261912) and *Forgotten Republics* (1952, RE64670) were renewed:
not taken.

Seen and left: Frederic Arnold Kummer **Jr.** (1913-1990) has four 1940s-50s
pulp stories on Gutenberg (61781, 61869, 61958, 62085); the
frederic-arnold-kummer shelf is his father's, so these would need a shelf of
their own (Lane D's call). Checked and pre-1931 (PD by date, so not this
sweep's; left to each shelf's owner): Underwood's *The Taste of Honey*
(Mosher, 1930, PG 71882), *Garden of Desire* (1913), *Book of Dear Dead Women*
(1909); Howard's *Deems Taylor* (1927); Munro's *Social Civics* (1922).

## Batch 5 (2026-11-15): Gutenberg religion-subject books no shelf lists

Method: PG catalog rows with a religion subject or LoCC, number 20000+, an
author dying 1958 or later, and no shelf listing the number (115 texts); each
one's "Original publication" header line read, kept if 1931-1963. Older
releases lack that line (83 of 115), so they still need reading by hand.

On the shelves now:

| shelf | book | renewal |
|---|---|---|
| gore-vidal (new) | Vidal, *Messiah* (Dutton, 1954), PG 73527 | none, while every other Vidal book of 1948-60 shows its renewal |

Also shelved (new weston-la-barre shelf): La Barre, *The Peyote
Cult* (Yale Publications in Anthropology 19, 1938; Shoe String reprint 1959,
PG 77791): no renewal of either printing, while his *Human Animal* (1954,
RE135555) shows one. American author, US imprints. The 1950s pulp stories in
the same hit list (PG 67455, 67497, 68529, 72614, 78935) are Lane D's.

## Batch 6 (2026-11-15): Gutenberg's recent releases, non-fiction and books

Method: every English Gutenberg text numbered 60000 or above, by an author
dying 1955 or later (born 1870 or later), that no shelf lists (3,069 texts).
Each one's "Original publication" header line was read (2,049 have one) and
kept if it gives 1931-1963: about 1,450. Most are pulp magazine stories (science
fiction, westerns, horror), put aside below. The 152 left are books; this batch
took the ones that suit the Word Hoard and checked each with
`renewal_check.py` (author plus title words, the title's key words under any
name, and every renewal under the surname).

On the shelves now (new `nonrenewal-singles` shelf unless named):

| book | year | note |
|---|---|---|
| Weaver, *The Ethics of Rhetoric* | 1953 | |
| Brinton, *The Anatomy of Revolution* | 1938 | the 1952 revision was renewed; the 1938 text was not |
| Pearl S. Buck, *The Mother* | 1934 | her 1933 and 1935 books were renewed |
| L'Engle, *And Both Were Young* | 1949 | |
| Enright, *Return to Gone-Away* | 1961 | her *Gone-Away Lake* (1957) was renewed |
| Marguerite Henry, *Stormy, Misty's Foal* and *Gaudenzia* | 1963, 1960 | |
| Russell Kirk, *Old House of Fear* | 1961 | |
| Neihardt, *When the Tree Flowered* | 1951 | |
| Styron, *The Long March* | 1952 | |
| Muste, *Of Holy Disobedience* | 1952 | |
| Fred C. Kelly, *The Wright Brothers* | 1943 | |
| Kalashnikoff, *The Defender* (Newbery Honor) | 1951 | US first edition |
| Wilhelmsen, *Hilaire Belloc: No Alienated Man* | 1953 | |
| Kallen, *College Prolongs Infancy* | 1932 | |
| Goldwater, *The Conscience of a Conservative* | 1960 | |
| Stefansson, *Adventures in Error* | 1936 | |
| C. S. Baldwin, *Renaissance Literary Theory and Practice* | 1939 | |
| Hazlitt, *The Free Man's Library* | 1956 | |
| Vidal, *Williwaw* (gore-vidal shelf) | 1946 | RE492396 renews only the 1962 omnibus |

**Renewed, though Gutenberg released them** (not taken; worth telling PG):
Ellsberg, *Hell on Ice* (1938, R355571); Shirley Graham, *There Was Once a
Slave* (1947, R574012).

## Batch 7 (2026-11-15): 64 more from the same 152

Same method and checks as batch 6, onto `nonrenewal-singles` (83 titles now;
each slug's evidence under `_nonrenewal`). Among them: Howe's *Salt Mines and
Castles* (1946), Berkeley's *Giant Brains* (1949), Blotner's *The Political
Novel* (1955), Menzel's *World of Flying Saucers* (1963), Sterling Brown's *The
Negro in American Fiction* (1937), Dobie's *Stories of Christmas and the Bowie
Knife* (1953), John Hay's three Cape Cod books, *The Letters of Hart Crane*
(1952), Chubb's *The Byzantines* (1959), Mirsky's *Thirty-One Brothers and
Sisters* (1952), Bester's *Who He?* (1953), J. Edgar Hoover's *Masters of
Deceit* (1958), Hurok's memoir (1953), and Helen Hull's three novels.

Found unrenewed but left for Adam (content, not rights): *The Price of Salt*
(Highsmith as Claire Morgan, 1952), *Women's Barracks* (1950), *The Scorpion*
(Weirauch tr., 1932: a German work, also a URAA question), two Nightstand
paperbacks (1960-61), Foster's and Garde's literature bibliographies (1956,
1959), Putnam's *Race and Reason* (1961). Also left: the US government
publications in the list (PD anyway as federal works, not by non-renewal).

## Batch 8 (2026-11-15): older Gutenberg releases (20000-59999)

Method: every English text numbered 20000-59999 by an author dying 1955 or
later (born 1870 or later) that no shelf lists (3,345 texts). The first 40 KB
of each was read for a 1931-63 copyright line or PG's note that "research did
not uncover any evidence that the U.S. copyright on this publication was
renewed" (478 hits). Leaving out science fiction, westerns, horror and
mystery magazine stories left 201. Thirteen were dropped before checking: old
books with renewal lines, Canadian and British-law works, later editions,
two atheist tracts and a bibliography. Four pulp texts had no readable date.
The other 184 were each checked with `renewal_check.py`, and all 184 were
clear.

New author shelves (three or more titles each): mildred-wirt (29; she wrote
the first Nancy Drews as "Carolyn Keene"), robert-sidney-bowen (15, Dave
Dawson), paul-hutchens (6, the Sugar Creek Gang), robert-leckie (6, Sandy
Steele), t-j-wertenbaker (5, colonial Virginia), rutherford-g-montgomery,
jim-kjelgaard, paul-linebarger, graham-m-dean (4 each), ethel-c-brill,
natt-n-dodge, mary-elting, francis-lynde-kroll (3 each). The rest went onto
nonrenewal-singles (178 titles now). Among them: Neville's *It's Like This,
Cat* (1963, Newbery Medal), Messenger's *Christian Hymns of the First Three
Centuries* (1942) and *The Medieval Latin Hymn* (1953), Aaberg's *Hymns and
Hymnwriters of Denmark* (1945), Reuel Howe's *Herein Is Love* (1961), Toomer's
*An Interpretation of Friends Worship* (1947), Pfeiffer's *Tell el Amarna and
the Bible* (1963), MacKendrick's *The Mute Stones Speak* (1960), Haight's
*Essays on the Greek Romances* (1943), Peattie's *Trees You Want to Know*
(1934), and Andre Norton's *Ride Proud, Rebel!* (1961).

Two Wirt titles of 1940 have renewals, but those renew 1958 re-registrations
of revised editions; the 1940 texts were never renewed (noted per slug).

## Batch 9 (2026-11-15): the rest of the 60000+ books

33 more of the batch-6 list went onto nonrenewal-singles (211 now). They are
regional history (Plymouth, Cape Cod, Nantucket, Chattanooga, Texas tall
tales), museum and university reports, Cyril Clemens's *Chesterton as Seen by
His Contemporaries* (1939), and Warren's and Winthrop's old texts in their
1950s and 1930s editions. Left out: Hitchcock's *Architecture: Nineteenth and
Twentieth Centuries* (first printed by Penguin in England, and his other
books were renewed), federal government publications (public domain
anyway), and the pulp and western magazine pieces.

## Batch 10 (2026-11-15): authors with no death date in Gutenberg's catalogue

Method: English texts numbered 20000+ whose author has no death year in the
catalogue (batch 8 needed one), copyright line 1931-1963 in the header: 210
rows. Kept 91 real books; every one cleared renewal_check (none renewed). Two
near misses, both other works: the renewal of *Ticktock and Jim, Deputy
Sheriffs* (1949) is the sequel, not the 1948 *Ticktock and Jim*; the renewal of
*The Mennonite Hymnary* (1940) is the hymnary, not Hostetler's 1949
*Handbook*. Eight new shelves for authors with three or more: ruthe-s-wheeler
(4), harriet-pyne-grove (Betty Lee, 4), noel-sainsbury (8: Bill Bolton, and
Dorothy Dixon under his pen name Dorothy Wayne), edith-lavell (4),
carl-saxon (Camp Lenape, 3), van-powell (Mystery Boys, 4), jean-l-mckechnie
(5: Jean Craig as Kay Lyttleton, and Penny Allen),
don-palmer-boy-scout-explorers (3). The other 56 went onto nonrenewal-singles
(267 now): the Virginia 350th booklets (1957), *My Father's Dragon* (1948),
*David and the Phoenix* (1957), *Mr. Wicker's Window* (1952), Potts's two
prayer books, Cumming's *Assyrian and Hebrew Hymns of Praise* (1934),
Koppenhaver's *Martin Luther* (1953), Heath's *Mourt's Relation* (1963),
Teller and Latter's *Our Nuclear Future* (1958), Gekle's *Arthur Machen*
(1949), Murie's *Mammals of Mount McKinley* (1962) and others. Left out:
trade booklets (cookbooks, crochet patterns, appliance manuals), park road
guides, copyright-office catalogues, Thomas Hoover's books (their copyright
lines are quotations; he is post-1963), the Nuremberg volumes, a Weird Tales
poem (C. A. Butz, 1936: pulp), and the lesbian pulp paperbacks (Bannon,
Herbert), which wait on Adam with the other held titles.

## Batch 11 (2026-12-24): Gutenberg releases below 20000

Method: as batch 10, for texts numbered below 20000 (3,435 with a living,
late-dying or undated author, none on a shelf). Only 31 headers carry a
1931-1963 copyright line, since most of Gutenberg's early releases are older
books. 24 of them are science fiction novels (Norton's Solar Queen books, Tom
Corbett, Piper, Leinster, Del Rey, Bradley, Nourse), set aside like the
science fiction in batches 6-10. The other 7 cleared renewal_check and went
onto nonrenewal-singles (274 now): Hurston's play *Poker!* (1931), Lashin and
Hastings's Federal Theatre play *Class of '29* (1936), Cavanah's *Abe
Lincoln Gets His Chance* (1959; her renewal is of *They Knew Abe Lincoln*,
1952), Ormsbee's *If You're Going to Live in the Country* (1937), Weschcke's
*Growing Nuts in the North* (1954), Norton's historical novel *Ralestone
Luck* (1938; her many renewals do not include it), and Elwyn A. Smith's *Men
Called Him Master* (Westminster, 1948). With this the Gutenberg catalogue is
swept end to end.

## Batch 12 (2026-12-24): the `_pending` scans

- **Deferrari's Hugh, *On the Sacraments* (1951):** shelved on
  hugh-of-saint-victor. The open copy is an upload of Google's scan of the
  UC Santa Cruz library copy; its title and copyright pages read Mediaeval
  Academy of America, 1951 (no renewal, due 1978-79).
- **Berkhof, *Principles of Biblical Interpretation* (Baker, 1950):** shelved
  on louis-berkhof from Princeton Seminary's scan; no renewal (due 1977-78).
  Not taken: *Systematic Theology* (1938/1941/1949). It shows no renewal of its
  own, but it is *Reformed Dogmatics* (1932) revised, and that was renewed
  (R267682), so the 1932 text inside it is still protected. *History of
  Christian Doctrines* (1937), *Manual of Reformed Doctrine* (1933) and
  *Summary of Christian Doctrine* (1938) show no renewal but are open only as
  lending-library scans.
- **Bounds, *The Weapon of Prayer*:** shelved on e-m-bounds from CCEL. Public
  domain whatever its date: before 1931 by date, after it by non-renewal (none
  under Bounds, Hodge or the title).
- **Still no open scan:** Robertson's *Word Pictures* IV (1931; every 1931-33
  volume on archive.org is a lending copy), Swenson's *Philosophical
  Fragments* (1936; the open copies are the 1962 Hong revision, renewed
  RE488470) and *Edifying Discourses* I (1943; lending copies only).

## Batch 13 (2026-12-24): Ironside and Pink

- **Ironside (h-a-ironside, +14):** his renewals in NYPL's data are The Lamp
  of Prophecy (1940), The Great Parenthesis (1943), What's the Answer (1944),
  Divine Priorities (1945) and the 1947-55 expository books. Every other title
  is free, before 1931 by date and in any later printing or revision by
  non-renewal. Shelved: *Holiness, the False and the True*, *Notes on
  Philippians* and *Lectures on Colossians* (the three `_pending` items),
  *Romans*, *Revelation* (1930 text), *Jeremiah*, *Death and Afterwards*, *Not
  Wrath but Rapture*, *The Mission of the Holy Spirit*, *Baptism* (1930),
  *Great Words of the Gospel* (Moody, 1944), *A Historical Sketch of the
  Brethren Movement* (Zondervan, 1942), *The Four Hundred Silent Years* and
  *The Mormon's Mistake*. Left out: *Notes on Proverbs* (the only open copy
  is a late printing with new jacket text).
- **Pink (arthur-w-pink, +1):** NYPL holds one Pink renewal, *Gleanings in
  Genesis* vol. 1 (1922). *The Sovereignty of God*, fourth edition (Herendeen,
  Swengel, 1949; the 1929 text) is shelved from CCEL. *Comfort for Christians*
  (1952) is held: never renewed, but Pink was in Scotland and CCEL gives no
  imprint, so it may be a British first edition that URAA restored.

## Batch 14 (2026-12-24): open Internet Archive scans by shelved authors

Source: archive.org's open (not lending-only) items dated 1931-1963, searched
author by author for every shelf's name form: 33,395 hits, 9,299 by the
shelf's own author, 457 by American authors who lived past 1935. Each was run
through `renewal_check.py` (title under any name, author plus title), and,
because long titles and "Revised Edition" slip past word matching (Dewey's
1932 *Ethics*, R258155, was missed that way), every author's whole 1931-63
renewal list was then read by hand. About 265 show no renewal; this batch
shelves the 53 whose title page and verso were read and give a US imprint.

- **Macartney (+9):** *Six Kings of the American Pulpit* (1942), *Grant and
  His Generals* (1953), *Christian Faith and the Spirit of the Age* (1940),
  *Lincoln and the Bible* (1949), *The Bonapartes in America* (with Gordon
  Dorrance, 1939), *More Sermons from Life* (1939), *The Greatest Men of the
  Bible* (1941), *Not Far from Pittsburgh* (1936), *The Lord's Prayer* (1942).
  Renewed, so not taken: *Sermons from Life*, *Lincoln and His Cabinet*,
  *Peter and His Lord*, *Bible Epitaphs*, *Old Testament Heroes*.
- **Mott (+6):** *The Present-Day Summons* (1931), *Cooperation and the World
  Mission* (1935), *Liberating the Lay Forces* (1932), *Methodists United*
  (1939), *The Price That Must Be Paid* (1944), *A Message to the World
  Mission* (1932). Only *Five Decades* (1939) is renewed.
- **Rufus M. Jones (+3):** *A Preface to Christian Faith* (1932), *Some
  Problems of Life* (1937), *A Small-Town Boy* (1941).
- **Speer (+3):** *George Bowen of Bombay* (1938, printed "not copyrighted"),
  *A Foreign Missionary Appraisal* (1937), *One Century Past* (1937).
- **McAfee (+5; no renewals at all):** *The Uncut Nerve of Missions* (1932),
  *The Foreign Missionary Enterprise and Its Sincere Critics* (1935), *The
  Major Christian Enterprise* (1933), and two typed conference papers (free
  either way: no notice, or unpublished and he died in 1944).
- **Stidger (+3):** *The Human Side of Greatness* (1940), *Edwin Markham*
  (1933), *The Seeing Eye* (1934, no imprint).
- **Gaebelein (+3):** *The Conflict of the Ages* (1933), *The Hope of the
  Ages* (1938), *Hopeless, Yet There Is Hope* (1935).
- **Weatherford (+2):** *Race Relations* (with Charles S. Johnson, Heath,
  1934), *American Churches and the Negro* (1957).
- **One each:** Chappell *The Seven Words* (1952); McConnell *Aids to
  Christian Belief* (1932); Riley *Hitlerism* (1941); Jefferson *Like a
  Trumpet* (1934); Coe *Educating for Citizenship* (1932); H. O. Taylor *A
  Layman's View of History* (1935); Beard (ed.) *America Faces the Future*
  (1932); Lane Cooper *Aristotle, Galileo, and the Tower of Pisa* (1935); H.
  B. Alexander *God and Man's Destiny* (1936); Lowell *What a University
  President Has Learned* (1938); Hayes *Wartime Mission in Spain* (1945); Buck
  *Comparative Grammar of Greek and Latin* (1933); D. M. Robinson *Baalbek,
  Palmyra* (1946); A. K. Rogers *Ethics and Moral Tolerance* (1934); Isaac
  Goldberg *Major Noah* (1936) and *The Wonder of Words* (1938); Paine *Life
  and Lillian Gish* (1932); Dorothy Canfield Fisher *A Fair World for All*
  (1952); Allen French *Historic Concord* (1942).
- **Left out:** Dewey's *Problems of Men* (1946): no renewal of the book, but
  it reprints essays whose periodical printings were renewed (`_excluded` on
  john-dewey says which). Renewed and so not taken, from the same pass: most of
  Fosdick, Brooks, Beard's 1932-37 books, Dewey's 1932-39 books, Rufus
  Jones's later books, Gaebelein 1939-45, Chappell's sermon series, Lane
  Cooper's 1932-52 books, Stidger's story books, Hayes's textbooks.

## Batch 15 (2026-12-24): the rest of the batch 14 list

The other ~100 no-renewal hits were read. Most were not new: duplicate scans of
batch 14 books, later reprints of books already free by date (Taylor's
Mediaeval Mind, Ryder's Panchatantra, Graves, Zane Grey, Burgess), works by
other people who share a name (wind-tunnel tests, soil studies, yearbooks),
translations of foreign works, Loebs (Babbitt's Moralia, Miller's
Cyropaedia: Lanes B/C) and Winston Churchill the British statesman, wrongly
matched to the American novelist's shelf. Seven are new and shelved:

- Fosdick, *Dare We Break the Vicious Circle* (Riverside Church sermon, 1939, no notice).
- Rufus M. Jones, *Addresses about South China* (talks 1942-47, printed 1955, no notice).
- Speer, *John J. Eagan: A Memoir* (privately printed, Birmingham, 1939).
- Lane Cooper, *Methods and Aims in the Study of Literature* (Cornell, 1940 reissue).
- Smyth, *Greek Grammar*, revised by Gordon M. Messing (Harvard, 1956): no
  renewal by Harvard, Messing or under the title through 1991.
- nonrenewal-singles: J. Waskom Pickett, *Christian Mass Movements in India*
  (Abingdon, 1933; Mott's foreword), and Lewisohn, *What Is This Jewish
  Heritage?* (Hillel, 1954).

## Batch 16 (2026-12-25): the Loeb Moralia

Lane B is closed, so the coordinator passed the Moralia here. All 17 archive.org
volumes were read (their metadata dates every volume 1957; that date is wrong).
NYPL's data holds one Moralia renewal: vol. IX (Minar, Sandbach, Helmbold,
1961, RE440151). Shelved on plutarch, `plutarch-loeb-moralia-v*`: vols III
(Babbitt, 1931), IV and V (Babbitt, 1936), VI (Helmbold, 1939), VII (De Lacy
and Einarson, 1959), X (H. N. Fowler, 1936) and XII (Cherniss and Helmbold,
1957). London and the US issued Loebs together (Putnam, New York, then Harvard
from 1934), and every translator of these seven was American, so URAA could
not restore any of them even if London printed first. Not taken: IX
(renewed), VIII, XI, XIII-XV and the 2004 index (1965 and later: renewal was
automatic). Vols I-II (1927-28) are free by date and are shelved as full scans
too (first printings, London/Putnam, Greek kept), so the set runs from vol. I;
the coordinator's call, easy to undo. Perseus's 14 Babbitt texts on the shelf
are the same translation from those two volumes, English only; both kept.

## Batch 17 (2026-12-25): US religious publishers on archive.org

Source: archive.org's open items of 1931-63 whose publisher field names a US
religious house (Abingdon, Cokesbury, Revell, Eerdmans, Zondervan, Moody
Press, Westminster Press, Judson, Broadman, Fortress, Muhlenberg, Augsburg,
Van Kampen, Wilde, Loizeaux, Bethany Press, Baker Book House): 1,796 hits,
660 books once nurseries, colleges and periodicals were dropped. Each was run
through renewal_check (author plus title, title under any name), then against
its author's whole 1931-63 renewal list by title words. Left out before any
reading: translations of foreign works (Brunner, Nygren, Thielicke, Niesel,
Noth, Weiser, Kohler, Mowinckel, Althaus and others), British authors whose
books came out first in London (Rowley, Weatherhead, Sangster, Snaith,
Barclay, Neill and others), the Library of Christian Classics and the
Interpreter's Bible (many hands, some British; for Adam), and nineteenth-
century reprints (Maclaren, Trench, Hodge, Schaff, Alford: free by date
already).

297 were downloaded and their front matter read by script: copyright line,
"translated", "first published in Great Britain", "printed in the United
States", and the author's name in the text. 269 pass. They are NOT
shelved: Adam (2026-12-25) wants the library to hold digital transcriptions,
not scans that must be OCR'd and reprocessed, and every one of these is an
archive.org scan. They are listed as candidates, with imprint and renewal
evidence, in `docs/nonrenewal-candidates/batch17-religious-presses.tsv`, to
wait on the plan in "Plan a light, text-only library". 28 are left out (skipped list in the batch 17 notes): 11 marked as
translations, 10 whose OCR never shows the author's name, one renewed
(Jackson's *Understanding Grief*, 1957), two anthologies that reprint renewed
poems, one British first edition, two duplicates of books already shelved.

Not taken, for Adam: archive.org also holds open runs of *Moody Monthly*
(1931-53, 373 issues) and the *Westminster Theological Journal* (1938-63).
Magazines were seldom renewed, but each article can be, so they are a
separate question.

## Batch 18 (2026-12-25): Faded Page, proofread digital text

Source: Faded Page (fadedpage.com), the Distributed Proofreaders Canada
library: proofread digital text, not scans, so it fits Adam's 2026-12-25
ruling. Its catalogue search answers in JSON (POST `csearc2.php` with
`pubdate=<year>&pcountry=US`, run once per year to stay under its 500-row
page): 2,265 books recorded as first published 1931-63 with a US imprint.
Faded Page posts what is public domain in Canada and says so in every file;
it claims nothing for the US. Its files ask that a Faded Page administrator be
contacted before the text is changed (other than for display) or used
commercially. That is a request, not a licence on public-domain words; it is
noted in each touched shelf's `_about`.

Every one of the 2,265 is in `docs/nonrenewal-candidates/batch18-fadedpage.tsv`
with its verdict. How they were sorted:

- 977 have a renewal under the author's surname carrying every word of the
  title: treated as renewed and not read one by one (a common surname with a
  short title can match a different book, so this column errs toward leaving
  books out).
- 628 tagged short story or science fiction, and 127 more whose publisher is a
  magazine (Doc Savage, Weird Tales, Argosy, Blue Book...): pulp and magazine
  fiction, Lane D's count as before. Renewals filed under a magazine's name are
  not fully in NYPL's data.
- 241 by authors who are not US nationals, or whose nationality was not
  established (Faded Page records a US imprint for some London-first books:
  Henry Wade, Sackville-West). URAA may have restored them; they need the
  place of first publication. 28 more where Faded Page transcribed a London or
  Toronto edition.
- Pen names: Faded Page lists the real name, and many renewals are filed under
  the pen name. Its author table (`author_rmi.php`, `realToPseudo`) was read,
  and every book searched under each pen name too. This caught Fitzhugh's
  Hal Keen books (renewed as Hugh Lloyd), B. M. Bower's Dark Horse, and
  LeMay's Searchers (filed as "LeMay").
- Titles were also searched with Faded Page's subtitle and "[AKA ...]" titles
  split off, which caught The Rains Came (R348110), Timber Line, The Gnomobile,
  Mister Smith (RE38420) and 90 more.
- Set aside on purpose: plays (drama renewals are not in the data: Maxwell
  Anderson, Sherwood, Kaufman and Hart); story collections (their pieces were
  renewed one by one: Thurber, Benét's Selected Works, Sinclair Lewis); Faust,
  Burroughs and the Doc Savage writers (serial renewals under other titles);
  The Joy of Cooking 1946 (a revision of renewed editions); Nancy Drew 38,
  The Mystery of the Fire Dragon (1961): every Keene book before and after it
  is renewed and no 1961 Keene renewal is in the data, so that looks like a
  gap in the data, not a lapse.
- 14 are already shelved from Project Gutenberg, and Nazi Conspiracy and
  Aggression is on Gutenberg too (a US government work, PG 55368 and on): take
  those from Gutenberg, not twice.

66 are SHELVED, as a new fetch kind, `fadedpage` (pipeline/fetch_shelf.py:
the book's UTF-8 text file; the rights gate refuses a Faded Page item unless
the shelf gives US evidence for it, and the identity check reads the text after
Faded Page's header). 45 on `nonrenewal-singles`, and 21 on the authors' own
shelves: Kjelgaard 10, Fitzhugh 2, R. W. Chambers 2, Stewart Edward White 2,
and one each for Kyne, Leo Edwards, Atherton, George Gibbs and Irvin Cobb. Each
author's whole renewal list for the years round the book was read by title
word. Kjelgaard's estate renewed many of his books (Big Red, Outlaw Red,
Desert Dog, Stormy) and not these ten. Bent's Life Histories (Smithsonian) and
three volumes of Trials of War Criminals before the Nuernberg Military
Tribunals are US government works (`_rights_checked`). Frank Kane's Dead
Weight was first published in 1951 (the file says so; Faded Page's catalogue
gives the 1958 Dell printing it transcribed), and the renewal search was rerun
for 1951. `pipeline/convert_shelf_gutenberg.py` builds the `fadedpage` rows the
same way it builds Gutenberg's, with Faded Page's header, transcriber's notes
and end line cut (Kjelgaard's ten built: 11,482 units, every book with headings).

## Batch 19 (2026-12-25): Faded Page books by authors who are not US nationals

The 241 batch 18 left out because the author was not plainly a US national.
URAA restores only works first published outside the US (and not published
here within 30 days), so the question for each was where it came out first.
Each text's own front matter was read (copyright line, "First published in",
"First American edition", "Printed in Great Britain", "Translated from").
21 settled and are SHELVED on `nonrenewal-singles`, each with its reason in
`_nonrenewal`:

- US nationals the first pass mis-sorted: Alice Brown, Charles Yale Harrison
  (born in Philadelphia), Ann Head.
- Written and published first in the US by authors living here: Arthur
  Stringer (4, Bobbs-Merrill), Pierre van Paassen (2, Dial), Martha Ostenso,
  René Kraus, Jan Valtin's Out of the Night, Alexander Heidel (Concordia),
  Sally Bullock Cave (2, Christopher), Leroi Placet (Crown), They Still Draw
  Pictures (Spanish Child Welfare Association, New York), a Borden booklet.
- Trevelyan's English Social History, whose own page says "First published in
  the U.S.A. and Canada" (1942) and "in Great Britain 1944".
- Laut's Conquest of Our Western Empire carries a 1927 copyright: free by date.

Renewed, and out: Laut's Cadillac (R227398), Harrison's Nobody's Fool
(R638755), Beverly Gray's Vacation (R660579), Nancy Drew's Ski Jump (RE74208).
Left out as unsettled: everyone else, chiefly British authors with a US
edition that may have followed London (Oppenheim, Deeping, Wallace, Shute,
Cheyney, Buchan, Huxley, M. R. James...), Canadians whose first edition is not
shown (Footner, Leacock, de la Roche), "First U.S. edition" books (Dunsany's
Guerrilla), translations (Mann, Zweig, Vercel), Chandler's Long Goodbye
(London, 1953, before Boston), and Stringer's one-act plays.

## Resume point

Next, in order:
0. Gutenberg is done (batches 6-11). Pulp magazine stories and the science
   fiction set aside (about 1,300 plus 24 from batch 11) are Lane D's call:
   send the count, do not shelve.
1. Scans for the `_pending` items still open (batch 12: Robertson WP IV,
   Swenson's Fragments 1936 and Edifying Discourses I): HathiTrust full view
   or a DLI copy; archive.org has only lending copies.
2. Batch 3 read every `_excluded`/`_pending`/`_held` note naming a year
   1931-1963 (dumped by a one-off script); what remains is reprint questions
   ("later printing"), not new works. Batch 4 began the next source,
   Gutenberg's books by shelved authors: Manning done. Next in that list,
   read each hit's "Original publication" line (PG's header) and keep only
   1931-1963 US imprints. Recreate the list with the script described under
   Batch 4 (catalog x shelf `_surname`, author died >= 1955); then widen to
   authors with no shelf yet (PG's 1931-63 US books are cleared the same way).
3. Ironside and Pink: done in batch 13 for every open scan. Pink's other
   CCEL texts (law, godhood, just, tithing) and Comfort want a dated US imprint.
4. Loeb volumes of 1931-1963 published in Cambridge, Mass. at the same time as
   London (a simultaneous US publication is not restorable): Lanes B and C
   own those shelves; send them the list, do not shelve directly.
5. Bloom-list candidates go to Lane B's staging area only (Adam, 10/27).
6. HOLD (Adam 2026-12-25): add only books with a real digital transcription
   (Gutenberg, CCEL, Standard Ebooks, Perseus and the like); scans go on a
   candidate list until the text-only plan is settled. Batch 14-15's IA pass over shelved authors is done. Next: US religious and
   classical-education authors not yet shelved (rebuild candidate lists with an IA advancedsearch
   per shelf name form, `date:[1931-01-01 TO 1963-12-31]`,
   `-access-restricted-item:true`, then renewal_check plus a hand read of the
   author's whole renewal list). British authors (URAA), translations of
   foreign works, Loebs (Lanes B/C) and science fiction (Lane D's count) are
   skipped.
7. Faded Page (batch 18) is swept for 1931-63 US imprints. Open there: the
   220 non-US-author books batch 19 could not settle from their own pages
   (a bibliography or WorldCat would settle many: the London and New York
   dates of each), and the 39 hand-read books left out in batch 18 (see the TSV). Faded Page
   books with no US imprint recorded but by US authors were not searched:
   query `csearc2.php` by year without `pcountry` and keep US authors.
