#!/usr/bin/env python3
# prov: 2026-07-22 claude-fable-5 drafted (from git trailer; backfilled 2026-09-30)
# prov: 2026-09-06 claude-opus-5 edited (from git trailer; backfilled 2026-09-30)
# prov: 2026-09-07 claude-opus-5 edited (from git trailer; backfilled 2026-09-30)
# prov: 2026-10-19 claude-opus-5-5 edited
# prov: 2026-10-20 claude-opus-5-5 edited (Aphthonius + Rainolde manifest entries)
# prov: 2026-11-03 claude-opus-5-5 edited (Easton's, Nave's, Hurlbut's atlas; LEXICON_SHA256 pins)
# fable_review: pending
"""fetch_sources.py — manifest-driven fetcher for the structured shelves.

Three libraries (canon-corpus owns ALL fetching since the 2026-07-22
extraction from patrimonium — patrimonium's mine_names.py keeps its own
copy of the miner corpus, but the structure layer fetches here):

  PERSEUS   — TEI XML with canonical citations born-in (CTS URNs).
              Source: PerseusDL/canonical-greekLit + canonical-latinLit on GitHub.
  CCEL      — ThML XML with scripture references pre-tagged (scripRef).
              Source: ccel.org; URL pattern /ccel/<initial>/<author>/<work>.xml
  GUTENBERG — plain .txt by ebook id (KJV, Shakespeare, the verse/prose shelf).

These manifests ARE the collection: commit history is the acquisitions
ledger. Downloads land in data/corpus/ (gitignored, refetchable).
Resumable: existing files are skipped.

Run:  python3 pipeline/fetch_sources.py            # fetch everything missing
      python3 pipeline/fetch_sources.py --list     # show the manifests
"""
import json, os, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.join(HERE, "..", "data", "corpus")

# Perseus, PINNED (2026-12-26). It was read from `master` until Perseus renamed
# its files that autumn (eng1 -> eng2, old file deleted): 13 Cicero and Tacitus
# books went 404 at every rebuild, and 22 more quietly changed wording or ids
# under a manifest that recorded the old checksums. Each commit below was found
# by hashing Perseus's history against data/books/manifest.json: with these
# pins all 317 PERSEUS files have the sha256 the manifest records. To take
# Perseus's later corrections, move a pin on purpose, rebuild, and commit the
# manifest with it (their newer Cicero speeches rename the "?" units
# "argument").
RAW = "https://raw.githubusercontent.com/PerseusDL/{repo}/{commit}/data/{path}"
PERSEUS_COMMIT = {
    "canonical-latinLit": "44afba4279ac081baaedd9fb844a8938eeb5e7e7",   # 2026-09-15
    "canonical-greekLit": "f92719c50a8d068641c28e19fdd06118a2f2fd7e",   # 2026-09-02
}
# Three books were acquired earlier than the rest, from an older version.
PERSEUS_COMMIT_BOOK = {
    "aeneid-williams": "157baa1b6f44e80c3be1f13de6c10aaf16a554db",   # 2021-06-04
    "iliad-butler": "691f3c6d86905348896cd8264b548e3fe426898a",      # 2026-05-05
    "odyssey-eng4": "691f3c6d86905348896cd8264b548e3fe426898a",      # 2026-05-05
}

def perseus_url(slug):
    """The pinned address of one PERSEUS book's TEI file."""
    repo, path, _note = PERSEUS[slug]
    return RAW.format(repo=repo, commit=PERSEUS_COMMIT_BOOK.get(slug) or PERSEUS_COMMIT[repo], path=path)

# First1KGreek (Open Greek and Latin, Leipzig/Tufts/Harvard): the GREEK
# text of the church fathers, each the TEI of a printed critical edition.
# Rights, read per file 2026-10-02: every file's licence line is CC BY-SA 4.0
# (the markup); the edition itself must be published before 1931 (US public
# domain). The ancient text has no author's right, and an editor's right in
# a critical edition, where a country grants one at all (Germany: 25 years
# from publication, s.70 UrhG), is long expired. Taken only where the
# sourceDesc date is before 1931.
# Pinned to the commit every file's sha256 was measured at (the Apostolic
# Fathers' build pins the same one), so a later push upstream cannot change
# what a fetch returns.
F1K_COMMIT = "03776b39f4047c5cff06f5296fae4b2bae4b08fb"
F1K_RAW = ("https://raw.githubusercontent.com/OpenGreekAndLatin/First1KGreek/"
           + F1K_COMMIT + "/data/{path}")

# slug -> (path, note)
FIRST1K = {
    # Wave 1, 2026-10-02: Clement, Justin, the apologists, Origen,
    # Hippolytus, Methodius. NOT taken, and why:
    #   - the Apostolic Fathers and Diognetus (another thread's work);
    #   - Irenaeus, Adv. haer. (Harvey 1857): the file numbers its chapters
    #     in one series off by one from Harvey's printed Κεφ., runs Book II
    #     fragments on as chapters 38-46, and keeps marginal source
    #     references (Massuet, Theodoret) inside the Greek -- no citation it
    #     yields could be trusted;
    #   - Origen, Homilies on Luke (Rauer 1930): mostly Jerome's LATIN
    #     version (32k of 52k words), not a Greek text;
    #   - Origen, Comm. in Matt. books 10-17 (Klostermann 1935-37): after 1930;
    #   - Origen, Comm. in Jo. books 19/20/28/32 as tlg079: the same Preuschen
    #     text the whole commentary (tlg005) already carries;
    #   - Methodius, De libero arbitrio (Bonwetsch 1917): a third of it is
    #     Bonwetsch's German rendering of the Slavonic, interleaved.
    "clement-protrepticus-grc": ("tlg0555/tlg001/tlg0555.tlg001.1st1K-grc1.xml",
        "Clement of Alexandria, Protrepticus -- Greek, ed. Otto Stählin (GCS, Leipzig: Hinrichs, 1905)"),
    "clement-paedagogus-grc": ("tlg0555/tlg002/tlg0555.tlg002.1st1K-grc1.xml",
        "Clement of Alexandria, Paedagogus -- Greek, ed. Stählin (Hinrichs, 1905)"),
    "clement-eclogae-propheticae-grc": ("tlg0555/tlg005/tlg0555.tlg005.1st1K-grc1.xml",
        "Clement of Alexandria, Eclogae propheticae -- Greek, ed. Stählin (Hinrichs, 1909)"),
    "clement-quis-dives-grc": ("tlg0555/tlg006/tlg0555.tlg006.1st1K-grc1.xml",
        "Clement of Alexandria, Quis dives salvetur -- Greek, ed. Stählin (Hinrichs, 1909)"),
    "clement-excerpta-theodoto-grc": ("tlg0555/tlg007/tlg0555.tlg007.1st1K-grc1.xml",
        "Clement of Alexandria, Excerpta ex Theodoto -- Greek, ed. Stählin (Hinrichs, 1909)"),
    "justin-apology-1-grc": ("tlg0645/tlg001/tlg0645.tlg001.1st1K-grc1.xml",
        "Justin Martyr, First Apology -- Greek, ed. Gerhard Rauschen (Bonn: Hanstein, 1911)"),
    "justin-apology-2-grc": ("tlg0645/tlg002/tlg0645.tlg002.perseus-grc2.xml",
        "Justin Martyr, Second Apology -- Greek, ed. Rauschen (Hanstein, 1911)"),
    "justin-dialogue-trypho-grc": ("tlg0645/tlg003/tlg0645.tlg003.perseus-grc2.xml",
        "Justin Martyr, Dialogue with Trypho -- Greek, ed. Georges Archambault (Paris: Picard, 1909); "
        "his French translation is NOT in this file"),
    "tatian-oratio-grc": ("tlg1766/tlg001/tlg1766.tlg001.perseus-grc1.xml",
        "Tatian, Oratio ad Graecos -- Greek, ed. J. C. T. Otto (Jena: Mauke, 1851)"),
    "athenagoras-legatio-grc": ("tlg1205/tlg001/tlg1205.tlg001.perseus-grc1.xml",
        "Athenagoras, Legatio -- Greek, ed. J. C. T. von Otto (Mauke, 1857)"),
    "athenagoras-de-resurrectione-grc": ("tlg1205/tlg002/tlg1205.tlg002.perseus-grc1.xml",
        "Athenagoras, De resurrectione -- Greek, ed. von Otto (Mauke, 1857)"),
    "theophilus-ad-autolycum-grc": ("tlg1725/tlg001/tlg1725.tlg001.perseus-grc1.xml",
        "Theophilus of Antioch, Ad Autolycum -- Greek, ed. W. G. Humphry (Cambridge: Parker, 1852)"),
    "origen-contra-celsum-grc": ("tlg2042/tlg001/tlg2042.tlg001.perseus-grc1.xml",
        "Origen, Contra Celsum -- Greek, ed. Paul Koetschau (GCS, Hinrichs, 1899)"),
    "origen-commentary-john-grc": ("tlg2042/tlg005/tlg2042.tlg005.1st1K-grc1.xml",
        "Origen, Commentary on John -- Greek, ed. Erwin Preuschen (GCS, Hinrichs, 1903)"),
    "origen-exhortatio-martyrium-grc": ("tlg2042/tlg007/tlg2042.tlg007.perseus-grc1.xml",
        "Origen, Exhortation to Martyrdom -- Greek, ed. Koetschau (Hinrichs, 1899)"),
    "origen-de-oratione-grc": ("tlg2042/tlg008/tlg2042.tlg008.perseus-grc1.xml",
        "Origen, On Prayer -- Greek, ed. Koetschau (Hinrichs, 1899)"),
    "origen-homilies-jeremiah-1-11-grc": ("tlg2042/tlg009/tlg2042.tlg009.opp-grc1.xml",
        "Origen, Homilies on Jeremiah 1-11 -- Greek, ed. Erich Klostermann (GCS, Hinrichs, 1901)"),
    "origen-homilies-jeremiah-12-20-grc": ("tlg2042/tlg021/tlg2042.tlg021.opp-grc1.xml",
        "Origen, Homilies on Jeremiah 12-20 -- Greek, ed. Klostermann (Hinrichs, 1901)"),
    "origen-de-engastrimytho-grc": ("tlg2042/tlg013/tlg2042.tlg013.opp-grc1.xml",
        "Origen, On the Witch of Endor (Homily on 1 Sam 28) -- Greek, ed. Klostermann (Hinrichs, 1901)"),
    "origen-philocalia-grc": ("tlg2042/tlg019/tlg2042.tlg019.1st1K-grc1.xml",
        "Origen, Philocalia (compiled by Basil and Gregory Nazianzen) -- Greek, ed. J. Armitage "
        "Robinson (Cambridge UP, 1893); parts of the OCR are badly damaged, flagged per unit"),
    "origen-epistula-africanum-grc": ("tlg2042/tlg045/tlg2042.tlg045.1st1K-grc1.xml",
        "Origen, Letter to Africanus -- Greek, ed. de La Rue, repr. Migne PG 11 (1857)"),
    "hippolytus-refutatio-grc": ("tlg2115/tlg060/tlg2115.tlg060.opp-grc1.xml",
        "Hippolytus, Refutation of All Heresies -- Greek, ed. Paul Wendland (GCS, Hinrichs, 1916)"),
    "methodius-symposium-grc": ("tlg2959/tlg001/tlg2959.tlg001.opp-grc1.xml",
        "Methodius of Olympus, Symposium -- Greek, ed. G. Nathanael Bonwetsch (GCS, Hinrichs, 1917)"),
    # Wave 2, 2026-10-02: Eusebius, Athanasius, Gregory Nazianzen,
    # Epiphanius, Cyril of Alexandria, Marcellus. NOT taken, and why:
    #   - Eusebius, Church History grc1 and eng1: the Loeb (Lake 1926,
    #     Oulton 1932), after 1930 in part; Dindorf's Teubner (grc2) taken;
    #   - Eusebius, Onomasticon (Klostermann 1904): Jerome's Latin version
    #     interleaved, and its sources numbered "?";
    #   - Eusebius, Eclogae propheticae (Gaisford 1842): the scripture
    #     references of the margin are welded onto the Greek words
    #     ("σουGen."), all through;
    #   - Epiphanius, Panarion (Holl 1915-33): its third volume is 1933;
    #   - Basil, Gregory of Nyssa, Chrysostom: not in First1KGreek.
    "eusebius-praeparatio-evangelica-grc": ("tlg2018/tlg001/tlg2018.tlg001.1st1K-grc1.xml",
        "Eusebius, Praeparatio evangelica -- Greek, ed. Wilhelm Dindorf (Leipzig: Teubner, 1867)"),
    "eusebius-historia-ecclesiastica-grc": ("tlg2018/tlg002/tlg2018.tlg002.1st1K-grc2.xml",
        "Eusebius, Church History -- Greek, ed. Dindorf (Teubner, 1871)"),
    "eusebius-martyrs-palestine-grc": ("tlg2018/tlg003/tlg2018.tlg003.1st1K-grc1.xml",
        "Eusebius, Martyrs of Palestine (shorter recension) -- Greek, ed. Dindorf (Teubner, 1871)"),
    "eusebius-demonstratio-evangelica-grc": ("tlg2018/tlg005/tlg2018.tlg005.1st1K-grc1.xml",
        "Eusebius, Demonstratio evangelica -- Greek, ed. Dindorf (Teubner, 1867)"),
    "eusebius-contra-marcellum-grc": ("tlg2018/tlg007/tlg2018.tlg007.1st1K-grc1.xml",
        "Eusebius, Against Marcellus -- Greek, ed. Erich Klostermann (GCS, Hinrichs, 1906)"),
    "eusebius-ecclesiastica-theologia-grc": ("tlg2018/tlg009/tlg2018.tlg009.1st1K-grc1.xml",
        "Eusebius, Ecclesiastical Theology -- Greek, ed. Klostermann (Hinrichs, 1906)"),
    "eusebius-vita-constantini-grc": ("tlg2018/tlg020/tlg2018.tlg020.1st1K-grc1.xml",
        "Eusebius, Life of Constantine -- Greek, ed. Ivar A. Heikel (GCS, Hinrichs, 1902)"),
    "eusebius-oratio-ad-coetum-grc": ("tlg2018/tlg021/tlg2018.tlg021.1st1K-grc1.xml",
        "Constantine, Oration to the Assembly of the Saints (transmitted with Eusebius) -- "
        "Greek, ed. Heikel (Hinrichs, 1902)"),
    "eusebius-laudes-constantini-grc": ("tlg2018/tlg022/tlg2018.tlg022.1st1K-grc1.xml",
        "Eusebius, In Praise of Constantine -- Greek, ed. Heikel (Hinrichs, 1902)"),
    "marcellus-fragmenta-grc": ("tlg2041/tlg001/tlg2041.tlg001.1st1K-grc1.xml",
        "Marcellus of Ancyra, Fragments -- Greek, ed. Klostermann (Eusebius Werke IV, Hinrichs, 1906)"),
    "athanasius-de-incarnatione-grc": ("tlg2035/tlg002/tlg2035.tlg002.1st1K-grc1.xml",
        "Athanasius, On the Incarnation -- Greek, ed. Archibald Robertson (London: Nutt, 1893)"),
    "athanasius-de-decretis-grc": ("tlg2035/tlg003/tlg2035.tlg003.1st1K-grc1.xml",
        "Athanasius, De decretis 41-42 as quoted by Gelasius -- Greek, ed. Loeschke & Heinemann "
        "(GCS, Hinrichs, 1918)"),
    "athanasius-contra-arianos-1-grc": ("tlg2035/tlg130/tlg2035.tlg130.1st1K-grc1.xml",
        "Athanasius, Orations against the Arians I -- Greek, ed. William Bright (Oxford: Clarendon, 1884)"),
    "athanasius-contra-arianos-2-grc": ("tlg2035/tlg131/tlg2035.tlg131.1st1K-grc1.xml",
        "Athanasius, Orations against the Arians II -- Greek, ed. Bright (Clarendon, 1884)"),
    "athanasius-contra-arianos-3-grc": ("tlg2035/tlg132/tlg2035.tlg132.1st1K-grc1.xml",
        "Athanasius, Orations against the Arians III -- Greek, ed. Bright (Clarendon, 1884)"),
    "athanasius-contra-arianos-4-grc": ("tlg2035/tlg117/tlg2035.tlg117.1st1K-grc1.xml",
        "[Athanasius], Oration IV against the Arians (spurious) -- Greek, ed. Bright (Clarendon, 1884)"),
    "gregory-nazianzen-oration-27-grc": ("tlg2022/tlg007/tlg2022.tlg007.1st1K-grc1.xml",
        "Gregory Nazianzen, Theological Oration 1 (Or. 27) -- Greek, ed. A. J. Mason (Cambridge UP, 1899)"),
    "gregory-nazianzen-oration-28-grc": ("tlg2022/tlg008/tlg2022.tlg008.1st1K-grc1.xml",
        "Gregory Nazianzen, Theological Oration 2 (Or. 28) -- Greek, ed. Mason (1899)"),
    "gregory-nazianzen-oration-29-grc": ("tlg2022/tlg009/tlg2022.tlg009.1st1K-grc1.xml",
        "Gregory Nazianzen, Theological Oration 3 (Or. 29) -- Greek, ed. Mason (1899)"),
    "gregory-nazianzen-oration-30-grc": ("tlg2022/tlg010/tlg2022.tlg010.1st1K-grc1.xml",
        "Gregory Nazianzen, Theological Oration 4 (Or. 30) -- Greek, ed. Mason (1899)"),
    "gregory-nazianzen-oration-31-grc": ("tlg2022/tlg011/tlg2022.tlg011.1st1K-grc1.xml",
        "Gregory Nazianzen, Theological Oration 5 (Or. 31) -- Greek, ed. Mason (1899)"),
    "epiphanius-ancoratus-grc": ("tlg2021/tlg001/tlg2021.tlg001.1st1K-grc1.xml",
        "Epiphanius, Ancoratus -- Greek, ed. Karl Holl (GCS, Hinrichs, 1915)"),
    "cyril-alexandria-xii-prophetas-grc": ("tlg4090/tlg001/tlg4090.tlg001.1st1K-grc1.xml",
        "Cyril of Alexandria, Commentary on the Twelve Prophets -- Greek, ed. P. E. Pusey "
        "(Oxford: Clarendon, 1868); parts of the OCR are damaged, flagged per unit"),
    # Wave 3, 2026-10-02: the church historians after Eusebius. NOT taken:
    #   - Philostorgius (Bidez 1913): what survives is Photius's epitome and
    #     testimonia, and Bidez's German source labels and apparatus run
    #     through the text of half its units;
    #   - Theodoret's Church History in Migne (1864): Parmentier's GCS text
    #     (1911) taken instead, divided to the section.
    "socrates-historia-ecclesiastica-grc": ("tlg2057/tlg002/tlg2057.tlg002.1st1K-grc1.xml",
        "Socrates Scholasticus, Church History -- Greek, ed. Robert Hussey, rev. William Bright "
        "(Oxford: Clarendon, 1893)"),
    "sozomen-historia-ecclesiastica-grc": ("tlg2048/tlg001/tlg2048.tlg001.1st1K-grc1.xml",
        "Sozomen, Church History -- Greek, ed. Robert Hussey (Oxford, 1860)"),
    "theodoret-historia-ecclesiastica-grc": ("tlg4089/tlg003/tlg4089.tlg003.opp-grc1.xml",
        "Theodoret, Church History -- Greek, ed. Léon Parmentier (GCS, Hinrichs, 1911); some "
        "apparatus runs into the text, flagged per unit"),
    "theodoret-historia-religiosa-grc": ("tlg4089/tlg004/tlg4089.tlg004.1st1K-grc1.xml",
        "Theodoret, Religious History (lives of the Syrian monks) -- Greek, ed. J. L. Schulze, "
        "repr. Migne PG 82 (1864)"),
    "evagrius-historia-ecclesiastica-grc": ("tlg2733/tlg001/tlg2733.tlg001.1st1K-grc1.xml",
        "Evagrius Scholasticus, Church History -- Greek, ed. Joseph Bidez & Léon Parmentier "
        "(London: Methuen, 1898)"),
    "gelasius-historia-ecclesiastica-grc": ("tlg2768/tlg001/tlg2768.tlg001.1st1K-grc1.xml",
        "Gelasius of Cyzicus, Church History -- Greek, ed. Gerhard Loeschke & Margret Heinemann "
        "(GCS, Hinrichs, 1918); it quotes Athanasius, De decretis 41-42, also a book here"),
    "mark-deacon-vita-porphyrii-grc": ("tlg2806/tlg001/tlg2806.tlg001.1st1K-grc1.xml",
        "Mark the Deacon, Life of Porphyry of Gaza -- Greek, ed. the Bonn philological society "
        "(Leipzig: Teubner, 1895)"),
    "passio-perpetuae-grc": ("tlg2016/tlg001/tlg2016.tlg001.1st1K-grc1.xml",
        "The Passion of Perpetua and Felicity, Greek version -- ed. J. Armitage Robinson "
        "(Cambridge UP, 1891)"),
    # Wave 4, 2026-10-02: early Christian apocrypha and pseudepigrapha. Two
    # ENGLISH witnesses: M. R. James, The Apocryphal New Testament (Oxford,
    # 1924) -- published before 1931; James died 1936, so public domain in
    # life+70 countries too. NOT taken:
    #   - Enoch in Flemming & Radermacher (1901): their German of the
    #     Ethiopic is interleaved (6,486 Latin-letter words); Swete taken;
    #   - Cramer's NT catenae (1838-44): one unit per chapter of the catena,
    #     too coarse to cite; they want their own verse-keyed converter.
    "acts-of-thomas-grc": ("tlg2038/tlg001/tlg2038.tlg001.1st1K-grc1.xml",
        "Acts of Thomas -- Greek, ed. Maximilian Bonnet (Leipzig: Mendelssohn, 1903)"),
    "acts-of-thomas-james": ("tlg2038/tlg001/tlg2038.tlg001.1st1K-eng1.xml",
        "Acts of Thomas -- English, M. R. James, The Apocryphal New Testament (Oxford, 1924)"),
    "acts-of-philip-grc": ("tlg2948/tlg001/tlg2948.tlg001.1st1K-grc1.xml",
        "Acts of Philip -- Greek, ed. Bonnet (1903)"),
    "acts-of-philip-james": ("tlg2948/tlg001/tlg2948.tlg001.1st1K-eng1.xml",
        "Acts of Philip -- English, M. R. James (1924), abridged"),
    "acts-of-barnabas-grc": ("tlg2949/tlg001/tlg2949.tlg001.1st1K-grc1.xml",
        "Acts of Barnabas -- Greek, ed. Bonnet (1903)"),
    "testament-of-abraham-a-grc": ("tlg1701/tlg001/tlg1701.tlg001.1st1K-grc1.xml",
        "Testament of Abraham, long recension (A) -- Greek, ed. M. R. James (Cambridge UP, 1892)"),
    "testament-of-abraham-b-grc": ("tlg1701/tlg002/tlg1701.tlg002.1st1K-grc1.xml",
        "Testament of Abraham, short recension (B) -- Greek, ed. James (1892)"),
    "lives-of-prophets-dorotheus-grc": ("tlg1750/tlg001/tlg1750.tlg001.1st1K-grc1.xml",
        "Lives of the Prophets, recension of Pseudo-Dorotheus -- Greek, ed. Theodor Schermann "
        "(Teubner, 1907)"),
    "lives-of-prophets-anonymous-grc": ("tlg1750/tlg002/tlg1750.tlg002.1st1K-grc1.xml",
        "Lives of the Prophets, anonymous recension -- Greek, ed. Schermann (1907)"),
    "enoch-swete-grc": ("tlg1463/tlg001/tlg1463.tlg001.1st1K-grc1.xml",
        "1 Enoch, the Greek fragments (1-32, 89) -- ed. H. B. Swete, The Old Testament in Greek "
        "III (Cambridge UP, 1905)"),
    # Cramer's catenae (2026-10-02), through convert_catena, not the prose
    # converter: see CATENA in structure_texts.py. Every book Cramer
    # printed with verse marks. NOT taken: his three "Supplementum et
    # varietas lectionis" (tlg003, 006, 007), which are variant readings by
    # page and line, not comments. The Munich-type Romans (tlg011) and Jude
    # (tlg046) are divided by verse in the file: CATENA_VERSES reads them.
    "catena-matthew-cramer-grc": ("tlg4102/tlg001/tlg4102.tlg001.1st1K-grc1.xml",
        "Catena on Matthew (Paris. Coislin. 23 etc.) -- Greek, ed. J. A. Cramer, Catenae Graecorum "
        "Patrum in Novum Testamentum I (Oxford, 1840)"),
    "catena-mark-cramer-grc": ("tlg4102/tlg002/tlg4102.tlg002.1st1K-grc1.xml",
        "Catena on Mark -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum I "
        "(Oxford, 1840)"),
    "catena-luke-cramer-grc": ("tlg4102/tlg004/tlg4102.tlg004.1st1K-grc1.xml",
        "Catena on Luke -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum II "
        "(Oxford, 1841)"),
    "catena-john-cramer-grc": ("tlg4102/tlg005/tlg4102.tlg005.1st1K-grc1.xml",
        "Catena on John -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum II "
        "(Oxford, 1841)"),
    "catena-acts-cramer-grc": ("tlg4102/tlg008/tlg4102.tlg008.1st1K-grc1.xml",
        "Catena on Acts -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum III "
        "(Oxford, 1838)"),
    "catena-romans-cramer-grc": ("tlg4102/tlg010/tlg4102.tlg010.1st1K-grc1.xml",
        "Catena on Romans (Vatican type) -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum IV "
        "(Oxford, 1844)"),
    "catena-1corinthians-cramer-grc": ("tlg4102/tlg012/tlg4102.tlg012.1st1K-grc1.xml",
        "Catena on 1 Corinthians -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum V "
        "(Oxford, 1841)"),
    "catena-2corinthians-cramer-grc": ("tlg4102/tlg013/tlg4102.tlg013.1st1K-grc1.xml",
        "Catena on 2 Corinthians -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum V "
        "(Oxford, 1841)"),
    "catena-galatians-cramer-grc": ("tlg4102/tlg019/tlg4102.tlg019.1st1K-grc1.xml",
        "Catena on Galatians -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VI "
        "(Oxford, 1842)"),
    "catena-ephesians-cramer-grc": ("tlg4102/tlg020/tlg4102.tlg020.1st1K-grc1.xml",
        "Catena on Ephesians -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VI "
        "(Oxford, 1842)"),
    "catena-philippians-cramer-grc": ("tlg4102/tlg021/tlg4102.tlg021.1st1K-grc1.xml",
        "Catena on Philippians -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VI "
        "(Oxford, 1842)"),
    "catena-colossians-cramer-grc": ("tlg4102/tlg022/tlg4102.tlg022.1st1K-grc1.xml",
        "Catena on Colossians -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VI "
        "(Oxford, 1842)"),
    "catena-1thessalonians-cramer-grc": ("tlg4102/tlg023/tlg4102.tlg023.1st1K-grc1.xml",
        "Catena on 1 Thessalonians -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VI "
        "(Oxford, 1842)"),
    "catena-2thessalonians-cramer-grc": ("tlg4102/tlg024/tlg4102.tlg024.1st1K-grc1.xml",
        "Catena on 2 Thessalonians -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VI "
        "(Oxford, 1842)"),
    "catena-1timothy-cramer-grc": ("tlg4102/tlg034/tlg4102.tlg034.1st1K-grc1.xml",
        "Catena on 1 Timothy -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VII "
        "(Oxford, 1843)"),
    "catena-2timothy-cramer-grc": ("tlg4102/tlg035/tlg4102.tlg035.1st1K-grc1.xml",
        "Catena on 2 Timothy -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VII "
        "(Oxford, 1843)"),
    "catena-titus-cramer-grc": ("tlg4102/tlg036/tlg4102.tlg036.1st1K-grc1.xml",
        "Catena on Titus -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VII "
        "(Oxford, 1843)"),
    "catena-philemon-cramer-grc": ("tlg4102/tlg037/tlg4102.tlg037.1st1K-grc1.xml",
        "Catena on Philemon -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VII "
        "(Oxford, 1843)"),
    "catena-hebrews-cramer-grc": ("tlg4102/tlg038/tlg4102.tlg038.1st1K-grc1.xml",
        "Catena on Hebrews -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VII "
        "(Oxford, 1843)"),
    "catena-james-cramer-grc": ("tlg4102/tlg040/tlg4102.tlg040.1st1K-grc1.xml",
        "Catena on James -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VIII "
        "(Oxford, 1840)"),
    "catena-1peter-cramer-grc": ("tlg4102/tlg041/tlg4102.tlg041.1st1K-grc1.xml",
        "Catena on 1 Peter -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VIII "
        "(Oxford, 1840)"),
    "catena-2peter-cramer-grc": ("tlg4102/tlg042/tlg4102.tlg042.1st1K-grc1.xml",
        "Catena on 2 Peter -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VIII "
        "(Oxford, 1840)"),
    "catena-1john-cramer-grc": ("tlg4102/tlg043/tlg4102.tlg043.1st1K-grc1.xml",
        "Catena on 1 John -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VIII "
        "(Oxford, 1840)"),
    "catena-2john-cramer-grc": ("tlg4102/tlg044/tlg4102.tlg044.1st1K-grc1.xml",
        "Catena on 2 John -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VIII "
        "(Oxford, 1840)"),
    "catena-3john-cramer-grc": ("tlg4102/tlg045/tlg4102.tlg045.1st1K-grc1.xml",
        "Catena on 3 John -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum Testamentum VIII "
        "(Oxford, 1840)"),
    "catena-romans-monacensis-cramer-grc": ("tlg4102/tlg011/tlg4102.tlg011.1st1K-grc1.xml",
        "Catena on Romans 7-16 (Munich type, the fathers named) -- Greek, ed. J. A. Cramer, "
        "Catenae Graecorum Patrum in Novum Testamentum IV (Oxford, 1844)"),
    "catena-jude-cramer-grc": ("tlg4102/tlg046/tlg4102.tlg046.1st1K-grc1.xml",
        "Catena on Jude -- Greek, ed. J. A. Cramer, Catenae Graecorum Patrum in Novum "
        "Testamentum VIII (Oxford, 1840)"),
}


# CSEL (Corpus Scriptorum Ecclesiasticorum Latinorum, Vienna) -- the Latin
# FATHERS, 2026-10-02, from OpenGreekAndLatin/csel-dev: each the TEI of a
# CSEL volume published 1867-1922 (all before 1931; the Latin text has no
# author's right and any editor's right is long expired), OCR'd and
# machine-corrected by Leipzig, licence CC BY-SA 4.0 read from each file.
# The text is NOT proofread: the books say so. NOT taken:
#   - verse (Commodian; Lactantius' Phoenix and De passione; Augustine's
#     Psalmus contra partem Donati): no prose divisions to cite;
#   - stoa0040.stoa054.opp-lat2: the excerpts from Augustine's De natura et
#     gratia printed in Zangemeister's Orosius (CSEL 5, 1882), not the work
#     itself;
#   - Cyprian: not in csel-dev; Jerome beyond the Letters and Jeremiah, and
#     Augustine's sermons and Psalms: not there either.
CSEL_COMMIT = "2813e3a52b4206df0324299e5110e5bd0d95cee4"   # pinned as F1K_COMMIT is
CSEL_RAW = ("https://raw.githubusercontent.com/OpenGreekAndLatin/csel-dev/"
            + CSEL_COMMIT + "/data/{path}")
CSEL = {
    "ambrose-apologia-david-altera-lat": ("stoa0022/stoa014/stoa0022.stoa014.opp-lat1.xml",
        "Apologia Altera Prophetae David -- ed. Karl Schenkl, CSEL 32.2 (1897)"),
    "ambrose-apologia-david-lat": ("stoa0022/stoa015/stoa0022.stoa015.opp-lat1.xml",
        "Apologia Prophetae David Ad Theodosium Augustum -- ed. Karl Schenkl, CSEL 32.2 (1897)"),
    "ambrose-de-benedictionibus-patriarcharum-lat": ("stoa0022/stoa019/stoa0022.stoa019.opp-lat1.xml",
        "De Benedictionibus Patriarcharum Liber Unus -- ed. Karl Schenkl, CSEL 32.2 (1897)"),
    "ambrose-de-cain-et-abel-lat": ("stoa0022/stoa021/stoa0022.stoa021.opp-lat1.xml",
        "De Cain et Abel -- ed. Karl Schenkl, CSEL 32.1 (1896)"),
    "ambrose-de-helia-lat": ("stoa0022/stoa025/stoa0022.stoa025.opp-lat1.xml",
        "De Helia et Ieiunio -- ed. Karl Schenkl, CSEL 32.2 (1897)"),
    "ambrose-de-fuga-saeculi-lat": ("stoa0022/stoa029/stoa0022.stoa029.opp-lat1.xml",
        "De Fuga Saeculi -- ed. Karl Schenkl, CSEL 32.2 (1897)"),
    "ambrose-de-interpellatione-iob-lat": ("stoa0022/stoa032/stoa0022.stoa032.opp-lat1.xml",
        "De Interpellatione Iob et David -- ed. Karl Schenkl, CSEL 32.2 (1897)"),
    "ambrose-de-iacob-lat": ("stoa0022/stoa034/stoa0022.stoa034.opp-lat1.xml",
        "De Iacob -- ed. Karl Schenkl, CSEL 32.2 (1897)"),
    "ambrose-de-ioseph-lat": ("stoa0022/stoa035/stoa0022.stoa035.opp-lat1.xml",
        "De Joseph -- ed. Karl Schenkl, CSEL 32.2 (1897)"),
    "ambrose-de-nabuthae-lat": ("stoa0022/stoa038/stoa0022.stoa038.opp-lat1.xml",
        "De Nabuthae -- ed. Karl Schenkl, CSEL 32.2 (1897)"),
    "ambrose-de-noe-lat": ("stoa0022/stoa039/stoa0022.stoa039.opp-lat1.xml",
        "De Noe -- ed. Karl Schenkl, CSEL 32.1 (1896)"),
    "ambrose-de-paradiso-lat": ("stoa0022/stoa042/stoa0022.stoa042.opp-lat1.xml",
        "De Paradiso -- ed. Karl Schenkl, CSEL 32.1 (1896)"),
    "ambrose-de-tobia-lat": ("stoa0022/stoa044/stoa0022.stoa044.opp-lat1.xml",
        "De Tobia -- ed. Karl Schenkl, CSEL 32.2 (1897)"),
    "ambrose-explanatio-psalmorum-xii-lat": ("stoa0022/stoa048/stoa0022.stoa048.opp-lat1.xml",
        "Explanatio Psalmorum XII -- ed. Michael Petschenig, CSEL 64 (1919)"),
    "ambrose-expositio-lucam-lat": ("stoa0022/stoa051/stoa0022.stoa051.opp-lat1.xml",
        "Expositio Evangelii secundum Lucam -- ed. Karl Schenkl & Henricus Schenkl, CSEL 32.4 (1902)"),
    "ambrose-expositio-psalmi-118-lat": ("stoa0022/stoa052/stoa0022.stoa052.opp-lat1.xml",
        "Expositio Psalmi CXVIII -- ed. Michael Petschenig, CSEL 62 (1913)"),
    "ambrose-exameron-lat": ("stoa0022/stoa054/stoa0022.stoa054.opp-lat1.xml",
        "Exameron -- ed. Karl Schenkl, CSEL 32.1 (1896)"),
    "arnobius-adversus-nationes-lat": ("stoa0034/stoa001/stoa0034.stoa001.opp-lat1.xml",
        "Adversus nationes Libri VII -- ed. August Reifferscheid, CSEL 4 (1875)"),
    "augustine-confessiones-lat": ("stoa0040/stoa001/stoa0040.stoa001.opp-lat1.xml",
        "Confessiones -- ed. Pius Knöll, CSEL 33 (1896)"),
    "augustine-de-civitate-dei-lat": ("stoa0040/stoa003/stoa0040.stoa003.opp-lat3.xml",
        "De Civitate Dei -- ed. Emmanuel Hoffmann, CSEL 40 (1899-1900)"),
    "augustine-de-fide-et-symbolo-lat": ("stoa0040/stoa006/stoa0040.stoa006.opp-lat1.xml",
        "De Fide et Symbolo -- ed. Joseph Zycha, CSEL 41 (1900)"),
    "augustine-epistulae-lat": ("stoa0040/stoa011/stoa0040.stoa011.opp-lat2.xml",
        "Epistulae -- ed. Alois Goldbacher, CSEL 34.1-2, 44, 57 (1895-1911)"),
    "augustine-contra-academicos-lat": ("stoa0040/stoa016/stoa0040.stoa016.opp-lat1.xml",
        "Contra Academicos -- ed. Pius Knöll, CSEL 63 (1922)"),
    "augustine-contra-adimantum-lat": ("stoa0040/stoa017/stoa0040.stoa017.opp-lat1.xml",
        "Contra Adimantum -- ed. Joseph Zycha, CSEL 25.1 (1891)"),
    "augustine-contra-cresconium-lat": ("stoa0040/stoa019/stoa0040.stoa019.opp-lat1.xml",
        "Contra Cresconium -- ed. Michael Petschenig, CSEL 52 (1909)"),
    "augustine-ad-catholicos-de-secta-donatistarum-lat": ("stoa0040/stoa020/stoa0040.stoa020.opp-lat1.xml",
        "Epistula ad Catholicos de Secta Donatistarum -- ed. Michael Petschenig, CSEL 52 (1909)"),
    "augustine-contra-duas-epistulas-pelagianorum-lat": ("stoa0040/stoa021/stoa0040.stoa021.opp-lat1.xml",
        "Contra Duas Epistulas Pelagianorum -- ed. Karl F. Urba & Joseph Zycha, CSEL 60 (1913)"),
    "augustine-contra-epistulam-parmeniani-lat": ("stoa0040/stoa023/stoa0040.stoa023.opp-lat1.xml",
        "Contra Epistulam Parmeniani -- ed. Michael Petschenig, CSEL 51 (1908)"),
    "augustine-contra-faustum-lat": ("stoa0040/stoa024/stoa0040.stoa024.opp-lat1.xml",
        "Contra Faustum -- ed. Joseph Zycha, CSEL 25.1 (1891)"),
    "augustine-contra-gaudentium-lat": ("stoa0040/stoa025/stoa0040.stoa025.opp-lat1.xml",
        "Contra Gaudentium Donatistarum Episcopum -- ed. Michael Petschenig, CSEL 53 (1910)"),
    "augustine-contra-litteras-petiliani-lat": ("stoa0040/stoa027/stoa0040.stoa027.opp-lat1.xml",
        "Contra Litteras Petiliani -- ed. Michael Petschenig, CSEL 52 (1909)"),
    "augustine-contra-mendacium-lat": ("stoa0040/stoa029/stoa0040.stoa029.opp-lat1.xml",
        "Contra Mendacium -- ed. Joseph Zycha, CSEL 41 (1900)"),
    "augustine-contra-secundinum-lat": ("stoa0040/stoa031/stoa0040.stoa031.opp-lat1.xml",
        "Contra Secundinum -- ed. Joseph Zycha, CSEL 25.2 (1892)"),
    "augustine-de-agone-christiano-lat": ("stoa0040/stoa032/stoa0040.stoa032.opp-lat1.xml",
        "De agone christiano -- ed. Joseph Zycha, CSEL 41 (1900)"),
    "augustine-de-natura-et-origine-animae-lat": ("stoa0040/stoa033/stoa0040.stoa033.opp-lat1.xml",
        "De Natura et Origine Animae -- ed. Karl F. Urba & Joseph Zycha, CSEL 60 (1913)"),
    "augustine-de-beata-vita-lat": ("stoa0040/stoa034/stoa0040.stoa034.opp-lat1.xml",
        "De Beata Vita -- ed. Pius Knöll, CSEL 63 (1922)"),
    "augustine-de-bono-coniugali-lat": ("stoa0040/stoa035/stoa0040.stoa035.opp-lat1.xml",
        "De bono coniugali -- ed. Joseph Zycha, CSEL 41 (1900)"),
    "augustine-de-coniugiis-adulterinis-lat": ("stoa0040/stoa036/stoa0040.stoa036.opp-lat1.xml",
        "De Conjugiis Adulterinis -- ed. Joseph Zycha, CSEL 41 (1900)"),
    "augustine-de-consensu-evangelistarum-lat": ("stoa0040/stoa037/stoa0040.stoa037.opp-lat1.xml",
        "De Consensu Evangelistarum -- ed. Franz Weirich, CSEL 43 (1904)"),
    "augustine-de-duabus-animabus-lat": ("stoa0040/stoa040/stoa0040.stoa040.opp-lat1.xml",
        "De Duabus Animabus -- ed. Joseph Zycha, CSEL 25.1 (1891)"),
    "augustine-de-fide-et-operibus-lat": ("stoa0040/stoa041/stoa0040.stoa041.opp-lat1.xml",
        "De Fide et Operibus -- ed. Joseph Zycha, CSEL 41 (1900)"),
    "augustine-de-genesi-ad-litteram-imperfectus-lat": ("stoa0040/stoa042/stoa0040.stoa042.opp-lat1.xml",
        "De Genesi Ad Litteram Imperfectus Liber -- ed. Joseph Zycha, CSEL 28.1 (1894)"),
    "augustine-de-gestis-pelagii-lat": ("stoa0040/stoa044/stoa0040.stoa044.opp-lat1.xml",
        "De Gestis Pelagii -- ed. Karl F. Urba & Joseph Zycha, CSEL 42 (1902)"),
    "augustine-de-gratia-christi-lat": ("stoa0040/stoa046/stoa0040.stoa046.opp-lat1.xml",
        "De Gratia Christi (Book I only) -- ed. Karl F. Urba & Joseph Zycha, CSEL 42 (1902)"),
    "augustine-de-mendacio-lat": ("stoa0040/stoa050/stoa0040.stoa050.opp-lat1.xml",
        "De Mendacio -- ed. Joseph Zycha, CSEL 41 (1900)"),
    "augustine-de-natura-boni-lat": ("stoa0040/stoa053/stoa0040.stoa053.opp-lat1.xml",
        "De Natura Boni -- ed. Joseph Zycha, CSEL 25.2 (1892)"),
    "augustine-de-natura-et-gratia-lat": ("stoa0040/stoa054/stoa0040.stoa054.opp-lat1.xml",
        "De Natura et Gratia -- ed. Karl F. Urba & Joseph Zycha, CSEL 60 (1913)"),
    "augustine-de-opere-monachorum-lat": ("stoa0040/stoa055/stoa0040.stoa055.opp-lat1.xml",
        "De Opere Monachorum -- ed. Joseph Zycha, CSEL 41 (1900)"),
    "augustine-de-ordine-lat": ("stoa0040/stoa056/stoa0040.stoa056.opp-lat1.xml",
        "De Ordine -- ed. Pius Knöll, CSEL 63 (1922)"),
    "augustine-de-peccatorum-meritis-lat": ("stoa0040/stoa057/stoa0040.stoa057.opp-lat1.xml",
        "De Peccatorum Meritis et Remissione et de Baptismo Parvulorum -- ed. Karl F. Urba & Joseph Zycha, CSEL 60 (1913)"),
    "augustine-de-sancta-virginitate-lat": ("stoa0040/stoa060/stoa0040.stoa060.opp-lat1.xml",
        "De Sancta Virginitate -- ed. Joseph Zycha, CSEL 41 (1900)"),
    "augustine-de-spiritu-et-littera-lat": ("stoa0040/stoa062/stoa0040.stoa062.opp-lat1.xml",
        "De Spiritu et Littera -- ed. Karl F. Urba & Joseph Zycha, CSEL 60 (1913)"),
    "augustine-de-unico-baptismo-lat": ("stoa0040/stoa063/stoa0040.stoa063.opp-lat1.xml",
        "Liber de Unico Baptismo -- ed. Michael Petschenig, CSEL 53 (1910)"),
    "augustine-de-utilitate-credendi-lat": ("stoa0040/stoa064/stoa0040.stoa064.opp-lat1.xml",
        "De Utilitate Credendi -- ed. Joseph Zycha, CSEL 25.1 (1891)"),
    "augustine-quaestiones-in-heptateuchum-lat": ("stoa0040/stoa074/stoa0040.stoa074.opp-lat1.xml",
        "Quaestiones in Heptateuchum -- ed. Joseph Zycha, CSEL 28.2 (1895)"),
    "augustine-retractationes-lat": ("stoa0040/stoa077/stoa0040.stoa077.opp-lat1.xml",
        "Retractationum -- ed. Pius Knöll, CSEL 36 (1902)"),
    "augustine-speculum-lat": ("stoa0040/stoa080/stoa0040.stoa080.opp-lat1.xml",
        "Liber qui appellatur Speculum -- ed. Franz Weihrich, CSEL 12 (1887)"),
    "jerome-epistulae-lat": ("stoa0162/stoa004/stoa0162.stoa004.opp-lat1.xml",
        "Epistulae -- ed. Isidor Hilberg, CSEL 54-56 (1910-1918)"),
    "jerome-in-hieremiam-lat": ("stoa0162/stoa024/stoa0162.stoa024.opp-lat1.xml",
        "In Hieremiam Prophetam Libri Sex -- ed. Siegfried Reiter, CSEL 59 (1913)"),
    "lactantius-de-mortibus-persecutorum-lat": ("stoa0171/stoa002/stoa0171.stoa002.opp-lat1.xml",
        "De Mortibus Persecutorum -- ed. Samuel Brandt & Georg Laubmann, CSEL 27 (1897)"),
    "lactantius-de-ira-dei-lat": ("stoa0171/stoa006/stoa0171.stoa006.opp-lat1.xml",
        "De Ira Dei -- ed. Samuel Brandt & Georg Laubmann, CSEL 27 (1897)"),
    "lactantius-de-opificio-dei-lat": ("stoa0171/stoa007/stoa0171.stoa007.opp-lat1.xml",
        "De Opificio Dei -- ed. Samuel Brandt & Georg Laubmann, CSEL 27 (1897)"),
    "lactantius-epitome-lat": ("stoa0171/stoa008/stoa0171.stoa008.opp-lat1.xml",
        "Epitome Divinarum Institutionum -- ed. Samuel Brandt & Georg Laubmann, CSEL 19 (1890)"),
    "lactantius-divinae-institutiones-lat": ("stoa0171/stoa009/stoa0171.stoa009.opp-lat1.xml",
        "Divinarum Institutionum -- ed. Samuel Brandt & Georg Laubmann, CSEL 19 (1890)"),
    "lactantius-fragmenta-lat": ("stoa0171/stoa010/stoa0171.stoa010.opp-lat1.xml",
        "Fragmenta -- ed. Samuel Brandt & Georg Laubmann, CSEL 27 (1897)"),
    "minucius-felix-octavius-lat": ("stoa0203/stoa001/stoa0203.stoa001.opp-lat2.xml",
        "Octavius -- ed. Karl Halm, CSEL 2 (1867)"),
    "tertullian-ad-nationes-lat": ("stoa0275/stoa002/stoa0275.stoa002.opp-lat2.xml",
        "Ad Nationes Libri Duo -- ed. August Reifferscheid & Georg Wissowa, CSEL 20 (1890)"),
    "tertullian-adversus-hermogenem-lat": ("stoa0275/stoa004/stoa0275.stoa004.opp-lat2.xml",
        "Adversus Hermogenem -- ed. Emil Kroymann, CSEL 47 (1906)"),
    "tertullian-adversus-marcionem-lat": ("stoa0275/stoa006/stoa0275.stoa006.opp-lat2.xml",
        "Adversus Marcionem -- ed. Emil Kroymann, CSEL 47 (1906)"),
    "tertullian-adversus-praxean-lat": ("stoa0275/stoa007/stoa0275.stoa007.opp-lat2.xml",
        "Adversus Praxean -- ed. Emil Kroymann, CSEL 47 (1906)"),
    "tertullian-adversus-valentinianos-lat": ("stoa0275/stoa008/stoa0275.stoa008.opp-lat2.xml",
        "Adversus Valentinianos -- ed. Emil Kroymann, CSEL 47 (1906)"),
    "tertullian-de-anima-lat": ("stoa0275/stoa010/stoa0275.stoa010.opp-lat2.xml",
        "De Anima -- ed. August Reifferscheid & Georg Wissowa, CSEL 20 (1890)"),
    "tertullian-de-baptismo-lat": ("stoa0275/stoa011/stoa0275.stoa011.opp-lat2.xml",
        "De Baptismo -- ed. August Reifferscheid & Georg Wissowa, CSEL 20 (1890)"),
    "tertullian-de-idololatria-lat": ("stoa0275/stoa017/stoa0275.stoa017.opp-lat2.xml",
        "De idololatria -- ed. August Reifferscheid & Georg Wissowa, CSEL 20 (1890)"),
    "tertullian-de-ieiunio-lat": ("stoa0275/stoa018/stoa0275.stoa018.opp-lat2.xml",
        "De Ieiunio Adversus Psychicos -- ed. August Reifferscheid & Georg Wissowa, CSEL 20 (1890)"),
    "tertullian-de-oratione-lat": ("stoa0275/stoa020/stoa0275.stoa020.opp-lat2.xml",
        "De Oratione -- ed. August Reifferscheid & Georg Wissowa, CSEL 20 (1890)"),
    "tertullian-de-patientia-lat": ("stoa0275/stoa023/stoa0275.stoa023.opp-lat2.xml",
        "De Patientia -- ed. Emil Kroymann, CSEL 47 (1906)"),
    "tertullian-de-pudicitia-lat": ("stoa0275/stoa025/stoa0275.stoa025.opp-lat2.xml",
        "De Pudicitia -- ed. August Reifferscheid & Georg Wissowa, CSEL 20 (1890)"),
    "tertullian-de-resurrectione-carnis-lat": ("stoa0275/stoa026/stoa0275.stoa026.opp-lat2.xml",
        "De Carnis Resurrectione -- ed. Emil Kroymann, CSEL 47 (1906)"),
    "tertullian-de-spectaculis-lat": ("stoa0275/stoa027/stoa0275.stoa027.opp-lat2.xml",
        "De Spectaculis -- ed. August Reifferscheid & Georg Wissowa, CSEL 20 (1890)"),
    "tertullian-de-testimonio-animae-lat": ("stoa0275/stoa028/stoa0275.stoa028.opp-lat2.xml",
        "De Testimonio Animae -- ed. August Reifferscheid & Georg Wissowa, CSEL 20 (1890)"),
    "tertullian-scorpiace-lat": ("stoa0275/stoa030/stoa0275.stoa030.opp-lat2.xml",
        "Scorpiace -- ed. August Reifferscheid & Georg Wissowa, CSEL 20 (1890)"),
    # Wave 2, 2026-10-02: the other CSEL prose -- pilgrims (Egeria, the
    # Bordeaux pilgrim, Adamnan), Gallic monks (Eucherius, Sulpicius
    # Severus), Eugippius, Paulinus of Nola, Sedulius. NOT taken: verse;
    # Boethius (philosophy, the classical lane's); undivided single letters.
    "adamnan-de-locis-sanctis-lat": ("stoa0007/stoa002/stoa0007.stoa002.opp-lat1.xml",
        "De locis sanctis -- ed. Paul Geyer, CSEL 39 (1898)"),
    "egeria-itinerarium-lat": ("stoa0111/stoa001/stoa0111.stoa001.opp-lat3.xml",
        "Itinerarium Egeriae (Peregrinatio Silviae) -- ed. Paul Geyer, CSEL 39 (1898)"),
    "eucherius-de-laude-heremi-lat": ("stoa0117/stoa001/stoa0117.stoa001.opp-lat1.xml",
        "De laude heremi -- ed. Karl Wotke, CSEL 31 (1894)"),
    "eucherius-formulae-lat": ("stoa0117/stoa002/stoa0117.stoa002.opp-lat1.xml",
        "Formulae spiritalis intellegentiae -- ed. Karl Wotke, CSEL 31 (1894)"),
    "eucherius-instructiones-lat": ("stoa0117/stoa003/stoa0117.stoa003.opp-lat1.xml",
        "Instructiones -- ed. Karl Wotke, CSEL 31 (1894)"),
    "eucherius-passio-agaunensium-lat": ("stoa0117/stoa004/stoa0117.stoa004.opp-lat1.xml",
        "Passio Agaunensium martyrum -- ed. Karl Wotke, CSEL 31 (1894)"),
    "eugippius-vita-severini-lat": ("stoa0119/stoa001/stoa0119.stoa001.opp-lat2.xml",
        "Vita sancti Severini -- ed. Pius Knöll, CSEL 9.2 (1886)"),
    "eugippius-excerpta-augustini-lat": ("stoa0119/stoa003/stoa0119.stoa003.opp-lat1.xml",
        "Excerpta ex operibus Augustini -- ed. Pius Knöll, CSEL 9.1 (1885)"),
    "paulinus-nola-epistulae-lat": ("stoa0223/stoa002/stoa0223.stoa002.opp-lat1.xml",
        "Epistulae -- ed. Wilhelm von Hartel, CSEL 29 (1894)"),
    "sedulius-opus-paschale-lat": ("stoa0252/stoa008/stoa0252.stoa008.opp-lat1.xml",
        "Opus paschale -- ed. Johann Huemer, CSEL 10 (1885)"),
    "sulpicius-chronica-lat": ("stoa0270/stoa001/stoa0270.stoa001.opp-lat1.xml",
        "Chronica -- ed. Karl Halm, CSEL 1 (1866)"),
    "sulpicius-vita-martini-lat": ("stoa0270/stoa002/stoa0270.stoa002.opp-lat2.xml",
        "Vita sancti Martini -- ed. Karl Halm, CSEL 1 (1866)"),
    "sulpicius-dialogi-lat": ("stoa0270/stoa003/stoa0270.stoa003.opp-lat2.xml",
        "Dialogi -- ed. Karl Halm, CSEL 1 (1866)"),
    "sulpicius-epistulae-lat": ("stoa0270/stoa005/stoa0270.stoa005.opp-lat1.xml",
        "Epistulae tres -- ed. Karl Halm, CSEL 1 (1866)"),
    "pseudo-tertullian-adversus-omnes-haereses-lat": ("stoa0276/stoa003/stoa0276.stoa003.opp-lat2.xml",
        "Adversus omnes haereses -- ed. Emil Kroymann, CSEL 47 (1906)"),
    "itinerarium-burdigalense-lat": ("stoa0329/stoa001/stoa0329.stoa001.opp-lat1.xml",
        "Itinerarium Burdigalense (Hierosolymitanum) -- ed. Paul Geyer, CSEL 39 (1898)"),
}

# slug -> (repo, path, note)   — PD status verified per edition, see notes
PERSEUS = {
    "iliad-butler": ("canonical-greekLit",
        "tlg0012/tlg001/tlg0012.tlg001.perseus-eng4.xml",
        "Homer, Iliad — Samuel Butler 1898 (PD); urn ...tlg0012.tlg001.perseus-eng4"),
    "odyssey-eng4": ("canonical-greekLit",
        "tlg0012/tlg002/tlg0012.tlg002.perseus-eng4.xml",
        "Homer, Odyssey — English (eng4; translator recorded from TEI header at structure time)"),
    "aeneid-williams": ("canonical-latinLit",
        "phi0690/phi003/phi0690.phi003.perseus-eng2.xml",
        "Virgil, Aeneid — Theodore C. Williams 1910 (PD); urn ...phi0690.phi003.perseus-eng2"),
    # Sophocles, the seven plays (Adler vol. 5), 2026-10-02. All seven are
    # R. C. Jebb's prose translations (Cambridge, 1887-1900: PD), "modernized by
    # Perseus"; the rights line read is each file's own titleStmt/sourceDesc,
    # and every one names Jebb. Perseus markup is CC BY-SA; what we keep is
    # Jebb's PD text plus the Greek line numbers, which are facts. Trachiniae
    # is eng3 on purpose: eng4 is Torrance 1966, in copyright (Perseus itself
    # comments it out of the catalogue). Drama converter: convert_tei_drama.
    "sophocles-trachiniae-jebb": ("canonical-greekLit",
        "tlg0011/tlg001/tlg0011.tlg001.perseus-eng3.xml",
        "Sophocles, Trachiniae — R. C. Jebb 1892 (PD); urn ...tlg0011.tlg001.perseus-eng3"),
    "sophocles-antigone-jebb": ("canonical-greekLit",
        "tlg0011/tlg002/tlg0011.tlg002.perseus-eng2.xml",
        "Sophocles, Antigone — R. C. Jebb 1891 (PD); urn ...tlg0011.tlg002.perseus-eng2"),
    "sophocles-ajax-jebb": ("canonical-greekLit",
        "tlg0011/tlg003/tlg0011.tlg003.perseus-eng2.xml",
        "Sophocles, Ajax — R. C. Jebb 1896 (PD); urn ...tlg0011.tlg003.perseus-eng2"),
    "sophocles-oedipus-tyrannus-jebb": ("canonical-greekLit",
        "tlg0011/tlg004/tlg0011.tlg004.perseus-eng2.xml",
        "Sophocles, Oedipus Tyrannus — R. C. Jebb 1887 (PD); urn ...tlg0011.tlg004.perseus-eng2"),
    "sophocles-electra-jebb": ("canonical-greekLit",
        "tlg0011/tlg005/tlg0011.tlg005.perseus-eng2.xml",
        "Sophocles, Electra — R. C. Jebb 1894 (PD); urn ...tlg0011.tlg005.perseus-eng2"),
    "sophocles-philoctetes-jebb": ("canonical-greekLit",
        "tlg0011/tlg006/tlg0011.tlg006.perseus-eng2.xml",
        "Sophocles, Philoctetes — R. C. Jebb 1898 (PD); urn ...tlg0011.tlg006.perseus-eng2"),
    "sophocles-oedipus-colonus-jebb": ("canonical-greekLit",
        "tlg0011/tlg007/tlg0011.tlg007.perseus-eng2.xml",
        "Sophocles, Oedipus at Colonus — R. C. Jebb 1889 (PD); urn ...tlg0011.tlg007.perseus-eng2"),
    # Aeschylus, the seven plays (Adler vol. 5), 2026-10-02. Herbert Weir
    # Smyth's Loeb prose (Heinemann/Putnam, 1922 & 1926), "modernized by
    # Perseus". Rights line read per file: every titleStmt names Smyth. PD in
    # the US (published before 1931) and life+70 elsewhere (Smyth d. 1937).
    # Agamemnon is eng3 (Smyth) on purpose; eng4 is Browning's 1889 verse,
    # also PD, left for a second witness later.
    "aeschylus-supplices-smyth": ("canonical-greekLit",
        "tlg0085/tlg001/tlg0085.tlg001.perseus-eng2.xml",
        "Aeschylus, Suppliant Maidens — H. W. Smyth 1922 (PD); urn ...tlg0085.tlg001.perseus-eng2"),
    "aeschylus-persians-smyth": ("canonical-greekLit",
        "tlg0085/tlg002/tlg0085.tlg002.perseus-eng2.xml",
        "Aeschylus, Persians — H. W. Smyth 1922 (PD); urn ...tlg0085.tlg002.perseus-eng2"),
    "aeschylus-prometheus-smyth": ("canonical-greekLit",
        "tlg0085/tlg003/tlg0085.tlg003.perseus-eng2.xml",
        "Aeschylus, Prometheus Bound — H. W. Smyth 1922 (PD); urn ...tlg0085.tlg003.perseus-eng2"),
    "aeschylus-seven-smyth": ("canonical-greekLit",
        "tlg0085/tlg004/tlg0085.tlg004.perseus-eng2.xml",
        "Aeschylus, Seven Against Thebes — H. W. Smyth 1922 (PD); urn ...tlg0085.tlg004.perseus-eng2"),
    "aeschylus-agamemnon-smyth": ("canonical-greekLit",
        "tlg0085/tlg005/tlg0085.tlg005.perseus-eng3.xml",
        "Aeschylus, Agamemnon — H. W. Smyth 1926 (PD); urn ...tlg0085.tlg005.perseus-eng3"),
    "aeschylus-libation-bearers-smyth": ("canonical-greekLit",
        "tlg0085/tlg006/tlg0085.tlg006.perseus-eng2.xml",
        "Aeschylus, Libation Bearers — H. W. Smyth 1926 (PD); urn ...tlg0085.tlg006.perseus-eng2"),
    "aeschylus-eumenides-smyth": ("canonical-greekLit",
        "tlg0085/tlg007/tlg0085.tlg007.perseus-eng2.xml",
        "Aeschylus, Eumenides — H. W. Smyth 1926 (PD); urn ...tlg0085.tlg007.perseus-eng2"),
    # Euripides, the nineteen plays (Adler vol. 5), 2026-10-02. E. P.
    # Coleridge's prose (George Bell, 1891 & 1906), Bacchae alone in T. A.
    # Buckley's (Bohn, 1850): the translator Perseus has for it. Most are
    # "modernized by Perseus" and Iphigenia in Tauris says "heavily adapted".
    # Rights line read per file: each titleStmt names Coleridge or Buckley.
    # Rhesus is eng3 (Coleridge) on purpose: eng4 is Gilbert Murray 1913,
    # PD in the US but not yet in the UK (Murray d. 1957).
    "euripides-cyclops-coleridge": ("canonical-greekLit",
        "tlg0006/tlg001/tlg0006.tlg001.perseus-eng2.xml",
        "Euripides, Cyclops — E. P. Coleridge 1891 (PD); urn ...tlg0006.tlg001.perseus-eng2"),
    "euripides-alcestis-coleridge": ("canonical-greekLit",
        "tlg0006/tlg002/tlg0006.tlg002.perseus-eng2.xml",
        "Euripides, Alcestis — E. P. Coleridge 1906 (PD); urn ...tlg0006.tlg002.perseus-eng2"),
    "euripides-medea-coleridge": ("canonical-greekLit",
        "tlg0006/tlg003/tlg0006.tlg003.perseus-eng2.xml",
        "Euripides, Medea — E. P. Coleridge 1906 (PD); urn ...tlg0006.tlg003.perseus-eng2"),
    "euripides-heracleidae-coleridge": ("canonical-greekLit",
        "tlg0006/tlg004/tlg0006.tlg004.perseus-eng2.xml",
        "Euripides, Heracleidae — E. P. Coleridge 1906 (PD); urn ...tlg0006.tlg004.perseus-eng2"),
    "euripides-hippolytus-coleridge": ("canonical-greekLit",
        "tlg0006/tlg005/tlg0006.tlg005.perseus-eng2.xml",
        "Euripides, Hippolytus — E. P. Coleridge 1906 (PD); urn ...tlg0006.tlg005.perseus-eng2"),
    "euripides-andromache-coleridge": ("canonical-greekLit",
        "tlg0006/tlg006/tlg0006.tlg006.perseus-eng2.xml",
        "Euripides, Andromache — E. P. Coleridge 1891 (PD); urn ...tlg0006.tlg006.perseus-eng2"),
    "euripides-hecuba-coleridge": ("canonical-greekLit",
        "tlg0006/tlg007/tlg0006.tlg007.perseus-eng2.xml",
        "Euripides, Hecuba — E. P. Coleridge 1891 (PD); urn ...tlg0006.tlg007.perseus-eng2"),
    "euripides-suppliants-coleridge": ("canonical-greekLit",
        "tlg0006/tlg008/tlg0006.tlg008.perseus-eng2.xml",
        "Euripides, Suppliants — E. P. Coleridge 1906 (PD); urn ...tlg0006.tlg008.perseus-eng2"),
    "euripides-heracles-coleridge": ("canonical-greekLit",
        "tlg0006/tlg009/tlg0006.tlg009.perseus-eng2.xml",
        "Euripides, Heracles — E. P. Coleridge 1891 (PD); urn ...tlg0006.tlg009.perseus-eng2"),
    "euripides-ion-coleridge": ("canonical-greekLit",
        "tlg0006/tlg010/tlg0006.tlg010.perseus-eng2.xml",
        "Euripides, Ion — E. P. Coleridge 1906 (PD); urn ...tlg0006.tlg010.perseus-eng2"),
    "euripides-trojan-women-coleridge": ("canonical-greekLit",
        "tlg0006/tlg011/tlg0006.tlg011.perseus-eng2.xml",
        "Euripides, Trojan Women — E. P. Coleridge 1906 (PD); urn ...tlg0006.tlg011.perseus-eng2"),
    "euripides-electra-coleridge": ("canonical-greekLit",
        "tlg0006/tlg012/tlg0006.tlg012.perseus-eng2.xml",
        "Euripides, Electra — E. P. Coleridge 1891 (PD); urn ...tlg0006.tlg012.perseus-eng2"),
    "euripides-iphigenia-tauris-coleridge": ("canonical-greekLit",
        "tlg0006/tlg013/tlg0006.tlg013.perseus-eng2.xml",
        "Euripides, Iphigenia in Tauris — E. P. Coleridge 1891 (PD); urn ...tlg0006.tlg013.perseus-eng2"),
    "euripides-helen-coleridge": ("canonical-greekLit",
        "tlg0006/tlg014/tlg0006.tlg014.perseus-eng2.xml",
        "Euripides, Helen — E. P. Coleridge 1906 (PD); urn ...tlg0006.tlg014.perseus-eng2"),
    "euripides-phoenissae-coleridge": ("canonical-greekLit",
        "tlg0006/tlg015/tlg0006.tlg015.perseus-eng2.xml",
        "Euripides, Phoenissae — E. P. Coleridge 1891 (PD); urn ...tlg0006.tlg015.perseus-eng2"),
    "euripides-orestes-coleridge": ("canonical-greekLit",
        "tlg0006/tlg016/tlg0006.tlg016.perseus-eng2.xml",
        "Euripides, Orestes — E. P. Coleridge 1891 (PD); urn ...tlg0006.tlg016.perseus-eng2"),
    "euripides-bacchae-buckley": ("canonical-greekLit",
        "tlg0006/tlg017/tlg0006.tlg017.perseus-eng2.xml",
        "Euripides, Bacchae — T. A. Buckley 1850 (PD); urn ...tlg0006.tlg017.perseus-eng2"),
    "euripides-iphigenia-aulis-coleridge": ("canonical-greekLit",
        "tlg0006/tlg018/tlg0006.tlg018.perseus-eng2.xml",
        "Euripides, Iphigenia in Aulis — E. P. Coleridge 1891 (PD); urn ...tlg0006.tlg018.perseus-eng2"),
    "euripides-rhesus-coleridge": ("canonical-greekLit",
        "tlg0006/tlg019/tlg0006.tlg019.perseus-eng3.xml",
        "Euripides, Rhesus — E. P. Coleridge 1906 (PD); urn ...tlg0006.tlg019.perseus-eng3"),
    # Aristophanes (Adler vol. 5), 2026-10-02: Clouds ONLY. Perseus has
    # English for two comedies. Clouds is W. J. Hickie (Bohn, 1853): PD, its
    # titleStmt names Hickie. Birds is deliberately NOT taken: its edition is
    # "Anonymous, ed. Eugene O'Neill Jr., The Complete Greek Drama, Random
    # House 1938", and a 1938 compilation's editing cannot be assumed PD
    # without checking its renewal -- a rights line we could not read here.
    "aristophanes-clouds-hickie": ("canonical-greekLit",
        "tlg0019/tlg003/tlg0019.tlg003.perseus-eng2.xml",
        "Aristophanes, Clouds — W. J. Hickie 1853 (PD); urn ...tlg0019.tlg003.perseus-eng2"),
    # Greek historians in English prose (Adler vols. 5-6 and beyond),
    # 2026-10-02. Rights line read per file (titleStmt translator, and the
    # licence line where the file has one). All PD in the US (published
    # before 1931) AND in life+70 countries: Godley d. 1925, Crawley d. 1893,
    # Brownson d. 1948, Miller d. 1949. Perseus TEI is CC BY-SA (rights block).
    # Herodotus and Thucydides are SECOND witnesses here: the Adler shelf
    # has Macaulay and Jowett from Gutenberg without born-in sections.
    # Xenophon's Memorabilia/Oeconomicus (Marchant d. 1960) and Symposium/
    # Apology (Todd d. 1973) are NOT taken: PD in the US, not yet in the UK.
    "herodotus-histories-godley": ("canonical-greekLit",
        "tlg0016/tlg001/tlg0016.tlg001.perseus-eng2.xml",
        "Herodotus, Histories — A. D. Godley 1920-25 (PD); urn ...tlg0016.tlg001.perseus-eng2"),
    "thucydides-history-crawley": ("canonical-greekLit",
        "tlg0003/tlg001/tlg0003.tlg001.perseus-eng6.xml",
        "Thucydides, History of the Peloponnesian War — Richard Crawley (Dent 1914; PD); urn ...tlg0003.tlg001.perseus-eng6"),
    "xenophon-anabasis-brownson": ("canonical-greekLit",
        "tlg0032/tlg006/tlg0032.tlg006.perseus-eng2.xml",
        "Xenophon, Anabasis — C. L. Brownson 1921-22 (PD); urn ...tlg0032.tlg006.perseus-eng2"),
    "xenophon-hellenica-brownson": ("canonical-greekLit",
        "tlg0032/tlg001/tlg0032.tlg001.perseus-eng2.xml",
        "Xenophon, Hellenica — C. L. Brownson 1918-21 (PD); urn ...tlg0032.tlg001.perseus-eng2"),
    "xenophon-cyropaedia-miller": ("canonical-greekLit",
        "tlg0032/tlg007/tlg0032.tlg007.perseus-eng2.xml",
        "Xenophon, Cyropaedia — Walter Miller 1914 (PD); urn ...tlg0032.tlg007.perseus-eng2"),
    # Plutarch's Parallel Lives, all 66 pieces (the Lives and Plutarch's own
    # Comparisons), Adler vol. 13, 2026-10-02. Bernadotte Perrin's Loeb
    # (1914-1926); the rights line of every one names Perrin. PD in the US
    # (before 1931) and in life+70 countries (Perrin d. 1920). A second
    # witness beside the Adler shelf's Dryden/Clough, with born-in chapter.
    # section. NOT the Moralia: Babbitt's later volumes are 1931 and after.
    "plutarch-theseus-perrin": ("canonical-greekLit",
        "tlg0007/tlg001/tlg0007.tlg001.perseus-eng3.xml",
        "Plutarch, Theseus — B. Perrin 1914 (PD); urn ...tlg0007.tlg001.perseus-eng3"),
    "plutarch-romulus-perrin": ("canonical-greekLit",
        "tlg0007/tlg002/tlg0007.tlg002.perseus-eng2.xml",
        "Plutarch, Romulus — B. Perrin 1914 (PD); urn ...tlg0007.tlg002.perseus-eng2"),
    "plutarch-comparison-theseus-romulus-perrin": ("canonical-greekLit",
        "tlg0007/tlg003/tlg0007.tlg003.perseus-eng2.xml",
        "Plutarch, Comparison of Theseus and Romulus — B. Perrin 1914 (PD); urn ...tlg0007.tlg003.perseus-eng2"),
    "plutarch-lycurgus-perrin": ("canonical-greekLit",
        "tlg0007/tlg004/tlg0007.tlg004.perseus-eng2.xml",
        "Plutarch, Lycurgus — B. Perrin 1914 (PD); urn ...tlg0007.tlg004.perseus-eng2"),
    "plutarch-numa-perrin": ("canonical-greekLit",
        "tlg0007/tlg005/tlg0007.tlg005.perseus-eng2.xml",
        "Plutarch, Numa — B. Perrin 1914 (PD); urn ...tlg0007.tlg005.perseus-eng2"),
    "plutarch-comparison-lycurgus-numa-perrin": ("canonical-greekLit",
        "tlg0007/tlg006/tlg0007.tlg006.perseus-eng2.xml",
        "Plutarch, Comparison of Lycurgus and Numa — B. Perrin 1914 (PD); urn ...tlg0007.tlg006.perseus-eng2"),
    "plutarch-solon-perrin": ("canonical-greekLit",
        "tlg0007/tlg007/tlg0007.tlg007.perseus-eng2.xml",
        "Plutarch, Solon — B. Perrin 1914 (PD); urn ...tlg0007.tlg007.perseus-eng2"),
    "plutarch-publicola-perrin": ("canonical-greekLit",
        "tlg0007/tlg008/tlg0007.tlg008.perseus-eng2.xml",
        "Plutarch, Publicola — B. Perrin 1914 (PD); urn ...tlg0007.tlg008.perseus-eng2"),
    "plutarch-comparison-solon-publicola-perrin": ("canonical-greekLit",
        "tlg0007/tlg009/tlg0007.tlg009.perseus-eng2.xml",
        "Plutarch, Comparison of Solon and Publicola — B. Perrin 1914 (PD); urn ...tlg0007.tlg009.perseus-eng2"),
    "plutarch-themistocles-perrin": ("canonical-greekLit",
        "tlg0007/tlg010/tlg0007.tlg010.perseus-eng2.xml",
        "Plutarch, Themistocles — B. Perrin 1914 (PD); urn ...tlg0007.tlg010.perseus-eng2"),
    "plutarch-camillus-perrin": ("canonical-greekLit",
        "tlg0007/tlg011/tlg0007.tlg011.perseus-eng2.xml",
        "Plutarch, Camillus — B. Perrin 1914 (PD); urn ...tlg0007.tlg011.perseus-eng2"),
    "plutarch-pericles-perrin": ("canonical-greekLit",
        "tlg0007/tlg012/tlg0007.tlg012.perseus-eng2.xml",
        "Plutarch, Pericles — B. Perrin 1916 (PD); urn ...tlg0007.tlg012.perseus-eng2"),
    "plutarch-fabius-maximus-perrin": ("canonical-greekLit",
        "tlg0007/tlg013/tlg0007.tlg013.perseus-eng2.xml",
        "Plutarch, Fabius Maximus — B. Perrin 1914 (PD); urn ...tlg0007.tlg013.perseus-eng2"),
    "plutarch-comparison-pericles-fabius-maximus-perrin": ("canonical-greekLit",
        "tlg0007/tlg014/tlg0007.tlg014.perseus-eng2.xml",
        "Plutarch, Comparison of Pericles and Fabius Maximus — B. Perrin 1916 (PD); urn ...tlg0007.tlg014.perseus-eng2"),
    "plutarch-alcibiades-perrin": ("canonical-greekLit",
        "tlg0007/tlg015/tlg0007.tlg015.perseus-eng2.xml",
        "Plutarch, Alcibiades — B. Perrin 1916 (PD); urn ...tlg0007.tlg015.perseus-eng2"),
    "plutarch-caius-marcius-coriolanus-perrin": ("canonical-greekLit",
        "tlg0007/tlg016/tlg0007.tlg016.perseus-eng2.xml",
        "Plutarch, Caius Marcius Coriolanus — B. Perrin 1916 (PD); urn ...tlg0007.tlg016.perseus-eng2"),
    "plutarch-comparison-alcibiades-coriolanus-perrin": ("canonical-greekLit",
        "tlg0007/tlg017/tlg0007.tlg017.perseus-eng2.xml",
        "Plutarch, Comparison of Alcibiades and Coriolanus — B. Perrin 1916 (PD); urn ...tlg0007.tlg017.perseus-eng2"),
    "plutarch-timoleon-perrin": ("canonical-greekLit",
        "tlg0007/tlg018/tlg0007.tlg018.perseus-eng2.xml",
        "Plutarch, Timoleon — B. Perrin 1918 (PD); urn ...tlg0007.tlg018.perseus-eng2"),
    "plutarch-aemilius-paulus-perrin": ("canonical-greekLit",
        "tlg0007/tlg019/tlg0007.tlg019.perseus-eng2.xml",
        "Plutarch, Aemilius Paulus — B. Perrin 1918 (PD); urn ...tlg0007.tlg019.perseus-eng2"),
    "plutarch-comparison-timoleon-aemilius-perrin": ("canonical-greekLit",
        "tlg0007/tlg020/tlg0007.tlg020.perseus-eng2.xml",
        "Plutarch, Comparison of Timoleon and Aemilius — B. Perrin 1918 (PD); urn ...tlg0007.tlg020.perseus-eng2"),
    "plutarch-pelopidas-perrin": ("canonical-greekLit",
        "tlg0007/tlg021/tlg0007.tlg021.perseus-eng2.xml",
        "Plutarch, Pelopidas — B. Perrin 1917 (PD); urn ...tlg0007.tlg021.perseus-eng2"),
    "plutarch-marcellus-perrin": ("canonical-greekLit",
        "tlg0007/tlg022/tlg0007.tlg022.perseus-eng2.xml",
        "Plutarch, Marcellus — B. Perrin 1917 (PD); urn ...tlg0007.tlg022.perseus-eng2"),
    "plutarch-comparison-pelopidas-marcellus-perrin": ("canonical-greekLit",
        "tlg0007/tlg023/tlg0007.tlg023.perseus-eng2.xml",
        "Plutarch, Comparison of Pelopidas and Marcellus — B. Perrin 1917 (PD); urn ...tlg0007.tlg023.perseus-eng2"),
    "plutarch-aristides-perrin": ("canonical-greekLit",
        "tlg0007/tlg024/tlg0007.tlg024.perseus-eng2.xml",
        "Plutarch, Aristides — B. Perrin 1914 (PD); urn ...tlg0007.tlg024.perseus-eng2"),
    "plutarch-marcus-cato-perrin": ("canonical-greekLit",
        "tlg0007/tlg025/tlg0007.tlg025.perseus-eng2.xml",
        "Plutarch, Marcus Cato — B. Perrin 1914 (PD); urn ...tlg0007.tlg025.perseus-eng2"),
    "plutarch-comparison-aristides-marcus-cato-perrin": ("canonical-greekLit",
        "tlg0007/tlg026/tlg0007.tlg026.perseus-eng2.xml",
        "Plutarch, Comparison of Aristides and Marcus Cato — B. Perrin 1914 (PD); urn ...tlg0007.tlg026.perseus-eng2"),
    "plutarch-philopoemen-perrin": ("canonical-greekLit",
        "tlg0007/tlg027/tlg0007.tlg027.perseus-eng2.xml",
        "Plutarch, Philopoemen — B. Perrin 1921 (PD); urn ...tlg0007.tlg027.perseus-eng2"),
    "plutarch-titus-flamininus-perrin": ("canonical-greekLit",
        "tlg0007/tlg028/tlg0007.tlg028.perseus-eng2.xml",
        "Plutarch, Titus Flamininus — B. Perrin 1921 (PD); urn ...tlg0007.tlg028.perseus-eng2"),
    "plutarch-comparison-philopoemen-titus-perrin": ("canonical-greekLit",
        "tlg0007/tlg029/tlg0007.tlg029.perseus-eng2.xml",
        "Plutarch, Comparison of Philopoemen and Titus — B. Perrin 1921 (PD); urn ...tlg0007.tlg029.perseus-eng2"),
    "plutarch-pyrrhus-perrin": ("canonical-greekLit",
        "tlg0007/tlg030/tlg0007.tlg030.perseus-eng2.xml",
        "Plutarch, Pyrrhus — B. Perrin 1920 (PD); urn ...tlg0007.tlg030.perseus-eng2"),
    "plutarch-caius-marius-perrin": ("canonical-greekLit",
        "tlg0007/tlg031/tlg0007.tlg031.perseus-eng2.xml",
        "Plutarch, Caius Marius — B. Perrin 1920 (PD); urn ...tlg0007.tlg031.perseus-eng2"),
    "plutarch-lysander-perrin": ("canonical-greekLit",
        "tlg0007/tlg032/tlg0007.tlg032.perseus-eng2.xml",
        "Plutarch, Lysander — B. Perrin 1916 (PD); urn ...tlg0007.tlg032.perseus-eng2"),
    "plutarch-sulla-perrin": ("canonical-greekLit",
        "tlg0007/tlg033/tlg0007.tlg033.perseus-eng2.xml",
        "Plutarch, Sulla — B. Perrin 1916 (PD); urn ...tlg0007.tlg033.perseus-eng2"),
    "plutarch-comparison-lysander-sulla-perrin": ("canonical-greekLit",
        "tlg0007/tlg034/tlg0007.tlg034.perseus-eng2.xml",
        "Plutarch, Comparison of Lysander and Sulla — B. Perrin 1916 (PD); urn ...tlg0007.tlg034.perseus-eng2"),
    "plutarch-cimon-perrin": ("canonical-greekLit",
        "tlg0007/tlg035/tlg0007.tlg035.perseus-eng2.xml",
        "Plutarch, Cimon — B. Perrin 1914 (PD); urn ...tlg0007.tlg035.perseus-eng2"),
    "plutarch-lucullus-perrin": ("canonical-greekLit",
        "tlg0007/tlg036/tlg0007.tlg036.perseus-eng2.xml",
        "Plutarch, Lucullus — B. Perrin 1914 (PD); urn ...tlg0007.tlg036.perseus-eng2"),
    "plutarch-comparison-lucullus-cimon-perrin": ("canonical-greekLit",
        "tlg0007/tlg037/tlg0007.tlg037.perseus-eng2.xml",
        "Plutarch, Comparison of Lucullus and Cimon — B. Perrin 1914 (PD); urn ...tlg0007.tlg037.perseus-eng2"),
    "plutarch-nicias-perrin": ("canonical-greekLit",
        "tlg0007/tlg038/tlg0007.tlg038.perseus-eng2.xml",
        "Plutarch, Nicias — B. Perrin 1914 (PD); urn ...tlg0007.tlg038.perseus-eng2"),
    "plutarch-crassus-perrin": ("canonical-greekLit",
        "tlg0007/tlg039/tlg0007.tlg039.perseus-eng2.xml",
        "Plutarch, Crassus — B. Perrin 1914 (PD); urn ...tlg0007.tlg039.perseus-eng2"),
    "plutarch-comparison-nicias-crassus-perrin": ("canonical-greekLit",
        "tlg0007/tlg040/tlg0007.tlg040.perseus-eng2.xml",
        "Plutarch, Comparison of Nicias and Crassus — B. Perrin 1914 (PD); urn ...tlg0007.tlg040.perseus-eng2"),
    "plutarch-eumenes-perrin": ("canonical-greekLit",
        "tlg0007/tlg041/tlg0007.tlg041.perseus-eng2.xml",
        "Plutarch, Eumenes — B. Perrin 1919 (PD); urn ...tlg0007.tlg041.perseus-eng2"),
    "plutarch-sertorius-perrin": ("canonical-greekLit",
        "tlg0007/tlg042/tlg0007.tlg042.perseus-eng2.xml",
        "Plutarch, Sertorius — B. Perrin 1919 (PD); urn ...tlg0007.tlg042.perseus-eng2"),
    "plutarch-comparison-sertorius-eumenes-perrin": ("canonical-greekLit",
        "tlg0007/tlg043/tlg0007.tlg043.perseus-eng2.xml",
        "Plutarch, Comparison of Sertorius and Eumenes — B. Perrin 1919 (PD); urn ...tlg0007.tlg043.perseus-eng2"),
    "plutarch-agesilaus-perrin": ("canonical-greekLit",
        "tlg0007/tlg044/tlg0007.tlg044.perseus-eng2.xml",
        "Plutarch, Agesilaus — B. Perrin 1917 (PD); urn ...tlg0007.tlg044.perseus-eng2"),
    "plutarch-pompey-perrin": ("canonical-greekLit",
        "tlg0007/tlg045/tlg0007.tlg045.perseus-eng2.xml",
        "Plutarch, Pompey — B. Perrin 1917 (PD); urn ...tlg0007.tlg045.perseus-eng2"),
    "plutarch-comparison-agesilaus-pompey-perrin": ("canonical-greekLit",
        "tlg0007/tlg046/tlg0007.tlg046.perseus-eng2.xml",
        "Plutarch, Comparison of Agesilaus and Pompey — B. Perrin 1917 (PD); urn ...tlg0007.tlg046.perseus-eng2"),
    "plutarch-alexander-perrin": ("canonical-greekLit",
        "tlg0007/tlg047/tlg0007.tlg047.perseus-eng2.xml",
        "Plutarch, Alexander — B. Perrin 1919 (PD); urn ...tlg0007.tlg047.perseus-eng2"),
    "plutarch-caesar-perrin": ("canonical-greekLit",
        "tlg0007/tlg048/tlg0007.tlg048.perseus-eng2.xml",
        "Plutarch, Caesar — B. Perrin 1919 (PD); urn ...tlg0007.tlg048.perseus-eng2"),
    "plutarch-phocion-perrin": ("canonical-greekLit",
        "tlg0007/tlg049/tlg0007.tlg049.perseus-eng2.xml",
        "Plutarch, Phocion — B. Perrin 1919 (PD); urn ...tlg0007.tlg049.perseus-eng2"),
    "plutarch-cato-the-younger-perrin": ("canonical-greekLit",
        "tlg0007/tlg050/tlg0007.tlg050.perseus-eng2.xml",
        "Plutarch, Cato the Younger — B. Perrin 1919 (PD); urn ...tlg0007.tlg050.perseus-eng2"),
    "plutarch-agis-cleomenes-perrin": ("canonical-greekLit",
        "tlg0007/tlg051/tlg0007.tlg051.perseus-eng1.xml",
        "Plutarch, Agis and Cleomenes — B. Perrin 1921 (PD); urn ...tlg0007.tlg051.perseus-eng1"),
    "plutarch-tiberius-caius-gracchus-perrin": ("canonical-greekLit",
        "tlg0007/tlg052/tlg0007.tlg052.perseus-eng1.xml",
        "Plutarch, Tiberius and Caius Gracchus — B. Perrin 1921 (PD); urn ...tlg0007.tlg052.perseus-eng1"),
    "plutarch-comparison-agis-cleomenes-the-gracchi-perrin": ("canonical-greekLit",
        "tlg0007/tlg053/tlg0007.tlg053.perseus-eng2.xml",
        "Plutarch, Comparison of Agis and Cleomenes and the Gracchi — B. Perrin 1921 (PD); urn ...tlg0007.tlg053.perseus-eng2"),
    "plutarch-demosthenes-perrin": ("canonical-greekLit",
        "tlg0007/tlg054/tlg0007.tlg054.perseus-eng2.xml",
        "Plutarch, Demosthenes — B. Perrin 1919 (PD); urn ...tlg0007.tlg054.perseus-eng2"),
    "plutarch-cicero-perrin": ("canonical-greekLit",
        "tlg0007/tlg055/tlg0007.tlg055.perseus-eng2.xml",
        "Plutarch, Cicero — B. Perrin 1919 (PD); urn ...tlg0007.tlg055.perseus-eng2"),
    "plutarch-comparison-demosthenes-cicero-perrin": ("canonical-greekLit",
        "tlg0007/tlg056/tlg0007.tlg056.perseus-eng2.xml",
        "Plutarch, Comparison of Demosthenes and Cicero — B. Perrin 1919 (PD); urn ...tlg0007.tlg056.perseus-eng2"),
    "plutarch-demetrius-perrin": ("canonical-greekLit",
        "tlg0007/tlg057/tlg0007.tlg057.perseus-eng2.xml",
        "Plutarch, Demetrius — B. Perrin 1920 (PD); urn ...tlg0007.tlg057.perseus-eng2"),
    "plutarch-antony-perrin": ("canonical-greekLit",
        "tlg0007/tlg058/tlg0007.tlg058.perseus-eng2.xml",
        "Plutarch, Antony — B. Perrin 1920 (PD); urn ...tlg0007.tlg058.perseus-eng2"),
    "plutarch-comparison-demetrius-antony-perrin": ("canonical-greekLit",
        "tlg0007/tlg059/tlg0007.tlg059.perseus-eng2.xml",
        "Plutarch, Comparison of Demetrius and Antony — B. Perrin 1920 (PD); urn ...tlg0007.tlg059.perseus-eng2"),
    "plutarch-dion-perrin": ("canonical-greekLit",
        "tlg0007/tlg060/tlg0007.tlg060.perseus-eng2.xml",
        "Plutarch, Dion — B. Perrin 1918 (PD); urn ...tlg0007.tlg060.perseus-eng2"),
    "plutarch-brutus-perrin": ("canonical-greekLit",
        "tlg0007/tlg061/tlg0007.tlg061.perseus-eng2.xml",
        "Plutarch, Brutus — B. Perrin 1918 (PD); urn ...tlg0007.tlg061.perseus-eng2"),
    "plutarch-comparison-dion-brutus-perrin": ("canonical-greekLit",
        "tlg0007/tlg062/tlg0007.tlg062.perseus-eng2.xml",
        "Plutarch, Comparison of Dion and Brutus — B. Perrin 1918 (PD); urn ...tlg0007.tlg062.perseus-eng2"),
    "plutarch-aratus-perrin": ("canonical-greekLit",
        "tlg0007/tlg063/tlg0007.tlg063.perseus-eng2.xml",
        "Plutarch, Aratus — B. Perrin 1926 (PD); urn ...tlg0007.tlg063.perseus-eng2"),
    "plutarch-artaxerxes-perrin": ("canonical-greekLit",
        "tlg0007/tlg064/tlg0007.tlg064.perseus-eng2.xml",
        "Plutarch, Artaxerxes — B. Perrin 1926 (PD); urn ...tlg0007.tlg064.perseus-eng2"),
    "plutarch-galba-perrin": ("canonical-greekLit",
        "tlg0007/tlg065/tlg0007.tlg065.perseus-eng2.xml",
        "Plutarch, Galba — B. Perrin 1926 (PD); urn ...tlg0007.tlg065.perseus-eng2"),
    "plutarch-otho-perrin": ("canonical-greekLit",
        "tlg0007/tlg066/tlg0007.tlg066.perseus-eng2.xml",
        "Plutarch, Otho — B. Perrin 1926 (PD); urn ...tlg0007.tlg066.perseus-eng2"),
    # More Greek historians and a geographer, 2026-10-02. Rights line read
    # per file; all PD everywhere, long dead translators: Shuckburgh (1889,
    # d. 1906), Hamilton &
    # Falconer (Bohn 1854-57). Strabo is eng4, the complete Bohn version;
    # eng3 (H. L. Jones, Loeb) covers only books 6-14. NOT taken: Pausanias
    # (W. H. S. Jones d. 1963, not yet PD in the UK). Josephus (Whiston) is
    # PR #8's build_josephus.py, aligned to Niese: not here, one owner per slug.
    "polybius-histories-shuckburgh": ("canonical-greekLit",
        "tlg0543/tlg001/tlg0543.tlg001.perseus-eng2.xml",
        "Polybius, Histories — E. S. Shuckburgh 1889 (PD); urn ...tlg0543.tlg001.perseus-eng2"),
    "strabo-geography-hamilton": ("canonical-greekLit",
        "tlg0099/tlg001/tlg0099.tlg001.perseus-eng4.xml",
        "Strabo, Geography — H. C. Hamilton & W. Falconer 1854-57 (PD); urn ...tlg0099.tlg001.perseus-eng4"),
    # Mythography, philosophers' lives, Stoics, an orator. 2026-10-02.
    # Rights line read per file. PD in the US and in life+70 countries:
    # Frazer (1921, d. 1941), Hicks (1925, d. 1929), Higginson (1890,
    # d. 1911), C. D. Adams (1919, d. 1938; Perseus keyed it from the 1958
    # reprint of the 1919 Loeb, which adds no new translation).
    "apollodorus-library-frazer": ("canonical-greekLit",
        "tlg0548/tlg001/tlg0548.tlg001.perseus-eng2.xml",
        "Apollodorus, Library — J. G. Frazer 1921 (PD); urn ...tlg0548.tlg001.perseus-eng2"),
    "apollodorus-epitome-frazer": ("canonical-greekLit",
        "tlg0548/tlg002/tlg0548.tlg002.perseus-eng2.xml",
        "Apollodorus, Epitome — J. G. Frazer 1921 (PD); urn ...tlg0548.tlg002.perseus-eng2"),
    "diogenes-laertius-lives-hicks": ("canonical-greekLit",
        "tlg0004/tlg001/tlg0004.tlg001.perseus-eng2.xml",
        "Diogenes Laertius, Lives of Eminent Philosophers — R. D. Hicks 1925 (PD); urn ...tlg0004.tlg001.perseus-eng2"),
    "epictetus-discourses-higginson": ("canonical-greekLit",
        "tlg0557/tlg001/tlg0557.tlg001.perseus-eng4.xml",
        "Epictetus, Discourses — T. W. Higginson 1890 (PD); urn ...tlg0557.tlg001.perseus-eng4"),
    "epictetus-handbook-higginson": ("canonical-greekLit",
        "tlg0557/tlg002/tlg0557.tlg002.perseus-eng4.xml",
        "Epictetus, Handbook (Enchiridion) — T. W. Higginson 1890 (PD); urn ...tlg0557.tlg002.perseus-eng4"),
    "aeschines-timarchus-adams": ("canonical-greekLit",
        "tlg0026/tlg001/tlg0026.tlg001.perseus-eng2.xml",
        "Aeschines, Against Timarchus — C. D. Adams 1919 (PD); urn ...tlg0026.tlg001.perseus-eng2"),
    "aeschines-embassy-adams": ("canonical-greekLit",
        "tlg0026/tlg002/tlg0026.tlg002.perseus-eng2.xml",
        "Aeschines, On the Embassy — C. D. Adams 1919 (PD); urn ...tlg0026.tlg002.perseus-eng2"),
    "aeschines-ctesiphon-adams": ("canonical-greekLit",
        "tlg0026/tlg003/tlg0026.tlg003.perseus-eng2.xml",
        "Aeschines, Against Ctesiphon — C. D. Adams 1919 (PD); urn ...tlg0026.tlg003.perseus-eng2"),
    # Latin prose, from canonical-latinLit. Every translator died before 1955
    # and every edition predates 1931: McDevitte & Bohn (Bohn 1869), Peskett
    # (1914, d. 1924), Church (d. 1912) & Brodribb (d. 1905) 1864-77,
    # Thomson (d. 1803) revised by J. E. Reed (1883: an adult reviser of 1883
    # would have had to live past ninety to still be in copyright anywhere).
    # Perseus keyed Tacitus from the Modern Library's 1942 reprint of
    # Church & Brodribb: the translation is the PD one; the reprint's
    # marginal headings may be its own, and are kept apart (see the rights
    # note on each Tacitus book).
    "caesar-gallic-war-mcdevitte": ("canonical-latinLit",
        "phi0448/phi001/phi0448.phi001.perseus-eng2.xml",
        "Caesar, Gallic War — W. A. McDevitte & W. S. Bohn 1869 (PD); urn ...phi0448.phi001.perseus-eng2"),
    "caesar-civil-war-peskett": ("canonical-latinLit",
        "phi0448/phi002/phi0448.phi002.perseus-eng2.xml",
        "Caesar, Civil War — A. G. Peskett 1914 (PD); urn ...phi0448.phi002.perseus-eng2"),
    "tacitus-agricola-church": ("canonical-latinLit",
        "phi1351/phi001/phi1351.phi001.perseus-eng2.xml",
        "Tacitus, Agricola — A. J. Church & W. J. Brodribb 1868 (PD); urn ...phi1351.phi001.perseus-eng2"),
    "tacitus-germania-church": ("canonical-latinLit",
        "phi1351/phi002/phi1351.phi002.perseus-eng1.xml",
        "Tacitus, Germania — A. J. Church & W. J. Brodribb 1868 (PD); urn ...phi1351.phi002.perseus-eng1"),
    "tacitus-dialogus-church": ("canonical-latinLit",
        "phi1351/phi003/phi1351.phi003.perseus-eng1.xml",
        "Tacitus, Dialogue on Oratory — A. J. Church & W. J. Brodribb 1877 (PD); urn ...phi1351.phi003.perseus-eng1"),
    "tacitus-histories-church": ("canonical-latinLit",
        "phi1351/phi004/phi1351.phi004.perseus-eng1.xml",
        "Tacitus, Histories — A. J. Church & W. J. Brodribb 1864 (PD); urn ...phi1351.phi004.perseus-eng1"),
    "tacitus-annals-church": ("canonical-latinLit",
        "phi1351/phi005/phi1351.phi005.perseus-eng1.xml",
        "Tacitus, Annals — A. J. Church & W. J. Brodribb 1869 (PD); urn ...phi1351.phi005.perseus-eng1"),
    "suetonius-julius-thomson": ("canonical-latinLit",
        "phi1348/abo011/phi1348.abo011.perseus-eng2.xml",
        "Suetonius, Julius — Alexander Thomson, rev. J. E. Reed 1883 (PD); urn ...phi1348.abo011.perseus-eng2"),
    "suetonius-augustus-thomson": ("canonical-latinLit",
        "phi1348/abo012/phi1348.abo012.perseus-eng2.xml",
        "Suetonius, Augustus — Alexander Thomson, rev. J. E. Reed 1883 (PD); urn ...phi1348.abo012.perseus-eng2"),
    "suetonius-tiberius-thomson": ("canonical-latinLit",
        "phi1348/abo013/phi1348.abo013.perseus-eng2.xml",
        "Suetonius, Tiberius — Alexander Thomson, rev. J. E. Reed 1883 (PD); urn ...phi1348.abo013.perseus-eng2"),
    "suetonius-caligula-thomson": ("canonical-latinLit",
        "phi1348/abo014/phi1348.abo014.perseus-eng2.xml",
        "Suetonius, Caligula — Alexander Thomson, rev. J. E. Reed 1883 (PD); urn ...phi1348.abo014.perseus-eng2"),
    "suetonius-claudius-thomson": ("canonical-latinLit",
        "phi1348/abo015/phi1348.abo015.perseus-eng2.xml",
        "Suetonius, Claudius — Alexander Thomson, rev. J. E. Reed 1883 (PD); urn ...phi1348.abo015.perseus-eng2"),
    "suetonius-nero-thomson": ("canonical-latinLit",
        "phi1348/abo016/phi1348.abo016.perseus-eng2.xml",
        "Suetonius, Nero — Alexander Thomson, rev. J. E. Reed 1883 (PD); urn ...phi1348.abo016.perseus-eng2"),
    "suetonius-galba-thomson": ("canonical-latinLit",
        "phi1348/abo017/phi1348.abo017.perseus-eng2.xml",
        "Suetonius, Galba — Alexander Thomson, rev. J. E. Reed 1883 (PD); urn ...phi1348.abo017.perseus-eng2"),
    "suetonius-otho-thomson": ("canonical-latinLit",
        "phi1348/abo018/phi1348.abo018.perseus-eng2.xml",
        "Suetonius, Otho — Alexander Thomson, rev. J. E. Reed 1883 (PD); urn ...phi1348.abo018.perseus-eng2"),
    "suetonius-vitellius-thomson": ("canonical-latinLit",
        "phi1348/abo019/phi1348.abo019.perseus-eng2.xml",
        "Suetonius, Vitellius — Alexander Thomson, rev. J. E. Reed 1883 (PD); urn ...phi1348.abo019.perseus-eng2"),
    "suetonius-vespasian-thomson": ("canonical-latinLit",
        "phi1348/abo020/phi1348.abo020.perseus-eng2.xml",
        "Suetonius, Vespasian — Alexander Thomson, rev. J. E. Reed 1883 (PD); urn ...phi1348.abo020.perseus-eng2"),
    "suetonius-titus-thomson": ("canonical-latinLit",
        "phi1348/abo021/phi1348.abo021.perseus-eng2.xml",
        "Suetonius, Titus — Alexander Thomson, rev. J. E. Reed 1883 (PD); urn ...phi1348.abo021.perseus-eng2"),
    "suetonius-domitian-thomson": ("canonical-latinLit",
        "phi1348/abo022/phi1348.abo022.perseus-eng2.xml",
        "Suetonius, Domitian — Alexander Thomson, rev. J. E. Reed 1883 (PD); urn ...phi1348.abo022.perseus-eng2"),
    # Cicero, Sallust, Vitruvius, Quintilian, Seneca. Translators all died
    # before 1955, editions all before 1931: Yonge (d. 1891), Falconer
    # (d. 1927), Walter Miller (d. 1949), J. S. Watson (d. 1884), Morgan
    # (d. 1910), H. E. Butler (d. 1951), Rouse (d. 1950).
    "cicero-quinctius-yonge": ("canonical-latinLit",
        "phi0474/phi001/phi0474.phi001.perseus-eng2.xml",
        "Cicero, For Publius Quinctius — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi001.perseus-eng2"),
    "cicero-roscius-amerinus-yonge": ("canonical-latinLit",
        "phi0474/phi002/phi0474.phi002.perseus-eng2.xml",
        "Cicero, For Sextus Roscius of Ameria — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi002.perseus-eng2"),
    "cicero-roscius-comoedus-yonge": ("canonical-latinLit",
        "phi0474/phi003/phi0474.phi003.perseus-eng2.xml",
        "Cicero, For Quintus Roscius the Actor — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi003.perseus-eng2"),
    "cicero-divinatio-caecilium-yonge": ("canonical-latinLit",
        "phi0474/phi004/phi0474.phi004.perseus-eng2.xml",
        "Cicero, Against Quintus Caecilius — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi004.perseus-eng2"),
    "cicero-verrines-yonge": ("canonical-latinLit",
        "phi0474/phi005/phi0474.phi005.perseus-eng2.xml",
        "Cicero, Against Verres — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi005.perseus-eng2"),
    "cicero-tullius-yonge": ("canonical-latinLit",
        "phi0474/phi006/phi0474.phi006.perseus-eng2.xml",
        "Cicero, For Marcus Tullius — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi006.perseus-eng2"),
    "cicero-fonteius-yonge": ("canonical-latinLit",
        "phi0474/phi007/phi0474.phi007.perseus-eng2.xml",
        "Cicero, For Marcus Fonteius — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi007.perseus-eng2"),
    "cicero-caecina-yonge": ("canonical-latinLit",
        "phi0474/phi008/phi0474.phi008.perseus-eng2.xml",
        "Cicero, For Aulus Caecina — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi008.perseus-eng2"),
    "cicero-manilian-law-yonge": ("canonical-latinLit",
        "phi0474/phi009/phi0474.phi009.perseus-eng2.xml",
        "Cicero, On the Manilian Law — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi009.perseus-eng2"),
    "cicero-cluentius-yonge": ("canonical-latinLit",
        "phi0474/phi010/phi0474.phi010.perseus-eng2.xml",
        "Cicero, For Aulus Cluentius — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi010.perseus-eng2"),
    "cicero-agrarian-law-yonge": ("canonical-latinLit",
        "phi0474/phi011/phi0474.phi011.perseus-eng2.xml",
        "Cicero, On the Agrarian Law — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi011.perseus-eng2"),
    "cicero-rabirius-yonge": ("canonical-latinLit",
        "phi0474/phi012/phi0474.phi012.perseus-eng3.xml",
        "Cicero, For Gaius Rabirius — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi012.perseus-eng3"),
    "cicero-catiline-yonge": ("canonical-latinLit",
        "phi0474/phi013/phi0474.phi013.perseus-eng2.xml",
        "Cicero, Against Catiline — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi013.perseus-eng2"),
    "cicero-murena-yonge": ("canonical-latinLit",
        "phi0474/phi014/phi0474.phi014.perseus-eng2.xml",
        "Cicero, For Lucius Murena — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi014.perseus-eng2"),
    "cicero-sulla-yonge": ("canonical-latinLit",
        "phi0474/phi015/phi0474.phi015.perseus-eng2.xml",
        "Cicero, For Publius Sulla — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi015.perseus-eng2"),
    "cicero-archias-yonge": ("canonical-latinLit",
        "phi0474/phi016/phi0474.phi016.perseus-eng2.xml",
        "Cicero, For Archias — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi016.perseus-eng2"),
    "cicero-flaccus-yonge": ("canonical-latinLit",
        "phi0474/phi017/phi0474.phi017.perseus-eng2.xml",
        "Cicero, For Lucius Flaccus — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi017.perseus-eng2"),
    "cicero-post-reditum-quirites-yonge": ("canonical-latinLit",
        "phi0474/phi018/phi0474.phi018.perseus-eng2.xml",
        "Cicero, To the Citizens after his Return — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi018.perseus-eng2"),
    "cicero-post-reditum-senatu-yonge": ("canonical-latinLit",
        "phi0474/phi019/phi0474.phi019.perseus-eng2.xml",
        "Cicero, In the Senate after his Return — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi019.perseus-eng2"),
    "cicero-philippics-yonge": ("canonical-latinLit",
        "phi0474/phi035/phi0474.phi035.perseus-eng1.xml",
        "Cicero, Philippics — C. D. Yonge (Bohn, 1856; d. 1891) (PD); urn ...phi0474.phi035.perseus-eng1"),
    "cicero-de-senectute-falconer": ("canonical-latinLit",
        "phi0474/phi051/phi0474.phi051.perseus-eng1.xml",
        "Cicero, On Old Age — W. A. Falconer (Loeb, 1923; d. 1927) (PD); urn ...phi0474.phi051.perseus-eng1"),
    "cicero-de-amicitia-falconer": ("canonical-latinLit",
        "phi0474/phi052/phi0474.phi052.perseus-eng2.xml",
        "Cicero, On Friendship — W. A. Falconer (Loeb, 1923; d. 1927) (PD); urn ...phi0474.phi052.perseus-eng2"),
    "cicero-de-divinatione-falconer": ("canonical-latinLit",
        "phi0474/phi053/phi0474.phi053.perseus-eng1.xml",
        "Cicero, On Divination — W. A. Falconer (Loeb, 1923; d. 1927) (PD); urn ...phi0474.phi053.perseus-eng1"),
    "cicero-de-officiis-miller": ("canonical-latinLit",
        "phi0474/phi055/phi0474.phi055.perseus-eng1.xml",
        "Cicero, On Duties — Walter Miller (Loeb, 1913; d. 1949) (PD); urn ...phi0474.phi055.perseus-eng1"),
    "sallust-catiline-watson": ("canonical-latinLit",
        "phi0631/phi001/phi0631.phi001.perseus-eng2.xml",
        "Sallust, Conspiracy of Catiline — J. S. Watson (1899 printing; d. 1884) (PD); urn ...phi0631.phi001.perseus-eng2"),
    "sallust-jugurthine-war-watson": ("canonical-latinLit",
        "phi0631/phi002/phi0631.phi002.perseus-eng2.xml",
        "Sallust, The Jugurthine War — J. S. Watson (1899 printing; d. 1884) (PD); urn ...phi0631.phi002.perseus-eng2"),
    "vitruvius-architecture-morgan": ("canonical-latinLit",
        "phi1056/phi001/phi1056.phi001.perseus-eng2.xml",
        "Vitruvius, The Ten Books on Architecture — M. H. Morgan (1914; d. 1910) (PD); urn ...phi1056.phi001.perseus-eng2"),
    "quintilian-institutio-butler": ("canonical-latinLit",
        "phi1002/phi001/phi1002.phi001.perseus-eng2.xml",
        "Quintilian, Institutio Oratoria — H. E. Butler (Loeb, 1920-22; d. 1951) (PD); urn ...phi1002.phi001.perseus-eng2"),
    "seneca-apocolocyntosis-rouse": ("canonical-latinLit",
        "phi1017/phi011/phi1017.phi011.perseus-eng2.xml",
        "Seneca, Apocolocyntosis — W. H. D. Rouse (Loeb, 1913; d. 1950) (PD); urn ...phi1017.phi011.perseus-eng2"),
    # Cicero's letters in Shuckburgh's chronological translation (Bell,
    # 1899-1900; E. S. Shuckburgh d. 1906). Perseus splits his one series
    # into four files; see TEI_LETTERS in structure_texts.py.
    "cicero-letters-friends-shuckburgh": ("canonical-latinLit",
        "phi0474/phi056/phi0474.phi056.perseus-eng1.xml",
        "Cicero, Letters to his Friends — E. S. Shuckburgh 1899-1900 (PD); urn ...phi0474.phi056.perseus-eng1"),
    "cicero-letters-atticus-shuckburgh": ("canonical-latinLit",
        "phi0474/phi057/phi0474.phi057.perseus-eng1.xml",
        "Cicero, Letters to Atticus — E. S. Shuckburgh 1899-1900 (PD); urn ...phi0474.phi057.perseus-eng1"),
    "cicero-letters-quintus-shuckburgh": ("canonical-latinLit",
        "phi0474/phi058/phi0474.phi058.perseus-eng1.xml",
        "Cicero, Letters to his brother Quintus — E. S. Shuckburgh 1899-1900 (PD); urn ...phi0474.phi058.perseus-eng1"),
    "cicero-letters-brutus-shuckburgh": ("canonical-latinLit",
        "phi0474/phi059/phi0474.phi059.perseus-eng1.xml",
        "Cicero, Letters to Brutus — E. S. Shuckburgh 1899-1900 (PD); urn ...phi0474.phi059.perseus-eng1"),
    # Lucian in the Fowlers' translation (Clarendon, 1905; H. W. Fowler
    # d. 1933, F. G. Fowler d. 1918): all 63 pieces Perseus has in it. Not
    # taken: Harmon's Loeb volumes after 1930, Kilburn (1959), MacLeod (1961).
    "lucian-phalaris-fowler": ("canonical-greekLit",
        "tlg0062/tlg001/tlg0062.tlg001.perseus-eng4.xml",
        "Lucian, Phalaris, I — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg001.perseus-eng4"),
    "lucian-bacchus-fowler": ("canonical-greekLit",
        "tlg0062/tlg003/tlg0062.tlg003.perseus-eng4.xml",
        "Lucian, Dionysus, an Introductory Lecture — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg003.perseus-eng4"),
    "lucian-hercules-fowler": ("canonical-greekLit",
        "tlg0062/tlg004/tlg0062.tlg004.perseus-eng4.xml",
        "Lucian, Heracles, an Introductory Lecture — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg004.perseus-eng4"),
    "lucian-electrum-fowler": ("canonical-greekLit",
        "tlg0062/tlg005/tlg0062.tlg005.perseus-eng4.xml",
        "Lucian, Swans and Amber — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg005.perseus-eng4"),
    "lucian-muscae-encomium-fowler": ("canonical-greekLit",
        "tlg0062/tlg006/tlg0062.tlg006.perseus-eng4.xml",
        "Lucian, The Fly, an Appreciation — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg006.perseus-eng4"),
    "lucian-nigrinus-fowler": ("canonical-greekLit",
        "tlg0062/tlg007/tlg0062.tlg007.perseus-eng4.xml",
        "Lucian, Nigrinus — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg007.perseus-eng4"),
    "lucian-demonax-fowler": ("canonical-greekLit",
        "tlg0062/tlg008/tlg0062.tlg008.perseus-eng4.xml",
        "Lucian, Life of Demonax — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg008.perseus-eng4"),
    "lucian-de-domo-fowler": ("canonical-greekLit",
        "tlg0062/tlg009/tlg0062.tlg009.perseus-eng4.xml",
        "Lucian, The Hall — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg009.perseus-eng4"),
    "lucian-patriae-encomium-fowler": ("canonical-greekLit",
        "tlg0062/tlg010/tlg0062.tlg010.perseus-eng4.xml",
        "Lucian, Patriotism — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg010.perseus-eng4"),
    "lucian-verae-historiae-fowler": ("canonical-greekLit",
        "tlg0062/tlg012/tlg0062.tlg012.perseus-eng4.xml",
        "Lucian, The True History — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg012.perseus-eng4"),
    "lucian-calumniae-non-temere-credundum-fowler": ("canonical-greekLit",
        "tlg0062/tlg013/tlg0062.tlg013.perseus-eng4.xml",
        "Lucian, Slander, a Warning — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg013.perseus-eng4"),
    "lucian-judicium-vocalium-fowler": ("canonical-greekLit",
        "tlg0062/tlg014/tlg0062.tlg014.perseus-eng4.xml",
        "Lucian, Trial in the Court of Vowels — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg014.perseus-eng4"),
    "lucian-symposium-fowler": ("canonical-greekLit",
        "tlg0062/tlg015/tlg0062.tlg015.perseus-eng4.xml",
        "Lucian, A Feast of Lapithae — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg015.perseus-eng4"),
    "lucian-cataplus-fowler": ("canonical-greekLit",
        "tlg0062/tlg016/tlg0062.tlg016.perseus-eng4.xml",
        "Lucian, Voyage To the Lower World — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg016.perseus-eng4"),
    "lucian-juppiter-confutatus-fowler": ("canonical-greekLit",
        "tlg0062/tlg017/tlg0062.tlg017.perseus-eng4.xml",
        "Lucian, Zeus Cross-examined — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg017.perseus-eng4"),
    "lucian-juppiter-tragoedus-fowler": ("canonical-greekLit",
        "tlg0062/tlg018/tlg0062.tlg018.perseus-eng4.xml",
        "Lucian, Zeus Tragoedus — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg018.perseus-eng4"),
    "lucian-gallus-fowler": ("canonical-greekLit",
        "tlg0062/tlg019/tlg0062.tlg019.perseus-eng4.xml",
        "Lucian, The Cock — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg019.perseus-eng4"),
    "lucian-prometheus-fowler": ("canonical-greekLit",
        "tlg0062/tlg020/tlg0062.tlg020.perseus-eng4.xml",
        "Lucian, Prometheus on Caucasus — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg020.perseus-eng4"),
    "lucian-icaromenippus-fowler": ("canonical-greekLit",
        "tlg0062/tlg021/tlg0062.tlg021.perseus-eng4.xml",
        "Lucian, Icaromenippus, an Aerial Expedition — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg021.perseus-eng4"),
    "lucian-timon-fowler": ("canonical-greekLit",
        "tlg0062/tlg022/tlg0062.tlg022.perseus-eng4.xml",
        "Lucian, Timon the Misanthrope — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg022.perseus-eng4"),
    "lucian-contemplantes-fowler": ("canonical-greekLit",
        "tlg0062/tlg023/tlg0062.tlg023.perseus-eng4.xml",
        "Lucian, Charon — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg023.perseus-eng4"),
    "lucian-vitarum-auctio-fowler": ("canonical-greekLit",
        "tlg0062/tlg024/tlg0062.tlg024.perseus-eng4.xml",
        "Lucian, Sale of Creeds — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg024.perseus-eng4"),
    "lucian-piscator-fowler": ("canonical-greekLit",
        "tlg0062/tlg025/tlg0062.tlg025.perseus-eng4.xml",
        "Lucian, The Fisher — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg025.perseus-eng4"),
    "lucian-bis-accusatus-sive-tribunalia-fowler": ("canonical-greekLit",
        "tlg0062/tlg026/tlg0062.tlg026.perseus-eng4.xml",
        "Lucian, The Double Indictment — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg026.perseus-eng4"),
    "lucian-de-sacrificiis-fowler": ("canonical-greekLit",
        "tlg0062/tlg027/tlg0062.tlg027.perseus-eng4.xml",
        "Lucian, Of Sacrifice — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg027.perseus-eng4"),
    "lucian-adversus-indoctum-et-libros-multos-ementem-fowler": ("canonical-greekLit",
        "tlg0062/tlg028/tlg0062.tlg028.perseus-eng4.xml",
        "Lucian, Remarks Addressed To an Illiterate Book-fancier — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg028.perseus-eng4"),
    "lucian-somnium-sive-vita-luciani-fowler": ("canonical-greekLit",
        "tlg0062/tlg029/tlg0062.tlg029.perseus-eng4.xml",
        "Lucian, A Chapter of Autobiography — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg029.perseus-eng4"),
    "lucian-de-parasito-sive-artem-esse-parasiticam-fowler": ("canonical-greekLit",
        "tlg0062/tlg030/tlg0062.tlg030.perseus-eng4.xml",
        "Lucian, The Parasite: a Demonstration that Sponging is a Profession — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg030.perseus-eng4"),
    "lucian-philopseudes-sive-incredulus-fowler": ("canonical-greekLit",
        "tlg0062/tlg031/tlg0062.tlg031.perseus-eng4.xml",
        "Lucian, The Liar — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg031.perseus-eng4"),
    "lucian-de-mercede-fowler": ("canonical-greekLit",
        "tlg0062/tlg033/tlg0062.tlg033.perseus-eng4.xml",
        "Lucian, The Dependent Scholar — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg033.perseus-eng4"),
    "lucian-anacharsis-fowler": ("canonical-greekLit",
        "tlg0062/tlg034/tlg0062.tlg034.perseus-eng4.xml",
        "Lucian, Anacharsis, a Discussion of Physical Training — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg034.perseus-eng4"),
    "lucian-necyomantia-fowler": ("canonical-greekLit",
        "tlg0062/tlg035/tlg0062.tlg035.perseus-eng4.xml",
        "Lucian, Menippus — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg035.perseus-eng4"),
    "lucian-de-luctu-fowler": ("canonical-greekLit",
        "tlg0062/tlg036/tlg0062.tlg036.perseus-eng4.xml",
        "Lucian, Of Mourning — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg036.perseus-eng4"),
    "lucian-rhetorum-praeceptor-fowler": ("canonical-greekLit",
        "tlg0062/tlg037/tlg0062.tlg037.perseus-eng4.xml",
        "Lucian, The Rhetorician’s Vade Mecum — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg037.perseus-eng4"),
    "lucian-alexander-fowler": ("canonical-greekLit",
        "tlg0062/tlg038/tlg0062.tlg038.perseus-eng4.xml",
        "Lucian, Alexander the Oracle-monger — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg038.perseus-eng4"),
    "lucian-imagines-fowler": ("canonical-greekLit",
        "tlg0062/tlg039/tlg0062.tlg039.perseus-eng4.xml",
        "Lucian, A Portrait-study — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg039.perseus-eng4"),
    "lucian-pro-imaginibus-fowler": ("canonical-greekLit",
        "tlg0062/tlg040/tlg0062.tlg040.perseus-eng4.xml",
        "Lucian, Defence of the ‘portrait-study’ — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg040.perseus-eng4"),
    "lucian-de-morte-peregrini-fowler": ("canonical-greekLit",
        "tlg0062/tlg042/tlg0062.tlg042.perseus-eng4.xml",
        "Lucian, The Death of Peregrine — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg042.perseus-eng4"),
    "lucian-fugitivi-fowler": ("canonical-greekLit",
        "tlg0062/tlg043/tlg0062.tlg043.perseus-eng4.xml",
        "Lucian, The Runaways — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg043.perseus-eng4"),
    "lucian-toxaris-vel-amicitia-fowler": ("canonical-greekLit",
        "tlg0062/tlg044/tlg0062.tlg044.perseus-eng4.xml",
        "Lucian, Toxaris: a Dialogue of Friendship — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg044.perseus-eng4"),
    "lucian-de-saltatione-fowler": ("canonical-greekLit",
        "tlg0062/tlg045/tlg0062.tlg045.perseus-eng4.xml",
        "Lucian, Of Pantomime — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg045.perseus-eng4"),
    "lucian-lexiphanes-fowler": ("canonical-greekLit",
        "tlg0062/tlg046/tlg0062.tlg046.perseus-eng4.xml",
        "Lucian, Lexiphanes — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg046.perseus-eng4"),
    "lucian-deorum-concilium-fowler": ("canonical-greekLit",
        "tlg0062/tlg050/tlg0062.tlg050.perseus-eng4.xml",
        "Lucian, The Gods in Council — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg050.perseus-eng4"),
    "lucian-tyrannicida-fowler": ("canonical-greekLit",
        "tlg0062/tlg051/tlg0062.tlg051.perseus-eng4.xml",
        "Lucian, The Tyrannicide — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg051.perseus-eng4"),
    "lucian-abdicatus-fowler": ("canonical-greekLit",
        "tlg0062/tlg052/tlg0062.tlg052.perseus-eng4.xml",
        "Lucian, The Disinherited — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg052.perseus-eng4"),
    "lucian-quomodo-historia-conscribenda-sit-fowler": ("canonical-greekLit",
        "tlg0062/tlg053/tlg0062.tlg053.perseus-eng4.xml",
        "Lucian, The Way To Write History — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg053.perseus-eng4"),
    "lucian-dipsades-fowler": ("canonical-greekLit",
        "tlg0062/tlg054/tlg0062.tlg054.perseus-eng4.xml",
        "Lucian, Dipsas, the Thirst-snake — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg054.perseus-eng4"),
    "lucian-saturnalia-fowler": ("canonical-greekLit",
        "tlg0062/tlg055/tlg0062.tlg055.perseus-eng4.xml",
        "Lucian, Saturnalia — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg055.perseus-eng4"),
    "lucian-herodotus-fowler": ("canonical-greekLit",
        "tlg0062/tlg056/tlg0062.tlg056.perseus-eng4.xml",
        "Lucian, Herodotus and Aetion — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg056.perseus-eng4"),
    "lucian-zeuxis-fowler": ("canonical-greekLit",
        "tlg0062/tlg057/tlg0062.tlg057.perseus-eng4.xml",
        "Lucian, Zeuxis and Antiochus — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg057.perseus-eng4"),
    "lucian-pro-lapsu-inter-salutandum-fowler": ("canonical-greekLit",
        "tlg0062/tlg058/tlg0062.tlg058.perseus-eng4.xml",
        "Lucian, A Slip of the Tongue in Salutation — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg058.perseus-eng4"),
    "lucian-apologia-fowler": ("canonical-greekLit",
        "tlg0062/tlg059/tlg0062.tlg059.perseus-eng4.xml",
        "Lucian, Apology For ‘the Dependent Scholar’ — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg059.perseus-eng4"),
    "lucian-harmonides-fowler": ("canonical-greekLit",
        "tlg0062/tlg060/tlg0062.tlg060.perseus-eng4.xml",
        "Lucian, Harmonides — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg060.perseus-eng4"),
    "lucian-hesiod-fowler": ("canonical-greekLit",
        "tlg0062/tlg061/tlg0062.tlg061.perseus-eng4.xml",
        "Lucian, A Word with Hesiod — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg061.perseus-eng4"),
    "lucian-scytha-fowler": ("canonical-greekLit",
        "tlg0062/tlg062/tlg0062.tlg062.perseus-eng4.xml",
        "Lucian, The Scythian — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg062.perseus-eng4"),
    "lucian-hermotimus-fowler": ("canonical-greekLit",
        "tlg0062/tlg063/tlg0062.tlg063.perseus-eng4.xml",
        "Lucian, Hermotimus, or the Rival Philosophies — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg063.perseus-eng4"),
    "lucian-prometheus-es-in-verbis-fowler": ("canonical-greekLit",
        "tlg0062/tlg064/tlg0062.tlg064.perseus-eng4.xml",
        "Lucian, A Literary Prometheus — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg064.perseus-eng4"),
    "lucian-navigium-fowler": ("canonical-greekLit",
        "tlg0062/tlg065/tlg0062.tlg065.perseus-eng4.xml",
        "Lucian, The Ship: Or, the Wishes — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg065.perseus-eng4"),
    "lucian-dialogi-mortuorum-fowler": ("canonical-greekLit",
        "tlg0062/tlg066/tlg0062.tlg066.perseus-eng4.xml",
        "Lucian, Dialogues of the Dead — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg066.perseus-eng4"),
    "lucian-dialogi-marini-fowler": ("canonical-greekLit",
        "tlg0062/tlg067/tlg0062.tlg067.perseus-eng4.xml",
        "Lucian, Dialogues of the Sea-gods: — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg067.perseus-eng4"),
    "lucian-dialogi-deorum-fowler": ("canonical-greekLit",
        "tlg0062/tlg068/tlg0062.tlg068.perseus-eng4.xml",
        "Lucian, Dialogues of the Gods — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg068.perseus-eng4"),
    "lucian-dialogi-meretricii-fowler": ("canonical-greekLit",
        "tlg0062/tlg069/tlg0062.tlg069.perseus-eng4.xml",
        "Lucian, Dialogues of the Hetaerae — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg069.perseus-eng4"),
    "lucian-soleocista-fowler": ("canonical-greekLit",
        "tlg0062/tlg070/tlg0062.tlg070.perseus-eng4.xml",
        "Lucian, The Purist Purized — H. W. & F. G. Fowler (Clarendon, 1905; d. 1933, 1918) (PD); urn ...tlg0062.tlg070.perseus-eng4"),
    # Isocrates (Norlin, Loeb 1928-29; d. 1942): the eleven pieces in his
    # two volumes. Van Hook's third volume (1945) is not taken. Isaeus
    # (E. S. Forster, Loeb 1927; d. 1950). Appian (Horace White, 1899;
    # d. 1916). Athenaeus (C. D. Yonge, Bohn 1854; d. 1891).
    # Not taken: Demosthenes. Vince's 1926-30 volumes are PD in the US, but
    # J. H. Vince's death date could not be checked from here; Murray
    # (1936-39) and the DeWitts (1949) are in copyright.
    "isocrates-to-demonicus-norlin": ("canonical-greekLit",
        "tlg0010/tlg007/tlg0010.tlg007.perseus-eng2.xml",
        "Isocrates, To Demonicus — George Norlin (Loeb, 1928-29; d. 1942) (PD); urn ...tlg0010.tlg007.perseus-eng2"),
    "isocrates-to-nicocles-norlin": ("canonical-greekLit",
        "tlg0010/tlg013/tlg0010.tlg013.perseus-eng2.xml",
        "Isocrates, To Nicocles — George Norlin (Loeb, 1928-29; d. 1942) (PD); urn ...tlg0010.tlg013.perseus-eng2"),
    "isocrates-nicocles-or-the-cyprians-norlin": ("canonical-greekLit",
        "tlg0010/tlg014/tlg0010.tlg014.perseus-eng2.xml",
        "Isocrates, Nicocles or the Cyprians — George Norlin (Loeb, 1928-29; d. 1942) (PD); urn ...tlg0010.tlg014.perseus-eng2"),
    "isocrates-panegyricus-norlin": ("canonical-greekLit",
        "tlg0010/tlg011/tlg0010.tlg011.perseus-eng2.xml",
        "Isocrates, Panegyricus — George Norlin (Loeb, 1928-29; d. 1942) (PD); urn ...tlg0010.tlg011.perseus-eng2"),
    "isocrates-to-philip-norlin": ("canonical-greekLit",
        "tlg0010/tlg020/tlg0010.tlg020.perseus-eng2.xml",
        "Isocrates, To Philip — George Norlin (Loeb, 1928-29; d. 1942) (PD); urn ...tlg0010.tlg020.perseus-eng2"),
    "isocrates-archidamus-norlin": ("canonical-greekLit",
        "tlg0010/tlg016/tlg0010.tlg016.perseus-eng2.xml",
        "Isocrates, Archidamus — George Norlin (Loeb, 1928-29; d. 1942) (PD); urn ...tlg0010.tlg016.perseus-eng2"),
    "isocrates-areopagiticus-norlin": ("canonical-greekLit",
        "tlg0010/tlg018/tlg0010.tlg018.perseus-eng2.xml",
        "Isocrates, Areopagiticus — George Norlin (Loeb, 1928-29; d. 1942) (PD); urn ...tlg0010.tlg018.perseus-eng2"),
    "isocrates-on-the-peace-norlin": ("canonical-greekLit",
        "tlg0010/tlg017/tlg0010.tlg017.perseus-eng2.xml",
        "Isocrates, On the Peace — George Norlin (Loeb, 1928-29; d. 1942) (PD); urn ...tlg0010.tlg017.perseus-eng2"),
    "isocrates-panathenaicus-norlin": ("canonical-greekLit",
        "tlg0010/tlg021/tlg0010.tlg021.perseus-eng2.xml",
        "Isocrates, Panathenaicus — George Norlin (Loeb, 1928-29; d. 1942) (PD); urn ...tlg0010.tlg021.perseus-eng2"),
    "isocrates-against-the-sophists-norlin": ("canonical-greekLit",
        "tlg0010/tlg008/tlg0010.tlg008.perseus-eng2.xml",
        "Isocrates, Against the Sophists — George Norlin (Loeb, 1928-29; d. 1942) (PD); urn ...tlg0010.tlg008.perseus-eng2"),
    "isocrates-antidosis-norlin": ("canonical-greekLit",
        "tlg0010/tlg019/tlg0010.tlg019.perseus-eng2.xml",
        "Isocrates, Antidosis — George Norlin (Loeb, 1928-29; d. 1942) (PD); urn ...tlg0010.tlg019.perseus-eng2"),
    # Roman comedy: Plautus' twenty plays and Terence's six, all in H. T.
    # Riley's prose (Plautus 1852, Terence 1853; Riley d. 1878).
    "plautus-amphitryon-riley": ("canonical-latinLit",
        "phi0119/phi001/phi0119.phi001.perseus-eng2.xml",
        "Plautus, Amphitryon — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi001.perseus-eng2"),
    "plautus-asinaria-riley": ("canonical-latinLit",
        "phi0119/phi002/phi0119.phi002.perseus-eng2.xml",
        "Plautus, Asinaria — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi002.perseus-eng2"),
    "plautus-aulularia-riley": ("canonical-latinLit",
        "phi0119/phi003/phi0119.phi003.perseus-eng2.xml",
        "Plautus, Aulularia — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi003.perseus-eng2"),
    "plautus-bacchides-riley": ("canonical-latinLit",
        "phi0119/phi004/phi0119.phi004.perseus-eng2.xml",
        "Plautus, Bacchides — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi004.perseus-eng2"),
    "plautus-captivi-riley": ("canonical-latinLit",
        "phi0119/phi005/phi0119.phi005.perseus-eng2.xml",
        "Plautus, Captivi — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi005.perseus-eng2"),
    "plautus-casina-riley": ("canonical-latinLit",
        "phi0119/phi006/phi0119.phi006.perseus-eng2.xml",
        "Plautus, Casina — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi006.perseus-eng2"),
    "plautus-cistellaria-riley": ("canonical-latinLit",
        "phi0119/phi007/phi0119.phi007.perseus-eng2.xml",
        "Plautus, Cistellaria — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi007.perseus-eng2"),
    "plautus-curculio-riley": ("canonical-latinLit",
        "phi0119/phi008/phi0119.phi008.perseus-eng2.xml",
        "Plautus, Curculio — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi008.perseus-eng2"),
    "plautus-epidicus-riley": ("canonical-latinLit",
        "phi0119/phi009/phi0119.phi009.perseus-eng2.xml",
        "Plautus, Epidicus — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi009.perseus-eng2"),
    "plautus-menaechmi-riley": ("canonical-latinLit",
        "phi0119/phi010/phi0119.phi010.perseus-eng2.xml",
        "Plautus, Menaechmi — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi010.perseus-eng2"),
    "plautus-mercator-riley": ("canonical-latinLit",
        "phi0119/phi011/phi0119.phi011.perseus-eng2.xml",
        "Plautus, Mercator — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi011.perseus-eng2"),
    "plautus-miles-gloriosus-riley": ("canonical-latinLit",
        "phi0119/phi012/phi0119.phi012.perseus-eng2.xml",
        "Plautus, Miles Gloriosus — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi012.perseus-eng2"),
    "plautus-mostellaria-riley": ("canonical-latinLit",
        "phi0119/phi013/phi0119.phi013.perseus-eng2.xml",
        "Plautus, Mostellaria — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi013.perseus-eng2"),
    "plautus-persa-riley": ("canonical-latinLit",
        "phi0119/phi014/phi0119.phi014.perseus-eng2.xml",
        "Plautus, Persa — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi014.perseus-eng2"),
    "plautus-poenulus-riley": ("canonical-latinLit",
        "phi0119/phi015/phi0119.phi015.perseus-eng2.xml",
        "Plautus, Poenulus — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi015.perseus-eng2"),
    "plautus-pseudolus-riley": ("canonical-latinLit",
        "phi0119/phi016/phi0119.phi016.perseus-eng2.xml",
        "Plautus, Pseudolus — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi016.perseus-eng2"),
    "plautus-rudens-riley": ("canonical-latinLit",
        "phi0119/phi017/phi0119.phi017.perseus-eng2.xml",
        "Plautus, Rudens — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi017.perseus-eng2"),
    "plautus-stichus-riley": ("canonical-latinLit",
        "phi0119/phi018/phi0119.phi018.perseus-eng2.xml",
        "Plautus, Stichus — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi018.perseus-eng2"),
    "plautus-trinummus-riley": ("canonical-latinLit",
        "phi0119/phi019/phi0119.phi019.perseus-eng2.xml",
        "Plautus, Trinummus — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi019.perseus-eng2"),
    "plautus-truculentus-riley": ("canonical-latinLit",
        "phi0119/phi020/phi0119.phi020.perseus-eng2.xml",
        "Plautus, Truculentus — H. T. Riley (Bohn 1852, Bell reprint 1912-13; d. 1878) (PD); urn ...phi0119.phi020.perseus-eng2"),
    "terence-andria-riley": ("canonical-latinLit",
        "phi0134/phi001/phi0134.phi001.perseus-eng2.xml",
        "Terence, Andria — H. T. Riley (1874 printing; d. 1878) (PD); urn ...phi0134.phi001.perseus-eng2"),
    "terence-heautontimorumenos-riley": ("canonical-latinLit",
        "phi0134/phi002/phi0134.phi002.perseus-eng2.xml",
        "Terence, Heautontimorumenos — H. T. Riley (1874 printing; d. 1878) (PD); urn ...phi0134.phi002.perseus-eng2"),
    "terence-eunuchus-riley": ("canonical-latinLit",
        "phi0134/phi003/phi0134.phi003.perseus-eng2.xml",
        "Terence, Eunuchus — H. T. Riley (1874 printing; d. 1878) (PD); urn ...phi0134.phi003.perseus-eng2"),
    "terence-phormio-riley": ("canonical-latinLit",
        "phi0134/phi004/phi0134.phi004.perseus-eng2.xml",
        "Terence, Phormio — H. T. Riley (1874 printing; d. 1878) (PD); urn ...phi0134.phi004.perseus-eng2"),
    "terence-hecyra-riley": ("canonical-latinLit",
        "phi0134/phi005/phi0134.phi005.perseus-eng2.xml",
        "Terence, Hecyra — H. T. Riley (1874 printing; d. 1878) (PD); urn ...phi0134.phi005.perseus-eng2"),
    "terence-adelphi-riley": ("canonical-latinLit",
        "phi0134/phi006/phi0134.phi006.perseus-eng2.xml",
        "Terence, Adelphi — H. T. Riley (1874 printing; d. 1878) (PD); urn ...phi0134.phi006.perseus-eng2"),
    # Livy in Bohn's translation (Spillan, Edmonds, McDevitte, 1849-57);
    # Gellius (Rolfe, Loeb 1927; d. 1943); Horace's Satires and Art of
    # Poetry in Christopher Smart's prose (d. 1771); Caesar's Civil War in
    # William Duncan's (d. 1760), a second witness beside Peskett. Not
    # taken: Livy in Canon Roberts (1912; his death date unchecked here),
    # Celsus (Spencer, 1935-38).
    "livy-history-spillan": ("canonical-latinLit",
        "phi0914/phi001/phi0914.phi001.perseus-eng2.xml",
        "Livy, History of Rome — D. Spillan, Cyrus Edmonds, W. A. McDevitte (Bohn, 1849-57) (PD); urn ...phi0914.phi001.perseus-eng2"),
    "gellius-attic-nights-rolfe": ("canonical-latinLit",
        "phi1254/phi001/phi1254.phi001.perseus-eng1.xml",
        "Aulus Gellius, Attic Nights — J. C. Rolfe (Loeb, 1927; d. 1943) (PD); urn ...phi1254.phi001.perseus-eng1"),
    "horace-satires-smart": ("canonical-latinLit",
        "phi0893/phi004/phi0893.phi004.perseus-eng2.xml",
        "Horace, Satires — Christopher Smart (prose; 1863 printing; d. 1771) (PD); urn ...phi0893.phi004.perseus-eng2"),
    "horace-ars-poetica-smart": ("canonical-latinLit",
        "phi0893/phi006/phi0893.phi006.perseus-eng2.xml",
        "Horace, The Art of Poetry — Christopher Smart (prose; 1863 printing; d. 1771) (PD); urn ...phi0893.phi006.perseus-eng2"),
    "caesar-civil-war-duncan": ("canonical-latinLit",
        "phi0448/phi002/phi0448.phi002.perseus-eng3.xml",
        "Caesar, Civil War — William Duncan (1856 printing; d. 1760) (PD); urn ...phi0448.phi002.perseus-eng3"),
    "isaeus-on-the-estate-of-cleonymus-forster": ("canonical-greekLit",
        "tlg0017/tlg001/tlg0017.tlg001.perseus-eng2.xml",
        "Isaeus, On The Estate of Cleonymus — E. S. Forster (Loeb, 1927; d. 1950) (PD); urn ...tlg0017.tlg001.perseus-eng2"),
    "isaeus-on-the-estate-of-menecles-forster": ("canonical-greekLit",
        "tlg0017/tlg002/tlg0017.tlg002.perseus-eng2.xml",
        "Isaeus, On the Estate of Menecles — E. S. Forster (Loeb, 1927; d. 1950) (PD); urn ...tlg0017.tlg002.perseus-eng2"),
    "isaeus-on-the-estate-of-pyrrhus-forster": ("canonical-greekLit",
        "tlg0017/tlg003/tlg0017.tlg003.perseus-eng2.xml",
        "Isaeus, On The Estate Of Pyrrhus — E. S. Forster (Loeb, 1927; d. 1950) (PD); urn ...tlg0017.tlg003.perseus-eng2"),
    "isaeus-on-the-estate-of-nicostratus-forster": ("canonical-greekLit",
        "tlg0017/tlg004/tlg0017.tlg004.perseus-eng2.xml",
        "Isaeus, On the Estate of Nicostratus — E. S. Forster (Loeb, 1927; d. 1950) (PD); urn ...tlg0017.tlg004.perseus-eng2"),
    "isaeus-on-the-estate-of-dicaeogenes-forster": ("canonical-greekLit",
        "tlg0017/tlg005/tlg0017.tlg005.perseus-eng2.xml",
        "Isaeus, On the Estate of Dicaeogenes — E. S. Forster (Loeb, 1927; d. 1950) (PD); urn ...tlg0017.tlg005.perseus-eng2"),
    "isaeus-on-the-estate-of-philoctemon-forster": ("canonical-greekLit",
        "tlg0017/tlg006/tlg0017.tlg006.perseus-eng2.xml",
        "Isaeus, On the Estate of Philoctemon — E. S. Forster (Loeb, 1927; d. 1950) (PD); urn ...tlg0017.tlg006.perseus-eng2"),
    "isaeus-on-the-estate-of-apollodorus-forster": ("canonical-greekLit",
        "tlg0017/tlg007/tlg0017.tlg007.perseus-eng2.xml",
        "Isaeus, On The Estate of Apollodorus — E. S. Forster (Loeb, 1927; d. 1950) (PD); urn ...tlg0017.tlg007.perseus-eng2"),
    "isaeus-on-the-estate-of-ciron-forster": ("canonical-greekLit",
        "tlg0017/tlg008/tlg0017.tlg008.perseus-eng2.xml",
        "Isaeus, On The Estate of Ciron — E. S. Forster (Loeb, 1927; d. 1950) (PD); urn ...tlg0017.tlg008.perseus-eng2"),
    "isaeus-on-the-estate-of-astyphilus-forster": ("canonical-greekLit",
        "tlg0017/tlg009/tlg0017.tlg009.perseus-eng2.xml",
        "Isaeus, On the Estate of Astyphilus — E. S. Forster (Loeb, 1927; d. 1950) (PD); urn ...tlg0017.tlg009.perseus-eng2"),
    "isaeus-on-the-estate-of-aristarchus-forster": ("canonical-greekLit",
        "tlg0017/tlg010/tlg0017.tlg010.perseus-eng2.xml",
        "Isaeus, On The Estate of Aristarchus — E. S. Forster (Loeb, 1927; d. 1950) (PD); urn ...tlg0017.tlg010.perseus-eng2"),
    "isaeus-on-the-estate-of-hagnias-forster": ("canonical-greekLit",
        "tlg0017/tlg011/tlg0017.tlg011.perseus-eng2.xml",
        "Isaeus, On the Estate of Hagnias — E. S. Forster (Loeb, 1927; d. 1950) (PD); urn ...tlg0017.tlg011.perseus-eng2"),
    "isaeus-on-behalf-of-euphiletus-forster": ("canonical-greekLit",
        "tlg0017/tlg012/tlg0017.tlg012.perseus-eng2.xml",
        "Isaeus, On Behalf of Euphiletus — E. S. Forster (Loeb, 1927; d. 1950) (PD); urn ...tlg0017.tlg012.perseus-eng2"),
    "appian-author-s-preface-white": ("canonical-greekLit",
        "tlg0551/tlg001/tlg0551.tlg001.perseus-eng2.xml",
        "Appian, Author’s Preface — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg001.perseus-eng2"),
    "appian-concerning-the-kings-white": ("canonical-greekLit",
        "tlg0551/tlg002/tlg0551.tlg002.perseus-eng2.xml",
        "Appian, Concerning the Kings — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg002.perseus-eng2"),
    "appian-concerning-italy-white": ("canonical-greekLit",
        "tlg0551/tlg003/tlg0551.tlg003.perseus-eng2.xml",
        "Appian, Concerning Italy — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg003.perseus-eng2"),
    "appian-the-samnite-history-white": ("canonical-greekLit",
        "tlg0551/tlg004/tlg0551.tlg004.perseus-eng2.xml",
        "Appian, The Samnite History — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg004.perseus-eng2"),
    "appian-the-gallic-history-white": ("canonical-greekLit",
        "tlg0551/tlg005/tlg0551.tlg005.perseus-eng2.xml",
        "Appian, The Gallic History — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg005.perseus-eng2"),
    "appian-of-sicily-and-the-other-islands-white": ("canonical-greekLit",
        "tlg0551/tlg006/tlg0551.tlg006.perseus-eng2.xml",
        "Appian, Of Sicily and the Other Islands — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg006.perseus-eng2"),
    "appian-the-wars-in-spain-white": ("canonical-greekLit",
        "tlg0551/tlg007/tlg0551.tlg007.perseus-eng2.xml",
        "Appian, The Wars in Spain — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg007.perseus-eng2"),
    "appian-the-hannibalic-war-white": ("canonical-greekLit",
        "tlg0551/tlg008/tlg0551.tlg008.perseus-eng2.xml",
        "Appian, The Hannibalic War — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg008.perseus-eng2"),
    "appian-the-punic-wars-white": ("canonical-greekLit",
        "tlg0551/tlg009/tlg0551.tlg009.perseus-eng2.xml",
        "Appian, The Punic Wars — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg009.perseus-eng2"),
    "appian-numidian-affairs-white": ("canonical-greekLit",
        "tlg0551/tlg010/tlg0551.tlg010.perseus-eng2.xml",
        "Appian, Numidian Affairs — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg010.perseus-eng2"),
    "appian-macedonian-affairs-white": ("canonical-greekLit",
        "tlg0551/tlg011/tlg0551.tlg011.perseus-eng2.xml",
        "Appian, Macedonian Affairs — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg011.perseus-eng2"),
    "appian-the-illyrian-wars-white": ("canonical-greekLit",
        "tlg0551/tlg012/tlg0551.tlg012.perseus-eng2.xml",
        "Appian, The Illyrian Wars — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg012.perseus-eng2"),
    "appian-the-syrian-wars-white": ("canonical-greekLit",
        "tlg0551/tlg013/tlg0551.tlg013.perseus-eng2.xml",
        "Appian, The Syrian Wars — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg013.perseus-eng2"),
    "appian-the-mithridatic-wars-white": ("canonical-greekLit",
        "tlg0551/tlg014/tlg0551.tlg014.perseus-eng2.xml",
        "Appian, The Mithridatic Wars — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg014.perseus-eng2"),
    "appian-the-civil-wars-white": ("canonical-greekLit",
        "tlg0551/tlg017/tlg0551.tlg017.perseus-eng2.xml",
        "Appian, The Civil Wars — Horace White (Macmillan, 1899; d. 1916) (PD); urn ...tlg0551.tlg017.perseus-eng2"),
    "athenaeus-deipnosophists-yonge": ("canonical-greekLit",
        "tlg0008/tlg001/tlg0008.tlg001.perseus-eng2.xml",
        "Athenaeus, The Deipnosophists — C. D. Yonge (Bohn, 1854; d. 1891) (PD); urn ...tlg0008.tlg001.perseus-eng2"),
    # TERTULLIAN in Latin, 2026-10-02: the works CSEL (table CSEL) lacks,
    # from Perseus's Oehler edition (Leipzig, 1853-54; PD). The LATIN TEXT,
    # not a translation (TEI_ORIGINAL in structure_texts.py). Ad uxorem is
    # filed under stoa0276 (Pseudo-Tertullian) but is Tertullian's. NOT
    # taken: Glover's Apologeticum (Loeb, 1931: not before 1931); Baxter's
    # Augustine letters (Loeb, 1930: PD in the US but Baxter died 1973, so
    # not in life+70 countries; the Latin is in CSEL already); Wright's
    # Jerome letters (1933).
    "tertullian-ad-martyras-lat": ("canonical-latinLit", "stoa0275/stoa001/stoa0275.stoa001.opp-lat1.xml",
        "Tertullian, Ad martyras -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1853)"),
    "tertullian-ad-scapulam-lat": ("canonical-latinLit", "stoa0275/stoa003/stoa0275.stoa003.opp-lat1.xml",
        "Tertullian, Ad Scapulam -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1853)"),
    "tertullian-adversus-iudaeos-lat": ("canonical-latinLit", "stoa0275/stoa005/stoa0275.stoa005.opp-lat1.xml",
        "Tertullian, Adversus Iudaeos -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1854)"),
    "tertullian-de-carne-christi-lat": ("canonical-latinLit", "stoa0275/stoa012/stoa0275.stoa012.opp-lat1.xml",
        "Tertullian, De carne Christi -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1854)"),
    "tertullian-de-corona-lat": ("canonical-latinLit", "stoa0275/stoa013/stoa0275.stoa013.opp-lat1.xml",
        "Tertullian, De corona -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1853)"),
    "tertullian-de-cultu-feminarum-lat": ("canonical-latinLit", "stoa0275/stoa014/stoa0275.stoa014.opp-lat1.xml",
        "Tertullian, De cultu feminarum -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1853)"),
    "tertullian-de-exhortatione-castitatis-lat": ("canonical-latinLit", "stoa0275/stoa015/stoa0275.stoa015.opp-lat1.xml",
        "Tertullian, De exhortatione castitatis -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1853)"),
    "tertullian-de-fuga-lat": ("canonical-latinLit", "stoa0275/stoa016/stoa0275.stoa016.opp-lat1.xml",
        "Tertullian, De fuga in persecutione -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1853)"),
    "tertullian-de-monogamia-lat": ("canonical-latinLit", "stoa0275/stoa019/stoa0275.stoa019.opp-lat1.xml",
        "Tertullian, De monogamia -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1853)"),
    "tertullian-de-paenitentia-lat": ("canonical-latinLit", "stoa0275/stoa021/stoa0275.stoa021.opp-lat1.xml",
        "Tertullian, De paenitentia -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1853)"),
    "tertullian-de-pallio-lat": ("canonical-latinLit", "stoa0275/stoa022/stoa0275.stoa022.opp-lat1.xml",
        "Tertullian, De pallio -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1853)"),
    "tertullian-de-praescriptione-lat": ("canonical-latinLit", "stoa0275/stoa024/stoa0275.stoa024.opp-lat1.xml",
        "Tertullian, De praescriptione haereticorum -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1854)"),
    "tertullian-de-virginibus-velandis-lat": ("canonical-latinLit", "stoa0275/stoa029/stoa0275.stoa029.opp-lat1.xml",
        "Tertullian, De virginibus velandis -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1853)"),
    "tertullian-ad-uxorem-lat": ("canonical-latinLit", "stoa0276/stoa002/stoa0276.stoa002.opp-lat1.xml",
        "Tertullian, Ad uxorem -- Latin, ed. Franz Oehler, Opera omnia (Leipzig, 1853)"),
}

# Gutenberg .txt shelf (structured by structure_texts.py's converters).
# IDs are the acquisitions ledger. The first four migrated here from
# patrimonium's mine_names.py GUTENBERG dict at extraction (2026-07-22).
GUTENBERG_EXTRA = {
    "kjv_bible": 10,              # King James Version (verse-exact scheme)
    "shakespeare": 100,           # Complete Works (drama converter)
    "paradise_lost": 20,          # Milton
    "divine_comedy": 8800,        # Dante, tr. Cary
    "paradise_regained": 58,      # Milton
    "beowulf": 16328,             # tr. J. Lesslie Hall (1892). Not Gummere: his is PG 981
    "gilgamesh": 11000,           # Old Babylonian, tr. Jastrow & Clay
    "faust": 14591,               # Goethe, tr. Bayard Taylor (original metres)
    "treasure_island": 120,       # Stevenson
    "dickens-carol": 46,          # A Christmas Carol (2026-10-16, for the LibriVox read-along; KCCS November)
    # G. A. Henty (d. 1902), the two Adam asked for as "the most popular" (2026-10-16): Gutenberg's own
    # popularity list puts The Cat of Bubastes first, and In Freedom's Cause is the perennial classroom
    # favourite (AmblesideOnline). Both PG headers read as public domain; no translator.
    "henty-bubastes": 29756,      # The Cat of Bubastes: A Tale of Ancient Egypt (1889)
    "henty-freedom": 4792,        # In Freedom's Cause: A Story of Wallace and Bruce (1885)
    # Winning His Spurs (2026-10-28): Adam's "boy crusader" book, for the LibriVox read-along. PG #12308 is
    # the text the solo LibriVox recording (Jennifer Gasiecki, 2014) was read from. PG header: public domain.
    "henty-spurs": 12308,         # Winning His Spurs: A Tale of the Crusades (1882; this edition 1895)
    # Richard Rainolde, The Foundacion of Rhetorike (1563): Aphthonius adapted into English, for the
    # Word Hoard's ProGym room (2026-10-20). PG header reads public domain; transcribed from microfiche.
    "rainolde-foundacion": 26056,
}

# Scans with no Gutenberg text (2026-10-16). Alfred J. Church (d. 1912) retold Homer "for Boys and
# Girls"; Gutenberg #21584 is the LibriVox AUDIO of the Iliad only, and the Odyssey is not on
# Gutenberg at all. These are the Internet Archive's OCR text of library scans (both marked not in
# copyright), cleaned by rule in structure_texts.convert_archive_ocr_prose and labelled unproofread
# OCR in their honesty field. slug: (archive.org identifier, file, note)
ARCHIVE_OCR = {
    "church-iliad-boys": ("iliadforboysgirl00chur_0", "iliadforboysgirl00chur_0_djvu.txt",
        "Alfred J. Church, The Iliad for Boys and Girls (Macmillan, 1907; this scan the 1923 printing, Library of Congress)"),
    "church-odyssey-boys": ("odysseyforboysgi00chur", "odysseyforboysgi00chur_djvu.txt",
        "Alfred J. Church, The Odyssey for Boys and Girls (Macmillan, 1906; New York Public Library scan)"),
}
ARCHIVE_TXT = "https://archive.org/download/{id}/{fn}"

# The illustrated-classics queue (2026-11-01): the books Adam named for pictures in the reader. Fetched from
# the GITenberg mirror of Project Gutenberg on GitHub, PINNED to a commit, so a refetch gives byte-identical
# files and identical unit ids (gutenberg.org revises its files in place). A book in two Gutenberg volumes
# lists both parts, in order; structure_texts.QUEUE_BOOKS reads them as one book.
# slug: [(GITenberg repo, commit, file in the repo), ...]
GITENBERG = {
    "hesiod-evelyn-white": [("Hesiod-the-Homeric-Hymns-and-Homerica_348",
                             "54953dfc52d9477484a10dfb0e9346b699d17899", "348.txt")],
    "pyle-robin-hood": [("The-Merry-Adventures-of-Robin-Hood_10148",
                         "eb81d295dd9921f35c42bc7fec5a10ffd2e52266", "10148.txt")],
    "malory-morte": [("Le-Morte-d-Arthur--Volume-1_1251", "7912965ec79672bdcbc90fdb67071b28eec33573", "1251.txt"),
                     ("Le-Morte-d-Arthur--Volume-2_1252", "d9125c6374144fd316f2ff0f49424cb0d6b1f0d2", "1252.txt")],
    "bulfinch-age-of-fable": [("Bulfinch-s-Mythology--The-Age-of-Fable_3327",
                               "26edf778665e86cf91f1ecb56ebfbdcaf2b5c4c0", "3327.txt")],
    "ovid-riley": [("The-Metamorphoses-of-Ovid-Books-I-VII_21765",
                    "32980ce0f795d24502dd46a36fcd5fe9e64428f5", "21765-0.txt"),
                   ("The-Metamorphoses-of-Ovid-Books-VIII-XV_26073",
                    "3cb226269600e0d797374388d202328e58e76fdf", "26073-0.txt")],
    # The children's classics (2026-12-24): books with a reading companion, brought in for their plates.
    # Slugs are the ones the author shelves already name (carroll_shelf.json, baum_shelf.json, ...).
    "carroll-alice-wonderland": [("Alice-s-Adventures-in-Wonderland_11",
                                  "7f18748e114b994d5d9454d5793581bc0b9cf9d7", "11-0.txt")],
    "carroll-looking-glass": [("Through-the-Looking-Glass_12",
                               "46dc9d18c6a61f94f15e9fb8977416c167fb3415", "12-0.txt")],
    "baum-wonderful-wizard-of-oz": [("The-Wonderful-Wizard-of-Oz_55",
                                     "d19a4315b7c6f4471de8840a1a81609b34841dff", "55.txt")],
    "pyle-king-arthur": [("The-Story-of-King-Arthur-and-his-Knights_60184",
                          "c8782cad7daef9092ef9d063b485bab4e63d3888", "60184-0.txt")],
    "stevenson-kidnapped": [("Kidnapped_421", "9c8d81a8c5a780094821215c578e9ec0f33461fa", "421-0.txt")],
    "defoe-robinson-crusoe": [("The-Life-and-Adventures-of-Robinson-Crusoe_521",
                               "8de290556fe8c5c6d41e5547bead2a5032722f44", "521-0.txt")],
}
GITENBERG_RAW = "https://raw.githubusercontent.com/GITenberg/{repo}/{commit}/{fn}"

# Scans read from their OCR's LAYOUT file (hOCR or djvu.xml), not the plain text, because the page's
# parts must be told apart by position and type size (2026-10-20, Aphthonius for the ProGym room).
# slug: (archive.org identifier, file, saved as archive/<slug><ext>, title, author)
ARCHIVE_LAYOUT = {
    # Rabe's Teubner (Rhetores Graeci X, Leipzig 1926; the file name says 1925): the Greek edition scholars
    # cite. US public domain. The uploader tagged the scan CC BY-ND 4.0; Tesseract OCR, lang grc.
    "aphthonius-rabe": ("aphthonii-progymnasmata-rabe",
        "Rhetores Graeci vol. X. Aphthonius. Progymnasmata, ed. Rabe, H. [BT], Leipzig, Teubner, 1925_hocr.html",
        ".hocr.html", "Aphthonius, Progymnasmata (Greek, ed. Hugo Rabe, Teubner 1926)", "Aphthonius (ed. Hugo Rabe)"),
    # Rudolph Agricola's Latin (Paris: Michael Vascosan, 1540); Google Books scan, archive.org OCR.
    "aphthonius-agricola": ("bub_gb_MTf8uXACTVYC", "bub_gb_MTf8uXACTVYC_djvu.xml", ".djvu.xml",
        "Aphthonii Sophistae Progymnasmata, Rodolpho Agricola interprete (Paris, 1540)",
        "Aphthonius (tr. Rudolph Agricola)"),
}
GUTENBERG_TXT = "https://www.gutenberg.org/cache/epub/{id}/pg{id}.txt"

CCEL_XML = "https://ccel.org/ccel/{initial}/{author}/{work}.xml"

# Bibles fetched from GitHub mirrors, pinned to a commit (2026-10-02).
#
# VULGATE -- the Clementine Vulgate (Sixto-Clementine, 1592; the Clementine
# Vulgate Project's electronic text, Michael Tweedale et al.). Public domain:
# "The text has been released into the public domain" (vulsearch.sourceforge.net,
# evidence pinned in benchmark_whitaker.LICENCE, which already reads these same
# 73 files). The project ASKS, without licence, for acknowledgment, error
# reports, and that modifications be made clear: the converter changes no
# file and keeps each verse's marked-up line beside its plain text.
# Mirror: github.com/BibleGet-I-O/Clementine-Vulgate, src/iso-encoded (the
# project's own cp1252 files; the mirror's utf8 copies mangle the oe ligature).
# The pin is one sha256 over "name<TAB>sha256\n" for the files, sorted.
# NOT INCLUDED: the Clementine appendix (Prayer of Manasses, 3 and 4 Esdras),
# which the mirror does not carry.
VULGATE = {
    "repo": "BibleGet-I-O/Clementine-Vulgate",
    "commit": "d57e2cde0cceda0d073ea9efc1fee616bcfeb2c1",
    "dir": "src/iso-encoded",
    "books": ("Gn Ex Lv Nm Dt Jos Jdc Rt 1Rg 2Rg 3Rg 4Rg 1Par 2Par Esr Neh Tob Jdt Est Job "
              "Ps Pr Ecl Ct Sap Sir Is Jr Lam Bar Ez Dn Os Joel Am Abd Jon Mch Nah Hab Soph "
              "Agg Zach Mal 1Mcc 2Mcc Mt Mc Lc Jo Act Rom 1Cor 2Cor Gal Eph Phlp Col 1Thes "
              "2Thes 1Tim 2Tim Tit Phlm Hbr Jac 1Ptr 2Ptr 1Jo 2Jo 3Jo Jud Apc").split(),
    "pin": "8002776ae05d72fcec447dac1b890728423096ffd22970771cbb419b0536b990",
    "note": "Biblia Sacra Vulgatae Editionis (Clementine, 1592), 73 books; PD",
}


def vulgate_digest(d):
    import hashlib
    lines = []
    for b in sorted(VULGATE["books"]):
        with open(os.path.join(d, b + ".lat"), "rb") as f:
            lines.append(f"{b}.lat\t{hashlib.sha256(f.read()).hexdigest()}\n")
    return hashlib.sha256("".join(lines).encode("ascii")).hexdigest()


def fetch_vulgate():
    """73 files into data/corpus/vulgate/ (skips present ones); hard stop on a
    digest other than the pin."""
    d = os.path.join(CORPUS, "vulgate")
    os.makedirs(d, exist_ok=True)
    raw = (f"https://raw.githubusercontent.com/{VULGATE['repo']}/"
           f"{VULGATE['commit']}/{VULGATE['dir']}/")
    for b in VULGATE["books"]:
        p = os.path.join(d, b + ".lat")
        if not os.path.exists(p):
            req = urllib.request.Request(raw + b + ".lat", headers={"User-Agent": "canon-corpus"})
            with urllib.request.urlopen(req, timeout=120) as r:
                blob = r.read()
            with open(p + ".tmp", "wb") as f:
                f.write(blob)
            os.replace(p + ".tmp", p)
    got = vulgate_digest(d)
    if got != VULGATE["pin"]:
        raise RuntimeError(f"Clementine digest {got} != pinned {VULGATE['pin']}: delete "
                           f"{d} and re-fetch (only the 73 files together are pinned)")
    return f"{len(VULGATE['books'])} books, digest pinned"


# DOUAY -- the Douay-Rheims, Challoner revision (1749-52), the Vulgate's
# English companion. Public domain (Challoner died 1781); the mirror's own
# README for this file: "DRC: Douay-Rheims Bible, Challoner Revision.
# License: Public Domain" (scrollmapper/bible_databases, MIT code over PD
# texts). One JSON file of books -> chapters -> verses, numbered as the
# Vulgate numbers them. Its 73 books run in the Clementine's order; the
# five after them (3-4 Esdras as "I/II Esdras", the Prayer of Manasses, an
# "Additional Psalm", Laodiceans) have no Clementine text and are not read.
DOUAY = {
    "repo": "scrollmapper/bible_databases",
    "commit": "e1b254cef86d0e65b1a5d1a94b8b112d0f296a2c",
    "path": "sources/en/DRC/DRC.json",
    "sha256": "2c9b2ab58363bcddccdcaaf9e9a75924bbbc636d918e798d9ab517de07767b4f",
    "note": "Douay-Rheims, Challoner revision (1749-52), 73 books; PD",
}


def fetch_douay():
    """data/corpus/douay/DRC.json (skips a present file); hard stop on a sha256
    other than the pin."""
    import hashlib
    p = os.path.join(CORPUS, "douay", "DRC.json")
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        url = (f"https://raw.githubusercontent.com/{DOUAY['repo']}/"
               f"{DOUAY['commit']}/{DOUAY['path']}")
        req = urllib.request.Request(url, headers={"User-Agent": "canon-corpus"})
        with urllib.request.urlopen(req, timeout=120) as r:
            blob = r.read()
        if hashlib.sha256(blob).hexdigest() != DOUAY["sha256"]:   # never keep a bad download
            raise RuntimeError(f"{url}: downloaded file differs from the pinned sha256")
        with open(p + ".tmp", "wb") as f:
            f.write(blob)
        os.replace(p + ".tmp", p)
    with open(p, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != DOUAY["sha256"]:     # a file already here: delete it and re-fetch
        raise RuntimeError(f"Douay-Rheims sha256 {got} != pinned {DOUAY['sha256']}")
    return "1 file, sha256 pinned"

# ENGLISH -- the historic Protestant English Bibles, from the same pinned
# scrollmapper commit as the Douay. scrollmapper builds them from CrossWire's
# SWORD modules, so each sits on the KJV's verse GRID: where a Bible numbers
# otherwise (the Geneva follows the Hebrew in Num 13, Dan 4...), its verses
# stand in the KJV's slots and a chapter's overflow is merged into its last
# slot. build_english_versification.py measures each against the KJV's
# English. Rights lines, read 2026-10-02 in each folder's README.md at the
# pin ("**License:** Public Domain" for all five; the folder's KJV, built
# from a module with Strong's markup, says GPL and is not used). The Tudor
# Bibles scrollmapper lacks come from Bible SuperSearch ("source": "bss",
# ENGLISH_BSS below), on the same KJV grid.
ENGLISH = {
    "geneva": {"file": "Geneva1599.json", "title": "The Geneva Bible (1599)",
               "author": "the Geneva translators (Whittingham and others)", "year": 1599,
               "sha256": "94258cf6fd486759b4b7ad2af7186b49eff2e85b595bdce89fd5e0e6c226cf0d",
               "readme": "# Geneva1599: Geneva Bible (1599) / **License:** Public Domain"},
    # Tyndale: Bible SuperSearch since 2026-10-02 (ENGLISH_BSS below). The
    # scrollmapper file it replaces (Tyndale.json, sha256 dbd7bc4e...) held ten
    # books only, and its 7,886 verses that BSS also has agree with BSS at a
    # character-level ratio of 0.999 (the same transcription, BSS a little
    # more corrected, with its empty slots filled). Its two other verses
    # (Luke 17:36, Rev 21:26) held the next verse's words; BSS puts them in
    # the next slot and has none for the two, as eBible's engtnt has none.
    "tyndale": {"file": "bss-tyndale.json", "source": "bss", "module": "tyndale",
                "title": "Tyndale's Bible (1525-1534)",
                "author": "William Tyndale (translator)", "year": 1534,
                "sha256": "8d92615184b65c7d927060758605569b0d56ab1e170b67329f6e06f3097b63de",
                "readme": "This Bible is in the Public Domain.",
                "coverage": "what Tyndale translated and printed: Genesis-Deuteronomy, Jonah "
                            "and the whole New Testament (33 books)",
                "numbering": "Tyndale printed no verse numbers: the numbers are the "
                             "transcription's, on the KJV's grid",
                "rights_finding": "BSS does not name its transcription. The 16th-century "
                                  "text is PD and a verbatim transcription carries no new US "
                                  "copyright. eBible.org's engtnt (the 1534 NT, its "
                                  "copr.htm: Public Domain) agrees closely: "
                                  "docs/pending-sources.md"},
    "ylt": {"file": "YLT.json", "title": "Young's Literal Translation (1898)",
            "author": "Robert Young (translator)", "year": 1898,
            "sha256": "73c9dd9466ee24cdab7872ec956aae2a8ada2d1c92203e40caeba5a14587dcea",
            "readme": "# YLT: Young's Literal Translation (1898) / **License:** Public Domain"},
    "darby": {"file": "Darby.json", "title": "The Darby Bible (1889)",
              "author": "John Nelson Darby (translator)", "year": 1889,
              "sha256": "b7198ffbf978ae5670a5ecb2b7b1c073a4d9cf6a459b0c647884e0d340f0a05f",
              "readme": "# Darby: Darby Bible (1889) / **License:** Public Domain"},
    "asv": {"file": "ASV.json", "title": "The American Standard Version (1901)",
            "author": "the American Revision Committee", "year": 1901,
            "sha256": "1589f16be31b2aa2e9374951ac2ba1ce9566bf3704248b2daf034b3ff9b47b40",
            "readme": "# ASV: American Standard Version (1901) / **License:** Public Domain"},
    # From here, "source": "bss": Bible SuperSearch (ENGLISH_BSS below).
    "coverdale": {"file": "bss-coverdale.json", "source": "bss", "module": "coverdale",
                  "title": "The Coverdale Bible (1535)",
                  "author": "Miles Coverdale (translator)", "year": 1535,
                  "sha256": "b650b041ede53f3d09af02a9048b33643630b719da15b7a144fbcd8ebf2d755e",
                  "readme": "This Bible is in the Public Domain.",
                  "coverage": "the 66 books of the Protestant canon; the printed Bible's "
                              "Apocrypha are not in this transcription",
                  "numbering": "Coverdale (1535) printed no verse numbers: the numbers are "
                               "the transcription's, on the KJV's grid",
                  "rights_finding": "BSS does not name its transcription. The same text is "
                                    "on textusreceptusbibles.com, whose site terms restrict "
                                    "reuse; the 1535 text is PD and a verbatim transcription "
                                    "carries no new US copyright. For Adam: "
                                    "docs/pending-sources.md"},
    "bishops": {"file": "bss-bishops.json", "source": "bss", "module": "bishops",
                "title": "The Bishops' Bible (1568)",
                "author": "the Bishops' Bible translators (under Matthew Parker)",
                "year": 1568,
                "sha256": "e9fc0c66c1b6e4d94c5b9301d5e2f33c470e1a6183fc93c54fdab63d180ac14d",
                "readme": "This Bible is in the Public Domain.",
                "coverage": "the 66 books of the Protestant canon; the printed Bible's "
                            "Apocrypha are not in this transcription",
                "rights_finding": "BSS does not name its transcription. The same text is "
                                  "on textusreceptusbibles.com (Gen 1:1-2 compared), whose "
                                  "site terms restrict reuse; the 1568 text is PD and a "
                                  "verbatim transcription carries no new US copyright. Its "
                                  "metadata says italics: 1, but the text carries no italic "
                                  "markup. For Adam: docs/pending-sources.md"},
}
ENGLISH_PIN = {"repo": "scrollmapper/bible_databases",
               "commit": "e1b254cef86d0e65b1a5d1a94b8b112d0f296a2c", "dir": "sources/en"}


# ENGLISH_BSS -- the Bibles with "source": "bss" come from Bible SuperSearch's
# download API: one JSON file per Bible, {"metadata": {...}, "verses":
# [{book_name, book, chapter, verse, text}]}, book = 1-66 in the KJV's order,
# on the KJV's verse grid. The API is not versioned, so each file is pinned by
# sha256 together with the module_version and the date it was retrieved, and
# the reader stops on another module_version. Rights line, read 2026-10-02 in
# each file's own metadata.copyright_statement: "This Bible is in the Public
# Domain." BSS does not say where its transcriptions came from. The same
# Coverdale text is on textusreceptusbibles.com, whose site terms restrict
# reuse; those are website terms, the 16th-century text is PD, and a verbatim
# transcription carries no new US copyright. A finding for Adam, not a cleared
# licence: docs/pending-sources.md.
ENGLISH_BSS = {"api": "https://api.biblesupersearch.com/api/download?bible={module}&format=json",
               "module_version": "6.2.0", "retrieved": "2026-10-02",
               "home": "https://www.biblesupersearch.com/bible-downloads/"}
BSS_OMITTED = "(Omitted Text)"   # BSS's placeholder in a slot with no words


def english_url(slug):
    e = ENGLISH[slug]
    if e.get("source") == "bss":
        return ENGLISH_BSS["api"].format(module=e["module"])
    folder = e["file"].rsplit(".", 1)[0]
    return (f"https://raw.githubusercontent.com/{ENGLISH_PIN['repo']}/"
            f"{ENGLISH_PIN['commit']}/{ENGLISH_PIN['dir']}/{folder}/{e['file']}")


def english_source(slug):
    """The pin of one English Bible's source, as its map records it."""
    e = ENGLISH[slug]
    if e.get("source") == "bss":
        return {"name": e["title"], "api": "Bible SuperSearch", "url": english_url(slug),
                "module": e["module"], "module_version": ENGLISH_BSS["module_version"],
                "retrieved": ENGLISH_BSS["retrieved"], "sha256": e["sha256"],
                "rights_line": e["readme"]}
    return {"name": e["title"], "repo": ENGLISH_PIN["repo"], "commit": ENGLISH_PIN["commit"],
            "path": f"{ENGLISH_PIN['dir']}/{e['file'].rsplit('.', 1)[0]}/{e['file']}",
            "sha256": e["sha256"], "rights_line": e["readme"]}


def english_slots(slug, path, nbooks=66):
    """[(book number 1-66 in the KJV's order, book name, chapter, verse, text)]
    of one English Bible's file, in the file's order, the text as the source
    has it ('' for an empty slot). Both source formats read the same way.
    BSS writes "(Omitted Text)" in a slot the transcription has no words for
    (Coverdale: 14 slots); that placeholder is read as an empty slot."""
    import json
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if ENGLISH[slug].get("source") == "bss":
        mv = data["metadata"].get("module_version")
        if mv != ENGLISH_BSS["module_version"]:
            raise RuntimeError(f"{slug}: module_version {mv} != {ENGLISH_BSS['module_version']}")
        return [(v["book"], v["book_name"], v["chapter"], v["verse"],
                 "" if v["text"].strip() == BSS_OMITTED else v["text"])
                for v in data["verses"]]
    if len(data["books"]) != nbooks:
        raise ValueError(f"{slug}: {len(data['books'])} books, expected {nbooks}")
    return [(n, b["name"], c["chapter"], v["verse"], v["text"])
            for n, b in enumerate(data["books"], 1) for c in b["chapters"] for v in c["verses"]]


def fetch_english(slug):
    """data/corpus/english/<file> (skips a present file); hard stop on a
    sha256 other than the pin."""
    import hashlib
    e = ENGLISH[slug]
    p = os.path.join(CORPUS, "english", e["file"])
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        url = english_url(slug)
        req = urllib.request.Request(url, headers={"User-Agent": "canon-corpus"})
        with urllib.request.urlopen(req, timeout=120) as r:
            blob = r.read()
        if hashlib.sha256(blob).hexdigest() != e["sha256"]:   # never keep a bad download
            raise RuntimeError(f"{url}: downloaded file differs from the pinned sha256")
        with open(p + ".tmp", "wb") as f:
            f.write(blob)
        os.replace(p + ".tmp", p)
    with open(p, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != e["sha256"]:     # a file already here: delete it and re-fetch
        raise RuntimeError(f"{slug} sha256 {got} != pinned {e['sha256']}")
    return "1 file, sha256 pinned"

# BRENTON -- Brenton's English Septuagint (1851), as eBible.org transcribed
# and corrected it (eng-Brenton). eBible's rights line, in the archive's own
# copr.htm: "Translation of the Greek Septuagint into English by Sir Lancelot
# Charles Lee Brenton. Published in 1851, and now in the Public Domain." The
# archive is fetched from basil/bible, which commits eBible's
# eng-Brenton_usfm.zip unaltered (its sources/README.md: retrieved from
# https://ebible.org/Scriptures/eng-Brenton_usfm.zip), because ebible.org is
# out of this sandbox's reach. Only the zip is used: that repository's own
# edition (CC BY-NC-ND) is not.
BRENTON = {
    "repo": "basil/bible",
    "commit": "af36d5cc04a6cbf9101488e1790142bfae928cce",
    "path": "sources/eng-Brenton_usfm.zip",
    "sha256": "93496ef23f7ff2427c32f5d353089dee73e82975ab92c80a00663fb333c57e32",
    "note": "Brenton's English Septuagint (1851), eBible.org USFM (source files 2025-12-12); PD",
}


def fetch_brenton():
    """data/corpus/brenton/eng-Brenton_usfm.zip (skips a present file); hard
    stop on a sha256 other than the pin."""
    import hashlib
    p = os.path.join(CORPUS, "brenton", "eng-Brenton_usfm.zip")
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        url = (f"https://raw.githubusercontent.com/{BRENTON['repo']}/"
               f"{BRENTON['commit']}/{BRENTON['path']}")
        req = urllib.request.Request(url, headers={"User-Agent": "canon-corpus"})
        with urllib.request.urlopen(req, timeout=120) as r:
            blob = r.read()
        if hashlib.sha256(blob).hexdigest() != BRENTON["sha256"]:   # never keep a bad download
            raise RuntimeError(f"{url}: downloaded file differs from the pinned sha256")
        with open(p + ".tmp", "wb") as f:
            f.write(blob)
        os.replace(p + ".tmp", p)
    with open(p, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != BRENTON["sha256"]:     # a file already here: delete it and re-fetch
        raise RuntimeError(f"Brenton sha256 {got} != pinned {BRENTON['sha256']}")
    return "1 archive, sha256 pinned"

# KJVA -- the King James Version's Apocrypha, from eBible.org's KJV Cambridge
# Paragraph Bible (engkjvcpb: Scrivener's 1873 text, with the Apocrypha).
# eBible's rights line, in the archive's own copr.htm: "Public Domain" (with
# its note that letters patent restrict printing in the United Kingdom only).
# Read for its fourteen Apocrypha books alone: their verse numbers are the
# shared key that the deuterocanon map aligns the Vulgate, the Douay and
# Brenton under (build_deuterocanon.py). Same unaltered-mirror route as
# Brenton: basil/bible commits eBible's zip (sources/README.md).
KJVA = {
    "repo": "basil/bible",
    "commit": "af36d5cc04a6cbf9101488e1790142bfae928cce",
    "path": "sources/engkjvcpb_usfm.zip",
    "sha256": "7940a2d164513b2bd2dbec2c8570b89ef8673621ed4f30f3099218a7ddd04936",
    "note": "KJV Cambridge Paragraph Bible, eBible.org USFM: read for the Apocrypha only; PD",
    "rights_line": "Public Domain",
}


def fetch_kjva():
    """data/corpus/kjva/engkjvcpb_usfm.zip (skips a present file); hard stop
    on a sha256 other than the pin."""
    import hashlib
    p = os.path.join(CORPUS, "kjva", "engkjvcpb_usfm.zip")
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        url = (f"https://raw.githubusercontent.com/{KJVA['repo']}/"
               f"{KJVA['commit']}/{KJVA['path']}")
        req = urllib.request.Request(url, headers={"User-Agent": "canon-corpus"})
        with urllib.request.urlopen(req, timeout=120) as r:
            blob = r.read()
        if hashlib.sha256(blob).hexdigest() != KJVA["sha256"]:   # never keep a bad download
            raise RuntimeError(f"{url}: downloaded file differs from the pinned sha256")
        with open(p + ".tmp", "wb") as f:
            f.write(blob)
        os.replace(p + ".tmp", p)
    with open(p, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != KJVA["sha256"]:     # a file already here: delete it and re-fetch
        raise RuntimeError(f"KJVA sha256 {got} != pinned {KJVA['sha256']}")
    return "1 archive, sha256 pinned"

# LIGHTFOOT -- J. B. Lightfoot & J. R. Harmer, The Apostolic Fathers (London:
# Macmillan, 1891), English, as CCEL's ThML (printSourceInfo: the Baker Book
# House reprint, 1956). Rights as read in the file 2026-10-02: DC.Rights
# "Public Domain"; the head also carries the comment "Copyright Christian
# Classics Ethereal Library" (CCEL's claim on its preparation); the file
# states no non-commercial condition. Kept OUT of CCEL{} on purpose: it lands
# in data/corpus/lightfoot/, not ccel/, so structure_texts.py does not also
# build it as a generic paragraph book; pipeline/build_lightfoot.py builds it,
# aligned to Lake's Greek (build_apostolic_fathers.py).
LIGHTFOOT = {
    "url": "https://www.ccel.org/ccel/lightfoot/fathers.xml",
    "sha256": "bd5be3b8c8435787a48f402ba31ffae240ebb5ad09ef1efcab99e7471744a4f9",
    "bytes": 612511,
    "note": "Lightfoot & Harmer, The Apostolic Fathers (1891), English, CCEL ThML; PD",
}


def fetch_lightfoot():
    """data/corpus/lightfoot/fathers.xml (skips a present file); hard stop on
    a sha256 other than the pin."""
    import hashlib
    p = os.path.join(CORPUS, "lightfoot", "fathers.xml")
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        req = urllib.request.Request(LIGHTFOOT["url"], headers=UA)
        with urllib.request.urlopen(req, timeout=120) as r:
            blob = r.read()
        with open(p + ".tmp", "wb") as f:
            f.write(blob)
        os.replace(p + ".tmp", p)
    with open(p, "rb") as f:
        got = hashlib.sha256(f.read()).hexdigest()
    if got != LIGHTFOOT["sha256"]:
        raise RuntimeError(f"Lightfoot sha256 {got} != pinned {LIGHTFOOT['sha256']}")
    return "1 file, sha256 pinned"

# ---------------------------------------------------------------- Lexicons
#
# Reference works keyed by lemma rather than linear texts (structured by
# structure_texts.py's lexicon converters). All three underlying works are
# public domain; the rights line of the exact edition was read, per the
# 2026-07-26 standing rule, and is recorded per entry below.
#
# THAYER'S is here too, but it is not a fetch -- it is an OCR job, and the
# only one in this repo. The 1889 lexicon is PD and scanned (archive.org
# greekenglishlexi00grimuoft, 760pp, NOT_IN_COPYRIGHT), but no machine-readable
# edition exists: that scan's own text layer contains ZERO Greek codepoints --
# every Greek word came out as mangled Latin ("edris" for elpis). Abbott-Smith
# 1922 fails identically. So on 2026-09-06 the PDF was re-OCR'd with tesseract
# grc+eng at 300dpi, recovering 552,594 Greek characters, and the page text
# lives in data/corpus/lexicons/thayer-pages.json (gitignored with the rest of
# the corpus; regenerate with the recipe in CLAUDE.md).
#
# slug -> (url, local filename, note)
LEXICONS = {
    "strongs-hebrew": (
        "https://raw.githubusercontent.com/openscriptures/HebrewLexicon/master/HebrewStrong.xml",
        "strongs-hebrew.xml",
        "Strong's Hebrew Dictionary (James Strong, 1890 — PD). OpenScriptures "
        "HebrewLexicon transcription; markup CC BY 4.0, dictionary text PD. "
        "8,674 entries = the complete H1–H8674 numbering (verified 2026-09-06)."),
    "strongs-greek": (
        "https://raw.githubusercontent.com/openscriptures/strongs/master/"
        "greek/StrongsGreekDictionaryXML_1.4/strongsgreek.xml",
        "strongs-greek.xml",
        "Strong's Greek Dictionary (James Strong, 1890 — PD). OpenScriptures "
        "strongs repo. 5,624 entries = the complete G1–G5624 numbering "
        "(verified 2026-09-06). Unicode Greek intact."),
    # STEPBible Greek. CC BY 4.0 — NOT public domain, and the only non-PD
    # material in this repo. Adam's call, 2026-09-06: collect and use, do not
    # redistribute in whole. The licence permits redistribution; the
    # maintainers ASK that people be pointed at github.com/STEPBible instead
    # so corrections flow from one source. Honored structurally, not just in
    # prose: these land in data/corpus/ and build to data/books/*.json, both
    # gitignored, so only the manifest pointer is ever committed. The built
    # books carry rights.redistribute_whole = false; anything serving this
    # corpus must respect it.
    "tbesg-greek": (
        "https://raw.githubusercontent.com/STEPBible/STEPBible-Data/master/Lexicons/"
        "TBESG%20-%20Translators%20Brief%20lexicon%20of%20Extended%20Strongs%20for%20Greek%20-%20STEPBible.org%20CC%20BY.txt",
        "tbesg-greek.txt",
        "Translators Brief lexicon of Extended Strongs for Greek — Abbott-Smith "
        "(1922, PD) definitions edited to extended Strong's by Tyndale House. "
        "CC BY 4.0. 9,550 entries."),
    "tflsj-greek-0-5624": (
        "https://raw.githubusercontent.com/STEPBible/STEPBible-Data/master/Lexicons/"
        "TFLSJ%20%200-5624%20-%20Translators%20Formatted%20full%20LSJ%20Bible%20lexicon%20-%20STEPBible.org%20CC%20BY.txt",
        "tflsj-greek-0-5624.txt",
        "Full Liddell-Scott-Jones, Bible edition, G0-G5624 — LSJ edited by "
        "Tyndale House scholars. CC BY 4.0. 5,709 entries, 2.17M Greek chars."),
    "tflsj-greek-extra": (
        "https://raw.githubusercontent.com/STEPBible/STEPBible-Data/master/Lexicons/"
        "TFLSJ%20extra%20-%20Translators%20Formatted%20full%20LSJ%20Bible%20lexicon%20-%20STEPBible.org%20CC%20BY.txt",
        "tflsj-greek-extra.txt",
        "Full LSJ, the G6000+ extras (LXX and variant vocabulary beyond Strong's "
        "range). CC BY 4.0. 3,840 entries."),
    "bdb-hebrew": (
        "https://raw.githubusercontent.com/eliranwong/unabridged-BDB-Hebrew-lexicon/"
        "master/unabridged-BDB-Hebrew-lexicon.csv.zip",
        "bdb-hebrew.tsv",
        "Brown-Driver-Briggs, A Hebrew and English Lexicon of the Old Testament "
        "(1906 — PD), UNABRIDGED. Repo states 'Public domain document'; formatting "
        "by Eliran Wong from Bible Analyzer data, scripture refs parsed by Stephen "
        "Ku et al. 10,022 entries, median 1,184 chars (the real thing, not the "
        "2.7MB abridged outline in OpenScriptures/HebrewLexicon)."),
    # ---- dictionaries of NAMES, not words (2026-10-19, Adam: "a classical
    # dictionary and a literary dictionary that are public domain") ----
    # Smith's DGRBM: London 1848, the 1873 printing; US public domain. Perseus's
    # TEI, pinned to a commit so the bytes cannot move under the manifest. The
    # markup is CC BY-SA 4.0 (repo licence.md, read 2026-10-19): credit Perseus,
    # share alike. Not one of Perseus's modernized texts -- its header records
    # no modernization. Chosen over Lempriere: Smith is the fuller, later work,
    # and the only machine-readable Lempriere (PG 68769) expands the printed
    # abbreviations, which relay lane B is holding for Adam.
    "smith-dgrbm": (
        "https://raw.githubusercontent.com/PerseusDL/canonical-pdlrefwk/"
        "02768b0c37d6102be4899fc0eb57f9d348195243/data/viaf88890045/003/"
        "viaf88890045.003.perseus-eng1.xml",
        "smith-dgrbm.xml",
        "Smith, Dictionary of Greek and Roman Biography and Mythology (1848; 1873 "
        "printing, PD). Perseus TEI, markup CC BY-SA 4.0. 19,893 entries + 8 "
        "sub-entries, each with Perseus's xml:id."),
    # Brewer's Character Sketches = the revised American edition of THE READER'S
    # HANDBOOK, ed. Marion Harland (New York: Selmar Hess, 1892), 4 vols, A-Z.
    # Each PG header read 2026-10-19: no COPYRIGHTED marker; Brewer d. 1897,
    # Harland d. 1922, published 1892. Brewer's Dictionary of Phrase and Fable,
    # the other natural pick, has no Gutenberg edition.
    "brewer-character-sketches-1": (
        "https://www.gutenberg.org/cache/epub/11431/pg11431.txt",
        "brewer-character-sketches-1.txt",
        "Brewer, Character Sketches of Romance, Fiction and the Drama, vol. I "
        "(A-Faliero), PG 11431. Headwords in capitals."),
    "brewer-character-sketches-2": (
        "https://www.gutenberg.org/cache/epub/58596/pg58596.txt",
        "brewer-character-sketches-2.txt",
        "Brewer, Character Sketches, vol. II (Falkland-Mark), PG 58596. "
        "Headwords in =bold=."),
    "brewer-character-sketches-3": (
        "https://www.gutenberg.org/cache/epub/20851/pg20851.txt",
        "brewer-character-sketches-3.txt",
        "Brewer, Character Sketches, vol. III (Mark Tapley-Sk), PG 20851. "
        "Headwords in =bold=."),
    "brewer-character-sketches-4": (
        "https://www.gutenberg.org/cache/epub/58988/pg58988.txt",
        "brewer-character-sketches-4.txt",
        "Brewer, Character Sketches, vol. IV (Skeggs-Z, three appendices), "
        "PG 58988. Headwords in =bold=."),
    # ---- Bible dictionaries for the hub pages (2026-11-03, vision map item 37) ----
    # CCEL's ThML is the house's first choice (scripture refs come pre-tagged),
    # but ccel.org was not reachable from the session that added these. The
    # CCEL files are CCEL's own ThML, byte copies kept in GitHub dataset repos
    # (CC BY 4.0 over its own parsing; the XML in 00_raw/ is CCEL's file as
    # published, header and all), PINNED to a commit and by sha256 below, so the
    # hosted rebuild fetches exactly these bytes. Rights read from each file.
    "easton": (
        "https://raw.githubusercontent.com/neuu-org/bible-dictionary-dataset/"
        "b8e82aa7ca847f4d97fb432cd965e398a111333c/data/00_raw/ccel/xml/easton_ebd2.xml",
        "easton-ebd.xml",
        "Easton's Bible Dictionary (M. G. Easton, Illustrated Bible Dictionary, 3rd ed., "
        "1897; PD). CCEL ThML ebd2 v2.0 (from the Online Bible), DC.Rights 'Public "
        "Domain'. 3,964 entries."),
    "nave": (
        "https://raw.githubusercontent.com/neuu-org/bible-topics-dataset/"
        "eeb9b7418be4d02c497d142da3b9890fad356252/data/00_raw/xml/nave_bible.xml",
        "nave-bible.xml",
        "Nave's Topical Bible (Orville J. Nave, 1896; PD). CCEL ThML nave/bible, the "
        "reference edition (topics + references, no quoted verses). DC.Rights EMPTY: "
        "held redistribute_whole false until CCEL's page is read. 5,322 topics."),
    # The atlas: Project Gutenberg 41140, from the Internet Archive's Gutenberg
    # mirror (gutenberg.org was not reachable). Header read 2026-11-03: no
    # COPYRIGHTED marker; printed copyrights 1884-1910 -- US public domain.
    "hurlbut-bible-atlas": (
        "https://archive.org/download/bibleatlasamanua41140gut/41140.txt",
        "hurlbut-bible-atlas.txt",
        "Jesse L. Hurlbut, The Rand-McNally Bible Atlas: A Manual of Biblical Geography "
        "and History (1884; 1910 printing), PG 41140 (ASCII). Text and its three printed "
        "indexes; the maps are images and are not carried."),
}

# sha256 of a lexicon file as fetched. A fetched file that differs is refused
# (renamed *.refused) rather than built. Pinned for the files added 2026-11-03.
LEXICON_SHA256 = {
    "easton": "10e3f432e38ee8197c30a613576dc363af3f29fa4aa90ebd0782533df906e5f1",
    "nave": "dc58dd4e37d5af639f508a4c64657b40f5ccbe727f523b219ffaa70d661f619d",
    "hurlbut-bible-atlas": "a5637c553ff33814e40ab2c6bd070cb87da9238c066be7328b84100b9a88ee64",
}


def check_pinned(slug, dest):
    """None if `dest` is the pinned file (or the slug has no pin); else why not."""
    import hashlib
    want = LEXICON_SHA256.get(slug)
    if not want or not os.path.exists(dest):
        return None
    got = hashlib.sha256(open(dest, "rb").read()).hexdigest()
    if got == want:
        return None
    os.replace(dest, dest + ".refused")
    return f"sha256 {got[:12]}..., not the pinned {want[:12]}... (kept as {os.path.basename(dest)}.refused)"


# ------------------------------------------------- Local sources (not fetched)
#
# A source of record that is a file Adam supplied, not a URL. It cannot be
# fetched, so it is PINNED: its sha256 is the identity, and the named script is
# the recipe from that exact file to data/corpus/. A different copy of "the
# same" book is refused by the script. Rights read per entry, as for every
# other manifest here.
#
# A source that cannot be fetched also cannot be rebuilt on a fresh clone,
# which is exactly what the hosted Armarium's rebuild is (clone -> this script
# -> structure_texts.py). So the recipe's OUTPUT ships in the repo, gzipped,
# under data/lexicons/ (PD text only), and this script unpacks it into
# data/corpus/ like any other fetch -- after checking it is byte-for-byte what
# the recipe made (paras sha256). Decided 2026-10-19 (Adam: "Can we get
# around the deploy gap?").
#
# slug -> (sha256 of the supplied file, recipe, corpus file, shipped copy,
#          sha256 of the unpacked corpus file, note)
LOCAL_SOURCES = {
    "brewer": (
        "f575cef46c5a94fb2eaab194c0e19bfc740900ec73094b3980a0ebe8bf95fd5c",
        "pipeline/extract_brewer.py --pdf <the PDF>",
        "lexicons/brewer-1894.paras.json",
        "data/lexicons/brewer-1894.paras.json.gz",
        "fb9e705796fd0f5dbb0725a6d0c2c74a754d05004a1ec871952152dfecd9ea6a",
        "E. Cobham Brewer, Dictionary of Phrase and Fable, New and Enlarged "
        "Edition of 1894 (Cassell). Brewer d. 1897; published 1894 -- public "
        "domain in the US and UK; no translator or later editor in this text. "
        "Supplied by Adam 2026-10-19 as a born-digital PDF (2,971pp, htmldoc "
        "1.8.23, 2003; text, not a scan). Archive.org scans of the 1894-95 "
        "printings exist (e.g. dictionaryofphra01brew, 1895) as a check copy; "
        "their OCR text layers are a worse reading than this transcription."),
}

# Working text the Unscanner made from a scan (2026-10-19). Its output is
# gitignored like the rest of data/corpus/, so a fresh clone (the hosted
# rebuild) fell back to the Archive's weaker djvu text. Same ruling as
# LOCAL_SOURCES: the working text of a PD book ships gzipped, and
# unpack_local() puts it where structure_texts.py prefers it, after its
# sha256 check. Regenerated 2026-10-19 from the same scans, and byte-identical
# to the 2026-10-17 build (the manifest's recorded sha256).
#
# slug -> (source, recipe, corpus file, shipped copy, sha256 unpacked, note)
SHIPPED_WORKING_TEXT = {
    "church-iliad-boys": (
        "archive.org iliadforboysgirl00chur_0",
        "python3 -m unscanner run church-iliad-boys --to-corpus --rights <reason>",
        "archive/church-iliad-boys.unscanned.json",
        "data/unscanned/church-iliad-boys.unscanned.json.gz",
        "d48108d4bb1e99d8776f29ab8ef370c3da936262945a44c43fcbd34831450e4e",
        "Unscanner reading of the LoC scan; the Archive marks it 'unaware of any "
        "copyright restrictions', so the run states the reason: first published "
        "1907, this printing 1923, both before 1931 -- US public domain."),
    "church-odyssey-boys": (
        "archive.org odysseyforboysgi00chur",
        "python3 -m unscanner run church-odyssey-boys --to-corpus",
        "archive/church-odyssey-boys.unscanned.json",
        "data/unscanned/church-odyssey-boys.unscanned.json.gz",
        "0ff9026e0d3b750aa4f6ba0e54d1b1455549ca224aff209bf7f285d2bf475786",
        "Unscanner reading of the NYPL scan (NOT_IN_COPYRIGHT)."),
}
# 2027-01-02: texts voted from several scans of one printing (pipeline/vote_scans.py), which keeps their pins.
with open(os.path.join(HERE, "..", "data", "unscanned", "voted.json"), encoding="utf-8") as _f:
    VOTED_TEXTS = json.load(_f)
SHIPPED_WORKING_TEXT.update({
    _s: (f"archive.org {_v['archive_id']}", f"python3 pipeline/vote_scans.py {_s}", f"archive/{_s}.unscanned.json",
         f"data/unscanned/{_s}.unscanned.json.gz", _v["sha256"], "voted from archive.org scans; first published 1931, US public domain 2027-01-01.")
    for _s, _v in VOTED_TEXTS.items()})

# slug -> (author, work, note)  — all probed 200 on 2026-07-21
CCEL = {
    "owen-mort":        ("owen", "mort", "Of the Mortification of Sin in Believers"),
    "owen-temptation":  ("owen", "temptation", "Of Temptation"),
    "owen-communion":   ("owen", "communion", "Of Communion with God"),
    "owen-glory":       ("owen", "glory", "Meditations on the Glory of Christ"),
    "flavel-fountain":  ("flavel", "fountain", "The Fountain of Life"),
    "bunyan-pilgrim":   ("bunyan", "pilgrim", "The Pilgrim's Progress"),
    "bunyan-holy_war":  ("bunyan", "holy_war", "The Holy War"),
    "edwards-affections": ("edwards", "affections", "Religious Affections"),
    "edwards-works1":   ("edwards", "works1", "Works of Jonathan Edwards, vol. 1 (1834 ed.)"),
    # 2026-09-28: the rest of CCEL's Edwards (see also edwards_shelf.json for
    # the Dwight / Worcester editions and early printings, raw OCR)
    "edwards-works2":   ("edwards", "works2", "Works of Jonathan Edwards, vol. 2 (1834 ed.)"),
    "edwards-sermons":  ("edwards", "sermons", "Select Sermons"),
    "edwards-treatiseongrace": ("edwards", "treatiseongrace", "Treatise on Grace"),
    "edwards-trinity":  ("edwards", "trinity", "An Unpublished Essay on the Trinity"),
    "edwards-will":     ("edwards", "will", "Freedom of the Will"),
}

# Calvin's Commentaries (Calvin Translation Society, 45 vols.) — CCEL's
# "Calvin's Commentaries—Complete" collection. Manifest-Ingest pilot library
# (Word Hoard vault, "Armarium Libraries" 2026-08-28): biggest, best-structured,
# uniformly-formatted CCEL corpus — if the ThML parser survives this, it
# survives the rest of the launch list. Slugs + volume titles confirmed
# against CCEL's own work-info page 2026-08-28; calcom01 probed 200 same day.
CALVIN_COMMENTARIES = {
    "calvin-com01": "Genesis 1-23",
    "calvin-com02": "Genesis 24-50",
    "calvin-com03": "Harmony of the Law, Vol. 1",
    "calvin-com04": "Harmony of the Law, Vol. 2",
    "calvin-com05": "Harmony of the Law, Vol. 3",
    "calvin-com06": "Harmony of the Law, Vol. 4",
    "calvin-com07": "Joshua",
    "calvin-com08": "Psalms 1-35",
    "calvin-com09": "Psalms 36-66",
    "calvin-com10": "Psalms 67-92",
    "calvin-com11": "Psalms 93-119",
    "calvin-com12": "Psalms 119-150",
    "calvin-com13": "Isaiah 1-16",
    "calvin-com14": "Isaiah 17-32",
    "calvin-com15": "Isaiah 33-48",
    "calvin-com16": "Isaiah 49-66",
    "calvin-com17": "Jeremiah-Lamentations 1-9",
    "calvin-com18": "Jeremiah-Lamentations 10-19",
    "calvin-com19": "Jeremiah-Lamentations 20-29",
    "calvin-com20": "Jeremiah-Lamentations 30-47",
    "calvin-com21": "Jeremiah-Lamentations 48-52",
    "calvin-com22": "Ezekiel 1-12",
    "calvin-com23": "Ezekiel 13-20",
    "calvin-com24": "Daniel 1-6",
    "calvin-com25": "Daniel 7-12",
    "calvin-com26": "Hosea",
    "calvin-com27": "Joel-Amos-Obadiah",
    "calvin-com28": "Jonah-Micah-Nahum",
    "calvin-com29": "Habakkuk-Zephaniah-Haggai",
    "calvin-com30": "Zechariah-Malachi",
    "calvin-com31": "Harmony of the Gospels, Vol. 1",
    "calvin-com32": "Harmony of the Gospels, Vol. 2",
    "calvin-com33": "Harmony of the Gospels, Vol. 3",
    "calvin-com34": "John 1-11",
    "calvin-com35": "John 12-21",
    "calvin-com36": "Acts 1-13",
    "calvin-com37": "Acts 14-28",
    "calvin-com38": "Romans",
    "calvin-com39": "1 Corinthians 1-14",
    "calvin-com40": "1 Corinthians 15-16, 2 Corinthians",
    "calvin-com41": "Galatians-Ephesians",
    "calvin-com42": "Philippians-Colossians-Thessalonians",
    "calvin-com43": "Timothy, Titus, Philemon",
    "calvin-com44": "Hebrews",
    "calvin-com45": "Catholic Epistles",
}
for _i in range(1, 46):
    _slug = f"calvin-com{_i:02d}"
    CCEL[_slug] = ("calvin", f"calcom{_i:02d}",
                   f"Commentary on {CALVIN_COMMENTARIES[_slug]} (Calvin Translation Society ed.)")

# G. K. Chesterton (1874-1936) — the public-domain library, 2026-09-29.
#
# RIGHTS RULE: US public domain = published 1930 or earlier (as of 2026). He
# died 1936, so the UK/life+70 rule clears everything, but the hosted chest is
# in the US and the US rule is the binding one. Every Gutenberg header below
# was grepped for "COPYRIGHTED Project Gutenberg" (none); every CCEL head reads
# DC.Rights "Public Domain" except queertrades/treesofpride (blank; 1905 and
# 1922, PD by date). No translators: all original English.
#
# SOURCE RULE: CCEL ThML first (stable section ids, scripRef harvest), then
# Gutenberg for what CCEL lacks. Where both hold a work, CCEL only.
#
# DELIBERATELY EXCLUDED (the completeness note):
#   ccel aquinas       — St. Thomas Aquinas (1933): US copyright until 2029.
#                        CCEL marks it PD (Canadian rule); we are US-hosted.
#   ccel preexistence  — "The Pre-Existence of Christ in Scripture,
#                        Patristics, and Creed": catalogued under Chesterton
#                        on CCEL but not a Chesterton work; rights unknown.
#   PG 130 / 16769     — Orthodoxy: taken from CCEL instead.
#   PG books where GKC is only illustrator (Belloc's novels), introducer
#   (Aesop, Gorky, Job, Cecil's History of the U.S., etc.) or contributor
#   (Joy Street annuals, Biography for Beginners); non-English PG
#   translations (Finnish, Portuguese); PG audio.
#   US-PD but on neither CCEL nor Gutenberg (would need archive.org scans ->
#   Unscanner, DEFERRED): The Incredulity of Father Brown (1926), The
#   Outline of Sanity (1926), The Return of Don Quixote (1927), Robert Louis
#   Stevenson (1927), Generally Speaking (1928), The Thing (1929), The Poet
#   and the Lunatics (1929), Four Faultless Felons (1930), The Resurrection
#   of Rome (1930), Come to Think of It (1930), and the uncollected
#   periodical essays.
#   Not yet PD in the US (1931+): Autobiography, The Well and the Shallows,
#   Chaucer, The Scandal of Father Brown, Aquinas, and the rest of the
#   1931-36 books.
CHESTERTON_CCEL = {   # slug -> (ccel work, title)
    "chesterton-america":      ("america", "What I Saw in America (1922)"),
    "chesterton-ball_cross":   ("ball_cross", "The Ball and the Cross (1909)"),
    "chesterton-defendant":    ("defendant", "The Defendant (1901)"),
    "chesterton-divorce":      ("divorce", "The Superstition of Divorce (1920)"),
    "chesterton-eugenics":     ("eugenics", "Eugenics and Other Evils (1922)"),
    "chesterton-everlasting":  ("everlasting", "The Everlasting Man (1925)"),
    "chesterton-heretics":     ("heretics", "Heretics (1905)"),
    "chesterton-historyengland": ("historyengland", "A Short History of England (1917)"),
    "chesterton-innocencebrown": ("innocencebrown", "The Innocence of Father Brown (1911)"),
    "chesterton-longbow":      ("longbow", "Tales of the Long Bow (1925)"),
    "chesterton-magic":        ("magic", "Magic: A Fantastic Comedy (1913)"),
    "chesterton-manalive":     ("manalive", "Manalive (1912)"),
    "chesterton-napoleon":     ("napoleon", "The Napoleon of Notting Hill (1904)"),
    "chesterton-orthodoxy":    ("orthodoxy", "Orthodoxy (1908)"),
    "chesterton-queertrades":  ("queertrades", "The Club of Queer Trades (1905)"),
    "chesterton-rightworld":   ("rightworld", "What Is Right with the World (1910 essay)"),
    "chesterton-thingsconsidered": ("thingsconsidered", "All Things Considered (1908)"),
    "chesterton-thursday":     ("thursday", "The Man Who Was Thursday (1908)"),
    "chesterton-toomuch":      ("toomuch", "The Man Who Knew Too Much (1922)"),
    "chesterton-treesofpride": ("treesofpride", "The Trees of Pride (1922)"),
    "chesterton-trifles":      ("trifles", "Tremendous Trifles (1909)"),
    "chesterton-victorianage": ("victorianage", "The Victorian Age in Literature (1913)"),
    "chesterton-whatwrong":    ("whatwrong", "What's Wrong with the World (1910)"),
    "chesterton-whitehorse":   ("whitehorse", "The Ballad of the White Horse (1911)"),
    "chesterton-wisdom":       ("wisdom", "The Wisdom of Father Brown (1914)"),
}
for _slug, (_work, _title) in CHESTERTON_CCEL.items():
    CCEL[_slug] = ("chesterton", _work, _title)

# slug -> (Gutenberg id, title, author as the book names it). Structured by
# structure_texts.py's prose converter with headings read from each book's
# own CONTENTS (contents_chapre). Verse collections and the one play (Magic,
# on CCEL) are paragraph/stanza-level first passes.
CHESTERTON_GUTENBERG = {
    "chesterton-calendar":     (45811, "A Chesterton Calendar (1911)", "G. K. Chesterton"),
    "chesterton-miscellany":   (2015, "A Miscellany of Men (1912)", "G. K. Chesterton"),
    "chesterton-alarms":       (9656, "Alarms and Discursions (1910)", "G. K. Chesterton"),
    "chesterton-dickens-appreciations": (22362, "Appreciations and Criticisms of the Works of Charles Dickens (1911)", "G. K. Chesterton"),
    "chesterton-dickens-bookman": (61760, "Charles Dickens (Bookman Booklets)", "G. K. Chesterton & F. G. Kitton"),
    "chesterton-dickens":      (68682, "Charles Dickens: A Critical Study (1906)", "G. K. Chesterton"),
    "chesterton-divorce-democracy": (62467, "Divorce versus Democracy (1916)", "G. K. Chesterton"),
    "chesterton-fancies":      (60164, "Fancies versus Fads (1923)", "G. K. Chesterton"),
    "chesterton-watts":        (64074, "G. F. Watts (1904)", "G. K. Chesterton"),
    "chesterton-shaw":         (19535, "George Bernard Shaw (1909)", "G. K. Chesterton"),
    "chesterton-greybeards":   (14706, "Greybeards at Play (1900)", "G. K. Chesterton"),
    "chesterton-irish":        (61758, "Irish Impressions (1919)", "G. K. Chesterton"),
    "chesterton-tolstoy":      (62045, "Leo Tolstoy (Bookman Booklets)", "G. K. Chesterton, G. H. Perris & Edward Garnett"),
    "chesterton-london":       (62048, "London (1914)", "G. K. Chesterton (photographs by A. L. Coburn)"),
    "chesterton-kitchener":    (25795, "Lord Kitchener (1917)", "G. K. Chesterton"),
    "chesterton-poems":        (31184, "Poems (1915)", "G. K. Chesterton"),
    "chesterton-browning":     (13342, "Robert Browning (1903)", "G. K. Chesterton"),
    "chesterton-francis":      (63084, "St. Francis of Assisi (1923)", "G. K. Chesterton"),
    "chesterton-tennyson":     (61764, "Tennyson (Bookman Booklets)", "G. K. Chesterton & Richard Garnett"),
    "chesterton-thackeray":    (62086, "Thackeray (Bookman Booklets)", "G. K. Chesterton & Lewis Melville"),
    "chesterton-appetite":     (11605, "The Appetite of Tyranny (1915)", "G. K. Chesterton"),
    "chesterton-barbara":      (32167, "The Ballad of St. Barbara, and Other Verses (1922)", "G. K. Chesterton"),
    "chesterton-berlin":       (11560, "The Barbarism of Berlin (1914)", "G. K. Chesterton"),
    "chesterton-conversion":   (76305, "The Catholic Church and Conversion (1926)", "G. K. Chesterton"),
    "chesterton-crimes":       (11554, "The Crimes of England (1915)", "G. K. Chesterton"),
    "chesterton-flyinginn":    (59239, "The Flying Inn (1914)", "G. K. Chesterton"),
    "chesterton-jerusalem":    (13468, "The New Jerusalem (1920)", "G. K. Chesterton"),
    "chesterton-diversity":    (60057, "The Uses of Diversity (1920)", "G. K. Chesterton"),
    "chesterton-wildknight":   (12037, "The Wild Knight and Other Poems (1900)", "G. K. Chesterton"),
    "chesterton-secretbrown":  (70175, "The Secret of Father Brown (1927)", "G. K. Chesterton"),
    "chesterton-carlyle":      (71159, "Thomas Carlyle (Bookman Booklets)", "G. K. Chesterton & J. E. Hodder-Williams"),
    "chesterton-twelvetypes":  (12491, "Twelve Types (1902)", "G. K. Chesterton"),
    "chesterton-usurers":      (2134, "Utopia of Usurers and Other Essays (1917)", "G. K. Chesterton"),
    "chesterton-variedtypes":  (14203, "Varied Types (1903)", "G. K. Chesterton"),
    "chesterton-blake":        (67639, "William Blake (1910)", "G. K. Chesterton"),
    "chesterton-winewater":    (35115, "Wine, Water, and Song (1915)", "G. K. Chesterton"),
}
for _slug, (_gid, _t, _a) in CHESTERTON_GUTENBERG.items():
    GUTENBERG_EXTRA[_slug] = _gid

# The Year 0 shelf (2026-11-02): the public-domain picture books and read-alouds on AmblesideOnline's
# Year 0 list, so the Word Hoard's My Reading page can link a child's Year 0 books to the Armarium
# (wordhoard data/ao/year0-armarium.json). Same shape and converter as the Chesterton shelf.
#
# RIGHTS: every header below was read for "COPYRIGHTED Project Gutenberg" (none), from the Internet
# Archive's mirror of each Gutenberg item (archive.org/details/<title><id>gut), because gutenberg.org
# was not reachable from the session that added them. All were first published 1880-1919; no translator.
# Where AO names an edition, it is the one taken: Milo Winter's Aesop (1919) and Jessie Willcox
# Smith's Child's Garden (1905). Of two Mrs. Tiggy-Winkle files, PG 15137 matches the other tales'
# transcription.
#
# NOT HERE (the completeness note):
#   Milne: Winnie-the-Pooh (1926), The House at Pooh Corner (1928), When We Were Very Young (1924),
#     Now We Are Six (1927). US public domain, and on Gutenberg since 2022-24, but not in the Internet
#     Archive's mirror, so their Gutenberg ids and rights lines were not read. A session that can
#     reach gutenberg.org adds them here.
#   The Little Engine That Could (1930 Platt & Munk): US PD since 2026-01-01; no Gutenberg text found.
#   Mother West Wind's Children (1911): no Gutenberg text found; Old Mother West Wind (1910) stands in
#     as AO's "etc." allows.
#   For the Children's Hour (Bailey & Lewis), Nursery Tales Told to Children, and the Reading-Literature
#     readers (Free & Treadwell): no Gutenberg text found. Archive.org scans -> Unscanner, DEFERRED.
#   Everything on the Year 0 list still in copyright, and the modern picture-book editions of
#     public-domain texts (Hiawatha, Wynken, the Just So picture books, the Potter board books).
YEAR0_GUTENBERG = {
    "potter-peter-rabbit":     (14838, "The Tale of Peter Rabbit (1902)", "Beatrix Potter"),
    "potter-two-bad-mice":     (45264, "The Tale of Two Bad Mice (1904)", "Beatrix Potter"),
    "potter-tiggy-winkle":     (15137, "The Tale of Mrs. Tiggy-Winkle (1905)", "Beatrix Potter"),
    "potter-jeremy-fisher":    (15077, "The Tale of Mr. Jeremy Fisher (1906)", "Beatrix Potter"),
    "potter-tom-kitten":       (14837, "The Tale of Tom Kitten (1907)", "Beatrix Potter"),
    "potter-jemima":           (14814, "The Tale of Jemima Puddle-Duck (1908)", "Beatrix Potter"),
    "potter-flopsy-bunnies":   (14220, "The Tale of the Flopsy Bunnies (1909)", "Beatrix Potter"),
    "potter-tittlemouse":      (17089, "The Tale of Mrs. Tittlemouse (1910)", "Beatrix Potter"),
    "harris-remus":            (2306, "Uncle Remus, His Songs and His Sayings (1880)", "Joel Chandler Harris"),
    "harris-remus-brer-rabbit": (22282, "Uncle Remus and Brer Rabbit (1907)", "Joel Chandler Harris"),
    "burgess-mother-west-wind": (2557, "Old Mother West Wind (1910)", "Thornton W. Burgess"),
    "burgess-reddy-fox":       (1825, "The Adventures of Reddy Fox (1913)", "Thornton W. Burgess"),
    "burgess-johnny-chuck":    (5844, "The Adventures of Johnny Chuck (1913)", "Thornton W. Burgess"),
    "burgess-peter-cottontail": (46866, "The Adventures of Peter Cottontail (1914)", "Thornton W. Burgess"),
    "stevenson-garden-verses": (25609, "A Child's Garden of Verses (1885; ill. Jessie Willcox Smith, 1905)",
                                "Robert Louis Stevenson"),
    "jacobs-english-fairy":    (7439, "English Fairy Tales (1890)", "Joseph Jacobs (coll. & ed.)"),
    "jacobs-more-english-fairy": (14241, "More English Fairy Tales (1894)", "Joseph Jacobs (coll. & ed.)"),
    "aesop-winter":            (19994, "The Aesop for Children (1919; pictures by Milo Winter)", "Aesop"),
    "real-mother-goose":       (10607, "The Real Mother Goose (1916; ill. Blanche Fisher Wright)", "Mother Goose"),
    "childhoods-favorites":    (19993, "Childhood's Favorites and Fairy Stories (1909)",
                                "ed. Hamilton Wright Mabie, Edward Everett Hale & William Byron Forbush"),
}
for _slug, (_gid, _t, _a) in YEAR0_GUTENBERG.items():
    GUTENBERG_EXTRA[_slug] = _gid

# The Kipling shelf (2026-11-03, Adam: "Give me a kippling shelf"): the ledger is pipeline/kipling_shelf.json,
# read here, never copied into this file. Its `gutenberg` rows are Rudyard Kipling's prose books, each a
# Project Gutenberg text from the GITenberg mirror PINNED to a commit and a sha256 (gutenberg.org revises
# its files in place, and was not reachable from the session that added them). Saved as
# data/corpus/kipling/<slug>.txt, always UTF-8: a row marked `"encoding": "latin-1"` is transcoded AFTER
# its sha256 is checked against the file as the mirror holds it. Every header was read for "COPYRIGHTED
# Project Gutenberg" (none); every book was first published in 1930 or before. His verse books are not
# here: they are volumes in the Poetry Hoard (wordhoard apps/poetryhoard/data/volumes.json, shelf
# "kipling"), which the Armarium binds as volumes. The ledger's `_waiting`, `_pending` and `_excluded`
# are the completeness note.
KIPLING_LEDGER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kipling_shelf.json")

def kipling_books():
    """{slug: row} for the Kipling shelf's prose books, in the ledger's order."""
    import json
    with open(KIPLING_LEDGER, encoding="utf-8") as f:
        return json.load(f)["gutenberg"]

def fetch_kipling(slug, row):
    import hashlib
    dest = os.path.join(CORPUS, "kipling", slug + ".txt")
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        return "skip"
    repo = row["mirror"].rstrip("/").rsplit("/", 1)[1]
    req = urllib.request.Request(GITENBERG_RAW.format(repo=repo, commit=row["commit"], fn=row["file"]), headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    got = hashlib.sha256(raw).hexdigest()
    if got != row["sha256"]:
        raise RuntimeError(f"sha256 {got[:12]}... is not the ledger's {row['sha256'][:12]}...; refused")
    if row.get("encoding") == "latin-1":
        raw = raw.decode("latin-1").encode("utf-8")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest + ".tmp", "wb") as f:      # atomic, rule 5
        f.write(raw)
    os.replace(dest + ".tmp", dest)
    return f"{len(raw):,} bytes (sha256 checked)"

# The author shelves (2026-11-03, Adam: "Get me Tolkien and C. S. Lewis shelves and populate the coming titles
# with their public domain release dates. Also [Dorothy] Sayers and all of Chesterton"). The ledger is
# pipeline/author_shelves.json, read here, never copied into this file: per author, what the house already
# holds, what it fetches here, what is free but not yet fetchable, and the completeness note. Every title
# still in US copyright is listed there by the day it opens; the same days are on the house release queue
# (wordhoard apps/thewordhoard/data/release-queue.json), titles and days only.
#
# What this file fetches from it:
#   `standard_ebooks`  a Standard Ebooks production, read from SE's own GitHub repository PINNED to a commit
#       (standardebooks.org and gutenberg.org were not reachable from the session that added them; GitHub
#       was). The spine's files are joined, in order, into data/corpus/standardebooks/<slug>.xhtml, each
#       after a `<!-- se-file: name -->` line, and the joined file's sha256 must be the ledger's pin. A row
#       with `files` takes only the spine files whose names start with it (C. S. Lewis's "Poetry" is two
#       books, Spirits in Bondage and Dymer). The imprint and uncopyright pages are always taken, and the
#       rights gate reads them: SE's CC0 dedication and its "believed to be in the United States public
#       domain" line must both be there, or the book is refused.
#   `archive_gutenberg`  a Project Gutenberg text from the Internet Archive's mirror of it, pinned by sha256.
AUTHOR_SHELVES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "author_shelves.json")
SE_RAW = "https://raw.githubusercontent.com/standardebooks/{repo}/{commit}/src/epub/{fn}"
SE_ALWAYS = ("imprint.xhtml", "uncopyright.xhtml")
SE_NOT_BOOK = ("titlepage.xhtml", "colophon.xhtml", "halftitlepage.xhtml", "loi.xhtml", "toc.xhtml")

def author_shelves():
    import json
    with open(AUTHOR_SHELVES, encoding="utf-8") as f:
        return json.load(f)

def se_books():
    """{slug: row (with `author`)} for every Standard Ebooks row on the author shelves, in ledger order."""
    out = {}
    for who, shelf in author_shelves()["shelves"].items():
        for slug, row in shelf.get("standard_ebooks", {}).items():
            out[slug] = dict(row, author=row.get("author") or shelf["author"])
    # The books a Public Domain Day opened (2026-12-24): pd<year>_shelf.json, pinned by pipeline/pin_se.py on the
    # day and never before it. Empty until then.
    import glob, json
    for path in sorted(glob.glob(os.path.join(os.path.dirname(AUTHOR_SHELVES), "pd2???_shelf.json"))):
        with open(path, encoding="utf-8") as f:
            for slug, row in json.load(f).get("_se_pins", {}).items():
                if slug in out:
                    raise ValueError(f"{slug} is pinned twice: author_shelves.json and {os.path.basename(path)}")
                out[slug] = row
    return out

def archive_gutenberg_books():
    out = {}
    for who, shelf in author_shelves()["shelves"].items():
        for slug, row in shelf.get("archive_gutenberg", {}).items():
            out[slug] = dict(row, author=row.get("author") or shelf["author"])
    return out

def se_spine(opf):
    """The spine's xhtml files, in reading order, from a content.opf."""
    import re as _re
    href = dict(_re.findall(r'<item href="text/([^"]+)" id="([^"]+)"', opf))
    ids = {v: k for k, v in href.items()}
    return [ids[i] for i in _re.findall(r'<itemref idref="([^"]+)"', opf) if i in ids]

def se_gate(joined):
    """SE's rights lines, read from the joined file's imprint and uncopyright: '' or why it is refused."""
    import re as _re
    flat = _re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", joined)).lower()
    why = [w for w, ok in (("no CC0 dedication", "cc0" in flat),
                           ("no US public-domain line", "believed to be in the united states public domain" in flat)) if not ok]
    return "; ".join(why)

def _se_get(url):
    # GitHub's raw host answers 429 when a shared address has asked too much (2027-01-01): wait as it says, then ask again.
    for wait in (5, 15, 30, 60, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code != 429 or wait is None:
                raise
            said = e.headers.get("Retry-After") or ""
            time.sleep(min(int(said), 120) if said.isdigit() else wait)

def se_join(row, get=None):
    """(the joined text of a Standard Ebooks book at row's commit, how many files), past the rights gate."""
    get = get or _se_get
    url = lambda fn: SE_RAW.format(repo=row["repo"], commit=row["commit"], fn=fn)
    spine = se_spine(get(url("content.opf")))
    pre = row.get("files")
    take = [f for f in spine if f in SE_ALWAYS or (f not in SE_NOT_BOOK and (not pre or f.startswith(pre)))]
    for f in SE_ALWAYS:
        if f not in take:
            take.append(f)
    joined = "".join(f"<!-- se-file: {f} -->\n" + get(url("text/" + f)) + "\n" for f in take)
    why = se_gate(joined)
    if why:
        raise RuntimeError(f"rights gate: {why}; refused")
    return joined, len(take)

def fetch_se(slug, row, corpus=None, get=None):
    """One Standard Ebooks book, joined from its pinned repository. Present: left alone."""
    import hashlib
    corpus = corpus or CORPUS
    dest = os.path.join(corpus, "standardebooks", slug + ".xhtml")
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        return "skip"
    joined, n = se_join(row, get)
    got = hashlib.sha256(joined.encode("utf-8")).hexdigest()
    if got != row["sha256"]:
        raise RuntimeError(f"sha256 {got[:12]}... is not the ledger's {str(row['sha256'])[:12]}...; refused")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest + ".tmp", "w", encoding="utf-8") as f:      # atomic, rule 5
        f.write(joined)
    os.replace(dest + ".tmp", dest)
    return f"{n} files, {len(joined):,} chars (sha256 checked)"

def fetch_archive_gutenberg(slug, row, corpus=None):
    import hashlib
    corpus = corpus or CORPUS
    dest = os.path.join(corpus, "archive", slug + ".txt")
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        return "skip"
    with urllib.request.urlopen(urllib.request.Request(ARCHIVE_TXT.format(id=row["ia"], fn=row["file"]), headers=UA), timeout=60) as r:
        raw = r.read()
    got = hashlib.sha256(raw).hexdigest()
    if got != row["sha256"]:
        raise RuntimeError(f"sha256 {got[:12]}... is not the ledger's {str(row['sha256'])[:12]}...; refused")
    if b"copyrighted project gutenberg" in raw[:20000].lower():
        raise RuntimeError("the Gutenberg header says COPYRIGHTED; refused")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest + ".tmp", "wb") as f:
        f.write(raw)
    os.replace(dest + ".tmp", dest)
    return f"{len(raw):,} bytes (sha256 checked)"

UA = {"User-Agent": "Canon-Corpus/0.1 (personal library research)"}

def fetch(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        return "skip"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    if len(data) < 1000:
        raise RuntimeError(f"suspiciously small ({len(data)} bytes): {url}")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as f:
        f.write(data)
    return f"{len(data):,} bytes"

def fetch_lexicon(url, dest):
    """Same as fetch(), but a .zip source is unpacked to `dest` — the BDB
    ships zipped and its inner filename is not stable enough to rely on, so
    take the single largest member."""
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        return "skip"
    if not url.endswith(".zip"):
        return fetch(url, dest)
    import io, zipfile
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        blob = r.read()
    zf = zipfile.ZipFile(io.BytesIO(blob))
    members = [m for m in zf.infolist()
               if not m.is_dir() and "__MACOSX" not in m.filename]
    if not members:
        raise RuntimeError(f"no usable member in {url}")
    biggest = max(members, key=lambda m: m.file_size)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as f:
        f.write(zf.read(biggest))
    return f"{biggest.file_size:,} bytes (unzipped {biggest.filename})"


def unpack_local(spec, corpus=None, root=None):
    """A LOCAL_SOURCES entry -> its corpus file. Present: left alone. Absent:
    unpacked from the shipped copy, refused unless its sha256 is the pin."""
    import gzip, hashlib
    sha, recipe, fn, shipped, psha, note = spec
    corpus = corpus or CORPUS
    root = root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dest = os.path.join(corpus, fn)
    if os.path.exists(dest):
        return "present"
    src = os.path.join(root, shipped)
    if not os.path.exists(src):
        raise RuntimeError(f"no shipped copy at {shipped}; run {recipe} (source sha256 {sha[:12]}...)")
    raw = gzip.open(src, "rb").read()
    got = hashlib.sha256(raw).hexdigest()
    if got != psha:
        raise RuntimeError(f"{shipped} unpacks to sha256 {got[:12]}..., not the pinned {psha[:12]}...")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest + ".tmp", "wb") as f:      # atomic, rule 5
        f.write(raw)
    os.replace(dest + ".tmp", dest)
    return f"{len(raw):,} bytes unpacked from {shipped} (sha256 checked)"


def main():
    if "--list" in sys.argv:
        for slug, (repo, path, note) in PERSEUS.items():
            print(f"perseus/{slug}: {note}")
        for slug, (path, note) in FIRST1K.items():
            print(f"first1k/{slug}: {note}")
        for slug, (path, note) in CSEL.items():
            print(f"csel/{slug}: {note}")
        for slug, (author, work, note) in CCEL.items():
            print(f"ccel/{slug}: {note}")
        for slug, (url, fn, note) in LEXICONS.items():
            print(f"lexicon/{slug}: {note}")
        for slug, gid in GUTENBERG_EXTRA.items():
            print(f"gutenberg/{slug}: pg{gid}")
        for slug, (ident, fn, note) in ARCHIVE_OCR.items():
            print(f"archive/{slug}: {ident} -- {note}")
        for slug, parts in GITENBERG.items():
            print(f"gitenberg/{slug}: " + " + ".join(f"{r}@{c[:7]}" for r, c, f in parts))
        for slug, (ident, fn, ext, title, author) in ARCHIVE_LAYOUT.items():
            print(f"archive/{slug}: {ident} -- {title}")
        for slug, row in kipling_books().items():
            print(f"kipling/{slug}: pg{row['id']} {row['title']} ({row['year']}) @{row['commit'][:7]}")
        for slug, row in se_books().items():
            print(f"standardebooks/{slug}: {row['repo']}@{row['commit'][:7]} {row['title']} ({row['year']})")
        for slug, row in archive_gutenberg_books().items():
            print(f"archive/{slug}: {row['ia']} {row['title']} ({row['year']})")
        for slug, (sha, recipe, fn, shipped, psha, note) in LOCAL_SOURCES.items():
            print(f"local/{slug}: {note}")
        for slug, (src, recipe, fn, shipped, psha, note) in SHIPPED_WORKING_TEXT.items():
            print(f"shipped/{slug}: {src} -- {note}")
        print(f"github/vulgate: {VULGATE['repo']}@{VULGATE['commit'][:7]} -- {VULGATE['note']}")
        print(f"github/douay: {DOUAY['repo']}@{DOUAY['commit'][:7]} -- {DOUAY['note']}")
        print(f"github/brenton: {BRENTON['repo']}@{BRENTON['commit'][:7]} -- {BRENTON['note']}")
        print(f"github/kjva: {KJVA['repo']}@{KJVA['commit'][:7]} -- {KJVA['note']}")
        print(f"ccel/lightfoot: {LIGHTFOOT['url']} -- {LIGHTFOOT['note']}")
        for slug, e in ENGLISH.items():
            if e.get("source") == "bss":
                print(f"bss/{slug}: Bible SuperSearch '{e['module']}' "
                      f"v{ENGLISH_BSS['module_version']} -- {e['title']}; PD")
                continue
            print(f"github/{slug}:{ENGLISH_PIN['repo']}@{ENGLISH_PIN['commit'][:7]} -- "
                  f"{e['title']}; PD")
        return
    failures = []
    for slug, (repo, path, note) in PERSEUS.items():
        dest = os.path.join(CORPUS, "perseus", slug + ".xml")
        try:
            print(f"perseus/{slug}: {fetch(perseus_url(slug), dest)}")
        except Exception as e:
            failures.append(slug); print(f"perseus/{slug}: FAIL {e}")
        time.sleep(0.5)
    for slug, (path, note) in FIRST1K.items():
        dest = os.path.join(CORPUS, "first1k", slug + ".xml")
        try:
            print(f"first1k/{slug}: {fetch(F1K_RAW.format(path=path), dest)}")
        except Exception as e:
            failures.append(slug); print(f"first1k/{slug}: FAIL {e}")
        time.sleep(0.5)
    for slug, (path, note) in CSEL.items():
        dest = os.path.join(CORPUS, "csel", slug + ".xml")
        try:
            print(f"csel/{slug}: {fetch(CSEL_RAW.format(path=path), dest)}")
        except Exception as e:
            failures.append(slug); print(f"csel/{slug}: FAIL {e}")
        time.sleep(0.5)
    for slug, (author, work, note) in CCEL.items():
        dest = os.path.join(CORPUS, "ccel", slug + ".xml")
        url = CCEL_XML.format(initial=author[0], author=author, work=work)
        try:
            print(f"ccel/{slug}: {fetch(url, dest)}")
        except Exception as e:
            failures.append(slug); print(f"ccel/{slug}: FAIL {e}")
        time.sleep(1.0)   # be polite to CCEL
    for slug, gid in GUTENBERG_EXTRA.items():
        dest = os.path.join(CORPUS, slug + ".txt")
        try:
            print(f"gutenberg/{slug}: {fetch(GUTENBERG_TXT.format(id=gid), dest)}")
        except Exception as e:
            failures.append(slug); print(f"gutenberg/{slug}: FAIL {e}")
        time.sleep(0.5)
    for slug, parts in GITENBERG.items():
        for i, (repo, commit, fn) in enumerate(parts):   # .0, .1: the order structure_texts reads
            dest = os.path.join(CORPUS, "gitenberg", f"{slug}.{i}.txt")
            try:
                print(f"gitenberg/{slug}.{i}: {fetch(GITENBERG_RAW.format(repo=repo, commit=commit, fn=fn), dest)}")
            except Exception as e:
                failures.append(slug); print(f"gitenberg/{slug}.{i}: FAIL {e}")
            time.sleep(0.5)
    for slug, row in kipling_books().items():
        try:
            print(f"kipling/{slug}: {fetch_kipling(slug, row)}")
        except Exception as e:
            failures.append(slug); print(f"kipling/{slug}: FAIL {e}")
        time.sleep(0.3)
    for slug, row in se_books().items():
        try:
            print(f"standardebooks/{slug}: {fetch_se(slug, row)}")
        except Exception as e:
            failures.append(slug); print(f"standardebooks/{slug}: FAIL {e}")
    for slug, row in archive_gutenberg_books().items():
        try:
            print(f"archive/{slug}: {fetch_archive_gutenberg(slug, row)}")
        except Exception as e:
            failures.append(slug); print(f"archive/{slug}: FAIL {e}")
    for slug, (ident, fn, note) in ARCHIVE_OCR.items():
        dest = os.path.join(CORPUS, "archive", slug + ".txt")
        try:
            print(f"archive/{slug}: {fetch(ARCHIVE_TXT.format(id=ident, fn=fn), dest)}")
        except Exception as e:
            failures.append(slug); print(f"archive/{slug}: FAIL {e}")
        time.sleep(0.5)
    for slug, (ident, fn, ext, title, author) in ARCHIVE_LAYOUT.items():
        dest = os.path.join(CORPUS, "archive", slug + ext)
        try:
            print(f"archive/{slug}: {fetch(ARCHIVE_TXT.format(id=ident, fn=urllib.parse.quote(fn)), dest)}")
        except Exception as e:
            failures.append(slug); print(f"archive/{slug}: FAIL {e}")
        time.sleep(0.5)
    for slug, (url, fn, note) in LEXICONS.items():
        dest = os.path.join(CORPUS, "lexicons", fn)
        try:
            got = fetch_lexicon(url, dest)
            bad = check_pinned(slug, dest)
            if bad:
                raise RuntimeError(bad)
            print(f"lexicon/{slug}: {got}")
        except Exception as e:
            failures.append(slug); print(f"lexicon/{slug}: FAIL {e}")
        time.sleep(0.5)
    for slug, spec in list(LOCAL_SOURCES.items()) + list(SHIPPED_WORKING_TEXT.items()):
        try:
            print(f"local/{slug}: {unpack_local(spec)}")
        except Exception as e:
            failures.append(slug); print(f"local/{slug}: FAIL {e}")
    try:
        print(f"github/vulgate: {fetch_vulgate()}")
    except Exception as e:
        failures.append("vulgate"); print(f"github/vulgate: FAIL {e}")
    try:
        print(f"github/douay: {fetch_douay()}")
    except Exception as e:
        failures.append("douay"); print(f"github/douay: FAIL {e}")
    try:
        print(f"github/brenton: {fetch_brenton()}")
        print(f"github/kjva: {fetch_kjva()}")
    except Exception as e:
        failures.append("brenton"); print(f"github/brenton: FAIL {e}")
    try:
        print(f"ccel/lightfoot: {fetch_lightfoot()}")
    except Exception as e:
        failures.append("lightfoot"); print(f"ccel/lightfoot: FAIL {e}")
    for slug, en in ENGLISH.items():
        src = "bss" if en.get("source") == "bss" else "github"
        try:
            print(f"{src}/{slug}: {fetch_english(slug)}")
        except Exception as e:
            failures.append(slug); print(f"{src}/{slug}: FAIL {e}")
    print("DONE" + (f" ({len(failures)} failures: {failures})" if failures else " — all fetched/present"))

if __name__ == "__main__":
    main()
