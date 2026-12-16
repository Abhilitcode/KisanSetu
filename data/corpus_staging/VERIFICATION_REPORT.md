# KisanSetu — Corpus Reconciliation and Verification Report (v2)

**Date:** 2026-12-16 (night).

**Scope:** collection and verification only. Nothing was ingested. The following were **not** changed:
- the index and `data/raw`;
- the application and UI;
- `.env`.

**Files:**
- **Round 1:** this report, the manifest and the raw results are preserved as `*_v1.*` in this folder.
- **Per-candidate detail:** `source_manifest.csv` / `.json` (56 rows: 44 inventory entries + 12 earlier downloads not in the inventories).
- **Per-page detail:** `verification_raw.json`.

## 0. Bottom line

- **Hindi:** none of the 10 inventory documents is usable.
  - 9 are typed in Kruti Dev legacy fonts, so their Hindi text extracts as Latin letters.
  - 1 (the NSRI bulletin) is a scanned image with no text.

  The only usable Hindi source is still the **IIMR millets book** from round 1 (PARTIAL, about 20% of words wrong).
- **Marathi:** none of the 17 inventory entries is usable.
  - 10 were collected: 4 have legacy-font text, 2 are image-only, 4 have broken Unicode.
  - 7 could not be located.

  **No Marathi document is recommended.**
- **English:** the corpus gains 7 recommended inventory documents and 6 recommended round-1 documents.
  - 4 NIPHM packages are **on hold for licensing**.
  - 3 inventory files are byte-identical to files **already indexed**.
- **Recommended for ingestion:** **13 English + 1 Hindi (PARTIAL)**. Nothing is approved yet.
- **New licensing finding:** the **already-indexed tomato IPM package** says "For internal circulation only / Not for sale". This affects the live index.

## 1. Method

The method is the same as round 1:
- Downloads come only from official institutional hosts. Each file sits in its own folder under `data/corpus_staging/<lang>/<institution>/` and keeps its original file name. The ICAR e-patrika downloads, which have no file name, are named `H<nn>_<magazine>_<ids>.pdf`.
- Each PDF is checked with `scripts/verify_corpus.py` (PyMuPDF text statistics; no OCR or models).
- I read the extracted text and fonts by hand for every failed or partial file. Devanagari word-error rates are my estimates from about 60-word samples. I am not a native speaker; a native speaker should confirm them.
- I scanned the full text of every English PDF for "internal circulation", "not for sale" and "without permission". In round 1 I checked only the first pages, which missed NIPHM Onion.
- Exact duplicates were identified by SHA-256.

**Five states**, tracked separately for every row (columns `1_`–`5_` in the manifest):

| State | Meaning |
|---|---|
| 1. Source discovered | Listed in an inventory or found in round 1 |
| 2. PDF located | An exact PDF URL on an official host is known |
| 3. PDF downloaded | Bytes saved and confirmed as `%PDF` |
| 4. Text verified | PASS / PARTIAL / FAIL from PyMuPDF extraction plus manual review |
| 5. Approved for ingestion | **No row is approved.** This needs your decision |

## 2. Counts by language

| | Inventory entries | 1 Discovered | 2 Located | 3 Downloaded | 4 Text PASS | 4 PARTIAL | 4 FAIL | Recommended | 5 Approved |
|---|---|---|---|---|---|---|---|---|---|
| Hindi | 10 + 1 tracked partial | 11 | 10 | 10 | 0 | 0 | 10 | 0 | 0 |
| Marathi | 14 titles = 17 entries (5a–5d) | 17 | 10 | 10 | 0 | 0 | 10 | 0 | 0 |
| English | 16 | 16 | 16 | 16 (3 identical to indexed files) | 12 | 0 | 1 | 7 | 0 |
| *Not in inventories (round 1)* | — | 12 | 12 | 12 | 7 | 1 | 4 | 7 (6 en + 1 hi) | 0 |
| **Total** | **44** | **56** | **48** | **48** | **19** | **1** | **25** | **14** | **0** |

**45 PDFs** are staged. The other 3 downloads were exact duplicates of indexed files; their staged copies were removed and their hashes kept in `duplicates_of_indexed.sha256`.

## 3. Matching existing downloads against the inventories

| Inventory entry | Round-1 file | Result |
|---|---|---|
| EN-10 NIPHM Sugarcane | `en/niphm/Sugarcane.pdf` | Same URL; already verified (PASS) |
| EN-11 NIPHM Cotton | `en/niphm/Cotton.pdf` | Same URL; already verified (PASS) |
| EN-15 NIPHM Onion | `en/niphm/Onion.pdf` | Same URL; already verified (PASS) |
| EN-16 NIPHM Redgram | `en/niphm/Redgram.pdf` | Same URL; already verified (PASS) |
| MR-04 MPKV शिफारशी 2022 | *(round 1 had only the 2024 and 2025 Marathi editions)* | **Not a match.** The 2022 edition was downloaded new; it is an alternate year of the same series |

The other 12 round-1 files are **not in the inventories**: MPKV 2024/2025 en and mr; NIPHM Chickpea, Groundnut and Brinjal; CRIDA Ahmednagar; IIMR GAP en, hi and mr; IIMR Hindi book. They are kept as rows `X-01`…`X-12`.

## 4. Duplicates and alternate editions

**Exact duplicates of indexed files** (byte-identical, SHA-256):

| Inventory | Official URL | Identical to (already indexed) |
|---|---|---|
| EN-01 MPKV 2026 English | `mpkv.ac.in/Uploads/Research/20261027_115327_5b42…pdf` | `data/raw/mpkv/recommendations_2026/mpkv_recommendations_2026_en.pdf` |
| EN-09 NIPHM Soyabean | `niphm.gov.in/IPMPackages/Soyabean.pdf` | `data/raw/ppqs/ipm_packages/soybean_ipm_package.pdf` |
| EN-14 NIPHM Tomato-R | `niphm.gov.in/IPMPackages/Tomato-R.pdf` | `data/raw/ppqs/ipm_packages/tomato_ipm_package.pdf` |

These URLs can fill the empty `source_url` of three indexed documents, if you approve that. §16 of the handoff said the tomato file differed from NIPHM's `Tomato.pdf`; that is still true, because the indexed file is `Tomato-R.pdf`.

**Alternate editions:**
- MPKV Recommendations: English 2023, 2024, 2025 (staged) and 2026 (indexed); Marathi 2022, 2024, 2025 (staged, all failing) and 2026 (indexed, garbled).
- PDKV Recommendations: English 2023 and 2025.
- DBSKKV Joint Agresco: only 2018 English collected. The DBSKKV page also lists English and Marathi editions for 2010–2024 (not collected).
- IIMR GAP millet manual: English, Hindi and Marathi editions of the same content.
- CICR weekly cotton advisories: the Marathi series 2025–26 and 2026–27 is in CICR's media library (more than 40 issues); only the 4 inventory issues were collected.
- शेतकरी मासिक: the August 2015 issue was not found. An **August 2023** issue on the same topic ("कीड व रोग व्यवस्थापन") exists on krishi.maharashtra.gov.in. It was **not downloaded**, and its search-index title is legacy-font garbage.

## 5. Verification status of every candidate

### 5.1 Hindi inventory

| ID | Document | Located at | Local file (`data/corpus_staging/…`) | Text | Cause |
|---|---|---|---|---|---|
| HI-01 | ICAR-NSRI Technical Bulletin 21 (2026), soybean | `icar-nsri.res.in/newwebsitehindi/pdfdoc/TechnicalBulletin14-04-26.pdf` | `hi/icar_nsri/H01_NSRI_TechnicalBulletin14-04-26.pdf` | ❌ FAIL | 64 pages, **all scanned images**, no text layer |
| HI-02 | बसंतकालीन गन्ने की उन्नत खेती (Feb 2023) | `epatrika.icar.org.in/…/kheti/article/download/142/606/3382` | `hi/icar_kheti/H02_kheti_142_606_3382.pdf` | ❌ FAIL | Kruti Dev |
| HI-03 | गन्ने में अंतःफसलीकरण से खरपतवार प्रबंधन (Aug 2023) | `…/kheti/article/download/627/748/3537` | `hi/icar_kheti/H03_kheti_627_748_3537.pdf` | ❌ FAIL | Kruti Dev |
| HI-04 | जलवायु अनुकूल कृषि में धान की सीधी बुआई (Dec 2023) | `…/kheti/article/download/937/753/3542` | `hi/icar_kheti/H04_kheti_937_753_3542.pdf` | ❌ FAIL | Kruti Dev |
| HI-05 | धान में सूत्रकृमि प्रबंधन (Dec 2022) | `…/kheti/article/download/70/568/3333` | `hi/icar_kheti/H05_kheti_70_568_3333.pdf` | ❌ FAIL | Kruti Dev |
| HI-06 | संसाधन संरक्षण से गेहूं की खेती (Jul 2023) | `…/kheti/article/download/469/719/3507` | `hi/icar_kheti/H06_kheti_469_719_3507.pdf` | ❌ FAIL | Kruti Dev |
| HI-07 | जैविक खेती से गेहूं का उत्पादन (May 2023) | `…/kheti/article/download/332/686/3472` | `hi/icar_kheti/H07_kheti_332_686_3472.pdf` | ❌ FAIL | Kruti Dev |
| HI-08 | टमाटर की खेती से बढाएं आय (Jan–Feb 2023) | `…/phalphool/article/download/124/901/3692` | `hi/icar_phalphool/H08_phalphool_124_901_3692.pdf` | ❌ FAIL | Kruti Dev |
| HI-09 | खरीफ प्याज की खेती (Mar–Apr 2024) | `…/phalphool/article/download/1154/983/3789` | `hi/icar_phalphool/H09_phalphool_1154_983_3789.pdf` | ❌ FAIL | Kruti Dev |
| HI-10 | अरहर उत्पादन की उन्नत विधि (Mar 2023) | `…/kheti/article/download/196/626/3409` | `hi/icar_kheti/H10_kheti_196_626_3409.pdf` | ❌ FAIL | Kruti Dev |
| HI-11 | ICAR-DWR Soybean Weed Management 2025 *(tracked partial)* | not located | — | not verified | No URL supplied; `dwr.icar.gov.in` does not resolve |

**Kruti Dev:**
- The articles use Kruti Dev / Walkman-Chanakya fonts. PyMuPDF returns **zero Devanagari characters**: खेती comes out as `[ksrh`, गन्ने as `xUus`.
- I matched all 9 titles to the inventory by searching for these Kruti Dev spellings.
- Readable Hindi would need font conversion, which the project rules do not allow.

**NSRI:**
- Windows rejects the site's certificate chain (eMudhra CA; the certificate itself is valid until 2027-01-12).
- The file was downloaded with Python `requests`, which still verified the certificate (against the certifi bundle).

### 5.2 Marathi inventory

| ID | Document | Located at | Local file | Text | Cause |
|---|---|---|---|---|---|
| MR-01 | खरीप हंगामातील बिजोत्पादन कार्यक्रम … काळजी (PDKV) | `pdkv.ac.in/Admin/pdf/khariphangam-bijotpadan-24.pdf` | `mr/pdkv/khariphangam-bijotpadan-24.pdf` | ❌ FAIL | Unicode (Mangal) but broken mapping, ~50% of words wrong ("बबयाण्याचे", "सुिाररत") |
| MR-02 | अग्रोटेक २०२४ … (PDKV) | **not located** | — | — | No listing page for PDKV articles; searches found only Agrotech circulars and tenders |
| MR-03 | ऊस पाचट व्यवस्थापन तंत्रज्ञान (VNMKV) | `vnmkv.ac.in/static/documents/farmers/Folders_Leaflets/Sugarcane.pdf` (listed by exact title on `vnmkv.ac.in/FC_Folders.php`) | `mr/vnmkv/Sugarcane.pdf` | ❌ FAIL | 2 pages, **image-only**. "प्रसारण क्र. १०/२०२२" cannot be confirmed |
| MR-04 | पीक उत्पादन तंत्रज्ञान शिफारशी २०२२ (MPKV) | `mpkv.ac.in/Uploads/Research/2022-Marathi_20230913025026.pdf` | `mr/mpkv/2022-Marathi_20230913025026.pdf` | ❌ FAIL | DV-Surekh; extracts as Latin letters |
| MR-05a | CICR कापूस साप्ताहिक सल्ला, अंक ३ (25 Jun–1 Jul 2026) | `aiccip.cicr.org.in/wp-content/uploads/2026/06/Marathi-Third-Weekly-Advisory-for-Cotton-25th-June-to-1st-July-2026.pdf` | `mr/icar_cicr/` (same name) | ❌ FAIL | Broken Unicode, ~40% wrong ("पेरिी", "पपकावर") |
| MR-05b | … अंक ४ (2–8 Jul 2026) | `…/2026/07/Marathi_-Fourth-Weekly-Advisory-2nd-to-8th-July-2026.pdf` | `mr/icar_cicr/` | ❌ FAIL | As 5a |
| MR-05c | … अंक ५ (9–15 Jul 2026) | `…/2026/07/Marathi-Fifth-Weekly-Advisory-for-Cotton-9th-to-15th-July-2026.pdf` | `mr/icar_cicr/` | ❌ FAIL | As 5a |
| MR-05d | … अंक ७ (23–29 Jul 2026) | `…/2026/07/Marathi-Seventh-Weekly-Advisory-for-Cotton-23th-to-29nd-July-2026.pdf` | `mr/icar_cicr/` | ❌ FAIL | As 5a |
| MR-06 | शेतकरी सल्ला – जलसंधारण सरी (MPKV) | **not located** | — | — | MPKV lists only its latest advisories (nos. 468–474) in a home-page ticker; no archive found |
| MR-07 | प्लॅस्टिक आच्छादनावरील भात-मधुमका-मूग … (DBSKKV) | `dbskkv.org/pdfs/faq-qr/Plastic%20Achhadanavaril%20Bhat%20Madhumaka%20(2).pdf` | `mr/dbskkv/Plastic_Achhadanavaril_Bhat_Madhumaka_(2).pdf` | ❌ FAIL | Kruti Dev |
| MR-08 | उत्तर कोकण … एकात्मिक कृषी पद्धती मॉडेल (DBSKKV) | `dbskkv.org/pdfs/faq-qr/Ekatmik%20krishi%20padhati%20Model.pdf` | `mr/dbskkv/Ekatmik_krishi_padhati_Model.pdf` | ❌ FAIL | Kruti Dev |
| MR-09 | रब्बी पीक सल्ला : गहू व खरीप कांदा (MPKV) | **not located** | — | — | As MR-06 |
| MR-10 | टोमॅटोवरील करपा, फळसड (MPKV) | **not located** | — | — | As MR-06 |
| MR-11 | कांदा पीक सल्लागार (DOGR) | `dogr.res.in/images/TechnicalBulletin/OnionCA_Mar.pdf` | `mr/icar_dogr/OnionCA_Mar.pdf` | ❌ FAIL | 2 pages, **image-only**. URL **inferred** from the English file's name; not linked from any page I found |
| MR-12 | रबी हंगामातील कांदा लागवड (PDKV) | **not located** | — | — | As MR-02 |
| MR-13 | कडधान्य पिके — कृषीदर्शनी (Maharashtra Dept.) | **not located** | — | — | The department's publication lists load by script; searches found only scheme circulars |
| MR-14 | शेतकरी मासिक ऑगस्ट २०१५ विशेषांक | **not located** | — | — | Only the August 2023 issue was found (see §4) |

**Notes:**
- **DBSKKV:** both files were found in the site's web-app code. In each case the transliterated file name matches the title.
- **CICR:** the four Marathi issues are not linked from the advisory page. They were found in CICR's public WordPress media library. Issues 5 and 7 match the inventory's dates exactly.
- **Weather decision:** the CICR advisories are dated weekly advisories with rainfall data. Even with clean text, they would fall under the no-weather decision.

### 5.3 English inventory

| ID | Document | Local file | Text | Recommendation |
|---|---|---|---|---|
| EN-01 | MPKV Recommendations 2026 | identical to indexed file | n/a | Already indexed |
| EN-02 | MPKV Recommendations 2023 | `en/mpkv/2023-English_20230913025314.pdf` | ✅ PASS (13 p) | **Recommend** |
| EN-03 | PDKV Joint Agresco-2025 recommendations | `en/pdkv/Recom-2025English.pdf` | ✅ PASS (15 p) | **Recommend** |
| EN-04 | PDKV Recommendations 2022-2023 | `en/pdkv/Recom-2023English.pdf` | ✅ PASS (8 p) | **Recommend** |
| EN-05 | DBSKKV Research Recommendations 2018 | `en/dbskkv/Joint_Agresco-2018_English_Recomendations.pdf` | ✅ PASS (8 p) | **Recommend** |
| EN-06 | CICR 13th Weekly Cotton Advisory (3–9 Sep 2026) | `en/icar_cicr/XIII__Weekly_Advisory_for_Cotton_-03rd-to-09th-Sep2026.pdf` | ✅ PASS (15 p) | Exclude (weather decision) |
| EN-07 | CICR Illustrative Guide to Cotton Cultivation, North Zone | `en/icar_cicr/An-Illustrative-Guide-to-Cotton-Cultivation-in-the-North-Zone-of-India-12-03-2026-2.pdf` | ✅ PASS (150 p) | **Recommend** (see note) |
| EN-08 | DOGR Onion Crop Advisor (English) | `en/icar_dogr/OnionCA_Eng.pdf` | ❌ FAIL (image-only) | Exclude |
| EN-09 | NIPHM Soybean | identical to indexed file | n/a | Already indexed |
| EN-10 | NIPHM Sugarcane | `en/niphm/Sugarcane.pdf` | ✅ PASS | **Hold (licence)** |
| EN-11 | NCIPM/DPPQ&S Cotton | `en/niphm/Cotton.pdf` | ✅ PASS | **Recommend** |
| EN-12 | NCIPM/DPPQ&S Rice | `en/niphm/Rice.pdf` | ✅ PASS (53 p) | **Recommend** |
| EN-13 | NIPHM Wheat | `en/niphm/Wheat.pdf` | ✅ PASS (83 p) | **Hold (licence)** |
| EN-14 | NIPHM Tomato-R | identical to indexed file | n/a | Already indexed (**licence concern**) |
| EN-15 | NIPHM Onion | `en/niphm/Onion.pdf` | ✅ PASS | **Hold (licence)** |
| EN-16 | NIPHM Redgram | `en/niphm/Redgram.pdf` | ✅ PASS | **Hold (licence)** |

**Notes:**
- **EN-05 URL:** the inventory URL was wrong. `dbskkv.org/assets/pdf/…` serves the site's HTML home page. The real file is `https://www.dbskkv.org/pdfs/recommendations/Joint%20Agresco-2018%20English%20Recomendations.pdf`.
- **EN-01 host:** `www.mpkv.ac.in` fails the TLS handshake, but the same path on `mpkv.ac.in` works.
- **EN-07 relevance:** the guide covers North India (Punjab, Haryana, Rajasthan), not Maharashtra. It carries ICAR's standard "not to be reproduced without permission" line.
- **PDKV 2025:** the one "garbled" page flag was a false positive caused by symbol-font bullets.
- **Image-only pages:** pages flagged "suspect" or image-only in passing files are tables, species lists, covers and photos.

### 5.4 Round-1 files not in the inventories

| ID | Document | Text | Recommendation |
|---|---|---|---|
| X-01 / X-02 | MPKV Recommendations 2025 / 2024 (en) | ✅ PASS | **Recommend** |
| X-03 / X-04 / X-05 | NCIPM/NIPHM Chickpea, Groundnut, Brinjal | ✅ PASS; no restriction statement | **Recommend** |
| X-06 | CRIDA Ahmednagar contingency plan | ✅ PASS | Exclude (your weather decision) |
| X-07 | IIMR GAP millets manual (en) | ✅ PASS | **Recommend** |
| X-08 | IIMR Hindi millets book | 🟡 **PARTIAL** (~20% of words wrong) | **Recommend with a visible text-quality warning** |
| X-09 / X-10 | IIMR GAP manual (hi / mr) | ❌ FAIL (~50% / ~45%) | Exclude |
| X-11 / X-12 | MPKV शिफारशी 2025 / 2024 (mr) | ❌ FAIL (~50% / ~55%) | Exclude (2025: your decision) |

## 6. Licensing concerns

| Document | Statement | Effect |
|---|---|---|
| NIPHM Sugarcane, Onion, Redgram, Wheat | "For internal circulation only" / "Not for sale" (citation page) | **Held**, not recommended until reuse is clarified. **Onion was missed in round 1.** |
| **Indexed** `tomato_ipm_package.pdf` (= NIPHM Tomato-R) | Same statement, p. 4 | **Already in the live index.** Your call: keep it, or remove it and rebuild |
| CICR North Zone cotton guide | "not to be reproduced … without permission of ICAR-CICR" | Standard copyright. We show short passages with attribution and do not redistribute the file. Low risk, but noted |
| All others | No restriction statement found in the extracted text | Reuse policies not checked on the websites |

Other NIPHM/NCIPM packages (Cotton, Rice, Chickpea, Groundnut, Brinjal, and the indexed Soybean) show "© 2014 DPPQ&S" or no statement, and no circulation restriction.

## 7. Recommended ingestion list (awaiting your approval)

**Recommended: 14 documents (13 English + 1 Hindi PARTIAL).**

| # | ID | Document | Lang | Notes |
|---|---|---|---|---|
| 1 | EN-02 | MPKV Recommendations 2023 | en | Needs its own section-heading map |
| 2 | X-02 | MPKV Recommendations 2024 | en | Needs its own section-heading map |
| 3 | X-01 | MPKV Recommendations 2025 | en | |
| 4 | EN-04 | PDKV Recommendations 2022-2023 | en | Vidarbha |
| 5 | EN-03 | PDKV Joint Agresco-2025 | en | Vidarbha |
| 6 | EN-05 | DBSKKV Recommendations 2018 | en | Konkan |
| 7 | EN-11 | IPM Package – Cotton | en | |
| 8 | EN-12 | IPM Package – Rice | en | New crop (paddy) |
| 9 | X-03 | IPM – Chickpea | en | |
| 10 | X-04 | IPM Package – Groundnut | en | |
| 11 | X-05 | AESA IPM – Brinjal | en | Year not printed |
| 12 | X-07 | IIMR GAP millets manual | en | Pairs with #14 for cross-language search |
| 13 | EN-07 | CICR North-Zone cotton guide | en | Optional: not Maharashtra-specific |
| 14 | X-08 | IIMR Hindi millets book | hi | **PARTIAL**: ingest only with a visible extraction warning (like the Marathi MPKV 2026 note) |

**Not recommended, and why:**
- **Licence hold (4):** NIPHM Sugarcane, Onion, Redgram, Wheat.
- **Weather / time-bound (2 English + the CICR Marathi issues):** CRIDA Ahmednagar, CICR weekly advisory (EN-06), CICR Marathi issues MR-05a–d.
- **Text failed (25):**
  - all 10 Hindi inventory files;
  - all 10 collected Marathi inventory files;
  - DOGR English (image-only);
  - IIMR GAP Hindi and GAP Marathi;
  - MPKV Marathi 2024 and 2025.
- **Already indexed (3):** EN-01, EN-09, EN-14.
- **Not located (8):** MR-02, MR-06, MR-09, MR-10, MR-12, MR-13, MR-14 and HI-11.

**What this means for the demo:**
- **Hindi** would have 1 document (PARTIAL quality).
- **Marathi** would stay at the single indexed MPKV 2026 file (garbled).
- **New crops:** paddy, cotton, chickpea, groundnut, brinjal, millets.
- **Without the held packages,** sugarcane, onion and pigeonpea stay covered only by the MPKV/PDKV recommendations.

**Before any build:**
- `build_index.py --dry-run` on the approved files;
- registry entries, including heading maps for MPKV 2023/2024 and the PDKV/DBSKKV formats;
- rerunning the 28-query evaluation.

## 8. Local paths of all 45 collected PDFs

All paths are under `data/corpus_staging/`:

```
en/dbskkv/Joint_Agresco-2018_English_Recomendations.pdf
en/icar_cicr/An-Illustrative-Guide-to-Cotton-Cultivation-in-the-North-Zone-of-India-12-03-2026-2.pdf
en/icar_cicr/XIII__Weekly_Advisory_for_Cotton_-03rd-to-09th-Sep2026.pdf
en/icar_crida/MH2-AHMEDNAGAR_31.03.2011.pdf
en/icar_dogr/OnionCA_Eng.pdf
en/icar_iimr/GAP-English.pdf
en/mpkv/2023-English_20230913025314.pdf
en/mpkv/2024-English_20241017111319.pdf
en/mpkv/2025-English_20250808061909.pdf
en/niphm/Brinjal.pdf
en/niphm/Chickpea.pdf
en/niphm/Cotton.pdf
en/niphm/Groundnut.pdf
en/niphm/Onion.pdf
en/niphm/Redgram.pdf
en/niphm/Rice.pdf
en/niphm/Sugarcane.pdf
en/niphm/Wheat.pdf
en/pdkv/Recom-2023English.pdf
en/pdkv/Recom-2025English.pdf
hi/icar_iimr/GAP-Hindi.pdf
hi/icar_iimr/Millets-hi-book.pdf
hi/icar_kheti/H02_kheti_142_606_3382.pdf
hi/icar_kheti/H03_kheti_627_748_3537.pdf
hi/icar_kheti/H04_kheti_937_753_3542.pdf
hi/icar_kheti/H05_kheti_70_568_3333.pdf
hi/icar_kheti/H06_kheti_469_719_3507.pdf
hi/icar_kheti/H07_kheti_332_686_3472.pdf
hi/icar_kheti/H10_kheti_196_626_3409.pdf
hi/icar_nsri/H01_NSRI_TechnicalBulletin14-04-26.pdf
hi/icar_phalphool/H08_phalphool_124_901_3692.pdf
hi/icar_phalphool/H09_phalphool_1154_983_3789.pdf
mr/dbskkv/Ekatmik_krishi_padhati_Model.pdf
mr/dbskkv/Plastic_Achhadanavaril_Bhat_Madhumaka_(2).pdf
mr/icar_cicr/Marathi-Fifth-Weekly-Advisory-for-Cotton-9th-to-15th-July-2026.pdf
mr/icar_cicr/Marathi-Seventh-Weekly-Advisory-for-Cotton-23th-to-29nd-July-2026.pdf
mr/icar_cicr/Marathi-Third-Weekly-Advisory-for-Cotton-25th-June-to-1st-July-2026.pdf
mr/icar_cicr/Marathi_-Fourth-Weekly-Advisory-2nd-to-8th-July-2026.pdf
mr/icar_dogr/OnionCA_Mar.pdf
mr/icar_iimr/GAP-Marathi.pdf
mr/mpkv/2022-Marathi_20230913025026.pdf
mr/mpkv/2024-Marathi_20241017111319.pdf
mr/mpkv/2025-Marathi_20250808051343.pdf
mr/pdkv/khariphangam-bijotpadan-24.pdf
mr/vnmkv/Sugarcane.pdf
```

SHA-256, byte size, page counts and fonts for each file are in `source_manifest.csv`.
