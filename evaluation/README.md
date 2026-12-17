# KisanSetu: Retrieval Evaluation

This folder contains the retrieval evaluation of **KisanSetu**, a multilingual semantic search tool for agricultural guidance. It has:

- the test questions and their relevance labels;
- the top-5 retrieval outputs of the shipped system for every question;
- the accuracy results, with the scripts that check them.

KisanSetu returns **verbatim passages** from trusted agricultural documents, with full source attribution. It does not generate text. Retrieval uses **BharatGen Param 2 Embedding**, the only AI model in the product.

All files here are copies of, or outputs generated from, the project's own evaluation data in `data/eval/`. The originals in `data/eval/` are unchanged; `SHA256SUMS.txt` and `scripts/verify_evaluation.py` confirm this.

---

## 1. At a glance

The table shows the shipped configuration: 15 documents, 1,790 passages, hybrid ranking with the crop filter on.

| Question set | Questions | MRR@10 | Hit@1 | Hit@3 | Hit@5 | Status |
|---|---|---|---|---|---|---|
| Development | 23 (13 en, 4 hi, 6 mr) | **0.866** | 0.78 | 0.91 | **0.96** | Used to choose the configuration |
| Tuning | 49 (26 en, 14 hi, 9 mr) | 0.448 | 0.33 | 0.55 | 0.61 | Written during development |
| Crop stress | 38 (17 en, 11 hi, 10 mr) | 0.666 | 0.55 | 0.74 | 0.76 | Written to probe the crop filter |
| Held-out (independent) | 0 | – | – | – | – | Not yet collected (§6) |

- **None of these sets is an independent held-out evaluation.** They are development evidence (§3), and are reported here in full, including the weaker subsets.
- **English retrieval shows the strongest results across the evaluated language subsets.** English MRR@10 is 0.962 on development, 0.824 on stress, and 0.792 on tuning (Hit@5 1.00) once the 4 questions whose source document was withheld are set aside (§5.2).
- **Cross-language retrieval works without any translation model.** The corpus has no Hindi documents, yet all 4 Hindi development questions find a relevant English or Marathi passage in the top 5, and Hindi crop-stress MRR@10 is 0.784.

## 2. Contents

```
evaluation/
├── README.md                      this file
├── SHA256SUMS.txt                 SHA-256 of every file in this folder (line endings normalised to LF)
├── queries/                       question sets and relevance labels (copies of data/eval/)
│   ├── retrieval_queries.json       development set: 23 active questions (+5 retired, see §5.4)
│   ├── tuning_queries.json          tuning set: 49 questions
│   ├── crop_stress_queries.json     crop-filter stress set: 38 questions in 6 groups
│   ├── heldout_queries.json         independent held-out set: empty, see §6
│   └── heldout_instructions.md      instructions for independent question writers
├── results/
│   ├── shipped/                   the shipped configuration (copies of data/eval/results/)
│   │   ├── 2026-12-17_production15_dev_crop_filter.json
│   │   ├── 2026-12-17_production15_tuning_crop_filter.json
│   │   ├── 2026-12-17_production15_stress_crop_filter.json
│   │   └── top5/                    generated here: top-5 retrieval outputs per question
│   │       ├── development_top5.json
│   │       ├── tuning_top5.json
│   │       ├── crop_stress_top5.json
│   │       └── all_sets_top5.csv      all 110 questions × 5 passages, one row per passage
│   ├── comparison/                crop filter off (same 15-document index); earlier 3-document index
│   │   ├── 2026-12-17_production15_dev_no_filter.json
│   │   └── 2026-12-16_after_tomato_removal.json
│   └── history/                   first ranking improvements (28-question set, 16 Dec)
│       ├── 2026-12-16_before_old_index.json
│       └── 2026-12-16_after.json
└── scripts/
    ├── verify_evaluation.py       checks checksums, copies, metrics and top-5 consistency
    └── export_top5.py             regenerates top5/ from the production index (0 API calls)
```

Result files record, per question, the rank of the first relevant passage, the top-1 passage ID and the number of relevant passages in the index. They contain the crops used by the filter and any relevant passages it left out, plus summary metrics for two modes: `semantic` (Param 2 only) and `hybrid` (as the app runs).

The `index_dir` and `queries_file` fields in these files are **absolute paths on the development machine** (Windows, `D:\KisanSetu\...`). They are kept as recorded so the copies stay identical to the originals apart from line endings. They correspond to `data/processed/index/` and `data/eval/` in this repository.

## 3. Question sets

| Set | Purpose | How it was written | Independent? |
|---|---|---|---|
| Development | Measure ranking changes. The keyword weight (0.4) and the crop filter were chosen on it. | 16 Dec 2026, for the first 3 documents. Its labels name only those 3 documents. | No |
| Tuning | Measure coverage of the 12 documents added in the corpus expansion. | 17 Dec 2026, after reading the extracted passages of those documents. | No |
| Crop stress | Probe the crop filter on hard cases: two crops, a crop mentioned in passing, answers in untagged documents, sugarcane, and techniques described mainly in other crops' guides. | 17 Dec 2026. Relevance labels were fixed before any stress question was scored. | No |
| Held-out | Independent validation. | To be written by independent people without access to the documents or the app (`heldout_instructions.md`). | Yes, once collected (currently empty) |

**Authorship disclosure.** The development, tuning and crop-stress questions and their relevance labels were **written by the AI coding assistant used during development**, after it had read the extracted passages. The assistant is a development tool and is not part of the product. Questions written this way tend to share wording with the passages, so scores on these sets are likely to be **optimistic**. The Hindi and Marathi questions were not written or reviewed by native speakers.

**Rules followed throughout:**

- the sets were scored separately and never merged;
- no relevance label was changed after results were seen;
- the held-out set is reserved for questions written independently.

## 4. Method

**System evaluated.** The evaluation uses the same code path as the app: `Retriever.rank` in `src/retrieval/search.py`.

1. **Semantic matching.** The question is embedded with Param 2 (2,048 dimensions) and compared with every passage by cosine similarity.
2. **Hybrid ranking.** For passages in the question's language, a BM25 keyword score (a formula, not a model) is combined with the similarity: `score = 0.6 × min-max(cosine) + 0.4 × BM25 / max(BM25)`. Passages in other languages are ranked by Param 2 alone, which is how cross-language retrieval works.
3. **Crop filter** (`CROP_FILTER = True`). If the question names a crop, passages tagged *only* with other crops are left out. Untagged passages always stay, and scores are not changed. Crop names are detected with a fixed English/Hindi/Marathi word list (`src/retrieval/crops.py`), not with a model.

**Corpus (shipped).** 15 documents, 1,790 passages: 1,701 English and 89 Marathi. There are no Hindi documents yet. The documents are:

- 8 university research-recommendation volumes: MPKV Rahuri 2023–2026 (English) and 2026 (Marathi), PDKV Akola 2023 and 2025, DBSKKV Dapoli 2018;
- 6 government IPM packages (DPPQ&S / NCIPM / NIPHM): soybean, cotton, rice, chickpea, groundnut, brinjal;
- the ICAR-IIMR millets good-agricultural-practices manual.

**Relevance labels.** Each question has a topic. Each topic lists rules of the form *(document, pages, text pattern)*, and a passage is relevant if it matches any rule. Rules are used instead of passage IDs so the labels survive re-chunking and stay comparable across index versions.

**Metrics.** For each question, the measure is the rank of the first relevant passage.

- **Hit@k:** the share of questions with a relevant passage in the top *k* (k = 1, 3, 5).
- **MRR@10:** the mean of 1/rank, counting 0 when the first relevant passage is below rank 10 or absent.
- **Modes:** results are reported overall and per question language, for the `hybrid` mode (as the app runs) and the `semantic` mode.

**Question vectors.** Each question was embedded once with the Param 2 API and cached. All scoring in this folder reuses those cached vectors.

## 5. Results

MRR@10, with Hit@1 / Hit@3 / Hit@5 in brackets. All rows use the shipped 15-document index.

### 5.1 Development set (23 questions)

| Mode | all | English (13) | Hindi (4) | Marathi (6) |
|---|---|---|---|---|
| **Hybrid + crop filter (shipped)** | **0.866** (0.78 / 0.91 / 0.96) | **0.962** (0.92 / 1.00 / 1.00) | 0.688 (0.50 / 0.75 / 1.00) | 0.778 (0.67 / 0.83 / 0.83) |
| Semantic + crop filter | 0.786 (0.70 / 0.78 / 0.91) | 0.942 | 0.688 | 0.514 |
| Hybrid, crop filter **off** | 0.736 (0.65 / 0.83 / 0.87) | 0.833 | 0.438 | 0.722 |

- The crop filter raises MRR@10 from 0.736 to 0.866. It does this by removing passages about other crops: for example, "pheromone traps per hectare in soybean" no longer returns the cotton trap table first.
- Hybrid ranking adds +0.264 for Marathi over semantic-only ranking.
- On this set, no relevant passage was removed by the filter.

### 5.2 Tuning set (49 questions)

| Mode | all | English (26) | Hindi (14) | Marathi (9) |
|---|---|---|---|---|
| **Hybrid + crop filter (shipped)** | 0.448 (0.33 / 0.55 / 0.61) | 0.670 (0.54 / 0.81 / 0.85) | 0.168 (0.07 / 0.21 / 0.36) | 0.241 (0.11 / 0.33 / 0.33) |
| Semantic + crop filter | 0.453 | 0.660 | 0.168 | 0.296 |

- **Four English cotton questions (t11–t14) have no answer in the shipped index.** Their labels name only the ICAR-CICR cotton guide, which was withheld pending reproduction permission. They are scored as misses. Without them, English is **0.792** (Hit@5 1.00, 22 questions) and the set overall is 0.487 (45 questions).
- **Hindi and Marathi tuning questions** (10 of the 23 are about millets; the rest cover cotton, rice, chickpea, groundnut, brinjal, mango and sugarcane) must be answered from English documents through cross-language matching. These remain the hardest cases (§7).

### 5.3 Crop stress set (38 questions)

| Mode | all | English (17) | Hindi (11) | Marathi (10) |
|---|---|---|---|---|
| **Hybrid + crop filter (shipped)** | 0.666 (0.55 / 0.74 / 0.76) | 0.824 (0.77 / 0.88 / 0.88) | 0.784 (0.73 / 0.82 / 0.82) | 0.267 (0.00 / 0.40 / 0.50) |
| Semantic + crop filter | 0.721 | 0.794 | 0.784 | 0.528 |

By group (shipped):

| Group | n | MRR@10 | Hit@5 |
|---|---|---|---|
| Sugarcane (no sugarcane-tagged passages) | 7 | 0.857 | 1.00 |
| Single crop | 4 | 0.792 | 0.75 |
| Answer in an untagged university recommendation | 10 | 0.738 | 0.90 |
| Two crops named | 9 | 0.681 | 0.78 |
| Crop mentioned in passing | 3 | 0.667 | 0.67 |
| Technique described mainly in other crops' guides | 5 | 0.125 | 0.20 |

- The last group was written to find the filter's known trade-off. For example, the groundnut guide does not mention bird perches, so a groundnut question about bird perches cannot reach the other crops' guides that describe them. The filter left out 60 relevant passages across these 5 questions, and for 2 of them (s22, s23) no relevant passage remains. **These are the only questions in any set where the filter removed a relevant passage.**
- Marathi hybrid ranking is lower than semantic-only on this set. Its keyword matching favours the one Marathi document, whose extracted text has font-encoding errors (§7).

### 5.4 Comparison with earlier indexes (development set)

| Index | Passages | Hybrid MRR@10 | File |
|---|---|---|---|
| 3 documents (16 Dec) | 274 | 0.902 | `comparison/2026-12-16_after_tomato_removal.json` |
| **15 documents + crop filter (shipped)** | 1,790 | **0.866** | `shipped/2026-12-17_production15_dev_crop_filter.json` |

The development labels name only the original 3 documents. On this set, the 12 added documents can therefore only add competing passages, never new answers. The expansion extends coverage to 18 crop tags and 8 university recommendation volumes, which the tuning and stress sets measure.

**History (28-question set, 16 Dec).** Two ranking changes were made and measured on this set. Five tomato questions were later retired when the tomato IPM package was withdrawn over a "not for sale / internal circulation" notice; they are kept unchanged in the `retired` section of `retrieval_queries.json`.

- **Per-recommendation chunking** of the university volumes: semantic MRR@10 0.662 → 0.721.
- **Same-language keyword matching:** hybrid MRR@10 0.821 (`history/`).

### 5.5 Top-5 retrieval outputs

`results/shipped/top5/` lists, for every question, the 5 passages the shipped system ranks first. Each passage has:

- `chunk_id`, `doc_id`, document title and institution;
- passage language and **PDF page**;
- the ranking `score`, `param2_similarity` and `keyword_score`;
- whether it matches the question's relevance labels.

**Passage text is deliberately not included**, so this folder does not redistribute source documents. A passage can be located from its document and PDF page.

`score` is relative to one question only and is **not a confidence value**. The app likewise shows it only in a collapsed "How these results were ranked" section.

## 6. Independent held-out evaluation

`queries/heldout_queries.json` is **empty**: no independent held-out evaluation has been run yet. The procedure is prepared in `heldout_instructions.md`:

1. Independent writers, ideally native Hindi and Marathi speakers, write questions without seeing the documents, the app or the developers' passages.
2. Relevance labels are written before any results are seen.
3. The set is frozen and scored once.

## 7. Limitations

1. **No independent validation yet.** All figures come from the development, tuning and stress sets, which were written during development (§3). They are likely to be optimistic, and the development set was also used to choose the configuration.
2. **Small subsets.** For example, there are 4 Hindi development questions. One question moving changes a subset's MRR@10 by up to 0.25.
3. **Lenient labels name selected documents.** A correct answer in an unlisted document is not counted, so some scores understate retrieval. A known case is tuning question t06, where a correct MPKV 2025 recommendation is unlabelled.
4. **Hindi:** the corpus has no Hindi documents. Hindi questions are answered with English and Marathi passages through Param 2's cross-language matching, and performance varies with the subject (§5.1–§5.3).
5. **Marathi:** the only Marathi document (MPKV 2026) was published with legacy fonts, so its extracted text contains systematic errors. The app shows a warning on these passages. This affects Marathi keyword matching (§5.3).
6. **Crop filter trade-off:** it hides techniques that appear only in other crops' guides (§5.3).
7. **Reproducing the scores needs the index.** `scripts/verify_evaluation.py` runs anywhere. Regenerating the results needs the production index and the query-vector cache, which are not in the repository because they are derived from the source PDFs, which are not redistributed. See §8.

## 8. Reproducing and verifying

**Verify this folder** (Python 3.10+, standard library only; no index, API key or network needed):

```
python evaluation/scripts/verify_evaluation.py
```

It checks the following, and exits with code 1 on any failure:

- every SHA-256 in `SHA256SUMS.txt`, computed over each file's content with line endings normalised to LF, so the result does not depend on how Git checks files out;
- that the copies are identical to `data/eval/` apart from line endings;
- that every stored metric equals the value recomputed from the per-question ranks;
- that the top-5 outputs are consistent with the shipped result files: same configuration, same ranks, same top-1 passage, and no passage text.

**Regenerate the top-5 outputs.** This needs the production index (`data/processed/index/`) and the query cache (`data/processed/eval_cache/`), both of which are git-ignored:

```
.kisansetu\Scripts\python.exe evaluation\scripts\export_top5.py
```

- **0 API calls.** Question vectors come from the cache. The script disables Param 2 client creation and all HTTP requests, and stops if a vector is missing.
- **Shipped state only.** It refuses to run unless `CROP_FILTER = True`, `KEYWORD_WEIGHT = 0.4` and the index is the shipped one (`chunks.jsonl` SHA-256 `4d6cc2c2…`).
- **Cross-checked.** It recomputes every question's rank with `scripts/evaluate_retrieval.py`'s own code and stops if any rank differs from the saved result files.
- **Deterministic.** Two runs produced identical output.

**Regenerate the scores from scratch.** This needs the 15 source PDFs in `data/raw/` and a Param 2 API key in `.env`. Download links for 12 documents are in `data/metadata/documents.json`. The links for MPKV 2026 (English and Marathi) and the soybean IPM package are not yet filled in. Then:

1. Build the index with `scripts/build_index.py`.
2. Score each set with `scripts/evaluate_retrieval.py --queries <set> --crop-filter`.

## 9. Compliance

- **Param 2 Embedding is the only AI model** used by KisanSetu and by this evaluation. There are no LLMs, other embedding models, rerankers, translation or OCR models. BM25 keyword scoring and the crop word list are deterministic formulas and lists, not models.
- The scripts in this folder read the product's code and data. They do not modify them.
- The folder contains no passage text, source PDFs, API keys or personal data.
