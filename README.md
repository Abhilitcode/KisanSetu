# KisanSetu

**Find trusted agricultural guidance using your own words and language.**

KisanSetu is a multilingual agricultural knowledge discovery platform. It uses semantic search to connect farming questions with relevant recommendations from agricultural universities and government research institutions. Every result is shown as the original published passage, together with where it came from.

> Built for the **BharatGen Embeddathon 2026**. Retrieval is powered by **BharatGen Param 2 Embedding**, the only AI model used in the product.

| | |
|---|---|
| **Ask questions in** | English, Hindi or Marathi |
| **Searches** | 15 publications from Maharashtra's agricultural universities and national plant-protection and millet research institutes: 1,790 passages, 18 crop-specific guides |
| **Shows** | Original source passages with institution, document, year and PDF page |
| **Ranking** | Param 2 semantic similarity, same-language BM25 keyword matching, crop-aware filtering |
| **Evaluation** | 110 labelled questions. On the development set: MRR@10 **0.866**, Hit@5 **0.96** ([details](evaluation/README.md)) |

---

## Screenshots

<table>
  <tr>
    <td width="50%" valign="top">
      <a href="screenshots/01-homepage.jpg"><img src="screenshots/01-homepage.jpg" alt="KisanSetu homepage with search box, question language and topic selectors" width="100%"></a>
      <br><sub><b>1. Homepage.</b> Ask a farming question in English, Hindi or Marathi, with an optional topic filter.</sub>
    </td>
    <td width="50%" valign="top">
      <a href="screenshots/02-english-search.jpg"><img src="screenshots/02-english-search.jpg" alt="English search result for soybean stem fly showing the original passage and its source" width="100%"></a>
      <br><sub><b>2. English search.</b> A soybean stem fly question returns the original published passage with institution, document, year and PDF page.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="screenshots/03-hindi-cross-language.jpg"><img src="screenshots/03-hindi-cross-language.jpg" alt="Hindi query retrieving an original English passage, marked Found across languages" width="100%"></a>
      <br><sub><b>3. Cross-language retrieval.</b> A Hindi question retrieves the original English passage, marked "Found across languages".</sub>
    </td>
    <td width="50%" valign="top">
      <a href="screenshots/04-ranking-transparency.jpg"><img src="screenshots/04-ranking-transparency.jpg" alt="Ranking explanation table with Param 2 similarity, keyword match and ranking score" width="100%"></a>
      <br><sub><b>4. Ranking transparency.</b> Each result's Param 2 similarity, keyword match and combined ranking score.</sub>
    </td>
  </tr>
</table>

---

## Contents

- [The problem](#the-problem)
- [The solution](#the-solution)
- [Key features](#key-features)
- [How it works](#how-it-works)
- [BharatGen Param 2 integration](#bharatgen-param-2-integration)
- [Retrieval methodology](#retrieval-methodology)
- [Languages](#languages)
- [Example questions](#example-questions)
- [Evaluation highlights](#evaluation-highlights)
- [Model and API calls](#model-and-api-calls)
- [Technology stack](#technology-stack)
- [Project structure](#project-structure)
- [Setup and running](#setup-and-running)
- [Data sources](#data-sources)
- [Future scope](#future-scope)
- [Credits and acknowledgements](#credits-and-acknowledgements)

---

## The problem

India's agricultural universities and government research institutes publish reliable, detailed guidance every year. It covers pest and disease control, fertilizer doses, irrigation, sowing and new varieties. Much of it never reaches the farmers it was written for:

- **It is scattered** across long PDFs on many institutional websites.
- **It is written in technical language**, often in English, which many farmers do not read comfortably.
- **Keyword search fails** when a farmer's wording differs from the document's. "My soybean seedlings are dying from stem fly" and "management of *Melanagromyza sojae*" describe the same problem with no words in common.
- **Trust is hard to judge.** A farmer cannot easily tell a university recommendation from unverified advice.

## The solution

KisanSetu lets a farmer, or an extension worker helping one, ask a question in their own words and in their own language.

1. **BharatGen Param 2** turns the question into an embedding that captures its meaning.
2. KisanSetu finds the passages in its curated library of institutional publications that are closest in meaning.
3. It shows those passages **exactly as published**, with the institution, document, year and PDF page, so every result can be checked against the original.

KisanSetu retrieves original source passages. It does not generate, summarise or rewrite agricultural advice, so every recommendation a user sees can be traced to a published source. The app's footer also advises users to confirm recommendations with their local Krishi Vigyan Kendra or agriculture officer.

## Key features

- **Natural-language questions** in English, Hindi or Marathi. No keywords or technical terms are needed.
- **Meaning-based retrieval** with BharatGen Param 2 embeddings, including **cross-language matching**: a question in Hindi can find a relevant English passage.
- **Hybrid ranking** that adds BM25 keyword matching for passages in the question's own language, helping exact crop, pest and product names.
- **Crop-aware filtering:** a question about cotton is not answered with a passage that is only about rice.
- **Verbatim results with full attribution.** Each result card shows:
  - the passage text as published;
  - the document title, institution, publication year and PDF page;
  - the section heading, where the document has one;
  - a link to the original document where the official URL is recorded.
- **Topic filter** for five agricultural categories: crop cultivation, pest and disease management, fertilizer and nutrient management, irrigation, and weather advisories.
- **Search context:** a short line above the results, in the question's language, showing the language, the crops recognised in the question and any topic filter applied.
- **Transparent ranking:** a collapsed "How these results were ranked" panel shows the Param 2 similarity and keyword score of each result. Scores are deliberately kept off the result cards, so they are not mistaken for confidence.
- **Honest coverage:**
  - a library section lists every document, language and topic with its passage count;
  - the app says when a selected topic, or the question's language, has no source documents yet;
  - passages whose extracted text may contain errors carry a visible warning.
- **Farmer-friendly interface:** a simple, responsive Streamlit app with plain-language messages, including a clear notice if the search service is temporarily unavailable.

## How it works

```
OFFLINE  (scripts/build_index.py)
  Source PDFs + hand-checked metadata registry (data/metadata/documents.json)
     │
     ├─ PyMuPDF text extraction, running headers and registered front matter removed
     ├─ Chunking that never crosses a page, so every passage cites one exact PDF page:
     │     · university recommendation volumes: one passage per numbered recommendation
     │     · manuals: chapter-aware, with per-chapter crop and topic tags
     │     · other documents: paragraph-aware packing
     ├─ Param 2 embeddings (batches of 16; unchanged passages reuse stored vectors)
     └─ NumPy vector index + passage metadata  →  data/processed/index/

ONLINE  (app.py → src/retrieval/search.py)
  Farmer's question + language (+ optional topic)
     │
     ├─ 1. Param 2 embeds the question                           (one API call)
     ├─ 2. Cosine similarity against every passage
     ├─ 3. + BM25 keyword score for passages in the question's language
     ├─ 4. Crop-aware filter (if the question names a crop)
     ├─ 5. Optional topic filter
     └─ 6. Top 5 passages → result cards with full source attribution
```

**Module responsibilities:**

- `src/embeddings/param2_client.py` is the only module that talks to the embedding service.
- `src/retrieval/` works with plain vectors and metadata and knows nothing about HTTP.
- `app.py` handles presentation only and calls retrieval through one function, `handle_search`.

The index is loaded once per server process, so a search costs one embedding call plus milliseconds of local ranking.

## BharatGen Param 2 integration

Param 2 Embedding is the core of KisanSetu. Every passage in the library, and every question a user asks, is represented as a Param 2 embedding. Retrieval is driven by the similarity between them.

| Item | Implementation |
|---|---|
| Endpoint | `POST https://api-3cf4b59f.bharatgen.com/v1/embeddings` (OpenAI-compatible) |
| Model | `param2-embedding`, 2,048-dimensional vectors |
| Client | `src/embeddings/param2_client.py`, the single integration point |
| Authentication | Bearer token read from the `PARAM2_API_KEY` environment variable (`.env`). The key is never logged, printed or included in errors. |
| Batching | Passages are sent in batches of 16, with automatic fallback to one text per request |
| Reliability | Retries with backoff (1 s, 2 s, 4 s) on HTTP 429, 5xx and network errors |
| Validation | Every response is checked for vector count, order, numeric values and a consistent dimension |
| Query format | Questions are embedded as plain text, the same way as passages. No instruction prefix is documented for Param 2, and plain queries ranked better than common prefixes in our tests. |

The vectors are L2-normalised and stored as a NumPy matrix, so a search is a single matrix-vector product. No vector database is needed at this scale.

## Retrieval methodology

Ranking is implemented in `Retriever.rank` in `src/retrieval/search.py`. The app and the evaluation use exactly the same code.

**1. Semantic similarity (Param 2).** The question embedding is compared with every passage embedding by cosine similarity. This is what lets KisanSetu match meaning rather than words, including across languages.

**2. Hybrid ranking with same-language BM25.** For passages written in the question's language, a BM25 keyword score is combined with the similarity:

```
score = 0.6 × min-max(cosine similarity) + 0.4 × BM25 / max(BM25)
```

Passages in other languages keep their keyword score at 0, so cross-language results are ranked by Param 2 alone. BM25 is a classical, deterministic scoring formula, implemented in plain Python and NumPy (`src/retrieval/lexical.py`). The weight 0.4 is `KEYWORD_WEIGHT` in `config/settings.py`.

**3. Crop-aware filtering.** Crop names in the question are recognised with a fixed English, Hindi and Marathi word list (`src/retrieval/crops.py`). If the question names a crop, passages tagged *only* with other crops are left out. Passages without a crop tag, such as university recommendations covering many crops, are always kept, and scores are never changed. The filter is controlled by `CROP_FILTER` in `config/settings.py` and is enabled.

**4. Topic filter.** If the user selects a topic, only passages tagged with it are shown. Topics are assigned in the metadata registry from each document's own structure. Section and chapter headings are used for the university volumes and manuals; the single-subject IPM packages are tagged at document level. Individual passages are not classified by any model.

## Languages

KisanSetu distinguishes between the language of the **question** and the language of the **source documents**.

| | English | Hindi | Marathi |
|---|---|---|---|
| Ask a question | ✅ | ✅ | ✅ |
| Source passages in the library | 1,701 (14 documents) | none yet | 89 (1 document) |
| Same-language keyword matching | ✅ | – | ✅ |
| Interface labels for the search context | ✅ | ✅ | ✅ |

- **Hindi questions** are matched by meaning to English and Marathi passages through Param 2's cross-language embeddings. The app tells the user this, and shows the passages in their original language, without machine translation.
- **The Marathi source** (MPKV Recommendations 2026, Marathi edition) was published with legacy fonts, so its extracted text contains character errors. The app shows a warning on these passages and asks users to check the original PDF page.
- **The main interface text is in English.** Hindi and Marathi are supported for questions and the search context line.

## Example questions

These are real outputs of the shipped system, taken from the verified top-5 retrieval outputs in [`evaluation/results/shipped/top5/`](evaluation/results/shipped/top5/). In each case the top-ranked passage matches the question's relevance labels.

| Question | Language | Top result |
|---|---|---|
| Girdle beetle control in soybean | English | *Integrated Pest Management for Soyabean* (DPPQ&S / NCIPM), PDF p. 27 |
| Drone spraying to control pod borer in chickpea | English | MPKV *Research Recommendations 2026*, PDF p. 9 |
| सोयाबीन में तना मक्खी का नियंत्रण कैसे करें? *(soybean stem fly control)* | Hindi | *Integrated Pest Management for Soyabean* (English passage), PDF p. 29 |
| धान में तना छेदक कीट का प्रबंधन कैसे करें? *(rice stem borer management)* | Hindi | *Integrated Pest Management for Rice* (English passage), PDF p. 23 |
| बाजरा में मृदुरोमिल आसिता (डाउनी मिल्ड्यू) रोग का नियंत्रण कैसे करें? *(pearl millet downy mildew)* | Hindi | ICAR-IIMR *GAP Manual for Sustainable Millets Production* (English passage), PDF p. 40 |
| गव्हावरील भुरी रोगाचे नियंत्रण *(wheat powdery mildew control)* | Marathi | MPKV *Research Recommendations 2026* (Marathi edition), PDF p. 10 |

**A typical search:**

1. Type the question.
2. Choose the question's language, and optionally a topic.
3. Press **Search**.

KisanSetu shows the search context, the search time (split into the Param 2 call and local ranking), and the five most relevant passages, each with its source.

## Evaluation highlights

KisanSetu was evaluated on **110 labelled questions** in English, Hindi and Marathi, across three development question sets. Results for the shipped configuration on the **development set** (23 questions; these figures are development-set results, not independent validation):

| Metric | All languages | English |
|---|---|---|
| MRR@10 | **0.866** | **0.962** |
| Hit@1 | 0.78 | 0.92 |
| Hit@5 | **0.96** | **1.00** |

- **The crop-aware filter raised development MRR@10 from 0.736 to 0.866** on the 15-document library, without removing any relevant passage on this set.
- All 4 Hindi development questions retrieve a relevant passage in the top 5, entirely through cross-language matching.

The full evaluation is in **[`evaluation/README.md`](evaluation/README.md)**. It covers:

- all three question sets and their relevance labels;
- top-5 retrieval outputs for every question;
- per-language and per-group results, methodology and limitations;
- a script that re-verifies every reported number.

An independent held-out question set, written by people who have not seen the documents, is prepared but not yet collected.

## Model and API calls

KisanSetu uses **one AI model: BharatGen Param 2 Embedding**, through one endpoint. Every call the project makes is listed below.

| When | Call | What is sent | Number of calls |
|---|---|---|---|
| **Each search in the app** | `POST /v1/embeddings`, model `param2-embedding` | The question text | **1** per search (plus up to 3 automatic retries on a temporary error). No call is made for an empty question, a topic with no sources, or a missing index. |
| **Building the index** (offline, `scripts/build_index.py`) | Same endpoint | Passage text, 16 passages per request | Only for new or changed passages. A first build of the full library makes about 112 requests; `--dry-run` prints the exact plan. A rebuild with no changes makes **0**. |
| **Scoring evaluation questions** (`scripts/evaluate_retrieval.py`) | Same endpoint | Each evaluation question, once | Embeddings are cached locally; reruns make **0** |
| **Evaluation checks** (`evaluation/scripts/`) | None | – | **0**. Network access is disabled in the export script. |
| **Automated tests** (`pytest`) | None | – | **0**. Tests use a fake HTTP session and fake embedders. |

**Not used anywhere in the product:** large language models, text generation, other embedding models, rerankers, translation models and OCR. BM25 keyword scoring and the crop word list are deterministic formulas and lists, not models.

The only other external request is made by the user's browser, which loads the Inter web font from Google Fonts for the interface.

## Technology stack

| Layer | Technology |
|---|---|
| Embeddings (the only AI model) | BharatGen Param 2 Embedding API |
| User interface | Streamlit 1.68 with a custom theme (`.streamlit/config.toml`) and Lucide SVG icons |
| PDF extraction | PyMuPDF 2.2 |
| Vector search | NumPy exact cosine similarity (L2-normalised matrix, persisted as `.npy` + JSONL) |
| Keyword ranking | BM25, implemented in Python and NumPy |
| HTTP and configuration | `requests`, `python-dotenv` |
| Testing | `pytest` (230 tests), including Streamlit `AppTest` UI tests |
| Language | Python 3.13 |

`requirements.txt` is a full pinned environment. It also lists `onnxruntime`, `pymupdf4llm` and `pymupdf_layout`, which are installed but **not imported by any KisanSetu code**. No model runtime is used.

## Project structure

```
KisanSetu/
├── app.py                         Streamlit application (presentation only)
├── config/settings.py             Central configuration: languages, topics, Param 2, ranking settings
├── src/
│   ├── embeddings/param2_client.py   The single Param 2 API client
│   ├── ingestion/
│   │   ├── document_loader.py     PDF text extraction with registry metadata
│   │   └── chunking.py            Page-bounded, structure-aware chunking
│   └── retrieval/
│       ├── search.py              Retriever: semantic + BM25 hybrid ranking, crop and topic filters
│       ├── vector_store.py        NumPy cosine index, atomic save/load
│       ├── lexical.py             BM25 keyword scoring
│       ├── crops.py               Crop detection word list (English, Hindi, Marathi)
│       └── catalog.py             Library coverage counts (languages, topics, crops)
├── scripts/
│   ├── build_index.py             Offline ingestion → embeddings → index
│   ├── evaluate_retrieval.py      Labelled-set evaluation (Hit@k, MRR@10)
│   ├── prepare_staging.py         Builds separate staging copies for corpus experiments
│   └── verify_corpus.py           Text-quality checks for candidate PDFs
├── data/
│   ├── metadata/documents.json    Hand-checked source registry (titles, institutions, years, URLs, topics)
│   ├── metadata/excluded_documents.json   Documents withheld for licensing reasons (never indexed)
│   ├── eval/                      Evaluation question sets and result files
│   ├── corpus_staging/            Source manifest and verification report
│   ├── raw/                       Source PDFs (git-ignored, not redistributed)
│   └── processed/                 Built index (git-ignored)
├── evaluation/                    Submission evaluation package (see evaluation/README.md)
├── tests/                         Automated tests
├── .streamlit/config.toml         Interface theme
├── .env.example                   Environment variable template (no secrets)
├── requirements.txt               Pinned dependencies
└── PROJECT_HANDOFF.md             Detailed engineering log and design decisions
```

## Setup and running

Developed and tested with Python 3.13 on Windows 11. Commands are shown for PowerShell. On macOS or Linux, use `source .kisansetu/bin/activate` and forward slashes.

**1. Clone the repository and create a virtual environment.**

```powershell
git clone https://github.com/Abhilitcode/KisanSetu.git
cd KisanSetu
python -m venv .kisansetu
.\.kisansetu\Scripts\Activate.ps1
pip install -r requirements.txt
```

**2. Add your Param 2 API key.** Copy the template and put your key after the `=`:

```powershell
Copy-Item .env.example .env
# edit .env:  PARAM2_API_KEY=<your BharatGen Param 2 key>
```

`.env` is git-ignored. `.env.example` contains only the variable name.

**3. Download the source documents.** The source PDFs are not redistributed in this repository. Download each one from its official source (see [Data sources](#data-sources)) and save it under `data/raw/` at the path shown. File names must match exactly, because the metadata registry is keyed by path.

**4. Build the search index.**

```powershell
python scripts\build_index.py --dry-run   # check extraction and see the embedding plan (no API calls)
python scripts\build_index.py             # embed passages with Param 2 and save the index
```

The build prints a per-document report and the number of Param 2 requests made.

**5. Run the app.**

```powershell
streamlit run app.py
```

Then open `http://localhost:8501`. If the index has not been built, the app shows "The document library is not ready" with the build command.

**6. Run the tests (optional).**

```powershell
python -m pytest tests -q
```

The tests run offline and need no API key. Tests that need the source PDFs or the built index skip themselves automatically if those are missing.

**7. Verify the evaluation package (optional).**

```powershell
python evaluation\scripts\verify_evaluation.py
```

On Windows, if a script prints Hindi or Marathi text to the console, set `$env:PYTHONIOENCODING="utf-8"` first. The app itself is unaffected.

## Data sources

All 15 documents are published by Indian agricultural universities and government institutes. Every link below was checked, and each linked PDF has the same file size as the indexed copy.

| Document | Publisher | Save as `data/raw/...` | Official source |
|---|---|---|---|
| Research Recommendations 2023 (English) | Mahatma Phule Krishi Vidyapeeth (MPKV), Rahuri | `mpkv/recommendations_2023/mpkv_recommendations_2023_en.pdf` | [PDF](https://mpkv.ac.in/Uploads/Research/2023-English_20230913025314.pdf) |
| Research Recommendations 2024 (English) | MPKV, Rahuri | `mpkv/recommendations_2024/mpkv_recommendations_2024_en.pdf` | [PDF](https://mpkv.ac.in/Uploads/Research/2024-English_20241017111319.pdf) |
| Research Recommendations 2025 (English) | MPKV, Rahuri | `mpkv/recommendations_2025/mpkv_recommendations_2025_en.pdf` | [PDF](https://mpkv.ac.in/Uploads/Research/2025-English_20250808061909.pdf) |
| Research Recommendations 2026 (English) | MPKV, Rahuri | `mpkv/recommendations_2026/mpkv_recommendations_2026_en.pdf` | [PDF](https://mpkv.ac.in/Uploads/Research/20261027_115327_5b42efd8f990e9156cab3c7d463b64f9.pdf) |
| Research Recommendations 2026 (Marathi) | MPKV, Rahuri | `mpkv/recommendations_2026/mpkv_recommendations_2026_mr.pdf` | [MPKV research recommendations page](https://mpkv.ac.in/Research/ResearchTechRecomm) (institutional publications page; select the 2026 Marathi edition) |
| Research Accomplishments and Recommendations 2023 | Dr. Panjabrao Deshmukh Krishi Vidyapeeth (PDKV), Akola | `pdkv/recommendations_2023/pdkv_recommendations_2023_en.pdf` | [PDF](https://www.pdkv.ac.in/Circulars/Recom-2023English.pdf) |
| Research Recommendations 2024-25 | PDKV, Akola | `pdkv/recommendations_2025/pdkv_recommendations_2025_en.pdf` | [PDF](https://www.pdkv.ac.in/Circulars/Recom-2025English.pdf) |
| Research Recommendations of 2018 | Dr. Balasaheb Sawant Konkan Krishi Vidyapeeth (DBSKKV), Dapoli | `dbskkv/recommendations_2018/dbskkv_recommendations_2018_en.pdf` | [PDF](https://www.dbskkv.org/pdfs/recommendations/Joint%20Agresco-2018%20English%20Recomendations.pdf) |
| GAP Manual for Sustainable Millets Production in India | ICAR-Indian Institute of Millets Research (ICAR-IIMR), Hyderabad | `icar/iimr/millets_gap_manual_en.pdf` | [PDF](https://millets.res.in/pub/2026/GAP-English.pdf) |
| Integrated Pest Management for Soyabean | DPPQ&S and NCIPM | `ppqs/ipm_packages/soybean_ipm_package.pdf` | [PDF](https://niphm.gov.in/IPMPackages/Soyabean.pdf) |
| Integrated Pest Management Package for Cotton | DPPQ&S and NCIPM | `ppqs/ipm_packages/cotton_ipm_package.pdf` | [PDF](https://niphm.gov.in/IPMPackages/Cotton.pdf) |
| Integrated Pest Management for Rice | DPPQ&S and NCIPM | `ppqs/ipm_packages/rice_ipm_package.pdf` | [PDF](https://niphm.gov.in/IPMPackages/Rice.pdf) |
| Integrated Pest Management for Chickpea | DPPQ&S and NCIPM | `ppqs/ipm_packages/chickpea_ipm_package.pdf` | [PDF](https://niphm.gov.in/IPMPackages/Chickpea.pdf) |
| Integrated Pest Management Package for Groundnut | DPPQ&S and NCIPM | `ppqs/ipm_packages/groundnut_ipm_package.pdf` | [PDF](https://niphm.gov.in/IPMPackages/Groundnut.pdf) |
| AESA based IPM – Brinjal | NIPHM, DPPQ&S and NCIPM | `ppqs/ipm_packages/brinjal_ipm_package.pdf` | [PDF](https://niphm.gov.in/IPMPackages/Brinjal.pdf) |

**Note on the Marathi edition:** the MPKV 2026 Marathi PDF is linked through the institution's research recommendations page rather than as a direct file link.

**Abbreviations:**

- **DPPQ&S:** Directorate of Plant Protection, Quarantine & Storage
- **NCIPM:** ICAR-National Centre for Integrated Pest Management
- **NIPHM:** National Institute of Plant Health Management

**Curation:**

- Every document was checked for text quality before indexing.
- Documents whose own pages restrict circulation ("for internal circulation only / not for sale") are excluded. They are listed in `data/metadata/excluded_documents.json`, and the build refuses to index them.
- All rights in the source documents remain with their publishers. KisanSetu shows short passages with full attribution and links back to the originals.

## Future scope

- **Broader library:**
  - more crops, regions and institutions;
  - the ICAR-CICR cotton guide, which is already processed and awaiting reproduction permission;
  - sources for the weather-advisory topic.
- **Stronger language coverage:**
  - Hindi source documents;
  - Unicode editions of Marathi publications;
  - native-speaker review of the Hindi and Marathi question handling and crop names.
- **Independent evaluation:** collect the held-out question set from independent Hindi and Marathi speakers, using the prepared protocol in [`evaluation/`](evaluation/), and report it alongside the development results.
- **More agricultural topics and guidance types:** for example soil health, seed and variety selection, and post-harvest handling, as trusted sources are added.

## Credits and acknowledgements

- **Developer:** Abhishek Khale (solo participant)
- **Repository:** <https://github.com/Abhilitcode/KisanSetu>
- **BharatGen**, for Param 2 Embedding and for organising the Embeddathon 2026.
- **The source institutions:** MPKV Rahuri, PDKV Akola, DBSKKV Dapoli, ICAR-IIMR Hyderabad, DPPQ&S, ICAR-NCIPM and NIPHM, whose published research makes KisanSetu possible.
- **Open-source tools:** Streamlit, PyMuPDF, NumPy and the Lucide icon set (ISC licence).
- **AI coding assistance** was used during development, for code, tests and documentation. It is not part of the product: at runtime, KisanSetu's only AI model is BharatGen Param 2 Embedding.

KisanSetu shows passages from published sources and does not provide farming advice of its own. Always check the original source, and confirm recommendations with your local Krishi Vigyan Kendra or agriculture officer.
