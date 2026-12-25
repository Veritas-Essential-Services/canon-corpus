# Short pieces

The stories, poems, fables, speeches and excerpts that classical and Christian curricula assign, kept as their own section of the corpus.

A short piece is rarely a book of its own. The Ransom of Red Chief lives in O. Henry's *Whirligigs*, and The Necklace lives in a Maupassant volume. So each collection is fetched as an ordinary shelf item (`pipeline/<shelf>_shelf.json`). `SHORT-PIECES.tsv` then says where each piece sits inside its collection. `pipeline/extract_short_pieces.py` cuts every piece out into `data/shorts/<piece>.json`, which is gitignored and rebuildable like `data/books/`.

## Columns

| Column | Meaning |
|---|---|
| `piece` | the piece's id, unique (used as the file name in `data/shorts/`) |
| `title`, `author`, `date`, `kind` | the piece itself. `kind` is one of short_story, poem, fable, fairy_tale, speech, essay, letter, document, sermon, hymn, excerpt |
| `lists` | the curricula that assign it, `;`-separated |
| `shelf`, `source` | the shelf and the item slug that hold it |
| `locator` | `heading:<words>`, which takes the units under the one heading of a converted book whose id contains those words; or `lines:<start>\|<end>[\|<n>]`, which takes the raw text from the first line matching regex `<start>` (the `<n>`th, when a contents page repeats the heading) up to the next line matching `<end>` |
| `status` | `ok` (cut), `held` (held as a whole work, or the same text as another row), `lane` (belongs to a relay lane), `notpd` (published after 1930), `nosource` (no PD source found yet), `todo` (PD or undated, not yet found in a shelved collection) |
| `note` | translator, edition, or why a piece is not cut |

Prefer `lines:` when a piece has numbered parts, because the converter turns each part into its own heading. A cut from an Internet Archive scan is unproofread OCR and says so in its `honesty` field.

    python3 pipeline/extract_short_pieces.py --check   # every ok row resolves exactly once
    python3 pipeline/extract_short_pieces.py           # writes data/shorts/
    python3 tests/short_pieces_test.py

## What is in it (2026-10-17)

1,568 rows from nine curricula: Classical Conversations, the Veritas Omnibus volumes, Wes Callihan, Andrew Kern, Andrew Pudewa, Heidi White, Angelina Stanford, Ambleside Online, Memoria Press, and the pieces inside the McGuffey, Elson and Baldwin readers those curricula use. The raw list rows, each with the URL it was read from, are in `docs/reading-lists/sources/` (`omnibus.tsv`, `callihan-kern.tsv`, `pudewa-white-stanford.tsv`, `readers.tsv`).

| Status | Rows |
|---|---|
| `ok`, cut and checked | 722 |
| `held` as a whole work | 137 |
| `todo` | 669 (135 of them hymns, which need a PD hymnal shelf) |
| `notpd` | 40 |

By kind, the cut pieces are 361 poems, 164 short stories, 77 essays, 53 excerpts, 43 speeches, 7 fables, 7 fairy tales, 6 plays, 2 sermons, a letter and a hymn.

How the locators were made: a scratch script looked for each title as a standalone heading (capitals, a numbered lesson heading, or a centred title) in every fetched collection, required the author's name near the heading or in the collection, skipped contents pages, took the cut up to the next heading of the same style, and threw out cuts too small or too large for their kind. Every `ok` row was then cut with `--check`, the outliers were read by hand, and six bad cuts were turned back to `held` or `todo` (each says why in `note`). The script is not committed: the TSV is the record, and every locator in it is plain text a person can read and fix.

Caveats:

- **A reader's cut is the reader's lesson.** McGuffey and Elson print a biographical note before the piece and vocabulary or study questions after it; those rows say so in `note`.
- **Readers sometimes abridge.** Elson and McGuffey print excerpts of long poems (The Vision of Sir Launfal, Snow-Bound) under the full title.
- **Most Internet Archive cuts are OCR** (the Elson grammar-school readers and Baldwin's Thirty More Famous Stories and Old Stories of the East) and keep their page numbers and running heads.
- **`held` from title matching is a pointer, not a proof.** It names the shelf whose title matched; open it before relying on it.
- **Undated rows** come from lists that gave no date. They are only `ok` where the collection that holds them is itself public domain.

## Batch 2: poems (2026-12-24)

125 more poems cut, from a new shelf of 39 Gutenberg books (`pipeline/short-pieces-poems_shelf.json`: the poets' own collections and school anthologies such as *Poems Teachers Ask For*, *The Posy Ring*, *Golden Numbers* and *The Book of Humorous Verse*) and from Gutenberg books other shelves already hold. A row whose source is on another shelf names that shelf; nothing was fetched twice.

How they were found: every todo poem's title was looked up as a standalone line in about 850 Gutenberg poetry books (the listed author's books plus English poetry collections), with the author's name required in the book or beside the poem except in a short list of anthologies, where each hit was read. The cut runs to the next heading of the same style. Every cut was read at its first and last lines, and wrong ones were fixed by hand or dropped. The Sing-Song rhymes have no titles in the 1893 book, so they are cut from their first line to the next rhyme's first line.

Left as todo, with the reason: poems still in copyright or of doubtful date (Desiderata, The Touch of the Master's Hand, Anyway, Galahad and the Grail), titles too common to pin to one poem (Coleridge's "Epigram", "The Optimist"), several where the only hit was a different poem of the same title (Wordsworth's March was found under its real title, "Written in March"; the Dekker cradle song, Cowper's "The Nightingale" and Sara Coleridge's "Trees" were not), and poems in no Gutenberg book searched.

Batch 3 (hymns, same day) is below; the counts after both are in its table.

## Batch 3: hymns (2026-12-24)

77 hymns cut from a new shelf of seven public-domain hymnals (`pipeline/short-pieces-hymns_shelf.json`): *The Otterbein Hymnal* (1892), the Missouri Synod's *Evangelical Lutheran Hymn-Book* (1912; this printing 1927), Campbell's *Christian Hymn Book*, Samuel Longfellow's *Book of Hymns*, the Universalist *Hymns for Christian Devotion*, *The St. Gregory Hymnal* (1920), all from Gutenberg, and Sankey's *Gospel Hymns Nos. 1 to 6* (1895 words edition) from an Internet Archive scan. Each hymn is found by its first line (the curricula list hymns by their common titles, so the first lines were supplied by hand) and cut from its hymn number to the next. The cut keeps the hymnal's tune name, metre and author line. The Sankey cuts are unproofread OCR.

How Great Thou Art (Hine, 1949) and Day by Day (Skoog's English, 1931) are now `notpd`. The 56 hymns left todo are mostly gospel songs from 1895 to 1923 and English hymns (The King of Love, Immortal, Invisible, For All the Saints) that no clean words-only hymnal searched holds. The music editions on the Internet Archive (the 1905 Methodist Hymnal, Hymns Ancient and Modern, the English Hymnal, Tabernacle Hymns) were tried and dropped, because their OCR mixes the words with the music.

Batch 4 (the other kinds, same day) is below; the counts after it are in its table.

## Batch 4: stories, fairy tales, fables and speeches (2026-12-24)

46 more pieces cut by the same title search, run over about 670 more Gutenberg books (each listed author's story, essay and speech collections, plus Lang's fairy books, Baldwin's story books and other school anthologies). Most come from books other shelves already hold: Lang's Blue Fairy Book, Baldwin's Fifty Famous Stories, Joyce's Dubliners, Twain's speeches, Chesterton, Tennyson's Idylls. Eight new books are on `pipeline/short-pieces-prose_shelf.json` (Perrault's Tales of Passed Times, Stickney's two Andersen volumes, Gilbert's Bab Ballads, Jewett's Best Stories, Van Dyke's The Mansion, Poe selections, an Aesop). Three pieces that are whole Gutenberg books (Bartleby, The Gift of the Magi, The Mansion) are cut to the end of the text.

A second pass by hand added 16 more: the Gettysburg Address, Douglass's "What to the Slave Is the Fourth of July?" (the extract he printed in My Bondage and My Freedom), Luther's Ninety-five Theses, Open Letter to the Christian Nobility and Babylonian Captivity (the 1915 Philadelphia Works), Emerson's Self-Reliance, The Legend of Sleepy Hollow, The Jumping Frog (English text only), Forster's The Machine Stops, Perrault's Cinderella, Moodie's Burning the Fallow, four Aesop fables and two stories from Abbott's The Child at Home. Four more books went on the prose shelf for them.

A third pass searched the school readers the reading lists drew from (McGuffey's Third, Fifth and Sixth, Elson's Book Four) and the Grimm and Perrault books already held: 29 more cut, among them fifteen McGuffey lessons, Hansel and Gretel, Rumpelstiltskin, Snow-white, The Elves and the Shoemaker, Perrault's Sleeping Beauty and Little Red Riding-Hood, and Baldwin's Damon and Pythias and Sword of Damocles. Two Cinderella rows are `held` as the same text as the-glass-slipper. Twenty rows are now `notpd`: the Omnibus volumes' modern essays, Flannery O'Connor, and Benét's The Devil and Daniel Webster (1936, renewal not checked).

## Batch 5: documents, speeches and renewals (2026-12-25)

17 more cut: the Emancipation Proclamation, the House Divided speech, the Atlanta Exposition Address, Taney's opinion in Dred Scott, Kennedy's inaugural, Federalist 30 and 47, the Code of Hammurabi (Johns), Luther's Freedom of a Christian, Tatler 249 (Addison's Adventures of a Shilling), Idler 22 (Johnson's vultures), and six stories from books already shelved (The Cop and the Anthem, A Retrieved Reformation, To Build a Fire, Désirée's Baby, The Celestial Railroad, Dickens's The Schoolboy's Story).

The rows marked `notpd` for being after 1930 were checked against the copyright renewal records (`pipeline/renewal_check.py`). Every US story, play and essay of 1931 to 1963 on the list was renewed, and each row's note now gives its renewal number. Benét's Devil and Daniel Webster is one of them (R330268, 1964). Five rows went back to `todo`. Four are works of the US government, which are public domain whatever their date: Kennedy's inaugural (now cut), the Pearl Harbor address, the Marshall Plan speech and Brown v. Board. The fifth is Beatrice Curtis Brown's Jonathan Bing, which the 1956 renewal shows was first printed in Child Life in May 1929. Skoog's 1931 Day by Day has no renewal on record and is back to `todo` until a text turns up. The tools that made these cuts are in `tools/short-pieces/`.

Most of the remaining todo rows are speeches, documents and excerpts (Lincoln, Douglass, the Treaty of Versailles, Kant), which sit inside larger books under headings the title search cannot match, so they need locating by hand.

| Status | Rows |
|---|---|
| `ok` | 1032 |
| `held` | 141 |
| `todo` | 339 |
| `notpd` | 56 |

## Batch 6: held works and poems (2026-12-25)

30 rows are now `held`, because a shelf already carries the whole work they name or come from: the Divine Comedy (Longfellow), the Faerie Queene (Smith) for Book I and the Mutabilitie Cantos, Wilde's two comedies, Oedipus and the Theban plays (Storr, Jebb), Livy's early books and the Hannibal books (Bohn), Calvin's Institutes (Beveridge), the Father Brown books, two passages from the Confessions, Donne's Meditation XVII, Scott's Tales of a Grandfather, Chesterton's Defence of Penny Dreadfuls, a chapter of The Brothers Karamazov, the seven Canterbury Tales rows (Purves's edition, already on the adler shelf), and In Memoriam with its section XXVIII.

15 poems were cut: Donne's Holy Sonnets X and XIV (Grierson), Byron's Eve before Waterloo and Apostrophe to the Ocean (Childe Harold), The Owl and the Pussy-Cat, two Dickinson poems, Lowell's First Snow-Fall, Scott's Lullaby of an Infant Chief, Coleridge's Hymn before Sun-rise (the list's "Ode to Mt. Blanc") and the "He prayeth well" stanzas, Emerson's The Titmouse (the list's "Chickadee"), Rands's Cat of Cats, and Belloc's Matilda and Rebecca from Cautionary Tales (PG 27424, added to `short-pieces-poems`). Every text is a Gutenberg transcription.

| Status | Rows |
|---|---|
A second pass held 33 more rows in shelved works: Paradise Lost Book I, the Mowgli stories, Pygmalion, Molière's Don Juan, the Rule of St Benedict, the Spiritual Exercises, Ursinus's Commentary, Lincoln's and Burke's speeches, Foxe on Cranmer, the Chalcedonian Creed and Trent's decree on justification (Schaff's Creeds, vol. II), Franklin's arrival in Philadelphia, the opening of A Tale of Two Cities, the First Catilinarian, Gentz, Nolan's speech, Bucephalus (Plutarch), the Trojan Horse (Aeneid II), Aladdin (Lang), the capture of Quebec (Parkman), Reid's Inquiry, and eleven Bible passages (KJV, with the chapter in each note). Some of these held books are archive.org scans, and their notes say so. Two Baldwin stories were cut from Fifty Famous Stories Retold. The seven stories from his Thirty More Famous Stories (1905) stay `todo`, because the only copy is a scan.

Three documents were cut: Washington's Farewell Address and Monroe's Seventh Annual Message (the Monroe Doctrine) from Richardson's Messages and Papers of the Presidents (PG 11314 and 10919, added to `short-pieces-prose`), and the Preamble from the Constitution already on the american-founding shelf.

| `ok` | 1052 |
| `held` | 205 |
| `todo` | 255 |

## Batch 7: documents and McGuffey's Fourth Reader (2026-12-25)

21 more cut. Documents: Wilson's War Message and Fourteen Points (Harper's edition of his addresses, PG 17427), the Seneca Falls Declaration with its resolutions (History of Woman Suffrage, vol. 1), the Hippocratic Oath (Harvard Classics vol. 38), Melanchthon's Apology (Bente and Dau), the Articles of Confederation (Richardson, vol. 1), and Roosevelt's The Strenuous Life. McGuffey: eleven lessons from the Fourth Reader, whose headings ("XXX. THE OLD EAGLE TREE. (86)") the title search had missed, and Lucy Forester (Fifth), the Puritan Fathers, Rienzi's Address and "With Brains, Sir" (Sixth). Five Gutenberg books were added to `short-pieces-prose`.

| Status | Rows |
|---|---|
| `ok` | 1073 |
| `held` | 205 |
| `todo` | 234 |
| `notpd` | 56 |

## Batches 8 and 9: poems and hymns found by first line (2026-12-25)

20 more cut and 1 held. The remaining titles were searched by their first lines across every cached Gutenberg text, which found pieces printed under another heading: Stevenson's Requiem for "The Hunter Home from the Hill", Rossetti's "A Birthday Gift" for "My Gift", Dekker's "Golden Slumbers" for "A Cradle Song", van Dyke's Hymn of Joy for "Joyful, Joyful", and Alexander's All Things Bright and Beautiful for "Maker of Heaven and Earth". Also Sandburg's Fog, Hodgson's Time, You Old Gipsy Man, Carryl's Miss Muffet, Riley's Prayer Perfect, Wells's Overworked Elocutionist and Mansfield's The Garden Party. Carroll's How Doth the Little Crocodile is held in the Alice shelf. Seven Gutenberg books were added to `short-pieces-poems` and `short-pieces-hymns`.

| Status | Rows |
|---|---|
| `ok` | 1093 |
| `held` | 206 |
| `todo` | 213 |
| `notpd` | 56 |

## Batches 10 to 12: speeches, stories, and pieces already on the shelves (2026-12-25)

14 more cut and 10 held. Cut: Madison's speech for the Constitution (Virginia convention, 1788) and Calhoun's speech on the slavery question (1850), both from Johnston's American Eloquence; Glaspell's A Jury of Her Peers (Best Short Stories of 1917); Amendments I to XV (Richardson); Newton's Opticks, Queries 28 to 31 in one cut; Elizabeth's Tilbury speech; Putnam's Little Gingerbread Man; Baldwin's Cincinnatus; McGuffey's The Money Amy Didn't Earn; Yeats, Willis and Rands; There Is a Happy Land and Ken's Evening Hymn. Held: King Midas, Bellerophon and the Minotaur in Hawthorne, Daedalus in Guerber, the possum's tail in Mooney, two Aesop fables, the sword in the stone in Pyle, the Cyclops in Colum, and Valiant-for-Truth's song in The Pilgrim's Progress.

| Status | Rows |
|---|---|
| `ok` | 1107 |
| `held` | 216 |
| `todo` | 189 |
| `notpd` | 56 |

## Batches 13 and 14: Ryden's hymn stories, documents on the shelves, two EEBO-TCP texts (2026-12-25)

Three hymns were cut from Ryden's *The Story of Our Hymns* (1930), which prints them whole: Break Thou the Bread of Life, O Love That Wilt Not Let Me Go, and Ah, Holy Jesus in Bridges's translation. Nine rows were marked held. Three of them point at archive.org scans already on the shelves, because no digital transcription was found, and their notes say so: the Northwest Ordinance and the Missouri Compromise in MacDonald's *Select Documents*, and Patrick's *Confession* in Hamilton's translation. Newton's General Scholium and Laws of Motion are held in the Motte scan; Gutenberg has Motte's text only as HTML (PG 76404), a candidate for the text-only plan. A new shelf, `pipeline/short-pieces-tcp_shelf.json`, holds three EEBO-TCP transcriptions: Hooker's *Lawes of Ecclesiasticall Politie* (1604), the 1572 *Admonition to the Parliament* (the whole piece) and Marshall's 1535 English *Defence of Peace* (Marsilius). MacDonald's Baby-Sermon is Diamond's song in *At the Back of the North Wind*.

| Status | Rows |
|---|---|
| `ok` | 1110 |
| `held` | 225 |
| `todo` | 177 |
| `notpd` | 56 |
