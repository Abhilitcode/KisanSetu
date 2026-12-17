# KisanSetu — Project Handoff

> **Purpose of this document.** This is the single source of truth for continuity between the project owner and any coding assistant (Claude, ChatGPT or others). Read it fully before making changes. Update it at meaningful milestones. Never record a feature as done unless it is implemented, and never record a test result that was not actually observed.

| | |
|---|---|
| **Last updated** | 2026-12-17 |
| **Current phase** | Phase 1: KisanSetu 1.0 (BharatGen Embeddathon 2026 prototype) |
| **Current milestone** | **Submission documentation (§26, 2026-12-17, latest): `evaluation/` package and root `README.md` written, verified and pushed to GitHub (commit `822a2ac`); this handoff pushed in the following commit. Next session: start at §26.** Before that: production corpus expanded and crop filter enabled (§25), search context indicator (§25.10–§25.11). |
| **Retrieval status** | **Connected to the UI.** Production index rebuilt 2026-12-17: **1,790 passages from 15 PDFs** (the 3 previous documents + 12 of the 13 approved; the CICR cotton guide is held for reproduction permission), `KEYWORD_WEIGHT` 0.4, **`CROP_FILTER = True`**. Built with 0 API calls (all embeddings reused). On the 23-question development set, hybrid MRR@10 is **0.866** (was 0.902 on the 3-document index). This set was used to choose the configuration, so it is **not independently validated**. The Hindi book stays out of production. **No held-out evaluation yet.** Tests: **230 passing**. |

**Status legend** (used throughout):

- ✅ **Implemented & tested**: code exists and was executed and verified.
- 🟡 **Implemented, not tested**: code exists but has not been verified.
- 📋 **Planned**: agreed design, no code yet.
- ⏳ **Pending / blocked**: cannot proceed until something external happens.

---

## 1. Project Overview

KisanSetu ("bridge for farmers") is a multilingual agricultural knowledge discovery platform for Indian farmers. A farmer asks a question in English, Hindi or Marathi. KisanSetu then retrieves relevant passages from trusted agricultural sources and shows them **verbatim**, with full source attribution.

KisanSetu is a **knowledge discovery / semantic search** product. **It is not a chatbot.** It does not generate answers.

## 2. Problem Statement

Reliable agricultural guidance exists in documents from universities, government departments and research institutes. It is hard for farmers to reach because:

- it is spread across many PDFs and websites;
- much of it is in a language the farmer may not read comfortably;
- keyword search fails when the farmer's wording differs from the document's;
- farmers cannot easily tell trusted sources from untrusted ones.

KisanSetu addresses this with multilingual semantic search over a curated corpus, showing original passages and their sources.

## 3. Product Vision

- **Ask naturally:** questions in the farmer's own language and words.
- **Find, don't fabricate:** only show passages that exist in source documents.
- **Show provenance:** every result names its institution, document, language, page or section, and URL.
- **Be usable by non-technical users:** simple controls, readable text, little jargon.
- **Grow without rewrites:** the 1.0 codebase is the foundation for 2.0.

## 4. Development Phases

### Phase 1: KisanSetu 1.0 (current)
A working prototype for the **BharatGen Embeddathon 2026**, built within 24 hours. Scope: semantic retrieval using **only** BharatGen Param 2 Embedding, a curated document corpus in 3 languages and 5 categories, and a Streamlit UI that shows retrieved passages with citations.

### Phase 2: KisanSetu 2.0 (after the hackathon)
A portfolio-grade AI engineering platform built on the **same codebase**, outside the hackathon restrictions. Candidate capabilities (none started; see §12): advanced RAG, hybrid retrieval, reranking, LLM answer generation with citations, translation, agentic orchestration, weather tools, evaluation, observability and deployment.

## 5. Hackathon Rules and Constraints (Phase 1 only)

| Rule | Implication for the code |
|---|---|
| BharatGen **Param 2 Embedding is the only AI model** allowed in the product | All embedding goes through one Param 2 client (`src/embeddings/param2_client.py`) |
| **No LLMs** | No answer generation, summarisation or chat |
| **No alternative embedding models** | No sentence-transformers, OpenAI embeddings, etc. |
| **No reranking models** | Ranking comes from vector similarity only (non-model heuristics allowed) |
| **No AI translation models** | No machine translation of queries or passages |
| AI coding assistants may help **develop** the product, not be **part of** it | No assistant APIs in runtime code |

**Behavioural rules:**

- Param 2 produces embeddings for retrieval. It does **not** generate or translate text.
- Never fabricate agricultural recommendations or search results.
- Show retrieved source passages. Never present output as if an LLM generated it.
- **The API contract comes from the official workshop notebook** (BharatGen Techfest '26 "Param Embeddings Lab", `param_embeddings_lab_(4).py`, kept outside the repo). Details are in §7. Anything the notebook does not document (e.g. a query instruction, input length limit) is **not** assumed.

> **Open compliance question (OCR):** Tesseract OCR is installed on the development machine and could fix the garbled Marathi text (§13). Tesseract 4+ recognises text with an LSTM neural network, so it may count as a second AI model under the Phase 1 rules. **It is not used.** Ask the organisers before adding OCR to the pipeline.

**Isolation principle:** These are Phase 1 constraints. They are documented here and enforced by what gets built (a single embedding client). They are not hardcoded across unrelated modules, so 2.0 can lift them without a rewrite.

> **Compliance note:** `requirements.txt` includes `onnxruntime` and `pymupdf4llm`. `pymupdf4llm` is a PDF-to-Markdown converter. Despite its name it contains no LLM. `onnxruntime` is a model *runtime*. Neither is used by any code yet. In Phase 1, `onnxruntime` must **not** be used to run any model other than Param 2 (if at all).

## 6. Supported Languages and Agricultural Categories

Both are defined in `config/settings.py`. Keys are stable identifiers for metadata and filtering; labels are for display only.

| Code | Label |
|---|---|
| `en` | English |
| `hi` | हिन्दी (Hindi) |
| `mr` | मराठी (Marathi) |

| Key | Category |
|---|---|
| `crop_cultivation` | Crop Cultivation and Sowing |
| `pest_disease` | Pest and Disease Management |
| `fertilizer_nutrient` | Fertilizer and Nutrient Management |
| `irrigation` | Irrigation Practices |
| `weather_advisory` | Weather-Based Agricultural Advisories |

## 7. Technology Stack

**Verified on 2026-12-16** (by running the interpreter and importing packages):

| Component | Version / detail |
|---|---|
| OS | Windows 11 |
| Python | 3.13.9 (the virtual environment's base interpreter is an Anaconda installation) |
| Virtual environment | `.kisansetu/` at the project root (ignored by `.gitignore`) |
| UI framework | Streamlit 1.68.0 |
| UI theme | `.streamlit/config.toml`: light base, forest green `#1F5132` primary, off-white `#FAF8F3` background, Inter font loaded from Google Fonts (falls back to the system sans-serif) |
| Icons | Inline SVG paths from the Lucide icon set (ISC licence), inside `app.py`. Streamlit's built-in Material icons are used on buttons. No extra package. |
| PDF extraction | PyMuPDF 2.2 (`import pymupdf`) |
| Vector maths | NumPy 2.5.5 |

**Param 2 embedding API** (from the workshop notebook; ✅ verified by real calls on 2026-12-16):

| Item | Value |
|---|---|
| Endpoint | `POST https://api-3cf4b59f.bharatgen.com/v1/embeddings` (OpenAI-compatible) |
| Auth | `Authorization: Bearer <key>`; key in `.env` as `PARAM2_API_KEY` |
| Model | `param2-embedding` (also the only model listed by `GET /v1/models`) |
| Request | `{"model": "param2-embedding", "input": "<text>"}` or `"input": ["<text>", ...]` |
| Response | `{"model", "object", "data": [{"object", "index", "embedding": [...]}], "usage": {...}}` |
| Batch input | ✅ Works (lists of 16 texts used in the build) |
| Dimension | **2048** (float) |
| Query instruction | **None documented.** Measured: plain queries rank better than common instruction prefixes (see D19) |
| Limits | Key quota is unlimited per the project owner. No limit was hit. The max input length is not documented; chunks of up to 1,585 characters were accepted |
| Not available | `/docs`, `/openapi.json` (404); `/v1/models/param2-embedding` returns HTTP 500 |

**Listed in `requirements.txt`** (pinned; presence confirmed in the file, individual imports not verified except Streamlit). Relevant ones:

| Package | Intended use |
|---|---|
| `streamlit==1.68.0` | Web UI |
| `pymupdf==2.2`, `pymupdf4llm==2.2`, `pymupdf_layout==2.2` | PDF text extraction for ingestion |
| `numpy==2.5.5`, `pandas==3.1.2` | Vector maths, metadata handling |
| `requests==2.34.2` | HTTP calls to the Param 2 API |
| `python-dotenv==1.2.4` | Loading secrets from `.env` |
| `pytest==9.2.0` | Tests |
| `onnxruntime==1.32.0` | Present, unused (see compliance note, §5) |

**Vector store:** NumPy exact cosine similarity, persisted as `.npy` + JSONL (see D11). No FAISS or vector database is used or installed.

**Keyword scoring:** BM25, implemented in plain Python + NumPy (`src/retrieval/lexical.py`). It is a formula, not a model. No new dependencies were added in the backend or Step 1 milestones.

## 8. Project Architecture and Module Responsibilities

```
KisanSetu/
├── app.py                         # Streamlit UI, connected to retrieval     ✅
├── .streamlit/
│   └── config.toml                # Visual theme (colours, font, radius)    ✅
├── config/
│   ├── __init__.py                # (empty)
│   └── settings.py                # Central configuration                    ✅
├── src/
│   ├── ingestion/
│   │   ├── document_loader.py     # PDFs + registry metadata → pages/paragraphs  ✅
│   │   └── chunking.py            # Paragraph-aware, page-bounded chunks        ✅
│   ├── embeddings/
│   │   └── param2_client.py       # The ONLY Param 2 API integration point      ✅
│   ├── retrieval/
│   │   ├── vector_store.py        # NumPy cosine index, atomic save/load        ✅
│   │   ├── lexical.py             # BM25 keyword scoring (no model)             ✅
│   │   ├── catalog.py             # Counts per language/topic/document (incl. zeros) ✅
│   │   ├── crops.py               # Crop names in a question (en/hi/mr word list, no model) ✅
│   │   └── search.py              # Retriever: query (+ language) → top-k passages + meta ✅
│   (citations/ and utils/ were empty stubs, removed 2026-12-17, §25.7; citations are formatted in app.py)
├── scripts/build_index.py         # Offline: ingest → embed → save index + report  ✅
├── scripts/evaluate_retrieval.py  # Labelled-set evaluation (Hit@k, MRR@10; --crop-filter) ✅
├── scripts/crop_filter_experiments.py # Staging-only crop-filter experiments (no API)   ✅
├── tests/
│   ├── test_param2_client.py      # Client tests (fake HTTP session)          ✅
│   ├── test_ingestion.py          # Loader + chunker tests (generated PDF)    ✅
│   ├── test_retrieval.py          # Vector store + retriever tests            ✅
│   ├── test_lexical.py            # BM25 tokeniser and scoring                ✅
│   ├── test_catalog.py            # Dataset catalog                           ✅
│   ├── test_evaluation.py         # Evaluation metrics + labelled-set integrity ✅
│   ├── test_app.py                # Streamlit AppTest UI tests (temp index, fake embedder) ✅
│   └── test_index_integration.py  # Real index: topics, #46, Marathi notes, 3-language search (cached vectors) ✅
├── data/
│   ├── raw/                       # 4 source PDFs (git-ignored, not redistributed)
│   ├── processed/index/           # Built index (git-ignored), see D11
│   ├── metadata/documents.json    # Source metadata registry (committed)      ✅
│   └── eval/                      # retrieval_queries.json (labelled set) + results/*.json  ✅
├── requirements.txt, .gitignore, .env (git-ignored), .env.example (empty), README.md (empty)
└── .kisansetu/                    # Virtual environment (git-ignored)
```

**Data flow:**

```
Offline (✅ working):
  data/raw/**/*.pdf + data/metadata/documents.json
    → document_loader.load_all()        pages → paragraphs (text blocks), running headers removed
    → chunking.chunk_document()         page-bounded chunks + full source metadata
                                        (strategy per document: default paragraph packing, or
                                         numbered_recommendations for MPKV, adding section + topics)
    → Param2Client.embed_documents()    batches of 16, embeddings reused for unchanged text
    → VectorStore.build().save()        data/processed/index/{vectors.npy, chunks.jsonl, index_info.json (incl. catalog)}

Online (✅ called by app.py handle_search):
  app.py: get_store() [st.cache_resource, loaded once per server process]
          get_retriever() = load_retriever(store=get_store())  [cached]
  Retriever.search(query, top_k, language, topic)
    → Param2Client.embed_query()  → cosine similarity to every chunk
    → if `language` has indexed passages: + BM25 keyword score for passages in that language only
    → if settings.CROP_FILTER (on in production since 2026-12-17, §25) and the query names crops: leave out passages
      tagged only with other crops; untagged passages stay (crops.py; scores unchanged)
    → if `topic`: keep only passages tagged with it (after ranking; scores unchanged)
    → SearchResponse(language, topic, keyword_matching,
                     results=[SearchResult(rank, score, similarity, keyword_score, text, section, ...)],
                     embedding_latency_ms, search_latency_ms)
```

**Backend API used by the UI:**

```python
from src.retrieval.search import load_retriever, Param2Error
retriever = load_retriever(store=store)  # reuse an already-loaded VectorStore (or omit to load settings.INDEX_DIR)
response = retriever.search(query, top_k=settings.TOP_K, language="mr", topic="crop_cultivation")
# language = the query language selector's code, or None; topic = a CATEGORIES key, or None for all passages
response.keyword_matching               # True if keyword scores were combined (that language has indexed passages)
for r in response.results:              # SearchResult fields:
    r.rank, r.text, r.title, r.institution, r.language, r.page, r.publication_year, r.source_url,
    r.file_name, r.categories, r.section, r.extraction_note, r.doc_id, r.chunk_id, r.crops,
    r.score,          # ranking score (what results are sorted by); relative to this query only
    r.similarity,     # Param 2 cosine similarity (query vs passage)
    r.keyword_score   # 0-1 keyword score, or None if keyword matching was not applied

from src.retrieval.catalog import build_catalog
catalog = build_catalog(retriever.store.records)  # chunks per language / topic / document, zeros included, + crops
```

Errors handled in the UI: `VectorStoreError` (index missing → "The document library is not ready" + build command), `Param2Error` (API failure or missing key → "The search service is not responding, try again in a minute"; the raw error is not shown), `ValueError` (empty query or unsupported language/topic). `Param2Error` is re-exported from `search.py` so `app.py` never imports the client.

**Module rules:**

- **`app.py`** handles presentation only. It never imports `param2_client` or makes HTTP calls. `handle_search()` is the single integration point; it calls `Retriever.search`. The index is loaded once (`st.cache_resource`) and never rebuilt or re-embedded by the app; failures are not cached, so fixing the index or key works on the next search.
- **`app.py` structure** (all UI code stays in this one file for now):
  - Sections, in page order: `render_header` → `render_hero` → `render_search` → `render_results` → `render_topics` → `render_coverage` → `render_footer`.
  - `handle_search` sits inside `render_results`; it renders `result_card()` per passage and `render_ranking_details()` (an expander).
  - Helpers:
    - `html()` renders static HTML, joining lines so Markdown never turns indented HTML into code blocks. **User text must go through `html.escape`.**
    - `notice()` draws the info and warning cards.
    - `icon()` returns an inline SVG.
  - `TOPIC_CARDS` holds the farmer-facing short titles, descriptions and icons per category key. `settings.CATEGORIES` still decides which categories exist.
  - Search context indicator (§25.10): `search_context()` → `SearchContext` → `search_context_html()`, rendered by `handle_search` above the summary chips. Display copy in `CONTEXT_TEXT`, `CONTEXT_LANGUAGE_NAMES`, `CONTEXT_TOPIC_NAMES`, `CONTEXT_CROP_NAMES`. Crops come from `src.retrieval.crops.detect_crops` (a pure word list, no API).
  - `CUSTOM_CSS` adds layout and card styling only. Colours, fonts and corner radius come from `.streamlit/config.toml`.
- **Session state keys:**
  - `header_language` and `search_language` are kept in sync by callbacks.
  - `topic` is set by the topic selector or by "Choose topic" on a card.
- **`config/settings.py`** holds non-secret constants and paths only. Paths resolve from the file's own location (`Path(__file__).resolve().parent.parent`), not the working directory.
- **`src/embeddings/param2_client.py`** holds all embedding-provider details: URL, auth, payload, retries and response validation. Its interface is `embed_documents(texts) -> ndarray (n, dim)` and `embed_query(text) -> ndarray (dim,)`. 2.0 can add other providers next to it.
  - Retries on HTTP 429, 5xx and network errors with exponential backoff (1 s, 2 s, 4 s).
  - Falls back to one text per request if batch input is rejected.
  - Validates the count, order (`index`), numeric values and consistent dimension of every embedding.
  - Never logs or includes the key in errors or `repr`.
- **`src/ingestion`** reads PDFs and the metadata registry, and never guesses metadata. Unregistered PDFs get `None` fields and a warning.
  - A registry entry can choose a chunking strategy (`"chunking"`) and list section headings (`"section_headings"`, verbatim heading → topic keys or `null`). Unknown strategies raise; unknown topic keys produce a warning.
- **`src/retrieval`** knows nothing about HTTP. `VectorStore` works on plain vectors. `Retriever` takes any object with `model` and `embed_query()`, so tests use a fake embedder.
  - `Retriever.rank()` scores every chunk and is shared by `search()` and `scripts/evaluate_retrieval.py`, so the evaluation measures the shipped ranking.
  - Keyword matching (`lexical.py`) is applied only to passages in the query's language. Ranking weight: `settings.KEYWORD_WEIGHT` (0 = semantic only).
- **Citations** are formatted from metadata in `app.py` (`result_card`). They never invent fields: a missing field is not shown. (The empty `src/citations` stub was removed on 2026-12-17, §25.7.)
- **Secrets:** `PARAM2_API_KEY` is read from the environment, or from `.env` via python-dotenv (git-ignored). `.env.example` lists the variable name only (`PARAM2_API_KEY=`).

## 9. Environment Setup and Installation

The virtual environment already exists at `.kisansetu/`. From the project root, in PowerShell:

```powershell
# Activate the existing environment
.\.kisansetu\Scripts\Activate.ps1

# (Fresh machine only) create and install
python -m venv .kisansetu
.\.kisansetu\Scripts\Activate.ps1
pip install -r requirements.txt

# Launch the app
streamlit run app.py
```

Without activating: `.\.kisansetu\Scripts\python.exe -m streamlit run app.py`

**Build the search index** (needs `PARAM2_API_KEY` in `.env`; from the project root):

```powershell
.\.kisansetu\Scripts\python.exe scripts\build_index.py            # build or update (reuses unchanged embeddings)
.\.kisansetu\Scripts\python.exe scripts\build_index.py --dry-run  # extract + chunk report only, no API calls
.\.kisansetu\Scripts\python.exe scripts\build_index.py --full     # re-embed every chunk
```

The script prints a per-document report (pages, empty pages, chunks, average size), then the index summary (chunks, dimension, API vs reused embeddings, batch support, errors, path). It exits with code 1 if any extraction or API error occurred. The full build took about 38 s; a rerun with no changes makes no API calls.

**Evaluate retrieval** on the labelled query set (query embeddings are cached in `data/processed/eval_cache/`, so reruns make no API calls):

```powershell
$env:PYTHONIOENCODING="utf-8"
.\.kisansetu\Scripts\python.exe scripts\evaluate_retrieval.py                        # semantic vs hybrid, per query + summary
.\.kisansetu\Scripts\python.exe scripts\evaluate_retrieval.py --json data\eval\results\<name>.json
.\.kisansetu\Scripts\python.exe scripts\evaluate_retrieval.py --keyword-weight 0.3   # try another weight
```

**Run the tests** (offline; no API key needed):

```powershell
.\.kisansetu\Scripts\python.exe -m pytest tests -q
```

> Set `$env:PYTHONIOENCODING="utf-8"` before running scripts that print Devanagari in the Windows console.

> `requirements.txt` is encoded as **UTF-16 LE** (typical of `pip freeze > requirements.txt` in Windows PowerShell). A fresh `pip install -r` from it has **not** been verified. See §13.

## 10. Implementation Progress

| Item | Status | Notes |
|---|---|---|
| Project folder scaffold (empty stubs) | ✅ exists | Created by the project owner before this milestone |
| `config/settings.py` | ✅ Implemented & tested | App name, tagline, version, languages, categories, `TOP_K = 5`, project and data paths |
| `app.py` farmer-facing UI (redesign) | ✅ Implemented & tested | Header (logo, tagline, links, language selector); hero ("Knowledge for every farmer."); search card (large question box, Search button, language + topic selectors); results area; 5 topic cards with "Choose topic"; footer with source-verification disclaimer. Responsive. |
| `.streamlit/config.toml` theme | ✅ Implemented & tested | Light forest-green theme; server log showed no config warnings |
| Search behaviour | ✅ Implemented & tested | Before searching: empty state. Empty question → amber "Please type your question" notice (no API call). Otherwise: summary chips (question, language, topic, search time split into Param 2 and ranking ms), then up to `TOP_K` = 5 result cards. Topic with 0 passages (weather) → "No sources for this topic yet", no API call. Query language with 0 documents (Hindi) → info notice that the question is matched by meaning to other-language passages, shown untranslated. |
| Document corpus (initial) | ✅ 4 PDFs | See the dataset table below |
| Source metadata registry `data/metadata/documents.json` | ✅ Implemented | Title, institution, language, year, categories and extraction notes, taken from the PDFs' own title and citation pages. `source_url` is `null` for all four (unknown) |
| `config/settings.py` backend settings | ✅ Implemented & tested | Param 2 URL, model, key variable name, timeout, batch size, retries, query instruction (empty); chunk sizes; registry and index paths |
| Param 2 client `src/embeddings/param2_client.py` | ✅ Implemented & tested | Real API: 347 documents + queries embedded. Unit tests: request format, batch ordering, batch fallback, malformed responses, HTTP errors, key never leaked, dimension consistency |
| Ingestion `document_loader.py`, `chunking.py` | ✅ Implemented & tested | Run on all 4 PDFs; unit tests on a generated PDF (metadata kept, empty pages, header removal, size limits, corrupt PDF) |
| MPKV per-recommendation chunking (`numbered_recommendations`) | ✅ Implemented & tested | Both MPKV PDFs: all 78 recommendations found once, in order. Synthetic tests (English and Marathi markers, sub-lists, headings, tiny fragments) plus a regression test on the real PDFs (skipped if `data/raw` is absent). See D23 |
| Section headings → topics (MPKV) | ✅ Implemented & tested | Verbatim headings in the registry, mapped to topics by hand. All 78 recommendations get the same topic in the English and Marathi editions (tested). See D24. Recommendation #46 now has **no topic** in both editions (override, D30) |
| Same-language keyword matching (`lexical.py`, `Retriever.search(language=...)`) | ✅ Implemented & tested | BM25 + Param 2. Measured below. See D25 |
| Dataset catalog (`catalog.py`) | ✅ Implemented & tested | Printed by `build_index.py` and saved in `index_info.json`. Lists languages and topics with zero chunks, and crops of crop-specific documents (D32). Drives the UI's topic counts, topic selector labels and library section |
| Labelled evaluation set + `scripts/evaluate_retrieval.py` | ✅ Implemented & tested | 28 queries (15 en, 6 hi, 7 mr), 15 topics. Results saved in `data/eval/results/` |
| Vector store `vector_store.py` | ✅ Implemented & tested | Real index saved and loaded; unit tests (cosine ranking, round trip, rerun replaces, duplicate IDs rejected) |
| Retrieval `search.py` | ✅ Implemented & tested | Real queries in English, Hindi and Marathi return ranked passages with metadata and latency. Ranking improved in Step 1 (see the evaluation below); known weak cases in §13 |
| Index build script `scripts/build_index.py` | ✅ Implemented & tested | Full build and no-change rerun both run successfully |
| Citation formatting | ✅ In `app.py` | Result cards format every citation field from `SearchResult`. The empty `src/citations/source_formatter.py` stub was removed on 2026-12-17 (§25.7) |
| Retrieval connected to the UI (`handle_search`) | ✅ Implemented & tested | Selected language passed to `search()`; topic passed as a filter (`All topics` → `None`). Index cached once per process |
| Result card rendering in UI | ✅ Implemented & tested (AppTest + one live search); **not yet seen in a browser after a search** | Each card: rank; original language; "Found across languages" tag when it differs from the question's language; topic (only if tagged); the passage verbatim (HTML-escaped, line breaks kept, `lang` attribute set); amber "Text may contain errors" warning with the registry's `extraction_note` on Marathi MPKV passages; source box with document title, institution, publication year, **PDF page**, section heading as printed, file name, and an "Open the original source" link **only when `source_url` is an http(s) URL** (none are, currently). No score on the cards |
| Ranking details | ✅ Implemented & tested | Collapsed expander "How these results were ranked": per result Param 2 similarity, keyword match, ranking score, with the caption that these are not a measure of confidence or correctness |
| Topic filter | ✅ Implemented & tested | `Retriever.search(topic=...)`: passages without a topic are excluded; with "All topics" every passage is included (D29) |
| Library coverage section | ✅ Implemented & tested | "The document library": documents, passages, languages (Hindi: "no documents yet"), passages per topic incl. "none yet" and "No topic", crop-specific guides, document list. Topic cards show "N passages in the library" or "No sources in the library yet" |
| Automated test suite | ✅ **80 tests passing** | Previous 44 + `test_app.py` (15 AppTest UI tests), `test_index_integration.py` (10, real index), plus new tests in `test_ingestion.py` (4), `test_retrieval.py` (5), `test_catalog.py` (2). All offline |

**Dataset processed** (build of 2026-12-16, after Step 1):

| doc_id | File (under `data/raw/`) | Institution | Lang | Year | Pages | Empty | Chunks |
|---|---|---|---|---|---|---|---|
| `mpkv_recommendations_2026_en` | `mpkv/recommendations_2026/mpkv_recommendations_2026_en.pdf` | MPKV, Rahuri | en | 2026 | 12 | 0 | 85 (was 37) |
| `mpkv_recommendations_2026_mr` | `mpkv/recommendations_2026/mpkv_recommendations_2026_mr.pdf` | MPKV, Rahuri | mr | 2026 | 19 | 0 | 89 (was 44) |
| `ppqs_soybean_ipm` | `ppqs/ipm_packages/soybean_ipm_package.pdf` | DPPQ&S / NCIPM | en | 2014 | 56 | 11 | 100 |
| `ppqs_tomato_ipm` | `ppqs/ipm_packages/tomato_ipm_package.pdf` | NIPHM / DPPQ&S | en | 2014 | 64 | 5 | 166 |
| **Total** | | | | | **151** | **16** | **440** (was 347) |

- Chunk sizes: min 41, median 583, max 1,585 characters. MPKV chunks: median 309 (en) and 402 (mr) characters.
- **Catalog** (from `build_index.py`, rebuild of 2026-12-16 after the #46 override): languages en 351, mr 89, **hi 0**. Topics: pest_disease **298** (was 301), fertilizer_nutrient 25, crop_cultivation 23, irrigation 9, **weather_advisory 0**; **85** chunks have no topic (was 82: MPKV sections with no matching topic, e.g. Agricultural Economics, the MPKV title chunks, and now #46: 1 English chunk + 2 Marathi chunks). Crop-specific documents: Soybean, Tomato (the two MPKV editions cover many crops and have no crop field).
- Embedding dimension 2048. Extraction errors: 0.
- "Empty" pages are image-only, blank, or "NOTES" pages with under 40 characters of text.
- No Hindi document is in the corpus yet.

**Step 1 retrieval evaluation (2026-12-16)** (actually run; files in `data/eval/results/`):

28 labelled queries (15 English, 6 Hindi, 7 Marathi) over 15 topics. A passage counts as relevant if it matches a topic's (document, page, text pattern) rule, so the labels survive re-chunking. MRR@10 counts ranks beyond 10 as 0.

| Configuration | Subset | Hit@1 | Hit@3 | Hit@5 | MRR@10 |
|---|---|---|---|---|---|
| **Before**: old index (347 chunks), Param 2 only | all | 0.536 | 0.750 | 0.821 | 0.662 |
| | en | 0.733 | 0.867 | 0.867 | 0.796 |
| | hi | 0.333 | 0.667 | 0.833 | 0.558 |
| | mr | 0.286 | 0.571 | 0.714 | 0.464 |
| Old index + same-language keywords | all | 0.679 | 0.857 | 0.929 | 0.789 |
| New index (440), Param 2 only | all | 0.607 | 0.750 | 0.929 | 0.721 |
| **After**: new index + same-language keywords (shipped) | all | **0.714** | **0.893** | **0.964** | **0.821** |
| | en | 0.867 | 1.000 | 1.000 | 0.922 |
| | hi | 0.500 | 0.833 | 1.000 | 0.708 |
| | mr | 0.571 | 0.714 | 0.857 | 0.699 |

- Each change helps on its own, and together they help most. Every language improves on MRR@10.
- Per query (rank of the first relevant passage, before → after):
  - big gains: mr04 okra 103 → 1, mr01 sugarcane 34 → 1, en01 tomato fruit borer 10 → 3, hi05 sugarcane 10 → 1, en09 sesame 6 → 1;
  - **one regression: mr03** (Marathi, tomato fruit borer) 2 → 7. There is no Marathi tomato document, and a beverage-powder recommendation got full keyword credit for one generic word, "फळ" (fruit). A coverage-scaled keyword variant was tried and rejected (D27).
- Keyword weight sweep, all-query MRR@10: 0.2 → 0.804, 0.3 → 0.809, **0.4 → 0.821**, 0.5 → 0.816, 0.6 → 0.804.
- Hindi does not change with keywords (no Hindi documents); its gain comes from the MPKV re-chunking.
- **Limits:**
  - 28 queries is small.
  - The queries were written by the development assistant after reading the passages; English queries probably share words with the text, which favours keyword matching.
  - The same set was used to choose the configuration and weight. There is no held-out set, so these numbers are **not an independent validation**.
  - Hindi and Marathi queries have not been reviewed by a native speaker.

**How the Streamlit integration (2026-12-16) was tested** (actually run):

1. Baseline before any change: `pytest tests` → 44 passed.
2. Rebuilt the index after the #46 registry override: `build_index.py` → 440 chunks, **0 embedded via the API, 440 reused**, 0 errors, 0.3 s. Diff against a backup of the previous index: same chunk IDs and texts; only 3 records changed, all `categories: ["pest_disease"] → null` (en p6 #46, mr p10 #46, mr p11 continuation). Vectors differ by at most 1.5e-8 (re-normalisation rounding).
3. `scripts/evaluate_retrieval.py` after the rebuild: hybrid MRR@10 **0.821**, Hit@1 0.714, Hit@3 0.893, Hit@5 0.964, identical to Step 1 (topics do not affect ranking). Evaluation data and results were not modified.
4. `pytest tests` → **80 passed** (0 skipped), about 4.5 s.
5. One live end-to-end search through the real app (`AppTest`, real index, real Param 2 API), deliberately **not** one of the three demo questions: "How to manage powdery mildew in grapes?" (English, All topics). No exception; 5 result cards (MPKV en p6 #44 and #40, then tomato IPM pp. 32, 15, 54); search time 1.03 s (Param 2 1025 ms, ranking 1 ms); ranking-details expander present. This only shows the wiring works; it is not a relevance claim.
6. `streamlit run app.py` headless on port 8599: `/_stcore/health` → `ok`; server log had no warnings or errors. Headless Edge screenshot (1366 px) of the landing page: layout unchanged; topic cards show counts (weather: "No sources in the library yet"); library section renders. Server stopped afterwards.

**Not verified in this milestone:** result cards, notices and the ranking expander in a real browser after a search (the screenshot tool cannot type or click; checked via AppTest HTML only); phone widths; **the three demo questions** (not run by the assistant; reserved for the owner's live test).

**How Step 1 (2026-12-16) was tested** (actually run):

1. Measured the baseline with `scripts/evaluate_retrieval.py` on the old index before any change. It reproduced the earlier exploratory result (MRR@10 0.662).
2. Ran exploratory variants in a temporary scratchpad (not in the repo): hybrid with min-max over all documents, coverage normalisation, same-language hybrid, title added to the embedded text, and per-recommendation MPKV chunks. Results led to D25–D27.
3. Implemented the chosen changes. The product `Retriever.rank` on the old index reproduced the exploratory same-language result exactly (0.789).
4. `build_index.py --dry-run`, then a full build: 440 chunks, 170 embedded via the API, 270 reused, 0 errors, 19.2 s (one transient HTTP 500 absorbed by retry).
5. A no-change rerun made 0 API calls. The index had 440 records and 440 unique chunk IDs.
6. Checked the chunks on the real MPKV PDFs: all 78 recommendations found in each edition, in order, at most one per chunk; topics agree between editions for all 78.
7. Live searches through `load_retriever()` (real API), one per language. Keyword scoring adds under 1 ms; the Param 2 call took 200–800 ms.
8. `pytest tests`: **44 passed**.

**How the backend milestone (2026-12-16) was tested** (actually run):

1. `build_index.py --dry-run` on all 4 PDFs. I inspected the chunk samples and the smallest chunks. That led to two fixes:
   - removing running headers (e.g. "INTEGRATED PEST MANAGEMENT PACKAGE FOR SOYBEAN");
   - keeping number-only table cells.
2. Full build: 347 chunks embedded through the real API in batches of 16, 0 errors, about 38 s.
3. Rerun with no changes: 347 embeddings reused, 0 API calls, same chunk count (no duplicates).
4. Real searches (top 3), about 200–500 ms per query (almost all of it the API call; the vector search itself takes under 1 ms):
   - **English** "How to control fruit borer in tomato?": top 3 were tomato IPM passages, but on nematodes, powdery mildew and soil practices, not fruit borer.
   - **Hindi** "सोयाबीन में तना मक्खी…" (stem fly): top 3 were soybean/tomato IPM passages; the stem-fly passage ranked 2nd in the evaluation below.
   - **Marathi** sugarcane weed-control question: the right passage was not in the top 3.
5. Small labelled check (6 queries, relevant chunks found by keyword) comparing query prefixes. MRR was 0.41 with no prefix and 0.29–0.38 with prefixes; see D19.
6. `pytest tests`: 25 passed.

**How the foundation milestone (2026-12-16) was tested** (actually run, using the project's virtual environment; it describes the UI *before* the redesign):

1. Imported `config.settings` from a script in a different working directory. Confirmed `PROJECT_ROOT` resolved to the project folder and the three data directories exist. Confirmed `TOP_K == 5`, 3 languages and 5 categories.
2. Ran `app.py` with `streamlit.testing.v1.AppTest`:
   - first render had no exceptions, 2 selectboxes, 1 text input;
   - clicking Search with an empty question showed the warning only;
   - choosing Marathi + Irrigation, entering a Marathi question and clicking Search showed the "not available yet" notice with the selected language and topic, and no exception.
3. Started `streamlit run app.py` headless. `/_stcore/health` returned `ok` and `/` returned HTTP 200. The server was then stopped.

**How the UI redesign (2026-12-16) was tested** (actually run):

1. `streamlit.testing.v1.AppTest` run from the project root, so `.streamlit/config.toml` was loaded:
   - the page loads with no exceptions, the hero headline and empty state appear, and the old developer field list is gone;
   - Search with an empty question shows only the warning notice;
   - clicking "Choose topic" on the Irrigation card set the topic selector to `irrigation`, and the card button changed to "Selected";
   - changing the header language to Hindi updated the search card's language; choosing Marathi in the search card and submitting updated the header;
   - a Marathi question containing `<b>` tags showed the "coming soon" notice with the tags HTML-escaped.
2. Started `streamlit run app.py` headless. The server log had no warnings or errors.
3. Took screenshots with headless Microsoft Edge:
   - **Desktop (1366px):** layout checked. Hero text alignment and card heights were fixed after the first pass.
   - **Narrow (500px):** single-column stacking checked.

**Not verified:**
- appearance at a true phone width below 500px (headless Edge would not render narrower);
- the notices' appearance after a search (checked by AppTest only; the screenshot tool cannot click);
- the final card-title height tweak on desktop;
- any check in an interactive browser by a person.

The UI AppTest scripts were run ad hoc, outside the repo; no UI tests exist in `tests/` yet.

## 11. Technical Decisions and Rationale

| # | Decision | Rationale |
|---|---|---|
| D1 | Modular `src/` packages (ingestion, embeddings, retrieval, citations) | Each can evolve independently for 2.0 (hybrid search, reranking, multiple embedders) |
| D2 | UI never calls the embedding API directly; one integration point (`handle_search`) | Swap or extend retrieval without touching the UI |
| D3 | Plain module-level constants in `settings.py` (no pydantic or config framework) | Simple, no extra dependency; easy to upgrade later if config grows |
| D4 | Languages and categories as `key → label` dicts | Stable keys for metadata and filters; labels editable without breaking stored data |
| D5 | Paths resolved from `__file__` with `pathlib` | Works no matter which directory the app is launched from |
| D6 | Language selector means *the language of the query*. No result-language filtering in the UI yet | Cross-lingual matching depends entirely on Param 2. It works (a Hindi query found English soybean passages) but its quality is weak so far (§13). Decide on filtering when wiring the UI |
| D7 | Topic selector includes "All topics" (UI-level option, key `all`, constant `ALL_TOPICS` in `app.py`) | Farmers may not know which category their question belongs to |
| D8 | Search shows an explicit "not connected" notice instead of sample results | Hackathon integrity: no fabricated results or scores |
| D9 | Colours, fonts and corner radius come from `.streamlit/config.toml`; CSS in `app.py` only handles layout and cards | *(Revised in the redesign.)* Theme settings style Streamlit's own widgets reliably, which keeps the custom CSS small |
| D9a | CSS targets keyed containers (`.st-key-ks_*`) and a few `data-testid` attributes | Stable hooks offered by Streamlit; no reliance on its generated class names |
| D12 | Results section sits **directly under the search card**, above the topic cards | Feedback after pressing Search is visible without scrolling. This departs from the brief's section order on purpose: swapping two lines in `main()` restores that order |
| D13 | Language selector appears in the header *and* in the search card, kept in sync | Both were requested. One value avoids conflicting choices |
| D14 | Topic cards are interactive: "Choose topic" sets the search topic | Cards that look clickable but do nothing would confuse users |
| D15 | Farmer-facing short labels and descriptions live in `TOPIC_CARDS` in `app.py`, not in settings | Presentation copy is a UI concern. Settings keeps the canonical category keys and labels |
| D16 | Icons are inline Lucide SVGs, not an icon package | No new dependency (requirements were out of scope); colour follows CSS |
| D10 | Hackathon restrictions documented here, not scattered in code | Phase 2 can lift them without a hunt through the codebase |
| D11 | **Vector store: NumPy exact cosine similarity** (resolved). Rows are L2-normalised at build time, so a search is one matrix-vector product. Saved as `vectors.npy` + `chunks.jsonl` + `index_info.json` | 347 × 2048 floats ≈ 2.8 MB; a search takes under 1 ms. No new dependency. FAISS or similar is only worth it at ~100k+ chunks |
| D17 | Source metadata lives in a hand-checked registry (`data/metadata/documents.json`), not in PDF metadata | PDF metadata was wrong or missing (e.g. title "Cover page Soybean.eps"). The registry values come from the documents' own title and citation pages; unknown values are `null` |
| D18 | Chunks never cross pages. Paragraph (text-block) packing, target 1,000 / max 1,600 / min 200 characters. Short tails merge into the previous chunk; long paragraphs split at sentence ends (`.?!।`). No overlap | Every result cites one exact PDF page. Paragraph boundaries keep recommendations intact. Overlap was skipped for simplicity and could be tested later |
| D19 | **No query instruction** (`PARAM2_QUERY_INSTRUCTION = ""`); queries and documents are embedded the same way | None is documented. Measured on 6 labelled queries, MRR was: no prefix **0.41**; `"query: "` 0.38; an "Instruct: … Query:" prefix 0.31; a "Represent this sentence…" prefix 0.29. The setting exists in case BharatGen documents one |
| D20 | Index rebuilds are full rebuilds with an atomic directory swap. Embeddings are reused by text hash when the model is the same | Rerunning can never duplicate chunks or leave a half-written index, and it only calls the API for new or changed text |
| D21 | Page numbers are **physical PDF pages** (1-based), not the printed page labels | Printed labels are inconsistent (roman numerals, offsets). The PDF page number reliably opens the right page |
| D23 | **MPKV: one chunk per numbered recommendation** (registry `"chunking": "numbered_recommendations"`), still page-bounded (D18). A number starts a recommendation only if it advances the running sequence by 1–5, so sub-lists ("viz., 1. MPKV released variety") and table row labels do not split. Continuations at the top of a page stay as their own chunk. A non-item fragment under 40 characters joins the next piece in the same section | Each old chunk packed 2–4 unrelated recommendations, which diluted embeddings. Measured: semantic MRR@10 0.662 → 0.721 |
| D24 | **MPKV topics from the documents' own section headings.** Headings are listed verbatim in the registry, in their garbled extracted form for Marathi. They are matched only as the trailing text of a paragraph (where PyMuPDF puts them), removed from the passage text and kept in `section`. Hand-written heading → topic map: Agronomy, Horticulture → `crop_cultivation`; Soil Science → `fertilizer_nutrient`; Interfaculty Dept. of Irrigation Water Management, Irrigation & Drainage Engineering → `irrigation`; Plant Protection, Entomology, Plant Pathology (mr: "Plant Pathology and Agricultural Microbiology") → `pest_disease`; all other headings → no topic | No invented classifications: topics follow the publisher's own headings, and individual recommendations are not classified. **Judgement calls for the owner to confirm:** Agronomy/Horticulture → crop cultivation, Soil Science → fertilizer. Heading-level mapping is coarse (e.g. #46, a bacterial consortium for saline soils, sits under Plant Pathology and so gets `pest_disease`) |
| D25 | **Hybrid ranking: Param 2 + BM25 keywords for passages in the query's language only.** `score = 0.6 × minmax(cosine) + 0.4 × BM25/max(BM25)`. Without a language, or with no indexed passages in it, ranking is Param 2 only | Keywords on all documents hurt Hindi badly (MRR 0.558 → 0.22): Hindi queries matched Marathi function words. Restricting keywords to the query's language keeps cross-language matching purely semantic. Divide-by-max (not min-max) so a single matching passage still counts |
| D26 | **Document titles are not added to the embedded text** | Measured: alone +0.03 MRR, but combined with keywords it did worse (0.779) than keywords alone (0.789) |
| D27 | **No coverage scaling of keyword scores** (scaling by the share of query terms matched) | Fixed mr03 partly (7 → 5) but cost mr01 (1 → 2) and overall MRR (0.821 → 0.793). Rejected to avoid tuning further on the same 28 queries |
| D28 | **Evaluation labels are (document, page, text pattern) rules, not chunk IDs** | They survive re-chunking, so before/after comparisons stay valid |
| D29 | **Topic filter excludes untagged passages**; "All topics" includes everything. Filtering happens after ranking over all passages, so scores are the same as in an unfiltered search | Owner's decision for this milestone. A topic with 0 passages is announced in the UI and not searched |
| D30 | **Per-recommendation topic overrides** in the registry (`"recommendation_topics": {"46": null}`) for both MPKV editions. Applies to the recommendation's continuation on the next page; a heading ends the current recommendation. The section heading itself stays verbatim | #46 (halophilic bacterial consortium for **sodic soil reclamation**, sugarcane) is printed under Plant Pathology but is not about pests or disease. Left unclassified rather than guessing a topic; `fertilizer_nutrient` would be the owner's call |
| D31 | **No score on result cards**; similarity, keyword and ranking scores only in a collapsed "How these results were ranked" expander, labelled as not confidence | Similarity sits in a narrow band and the top result can have lower similarity than lower ones (§13); farmers could misread any number as certainty |
| D32 | **Crops from a hand-entered registry field `crops`** (soybean and tomato IPM guides, from their titles); `null` for the MPKV editions | No crop field existed and none can be derived without inventing classifications. The UI says the MPKV documents cover many crops and are not tagged by crop |
| D33 | Query language selector still offers Hindi; the UI states there are no Hindi documents yet and that Hindi questions are matched to other-language passages | Hindi questions are a supported use case (cross-language retrieval); claiming Hindi sources would be false |
| D22 | Running headers removed: a short paragraph (≤100 chars) that is the first or last block on ≥20% of a document's pages | Removes repeated titles such as "AESA based IPM – Tomato" without touching repeated phrases inside body text (an earlier, broader rule wrongly removed recurring Marathi sentence endings) |

## 12. Future Development Roadmap

**Phase 1 (hackathon), in order:**
1. ✅ Initial corpus (4 PDFs) with a metadata registry.
2. ✅ Ingestion: load PDFs (PyMuPDF), chunk, attach metadata.
3. ✅ Param 2 client.
4. ✅ Build the index offline (`scripts/build_index.py`).
5. ✅ Retrieval backend (`Retriever.search`).
6. ✅ Improve ranking quality with non-model techniques, measured on a labelled query set (Step 1).
7. ✅ Retrieval wired into `handle_search`, result cards, topic filter and coverage (Streamlit integration).
7a. **Next:** owner's manual three-language live test (§15).
8. Optional, owner decision: targeted dataset expansion (6–10 documents, focused on Hindi sources and missing topics), timeboxed.
9. Demo script, README.

**Phase 2 (KisanSetu 2.0), not started, no code to be written for it yet:**

| Area | Possible extension |
|---|---|
| Embeddings | Multiple providers; embedding model evaluation |
| Ingestion | Larger pipelines, more source types, scheduled updates |
| Retrieval | Hybrid (BM25 + vector), reranking, query expansion |
| Generation | LLM answers grounded in retrieved passages, with citations |
| Language | Translation of queries and passages |
| Citations | Citation verification, source trust scoring |
| Agents | Orchestration; weather and market tools |
| Evaluation | Retrieval metrics, RAG and agent evaluation |
| Ops | Observability, deployment, CI |
| UI | Richer farmer experiences (voice, mobile-first) |

## 13. Known Issues and Limitations

- **Result cards have not been seen in a real browser after a search.** Their HTML is checked by AppTest and one live AppTest search; the owner's manual test is the first visual check.
- **Marathi section headings are shown in their garbled extracted form** (e.g. "िनस्पती रोगशास्त्र आषण कृषि अनुजीिशास्त्र"), because headings are kept verbatim. The card's extraction warning covers this.
- **Topic filter coverage:** 85 passages have no topic and never appear under a topic filter; weather advisories have no sources.
- **The first search after starting the server** also loads the index and builds the keyword indexes (well under a second on this machine, not separately timed); later searches reuse them.
- **Marathi PDF text is garbled throughout.** `mpkv_recommendations_2026_mr.pdf` uses legacy DV-Surekh fonts with a broken Unicode mapping. The substitutions are systematic, not occasional (e.g. "षिद्यापीठ" for "विद्यापीठ", "नशफारस" for "शिफारस", "र्" for "य"/"व"). Many crop names survive intact (ऊस, केळी, भेंडी), which is why Marathi keyword matching still helps.
  - **Recommendation:** ask MPKV for a version typed in a Unicode font (e.g. Nirmala UI or Mangal). If the original Word file was typed in DV-Surekh, it has the same problem, so check any file by pasting a few lines.
  - This hurts Marathi retrieval and would show odd spellings to readers. Each of its chunks carries an `extraction_note` so the UI can warn about it.
  - Possible fixes:
    - (a) obtain a Unicode-correct Marathi PDF or the source Word file from MPKV;
    - (b) OCR with Tesseract, which needs an organiser ruling (see §5);
    - (c) a reviewed character-mapping table for this font (risky).
- **Ranking improved but has known weak cases** (Step 1, measured on the 28-query set; see §10):
  - **Cross-language into the English pest guides** is the weakest area: tomato fruit borer in Hindi ranks 4, in Marathi ranks 7 (a regression from 2). The fix is source documents in those languages, not more tuning.
  - **Hindi is sensitive to wording.** Observed live: "गन्ने में खरपतवार नियंत्रण" had no sugarcane passage in its top 3, while the longer eval phrasing ranked it first. Hindi relies on Param 2 alone (no Hindi documents).
  - **The evaluation set is small and was used for tuning** (no held-out set). Its Hindi and Marathi queries need native-speaker review.
  - No model-based reranking is allowed in Phase 1.
- **Scores need careful display.** `similarity` (Param 2 cosine) sits in a narrow band (about 0.65–0.86), and a keyword-driven top result can have a lower similarity than results below it (e.g. the Marathi sugarcane top hit: 0.686). `score` is relative to one query only. Neither should be shown as "confidence".
- **Param 2 returned intermittent HTTP 500 errors** on 2026-12-16 (a few per few hundred calls). The client's retries absorbed all of them, but the UI must still show a clear message on `Param2Error`.
- **MPKV chunking quirks:**
  - English #6 begins with a 14-character table total ("Total 1.00 100") from #5's table, merged by the tiny-fragment rule.
  - Recommendations that continue onto the next page are split at the page break (D18). The continuation chunk has no number.
- **No source URLs.** `source_url` is `null` for all 4 documents; fill it in the registry when official URLs are known.
- **No Hindi document yet.** Hindi queries can only match English and Marathi passages (cross-lingual). The UI says so after every Hindi search.
- **Topic coverage is uneven.** MPKV chunks now carry topics from their section headings (D24), but 82 chunks have no topic and **weather_advisory has 0 chunks**. A UI topic filter must decide what to do with untagged chunks and must report topics without sources honestly (the catalog provides the counts).
- **Max input length is undocumented.** Chunks of up to 1,585 characters were accepted; longer inputs are untested.
- **`requirements.txt` is UTF-16 LE.** Pip usually handles BOM-marked UTF-16, but some tools (and diffs) expect UTF-8. Consider re-saving it as UTF-8 (needs the owner's approval; that file was outside this milestone's scope).
- **`requirements.txt` is a full `pip freeze`** (includes transitive dependencies). Fine for reproducibility; harder to read.
- **Cross-lingual retrieval works but is unreliable.** A Hindi query found the English soybean stem-fly passage at rank 2, but the Marathi query example failed. Measured on only 6 queries; there is no proper evaluation set yet.
- **The UI text is in English only.** Interface localisation would need human-written strings (AI translation is not permitted in Phase 1).
- **Git:** the project is now a git repository (initial commit `9274be5` by the owner). The backend milestone has **not** been committed (per instructions).
- **Windows console encoding:** printing Devanagari text from Python scripts in the default console can raise `UnicodeEncodeError` (cp1252). Set `PYTHONIOENCODING=utf-8` when running scripts that print Hindi or Marathi. The Streamlit UI is unaffected.
- `README.md` is empty.
- **UI depends on Streamlit internals to a small degree.** CSS uses `st-key-*` container classes and `data-testid` attributes. A future Streamlit upgrade could change these and break some styling (functionality would still work). Re-check visually after upgrading Streamlit.
- **Fonts load from Google Fonts** in the user's browser. Offline, text falls back to the system font. Inter has no Devanagari, so Hindi and Marathi text uses the system's Devanagari font.
- **The header links** (Search, Topics, About) are in-page anchor links. They are hidden on screens narrower than 640px.
- **The topic cards change their container key when selected** (`ks_topic_*` → `ks_topicsel_*`) to get the highlighted style. This works, but it relies on the CSS attribute-prefix selector.

## 14. Pending Tasks

- [x] Param 2 API details (from the workshop notebook; verified by real calls).
- [x] Initial corpus (4 PDFs) and metadata registry `data/metadata/documents.json`.
- [x] `document_loader.py`, `chunking.py`, `param2_client.py`, `vector_store.py`, `search.py`, `scripts/build_index.py`.
- [x] Connect `handle_search` in `app.py` to retrieval and render result cards.
- [x] Owner: manual three-language live test (§15; results reported by the owner).
- [ ] **Owner: approve or amend the dataset expansion plan (§16.5).**
- [ ] Owner: confirm #46 stays unclassified (alternative: `fertilizer_nutrient`).
- [x] Citations are formatted in the UI; the empty `src/citations` stub was removed (2026-12-17, §25.7).
- [x] Add `PARAM2_API_KEY=` (name only) to `.env.example`.
- [ ] Fill in `source_url` for the 4 documents in the registry.
- [ ] Decide how to fix the Marathi text (§13): ask MPKV for a Unicode PDF, or ask the organisers whether OCR is allowed.
- [x] Build a small labelled query set and measure retrieval before and after ranking changes (28 queries; §10).
- [x] Step 1 retrieval improvements: MPKV per-recommendation chunking, same-language keyword matching, section topics.
- [ ] Owner: confirm the heading → topic mapping (D24), especially Agronomy/Horticulture → crop cultivation and Soil Science → fertilizer.
- [ ] Native speakers: review the Hindi and Marathi evaluation queries; ideally add new, unseen queries as a held-out set.
- [ ] Native speakers: review the Hindi and Marathi labels, crop and topic names of the search context indicator (`app.py`, §25.10). The owner reviewed the full table (with ChatGPT) and approved three corrections, applied in §25.11; a native-speaker review is still outstanding.
- [x] Search context indicator checked in a real (headless Edge) browser after real searches: 15 desktop checks passed (§25.11).
- [ ] Optional: check the indicator at phone width, and after a service error that immediately follows a successful search (§25.11).
- [ ] Owner: ask MPKV for a Unicode Marathi file; ask the organisers whether OCR is allowed (plan assumes not).
- [ ] Add a Hindi source document. (Hindi IIMR millets book: experimental only, §19.)
- [x] Owner approved the staging plan; staging indexes built and evaluated (§20).
- [ ] Independent Hindi speaker: write held-out questions (`data/eval/heldout_instructions.md`).
- [ ] **Owner: decide on production ingestion of the 13 approved documents and on the Hindi book (§20.6; the evaluation advises against the Hindi book with the current hybrid ranking).**
- [x] Tried a lower Hindi keyword weight and crop filter/boost on staging, separately (§21).
- [x] Owner reviewed §21 (2026-12-17). Decisions in §21.7: crop filter is the strongest candidate but not approved; Hindi weight 0.2 is experimental only; Hindi book excluded from production; crop boost not recommended.
- [x] Crop filter implemented behind `settings.CROP_FILTER` (off) and evaluated on staging, incl. stress set, Hindi chapter crop tags and Hindi-weight combinations (§23).
- [x] Owner approved production ingestion with `CROP_FILTER = True`, except the CICR guide (§25). Done 2026-12-17: 15 documents, 1,790 passages.
- [x] Owner decided: the Hindi book stays out of production (extraction errors, unresolved copyright) (§25.1).
- [ ] CICR cotton guide: establish reproduction permission from ICAR-CICR before promoting it (§25.1).
- [x] Owner approved the project-cleanup list; done 2026-12-17 (§25.7).
- [ ] Licensing checks before any public release (§24.3).
- [x] ~~Optional notice showing which crops the results were limited to (§24.1.4)~~: not added, by owner decision (§25.1).
- [x] AppTest-based UI tests in `tests/test_app.py` (search states, 3 languages, topic filter, untagged handling, Marathi warnings, source URLs, caching, errors, escaping). Header/search language sync and topic-card clicks are still only covered by the earlier ad-hoc checks.
- [ ] Owner to review the redesigned UI in a real browser, on desktop and on a phone.
- [x] Write `README.md` (2026-12-17, §26.2; awaiting owner review).
- [ ] Optional (owner decision): `git init`; re-encode `requirements.txt` as UTF-8.

## 15. Next Steps

**Owner's three-language live test: done (reported by the owner on 2026-12-16; not observed by the assistant):**

- English sugarcane weed-control question: the correct English MPKV recommendation at rank 1.
- Hindi: cross-language retrieval returned passages, but none of the top 5 was relevant to sugarcane weed control (0 Hindi chunks in the index).
- Marathi: the correct sugarcane weed-control recommendation at rank 1; the passage text is garbled (DV-Surekh fonts, §13).

> **Update 2026-12-17:** the current status and next steps are in **§22**. The text below is kept for history.

**Next: owner decision on the dataset expansion plan in §16.** The commands and checklist below remain valid for re-testing after any expansion.

Run from the project root in PowerShell:

```powershell
.\.kisansetu\Scripts\python.exe -m pytest tests -q          # expect 80 passed
.\.kisansetu\Scripts\python.exe -m streamlit run app.py      # opens http://localhost:8501
```

Search each question separately (set "Language of your question" to match, Topic = All topics):

| Language | Question |
|---|---|
| English | How can farmers control weeds in sugarcane? |
| Hindi | गन्ने की फसल में खरपतवार को कैसे नियंत्रित करें? |
| Marathi | ऊस पिकातील तणांचे नियंत्रण कसे करावे? |

For each, record: the top 5 passages (document, PDF page, original language), whether a relevant passage appears and at which rank, "Found across languages" tags, the search time chip, and the "How these results were ranked" table. **These results have not been run or predicted by the assistant.** Expectations from the evaluation set only (not these exact phrasings): Hindi has no source documents, so it relies on Param 2 alone; Hindi was observed to be sensitive to wording (§13).

**Then (owner decision):** targeted dataset expansion of 6–10 documents, focused on Hindi sources and missing topics (weather). Every new PDF must pass a text-quality check in `--dry-run` (Hindi government PDFs often use legacy Kruti Dev fonts). Add `crops` for crop-specific documents. Extend the evaluation set with queries written *before* looking at the new passages.

Other open items: fill verified `source_url`s; decide on the Marathi text fix; demo script and README.

## 16. Dataset Expansion Assessment (2026-12-16, research only)

**Scope of this assessment.** No PDF was downloaded, nothing was added to `data/raw`, and the index, UI and `.env` were not touched. Availability was checked in two ways only:
- reading institutional HTML listing pages;
- an HTTP range request for the **first 1 KB** of each candidate PDF, discarded without saving. This confirms that the URL serves `application/pdf` and gives its total size and Last-Modified date.

**Page counts, content, font encoding (Unicode vs legacy) and text quality are therefore NOT verified** for any candidate. Each needs a download and `build_index.py --dry-run` check after approval.

### 16.1 Key findings

1. **No Unicode Marathi MPKV 2026 edition exists on the MPKV site.** The MPKV Recommendations page (`https://mpkv.ac.in/Research/ResearchTechRecomm`) lists one Marathi and one English file per year. The 2026 files it serves are exactly our local files by size (Marathi 663,196 bytes; English 521,571 bytes), so the official Marathi PDF *is* the DV-Surekh file. Fixing Marathi text still needs MPKV to supply a Unicode file (or an OCR ruling).
2. **No official Hindi agricultural PDF could be verified as reachable.** The strongest Hindi leads are on hosts that **do not resolve in DNS** as of 2026-12-16 evening, even via Google DNS 8.8.8.8 (`icar.gov.in` itself resolves):
   - `krishi.icar.gov.in` (ICAR KRISHI repository; lists IISR Indore Hindi soybean bulletins such as "सोयाबीन फसल उत्पादन तकनीकी" and "सोयाबीन के हानिकारक कीट एवं उनका प्रबंधन");
   - `iisr.icar.gov.in` (sugarcane, Lucknow);
   - `iisrindore.icar.gov.in`, `dwr.icar.gov.in` and `ncipm.icar.gov.in`.

   Agharkar Research Institute, Pune (`aripune.org`) lists Hindi soybean IPM and cultivation PDFs, but its **TLS certificate has expired**. Its files could not be checked and could not be authenticated if downloaded. The MP agriculture department's Hindi weather bulletin is reachable, but it is a short-lived Madhya Pradesh forecast (see 16.3).
3. **The NIPHM "AESA based IPM" series** (same series as our tomato document) is reachable for 5 of the 6 requested crops plus sugarcane. Pigeonpea is published as `Redgram.pdf`.
4. **Our existing documents' sources:**
   - The local soybean PDF has exactly the same size (1,995,214 bytes) as `https://niphm.gov.in/IPMPackages/Soyabean.pdf`, so it is very likely that file.
   - The local tomato PDF (2,421,033 bytes) is **not** the same size as NIPHM's `Tomato.pdf` (7,002,024 bytes); it is a different edition or source.
   - These URLs could fill `source_url` for 3 of 4 documents (needs approval).

### 16.2 Ranked shortlist (all URLs verified to serve a PDF on 2026-12-16)

Estimated chunks are **guesses** from file size and from our existing documents, which are not reliable predictors. Existing documents for comparison: soybean IPM 2.0 MB, 56 pages, 100 chunks; tomato IPM 2.4 MB, 64 pages, 166 chunks; MPKV 2026 en 0.52 MB, 85 chunks.

| # | Document (title as listed by the publisher) | Institution | Language | Size | Last-Modified | Est. chunks | Why |
|---|---|---|---|---|---|---|---|
| 1 | Recommendations-2025 (शिफारशी-२०२५), Marathi file | MPKV Rahuri | mr | 402,899 B | 2025-08-08 | 50–80 *if extractable* | New Maharashtra recommendations, not duplicates of 2026. **Likely the same DV-Surekh font problem**; a 5-minute dry-run decides it |
| 2 | AESA based IPM package – Sugarcane | NIPHM / DPPQ&S | en | 2,300,020 B | 2022-01-26 | 100–170 | Sugarcane is the demo crop; adds pest, disease and possibly weed passages. Could give Hindi questions more English sugarcane targets, but that is **not** guaranteed |
| 3 | Recommendations-2025, English file | MPKV Rahuri | en | 339,432 B | 2025-08-08 | 50–70 | Maharashtra-specific, same structure as 2026 (`numbered_recommendations`); needs a heading → topic map |
| 4 | AESA based IPM package – Cotton | NIPHM / DPPQ&S | en | 2,123,461 B | 2022-01-26 | 100–170 | Major Maharashtra crop; new crop |
| 5 | AESA based IPM package – Onion | NIPHM / DPPQ&S | en | 2,068,135 B | 2022-01-26 | 100–170 | Maharashtra is a leading onion state; new crop |
| 6 | AESA based IPM package – Redgram (pigeonpea / tur) | NIPHM / DPPQ&S | en | 1,820,131 B | 2022-01-26 | 100–160 | New crop, important in Marathwada/Vidarbha |
| 7 | AESA based IPM package – Chickpea | NIPHM / DPPQ&S | en | 1,883,531 B | 2022-01-26 | 100–160 | New rabi crop |
| 8 | Agriculture Contingency Plan for District: Ahmednagar (31.03.2011) | ICAR-CRIDA with MPKV | en | 516,693 B | 2011-03-31 | 30–60 | Only verified source for the empty **weather_advisory** topic (delayed-monsoon and drought contingency measures). Old (2011) and table-heavy |
| 9 | Recommendations-2024, English / Marathi files | MPKV Rahuri | en / mr | 308,641 / 439,842 B | 2024-10-17 | 50–70 each | Same as #1/#3, older |
| 10 | AESA based IPM package – Groundnut / Brinjal | NIPHM / DPPQ&S | en | 1,613,096 / 6,155,992 B | 2022-01-26 | 100–170 each | Lower priority crops for this demo |

Publication years of the NIPHM packages are not verified. Our tomato package says 2014 and search snippets suggest 2014 for cotton, groundnut and onion; Last-Modified is only the upload date. Topics: all NIPHM packages are pest and disease (`pest_disease`, document-level, as for tomato). MPKV editions span all topics via section headings. CRIDA covers weather contingency plus crop cultivation.

Verified URLs:
- MPKV 2025 mr: `https://mpkv.ac.in/Uploads/Research/2025-Marathi_20250808051343.pdf`
- MPKV 2025 en: `https://mpkv.ac.in/Uploads/Research/2025-English_20250808061909.pdf`
- MPKV 2024 mr / en: `https://mpkv.ac.in/Uploads/Research/2024-Marathi_20241017111319.pdf`, `https://mpkv.ac.in/Uploads/Research/2024-English_20241017111319.pdf`
- MPKV 2026 mr / en (= our local files): `https://mpkv.ac.in/Uploads/Research/20261027_115327_18a1e7ab94c9b553f6c5e5604178c005.pdf`, `https://mpkv.ac.in/Uploads/Research/20261027_115327_5b42efd8f990e9156cab3c7d463b64f9.pdf`
- NIPHM: `https://niphm.gov.in/IPMPackages/{Sugarcane,Cotton,Onion,Redgram,Chickpea,Groundnut,Brinjal}.pdf` (each checked individually; `Pigeonpea.pdf` and `Soybean.pdf` return 404; `Soyabean.pdf` = our soybean file)
- CRIDA Ahmednagar: `https://icar-crida.res.in/CP/Maharastra/MPKVV,%20Rahuri/MH2-AHMEDNAGAR%2031.03.2011.pdf` (Solapur and Sangli plans in the same folder were also verified)

### 16.3 Considered and not recommended for this window

| Candidate | Status | Reason |
|---|---|---|
| MPKV Krishi Darshani 2026 (कृषिदर्शनी-२०२६), `https://mpkv.ac.in/Uploads/Publication/20260725_120158_8d696de12b98586f94302f37cb1884b2.pdf` | PDF verified, **102.8 MB** | Valuable Marathi crop guide, but huge, probably the same legacy fonts, and too much curation for 3 h |
| MPKV Shri Sugi Rabbi / Kharif 2026 (Marathi magazine) | Verified, 21.8 MB / 49.5 MB | Mixed magazine articles; legacy-font risk; hard to cite cleanly |
| MPKV Marathi folders: तूर लागवड तंत्रज्ञान, हरभरा लागवड तंत्रज्ञान, माती परीक्षण | Verified, 4.5 / 5.8 / 6.4 MB | Short folders (large files are likely images); extraction quality unknown; worth a dry-run only if the 2025 Marathi test passes |
| MPKV crop-wise recommendation compilations 2019/2020 (Sugarcane, Cotton, Pulses, Oil seed, Vegetable; mr and en) | Verified | Older compilations that likely overlap the yearly editions; Marathi font risk |
| PDKV Akola Technology Inventory III | Verified, **196 MB** | Too large for the window |
| IMD Maharashtra Marathi state agromet sheet (`mausam.imd.gov.in/mumbai/mcdata/advisory-marathi.pdf`), IMD Pune district bulletin, MPKV GKMS Ahilyanagar bulletins, MP Hindi weather bulletin (`mpkrishi.mp.gov.in/UploadUtility/pdfs/Mausam_janakari_hindi.pdf`) | Verified (updated 15–16 Dec 2026) | Forecast-based advice valid for a few days; indexing it would show stale advice as if current. The MP bulletin is for Madhya Pradesh |
| NIPHM Tomato / Soyabean, PPQS brinjal-for-export IPM | Verified | Duplicates (soybean), different edition of a covered crop (tomato), export focus (brinjal) |
| ICAR KRISHI / IISR / DWR / NCIPM Hindi bulletins | **Host does not resolve** | Cannot be downloaded from here now |
| ARI Pune Hindi soybean IPM / cultivation | **Expired TLS certificate** | Not verified; source cannot be authenticated |

### 16.4 Risks

- **Licensing (unverified).** None of the publishers' copyright or reuse policies was checked. We index and display passages with attribution and do not redistribute the PDFs (`data/raw` is git-ignored). Still, check each site's copyright policy before a public demo or repository release.
- **Extraction.**
  - Marathi MPKV files probably share the DV-Surekh problem.
  - Hindi government PDFs often use Kruti Dev.
  - NIPHM packages are image-heavy with tables (the tomato package had 5 empty pages).
  - Every file must pass `--dry-run` inspection before indexing.
- **Ranking side effects.** Adding about 600–900 English pest-management chunks adds competitors for every query. Hindi and Marathi queries may get worse as well as better. The 28-query evaluation must be rerun, and regressions reported, not tuned away.
- **Hindi stays at 0 documents** under this plan unless a reachable official Hindi source appears. The UI already says so honestly.

### 16.5 Recommended plan (timeboxed ≈ 2–2.5 h; hard stop 13:00 on 17 Dec)

1. **Marathi test (≈10 min).** Download MPKV 2025 Marathi, run `--dry-run`, and inspect the text. Add it only if the Devanagari is clean; otherwise record that it is garbled and skip all MPKV Marathi.
2. **Core set (≈60–75 min).**
   - NIPHM Sugarcane, Cotton, Onion, Redgram, Chickpea: default chunking, document-level `pest_disease` topic, `crops` per document.
   - MPKV 2025 English: `numbered_recommendations`, plus a verbatim heading map that reuses the 2026 mappings.
   - For each document, a dry-run check and registry metadata taken from its own title and citation pages.
3. **Weather (≈20 min, optional).** CRIDA Ahmednagar contingency plan, if its tables extract readably.
4. **Build and measure (≈30 min).** `build_index.py` (existing 440 embeddings reused); evaluation rerun reported before/after; `pytest`; app smoke test. Write 5–10 new evaluation queries for the new documents **before** reading their passages.
5. **Handoff (≈15 min).**

Expected result: about 600–1,000 new chunks, so **roughly 1,050–1,450 total**. Crops gain cotton, onion, pigeonpea, chickpea and more sugarcane; weather_advisory gains its first passages if step 3 passes; Marathi gains about 60 if step 1 passes; Hindi stays 0.

**Download first, and why:** MPKV 2025 Marathi first (a cheap, decisive test of the Marathi question); then NIPHM Sugarcane (the demo crop); then Cotton and Onion (the highest Maharashtra relevance).

**Open questions for the owner:**
- Approve the plan and the 13:00 hard stop.
- Is an English-only expansion acceptable if the Marathi test fails?
- Should the verified `source_url`s for the existing MPKV and soybean documents be filled in?
- Can the team reach ICAR KRISHI or ARI Pune from another network? If so, the IISR Indore Hindi soybean bulletins are the best Hindi candidates (needs a fresh URL and font check).

## 17. Corpus Collection and Verification (2026-12-16, not ingested)

- **16 PDFs downloaded** to `data/corpus_staging/<lang>/<institution>/`. The files are unchanged, and the folder has its own `.gitignore` for PDFs. They are outside `data/raw`, so `build_index.py` cannot pick them up.
- **Checked with `scripts/verify_corpus.py`** (PyMuPDF text statistics; no OCR, no models), plus a manual word-error count on every Devanagari file.
- **Results:**
  - **11 English PASS:** MPKV 2024 and 2025 English; NIPHM/NCIPM sugarcane, cotton, onion, redgram, chickpea, groundnut and brinjal; CRIDA Ahmednagar; IIMR GAP English.
  - **1 Hindi PARTIAL:** IIMR "नवीनतम श्री अन्न उत्पादन एवं प्रसंस्करण प्रौद्योगिकियां", about 20% of words wrong.
  - **4 FAIL:** IIMR GAP Hindi and GAP Marathi; MPKV 2024 and 2025 Marathi. All are about 45–55% wrong words, similar to the already-indexed MPKV 2026 Marathi file (about 58%).
- **Files:** `data/corpus_staging/VERIFICATION_REPORT.md`, `source_manifest.{json,csv}`, `verification_raw.json`.
- **Hindi hosts** (ICAR KRISHI, IISR, DWR, NCIPM, ARI Pune) still did not resolve on 2026-12-16 at 21:00.
- **Not yet done:** `--dry-run` chunking checks, registry entries, ingestion and evaluation rerun. **Next:** the owner approves or amends the recommended list in the report (§4).

**Reconciliation (v2, 2026-12-16 night).** The owner's inventories were checked: 10 Hindi, 14 Marathi titles (17 entries) and 16 English. 29 new PDFs were downloaded, and 45 are now staged; the round-1 outputs are kept as `*_v1.*`.

- **Hindi:** all 10 inventory files fail. 9 ICAR *Kheti* / *Phal Phool* articles are in Kruti Dev (they extract as Latin letters), and the NSRI bulletin is image-only. The IIMR Hindi millets book (PARTIAL) is still the only usable Hindi source.
- **Marathi:** 10 of 17 collected, all failing (legacy fonts, image-only, or broken Unicode); 7 not located.
- **English:** 7 inventory files recommended. EN-01, EN-09 and EN-14 are byte-identical to the indexed MPKV 2026 English, soybean and tomato files, so their URLs can fill `source_url`.
- **Licensing:** NIPHM Sugarcane, Onion, Redgram and Wheat say "For internal circulation only / Not for sale", and are held. **So does the indexed tomato package.**
- **Recommended:** 13 English + 1 Hindi (PARTIAL). See `data/corpus_staging/VERIFICATION_REPORT.md` §7.

## 18. Corpus expansion (2026-12-16 night, in progress)

### 18.1 Stage 1: NIPHM tomato package withdrawn ✅ (owner-approved)

- **Why:** `tomato_ipm_package.pdf` (= NIPHM `Tomato-R.pdf`, SHA-256 `86beb3a2…`) says "For internal circulation only. Not for sale." (PDF p. 4).
- **Backups:** `data/processed/backups/2026-12-16_pre_tomato_removal/` holds the 440-chunk index, `documents.json`, `retrieval_queries.json` and the query cache, plus `SHA256SUMS`. `data/` is not in git, so this is the only copy of the previous registry and eval set.
- **PDF:** moved (not deleted) to `data/corpus_staging/en/niphm/Tomato-R.pdf`, where the staging `.gitignore` keeps it out of git. Checksum unchanged.
- **Registry:** entry removed. The withdrawal is recorded in the new **`data/metadata/excluded_documents.json`**, which also holds the 4 **held** NIPHM packages (Sugarcane, Onion, Redgram p. 4; Wheat p. 3, all "For internal circulation only. Not for sale.", re-checked in the PDFs).
- **Exclusion guard:** `settings.EXCLUDED_DOCUMENTS`.
  - `document_loader.load_all()` hashes every PDF. A file whose SHA-256 (even renamed) or registry `doc_id` is on the list is not read; it is flagged `excluded`.
  - `build_index.py` then refuses to build (exit 1, "Index not changed", no API client created), also in `--dry-run`.
  - The index now records each document's `sha256` in `index_info.json`.
- **Evaluation:** the 5 tomato questions (en01, en02, hi02, hi04, mr03) and 2 topics moved to a `retired` section of `retrieval_queries.json`, unchanged, with the reason and their last ranks (checked against `2026-12-16_after.json`). Active set: **23 questions** (13 en, 4 hi, 6 mr).
- **Rebuild:** 274 chunks, **0 API calls (274 reused)**, 0 errors. Compared with the backup: same chunk IDs in the same order, no record field changed, vectors differ by ≤ 1.5e-8, no tomato records.
- **Results (measured):**
  - Catalog: en 185, mr 89, hi 0; pest_disease 298 → 132; crops: Soybean.
  - Evaluation on the 23 questions: hybrid MRR@10 **0.902** (unchanged from the same 23 questions on the 440-chunk index); semantic 0.786 → 0.797. Saved as `data/eval/results/2026-12-16_after_tomato_removal.json`.
  - The 28-question figure of 0.821 is no longer comparable: the set changed.
- **Tests:** 91 passed (80 existing + `tests/test_exclusions.py` (9) + 1 integration + 1 evaluation-set test). The new integration test failed on the old index before the rebuild, as intended.
- **App:** AppTest render on the real index: "3 documents, 274 passages", "Crop-specific guides: Soybean", no exception.
- **Known gap:** tomato questions now return unrelated passages with no "not covered" notice (addressed in a later stage).
- **This is an intermediate state, not the final corpus.**

### 18.2 Stage 2: inspection of the 14 approved candidates (no project changes; awaiting owner approval of the ingestion design)

Done in a scratchpad sandbox with the project's own `load_all` / `chunk_document`. All 14 load with 0 errors and none matches the exclusion list. The 5 NIPHM/NCIPM packages to ingest (Cotton, Rice, Chickpea, Groundnut, Brinjal) carry no restriction statement (re-checked).

Findings that block a good-quality ingestion with the current chunker:

1. **MPKV 2023/2024/2025 (en):** the existing `numbered_recommendations` strategy fits. One real defect: MPKV 2023 #52, #53, #56 start with a low quotation mark („) that the item pattern rejects, so they would merge into the previous recommendation. Each edition needs its own verbatim heading map. Headings include typos ("Plant Pathologyand Microbiology", "Agricultural Economics/Stastistics", "Agril. Extension Edication").
2. **PDKV 2023/2025:** items are "N Text" (no full stop). There are three separate numbered lists (varieties table, implements table, recommendations), each restarting at 1. PDKV 2025's 16 subject headings sit mid-paragraph, directly before the next item number. PDKV 2023's recommendations have no subject headings.
3. **DBSKKV 2018:** numbering restarts under some sub-headings and continues under others.
4. **Variety and implement tables (PDKV, DBSKKV p1):** columns interleave line by line. Cutting at row numbers would put one variety's yield lines into the next variety's passage, so whole-page passages are safer.
5. **Heading-only passages from the default packer** ("PREFACE", "Grey Mildew", "Introduction"; CICR has 29 passages under 150 characters). They carry no advice but rank highly by keyword. Simulated fix (a short leading piece joins the next paragraph): MPKV unchanged, soybean 100 → 99 passages.
6. **Front matter** (contents pages, lists of tables/figures, abbreviations, prefaces) produces passages such as "FIGURE 3. Shoot fly damage … 21". The indexed soybean package already has about 10 such passages (title, citation, preface, contents).
7. **Multi-topic manuals:**
   - CICR North Zone has 29 chapters with a contents page (sowing, nutrients, irrigation, pests…).
   - IIMR GAP has 13 crop chapters (pearl millet … Job's tear), each covering cultivation, nutrients and protection.
   - A single document-level topic would mislabel most passages.
8. **Hindi IIMR millets book:** real content. Systematic errors: missing letters in conjuncts (ज्ार for ज्वार, श्ी for श्री) and doubled vowel signs (मौौसम, कोो). Usefulness must be measured in an experimental index.

## 19. Chunker improvements and staging preparation (2026-12-17)

**Status: chunking implementation approved by the owner on 2026-12-17, limitations in §19.6 accepted for the hackathon. The production index and the app are unchanged. Staging is prepared but nothing has been embedded: waiting for the owner to approve the staging plan and API estimate (§19.9).** *Update: approved and run on 2026-12-17; see §20.*

### 19.1 Owner decisions (2026-12-17)

1. Retrieval evaluation comes later, in a separate staging index. Production is never touched by it.
2. Tuning and held-out questions stay separate. The assistant may write tuning questions. Hindi held-out questions should come from (or be reviewed by) an independent Hindi speaker. Questions written from passages already read are never presented as independent.
3. Soybean front matter excluded: PDF pages 3, 4, 7 and 9, with a reason for each in the registry.
4. IIMR: the exact paragraph `bcvbvbcv` is removed through a document-specific `ignored_text` field. No broad text-removal rules.
5. Variety-release sections ("Crop Improvement", "Varieties released", …) map to `crop_cultivation`. IIMR chapters get per-crop tags, with topics from their own subsection headings.
6. MPKV 2026 chunk output must stay byte-for-byte identical (automated test).
7. The Hindi millets book is used only in a separate experimental index. No OCR or font conversion. It enters production only with explicit approval.

### 19.2 Implementation ✅

All changes extend the existing modules. There are no new dependencies or frameworks.

| Change | Where | What |
|---|---|---|
| A. Low quote „ | `chunking.py` `_ITEM_FIRST_CHAR` | A recommendation may start with „ (MPKV 2023 #52, #53, #56). |
| B. Heading joining | `chunking.py` `is_heading_like`, `units_with_headings` | A short heading-only paragraph (≤ 100 characters, no sentence end) is joined to the paragraph after it on the same page. If that paragraph is too long, it is split first so that the joined piece still fits. Used by the default and `chapters` strategies. `numbered_recommendations` is unchanged. |
| C. Numbering options | `chunking.py`, registry | `item_markers` (`dot` "12.", `paren` "12)", `none` "12 Text", English only; with markers, "20 DAS/DAT/DAP/DAE" is not an item); `numbering_restart_headings`; `inline_headings` (a listed heading mid-paragraph counts only directly before a confirmed next number); `whole_pages` (table pages kept whole, numbers still advance; a restart heading ends whole-page mode). |
| D. Chapters | `chunking.py` `chunk_chapters`, registry `chapters`, `subsection_headings` | Chapter title verbatim in `section`; per-chapter `crops` and `categories`; `start_text` for chapters starting mid-page; listed subsection headings at a paragraph start switch the topic. The catalog takes a document's crops as the union over its chunks. |
| E. Exclusions | `document_loader.py`, registry `excluded_pages`, `ignored_text` | Explicit per document, with a reason per page. Excluded pages are reported separately from empty pages. Nothing is removed without a registry entry. The exclusion list (`excluded_documents.json`) still applies. |

- **Registry** (`data/metadata/documents.json`): soybean `excluded_pages`; 13 new entries keyed by their planned `data/raw` paths, inert until the files are placed there. `_about` documents the new fields and topic decisions. The backup of the original is `data/processed/baselines/2026-12-17_pre_chunker_changes/documents.json`, with the MPKV 2026 chunks and the production `chunks.jsonl`.
- **Hindi book registry:** `data/metadata/experimental_documents.json`, keyed by its `data/corpus_staging` path. The production build never reads it.

### 19.3 Tests ✅ (observed)

- Before the work: 91 passed. After the chunker work: **136 passed**. After the staging preparation (§19.8): **149 passed**. No existing test was weakened. One mock in `test_exclusions.py` now accepts the new arguments of `load_all`.
- `tests/test_chunk_regression.py`:
  - Checks the MPKV 2026 en (85) and mr (89) chunks against hashes recorded before any code change (`tests/fixtures/mpkv_2026_chunk_baseline.json`).
  - It fails on a one-space change and on a change to the fragment rule.
- `tests/test_chunking_options.py` (27): synthetic tests for A–E, including "nothing removed without a registry entry".
- `tests/test_corpus_documents.py` (16): runs on the real candidate PDFs and is skipped if they are absent. It checks:
  - numbering completeness (MPKV 2023/24/25, PDKV 2023/25) and the DBSKKV sequences per section;
  - table pages;
  - CICR and IIMR chapter titles, crops and topics, and the absence of `bcvbvbcv`;
  - IPM and soybean exclusions.
- `tests/test_staging.py` (13): the staging workflow in §19.8.

### 19.4 Dry run of the approved corpus (no API calls)

| Document | Pages | Excluded | Passages |
|---|---|---|---|
| MPKV 2023 / 2024 / 2025 (en) | 13 / 14 / 8 | 0 | 77 / 99 / 62 |
| MPKV 2026 en / mr | 12 / 19 | 0 | 85 / 89 (**byte-for-byte unchanged**) |
| PDKV 2023 / 2025 | 8 / 15 | 0 | 69 / 83 |
| DBSKKV 2018 | 8 | 0 | 55 |
| IPM cotton / rice / chickpea / groundnut / brinjal | 94 / 53 / 56 / 64 / 88 | 5 each | 206 / 98 / 96 / 109 / 135 |
| Soybean IPM | 56 | 4 | 92 (was 100) |
| ICAR-CICR cotton guide (North Zone) | 150 | 7 | 241 |
| ICAR-IIMR millets GAP manual (en) | 147 | 12 | 435 |
| **Total (16 documents)** | 805 | 48 | **2,031** |

By topic: pest_disease 1,103, crop_cultivation 266, fertilizer_nutrient 108, irrigation 59, none 495. 18 crops are tagged. By language: en 1,942, mr 89, hi 0.

Verified:

- **Numbering:**
  - Every recommendation starts its own passage, once and in order: MPKV 2023 #1–69, 2024 #1–92, 2025 #1–58; PDKV 2023 #1–58; PDKV 2025 #1–70 except #59 (§19.6).
  - DBSKKV restarts per section as printed.
- **Tables:** PDKV 2025 pages 1–6 are one passage each; implement rows 8–9 on page 7 stay together. The DBSKKV varieties page is one passage.
- **Chapters:**
  - CICR: 33 chapters (31 numbered + 2 annexures, not "about 29" as §18.2 said), all tagged Cotton.
  - IIMR: 13 chapters, 12 crops (the introduction has none), four topic types from subsection headings.

### 19.5 Soybean (production document)

- Passages go from 100 to 92: the 10 passages on excluded pages are gone and the heading-only "Annexure-VI" is merged.
- Boundaries moved on 21 pages; each page's text is identical when its passages are joined back together.
- When production is rebuilt, the embeddings of 45 soybean passages can be reused, so 47 need embedding.

### 19.6 Accepted limitations (owner, 2026-12-17)

1. **PDKV 2025 #59** starts with a number ("59 83.33 percent…"), so it stays inside #58's passage.
2. **PDKV 2023 page 3** (1,684 characters, over the maximum) is split at a paragraph break. The tail of implement 3 is in the second passage.
3. **MPKV 2024 page 8** opens with "2. Use of sorghum flour…", which continues the recipe list in #41. Because passages never cross pages, it becomes its own passage.
4. **IIMR page 116:** a stray "." leaves a heading-only passage "CHAPTER 9…".
5. **Topic judgement calls:**
   - Seed production, harvesting, yield, physiological disorders and picking/stalk management have no topic.
   - Weeds map to pest_disease.
   - Horticulture and agroforestry map to crop_cultivation.
6. The private-use bullet character `&#xF0B7;` in PDKV text was already present before these changes.
7. `source_url` is filled in for the 13 new entries only.

### 19.7 Line-ending note

The working tree mixes LF and CRLF line endings (`core.autocrlf=true` normalises them on commit). This has no functional effect.

### 19.8 Staging workflow for the retrieval evaluation ✅ (prepared, not run)

Production (`data/raw`, `data/processed/index`, `documents.json`) is only ever read. Everything below lives in `data/processed/staging/`, which is git-ignored.

- **Manifest:** `data/metadata/staging_corpus.json`.
  - `approved`: the 13 candidates, mapped from their planned `data/raw` path to their file in `data/corpus_staging`.
  - `experimental`: the Hindi book.
- **`scripts/prepare_staging.py`** (new, no API) copies the PDFs and checks each copy by SHA-256:
  - `staging/raw/` = every PDF in `data/raw` + the approved candidates;
  - `staging/raw_hi/` = the same + the Hindi book.
  - Both folders are recreated on every run. Run on 2026-12-17: 16 PDFs (70.3 MB) and 17 PDFs (84.7 MB).
- **`scripts/build_index.py`** has new options: `--raw-dir`, `--registry` (one or more), `--index-dir` and `--reuse-from` (embeddings reused by chunk-text hash, same model only, read-only).
  - With no options it behaves as before.
  - It **refuses** to write a non-default corpus or registry to the production index (exit 1, before loading anything).
  - Every run, including `--dry-run`, prints an *embedding plan*: chunks, reusable, to embed, characters and expected batch requests.
  - A real build also prints the API requests sent and the `usage` totals the API reports.
- **`Param2Client`:** read-only counters `requests_sent` (including retries) and `usage` (summed numeric fields of the response `usage`). There is no behaviour change.
- **`load_all`:** accepts several registries and rejects a path listed in two of them.
- **`scripts/evaluate_retrieval.py`:** new `--queries` option. It stops before loading an index or calling the API if the set is empty, and reports API requests and usage.
- **Commands** (run only after approval):

```
.kisansetu\Scripts\python.exe scripts\prepare_staging.py
.kisansetu\Scripts\python.exe scripts\build_index.py --raw-dir data\processed\staging\raw --index-dir data\processed\staging\index --reuse-from data\processed\index
.kisansetu\Scripts\python.exe scripts\build_index.py --raw-dir data\processed\staging\raw_hi --registry data\metadata\documents.json data\metadata\experimental_documents.json --index-dir data\processed\staging\index_hi --reuse-from data\processed\staging\index data\processed\index
.kisansetu\Scripts\python.exe scripts\evaluate_retrieval.py --index-dir data\processed\staging\index --queries data\eval\tuning_queries.json --json data\eval\results\<date>_staging_tuning.json
.kisansetu\Scripts\python.exe scripts\evaluate_retrieval.py --index-dir data\processed\staging\index_hi --queries data\eval\tuning_queries.json --json data\eval\results\<date>_staging_hi_tuning.json
```

(Add `--dry-run` to either build to see its plan without API calls.)

### 19.9 Staging composition and API estimate (measured by dry run, 2026-12-17)

| Staging index | Documents | Passages | Reusable | To embed | Characters to embed | Batch requests (16 per request) |
|---|---|---|---|---|---|---|
| `staging/index` | 16 (3 production + 13 approved) | 2,031 | 224 (from production) | 1,807 | 1,143,457 | ≈ 113 |
| `staging/index_hi` | 17 (+ Hindi book: 110 pages, 5 excluded, 16 empty) | 2,247 | 2,031 (from `staging/index`) | 216 | ≈ 159,111 | ≈ 14 |
| Tuning questions | 49 queries (one request each) | — | 0 cached | 49 | 1,908 | 49 |
| Development set (23 queries) | — | — | all cached | 0 | — | 0 |
| **Total** | | | | **2,072 texts** | **≈ 1.30 M** | **≈ 176** (+ retries, if any) |

- Without reuse from `staging/index`, `index_hi` alone would need about 127 requests.
- Held-out questions add one request each, when they exist.
- The number of tokens is unknown because Param 2's tokenizer is not documented. The real figures are recorded from the API's `usage` during the build.
- Time: the 274-passage production build took about 38 s, so expect about 5 minutes for the staging builds.
- Quota: unlimited, per the owner (§7).

### 19.10 Evaluation question sets

| File | Purpose | Independence |
|---|---|---|
| `data/eval/retrieval_queries.json` | Development set, 23 active queries (16 Dec). The keyword weight was chosen on it. | Not independent. |
| `data/eval/tuning_queries.json` | **Tuning only**: 49 queries (26 en, 14 hi, 9 mr), 28 topics covering all 14 new documents. Rules use (doc_id, pages, pattern). Each rule was checked against the dry-run passages: none is empty, and the loose rules were tightened. | **Not independent.** Written by the assistant after reading the passages. Its Hindi and Marathi were written by a non-native speaker and need review. The labels are lenient, and relevant passages in documents not named in a topic are not counted. The rules for the Hindi book use page ranges and words that survive its faulty extraction; they only match in `index_hi`. |
| `data/eval/heldout_queries.json` | Held-out set, **empty** until an independent person writes questions using `data/eval/heldout_instructions.md` (no access to the PDFs, the app or the developers' passages). Relevance rules are added before any results are seen, then the set is frozen. | Independent when filled in that way. Hindi questions must come from or be reviewed by a Hindi speaker. |

A test checks that the three sets share no query text and that every rule names a known document.

### 19.11 Not done (by decision)

- No embedding.
- No staging index built.
- No production ingestion or rebuild.
- No app change.
- No commit or push.

## 20. Staging retrieval evaluation (2026-12-17) ✅ measured, ⚠️ tuning set only

Approved by the owner on 2026-12-17 under these conditions:

- no production rebuild or change;
- no app change;
- no commit or push;
- tuning results never presented as held-out results;
- the held-out set stays empty until an independent reviewer writes it.

### 20.1 What was run (commands as in §19.8)

1. Built `data/processed/staging/index`: 2,031 chunks, dimension 2048, 1,807 embedded and 224 reused from production, 0 errors, 69.9 s.
2. Built `data/processed/staging/index_hi`: 2,247 chunks, 216 embedded (the Hindi book) and 2,031 reused from `staging/index`, 0 errors, 10.0 s.
3. Embedded the 49 tuning questions **once** (cached in `data/processed/eval_cache/`) and scored the same vectors against both indexes.
4. Scored the 23 development questions, all already cached, on production, `staging/index` and `staging/index_hi`.

Results are saved in `data/eval/results/2026-12-17_{staging,staging_hi}_{tuning,dev}.json` and `2026-12-17_production_dev.json`. The index `built_at` timestamps are UTC (2026-12-16T20:30Z = 17 Dec, 02:00 IST).

### 20.2 API usage (measured)

| Step | Requests sent | Prompt tokens (API `usage`) | Failures / retries |
|---|---|---|---|
| `staging/index` build | 113 | 370,930 | 0 / 0 |
| `staging/index_hi` build | 14 | 59,999 | 0 / 0 |
| Tuning questions (once) | 49 | 618 | 0 / 0 |
| Development questions and all other scoring runs | 0 (cached) | 0 | – |
| **Total** | **176** (matches the §19.9 estimate) | **431,547** | **0 / 0** |

About 3.1 characters per token for English passages and about 2.7 for the Hindi book.

### 20.3 Tuning set (49 questions). NOT independent (see §19.10)

MRR@10, with Hit@1 / Hit@5 in brackets:

| Subset | `staging` semantic | `staging` hybrid | `staging_hi` semantic | `staging_hi` hybrid |
|---|---|---|---|---|
| en (26) | 0.668 (0.50 / 0.85) | **0.732** (0.58 / 0.92) | 0.677 (0.54 / 0.85) | **0.732** (0.58 / 0.92) |
| hi (14) | 0.179 (0.14 / 0.21) | 0.179 (0.14 / 0.21) | 0.302 (0.21 / 0.43) | **0.348** (0.29 / 0.43) |
| mr (9) | 0.241 (0.11 / 0.33) | 0.218 (0.11 / 0.33) | 0.201 (0.11 / 0.33) | 0.188 (0.11 / 0.33) |
| all (49) | 0.450 | 0.480 | 0.482 | 0.522 |

### 20.4 Development set (23 questions; the keyword weight was chosen on it)

Hybrid MRR@10, with semantic in brackets:

| Subset | Production (274) | `staging` (2,031) | `staging_hi` (2,247) |
|---|---|---|---|
| en (13) | 0.962 (0.904) | 0.833 (0.923) | 0.833 (0.923) |
| hi (4) | 0.875 (0.875) | 0.438 (0.438) | **0.000** (0.362) |
| mr (6) | 0.792 (0.514) | 0.722 (0.431) | 0.722 (0.406) |
| all (23) | 0.902 (0.797) | 0.736 (0.710) | 0.659 (0.691) |

The development labels only name the 3 production documents, so passages in the new documents that answer a question are not counted. This set mainly measures how much the larger corpus distracts from known answers.

### 20.5 Findings

1. **English works well on the new documents.**
   - Tuning hybrid Hit@5 is 0.92. 15 of 26 questions rank a relevant passage first, including CICR chapters, IIMR crop chapters and single PDKV, DBSKKV and MPKV recommendations.
   - The Hindi book does not change English results.
2. **The larger corpus causes crop confusion in English.**
   - "Stem fly … soybean" now ranks a barnyard-millet shoot-fly passage first (development question en06: 1 → 3).
   - "Pheromone traps per hectare in soybean" ranks the cotton IPM trap table first (en07: 1 → 6).
   - "Fertilizer for kodo millet" ranks the foxtail-millet passage first (t18: rank 9).
3. **Hindi questions with no Hindi documents** rely on Param 2's cross-language matching only: tuning MRR 0.18; development 0.875 → 0.438.
4. **The Hindi book helps millet questions and hurts all other Hindi questions.**
   - Millet questions in Hindi improve strongly (hybrid ranks):

     | Question | Topic | Rank without book | Rank with book |
     |---|---|---|---|
     | t38 | barnyard millet weeds | 61 | 1 |
     | t35 | ragi blast | 28 | 1 |
     | t39 | millet processing | 18 | 1 |
     | t34 | sorghum shoot fly | 55 | 2 |
     | t36 | kodo fertilizer | 200 | 6 |
     | t33 | pearl millet sowing | 148 | 5 |

   - Hindi questions about other crops get much worse in hybrid mode, because same-language keyword matching now favours the book's pest passages:

     | Question | Rank without book | Rank with book |
     |---|---|---|
     | t32 cotton whitefly | 1 | 32 |
     | t31 pink bollworm | 1 | 40 |
     | t27 brinjal | 6 | 38 |
     | All 4 Hindi development questions (soybean, sugarcane, chickpea) | MRR 0.438 | MRR 0.000 |

   - Semantic-only ranking is hurt much less: t32 stays at 1, t31 goes from 1 to 4.
   - The Hindi tuning average (0.18 → 0.35) mainly reflects the tuning set's makeup: 8 of its 14 Hindi questions are about millets.
5. **Marathi questions** mostly retrieve the garbled MPKV 2026 Marathi passages first (rice blast t43: rank 140; ragi blast t45: 117 → 51). Marathi tuning MRR is about 0.2.
6. **A known gap in the tuning labels:** MPKV 2025 #32 ("leaf blast disease of paddy") is a correct answer for t06 (English rice blast) but is not in the t06 rules. t06's rank of 17 therefore understates retrieval; the top passage is correct. The labels were not changed after seeing the results. Other gaps of this kind are likely, because the labels only name selected documents.

### 20.6 Implications (for owner decision; nothing changed)

- **Adding the 13 English documents:** English coverage gains a lot. The cost is some distraction by similar passages from other crops, and weaker Hindi and Marathi cross-language results for the old documents.
- **Adding the Hindi book with the current hybrid ranking** would make most Hindi questions about non-millet crops worse. Do not add it to production as it is.
- **Possible follow-ups, which need no API calls because all vectors are cached:**
  - try a lower keyword weight for Hindi, judged on the tuning set and then confirmed on held-out questions;
  - consider using the existing crop metadata to reduce cross-crop confusion.
- No conclusion here is independently validated. The held-out set (`heldout_queries.json`) is still empty, waiting for an independent reviewer.

## 21. Ranking experiments on staging (2026-12-17): Hindi keyword weight and crop tags ⚠️ tuning/development only

Approved by the owner on 2026-12-17. The two experiments ran **separately** and were not combined. Constraints:

- staging indexes only;
- no API calls (question vectors read from the cache; the script fails if an API client is created);
- no embedding or rebuild (index `built_at` unchanged);
- no change to production, the app or `config/settings.py` (`KEYWORD_WEIGHT` is still 0.4);
- **relevance labels not changed**.

Script: `data/processed/staging/experiments/experiments_2026-12-17.py`. Results: `data/eval/results/2026-12-17_experiments_hindi_weight_and_crop.json`. Tests: 149 passed.

### 21.1 Baseline and set-up

- **Baseline:** `KEYWORD_WEIGHT` 0.4 for every language, BM25 k1 1.2, b 0.75, no crop handling. The experiment's baseline reproduces the saved §20 results exactly, query by query.
- **Question sets:** the same 49 tuning and 23 development questions.
- **Hindi split, fixed by topic name before any result:**
  - millet: tuning t33–t40 (8 questions);
  - other crops: tuning t27–t32 (6) and all 4 Hindi development questions (hi01 soybean stem fly, hi03 soybean rust, hi05 sugarcane weeds, hi06 chickpea drone spraying).
- **A run that was discarded:** the first crop run used a lexicon bug (Marathi वरी matched inside वरील, tagging 9 Marathi questions as proso millet). It was found from the detection list before any metric was looked at, fixed, and rerun. Only the rerun is reported.

### 21.2 Experiment 1: Hindi keyword weight (only Hindi questions change; English and Marathi stay at 0.4)

- **`staging` (no Hindi documents):** the weight makes no difference, because there is no Hindi keyword index. English and Marathi are identical in every variant, as designed.
- **`staging_hi`**, MRR@10 with Hit@5 in brackets:

| Hindi weight | Hindi millet, tuning (8) | Hindi other, tuning (6) | Hindi development (4) | English tuning / dev | Marathi tuning / dev |
|---|---|---|---|---|---|
| 0.4 (current) | **0.608** (0.75) | 0.000 (0.00) | 0.000 (0.00) | 0.732 / 0.833 | 0.188 / 0.722 |
| 0.3 | 0.585 (0.75) | 0.000 (0.00) | 0.083 (0.25) | same | same |
| 0.2 | 0.576 (0.75) | 0.000 (0.00) | 0.250 (0.25) | same | same |
| 0.1 | 0.531 (0.62) | 0.060 (0.17) | 0.278 (0.25) | same | same |
| 0.0 (semantic only) | 0.372 (0.50) | 0.208 (0.33) | 0.362 (0.75) | same | same |
| *`staging`, no book, 0.4* | *0.043 (0.12)* | *0.361 (0.33)* | *0.438 (0.75)* | | |

Ranks of the Hindi development questions at weights 0.4 → 0.3 → 0.2 → 0.1 → 0.0, with the rank without the book in brackets:

| Question | Ranks | Without book | Recovered? |
|---|---|---|---|
| hi06 | 15 → 3 → 1 → 1 → 1 | (1) | Fully, from 0.2 down |
| hi03 | 29 → 22 → 17 → 9 → 4 | (4) | Only at 0.0 |
| hi05 | 49 → 29 → 19 → 11 → 5 | (3) | Partly |
| hi01 | 56 → 44 → 34 → 27 → 19 | (6) | No: the book's sorghum shoot-fly passage stays first |

Millet questions at 0.4 → 0.0:

| Question | Ranks |
|---|---|
| t38 | 1 → 1 (stays) |
| t39 | 1 → 2 |
| t40 | 1 → 1 (stays) |
| t35 | 1 → 7 |
| t34 | 2 → 17 |
| t36 | 6 → 46 |

**Finding: no Hindi weight wins on both groups.**

- A lower weight brings back non-millet Hindi questions only partly. Even with keyword matching off (0.0), the development figure (0.362) stays below the index without the book (0.438), because the book's passages also compete on semantic similarity.
- Meanwhile millet retrieval falls from 0.608 to 0.372.
- 0.2 is a middle point: millet 0.576, development 0.250, and hi06 recovered.

### 21.3 Experiment 2: crop tags (weight 0.4 for all languages)

- **Crop detection:** a fixed lexicon maps English, Hindi and Marathi crop names to the index's crop tags. It was written from the catalog's crop list and common names, not from results. It finds a crop in 51 of 72 questions, with no wrong detections after the fix above. Questions about untagged crops (sugarcane, mango, onion …) or millets in general get no crop.
- **Variants:**
  - **filter:** drop passages tagged with a different crop; keep matching and untagged ones.
  - **boost b:** add b (0.05, 0.1 or 0.2) to the score of passages whose tags match.
- **Tag coverage:** 1,389 of 2,031 passages are tagged. The MPKV, PDKV and DBSKKV recommendations and the Hindi book are **untagged**.

MRR@10 by subset:

| Variant | `staging` en tuning / dev | `staging` hi tuning / dev | `staging` mr tuning / dev | `staging_hi` hi tuning / dev | all, tuning / dev (`staging`) |
|---|---|---|---|---|---|
| none (baseline) | 0.732 / 0.833 | 0.179 / 0.438 | 0.218 / 0.722 | 0.348 / 0.000 | 0.480 / 0.736 |
| filter | 0.753 / **0.962** | 0.216 / 0.646 | 0.236 / 0.778 | 0.348 / 0.000 | 0.505 / 0.859 |
| boost 0.05 | 0.744 / 0.885 | 0.389 / 0.833 | 0.308 / 0.756 | 0.348 / 0.000 | 0.563 / 0.842 |
| boost 0.1 | 0.775 / 0.962 | 0.615 / 0.833 | 0.399 / 0.750 | 0.355 / 0.000 | 0.660 / 0.884 |
| boost 0.2 | 0.830 / 0.962 | 0.663 / 0.583 | 0.444 / 0.708 | 0.367 / 0.050 | 0.711 / 0.830 |

What changed at the question level:

- **Filter:**
  - It removed **no** relevant passage in any question and made **no** question worse.
  - It fixes the English crop confusion: development en06 3 → 1 and en07 6 → 1, so English development returns to the production level of 0.962.
  - It also fixes kodo t18 (9 → 4) and soybean mr02 (33 → 6).
- **Boost:**
  - Larger gains, especially for cross-language Hindi and Marathi on `staging`: for example t36 200 → 1, t43 140 → 6, t45 117 → 4.
  - **False positives:** the boost lifts crop-tagged IPM passages above untagged university recommendations that are the correct answer. At boost 0.2, "drone spraying for chickpea pod borer" (MPKV 2026, untagged) falls from rank 1 → 34 (hi06) and 3 → 29 (mr07). At boost 0.1 the losses are small: mr07 3 → 4, hi06 unchanged.
- **The Hindi book problem is not solved by crop tags**, because its passages are untagged: `staging_hi` Hindi development stays at 0.000 to 0.050.
- **The tuning gains from the boost are inflated.** Most tuning labels name crop-tagged documents (IPM packages, the IIMR and CICR manuals), which is exactly what the boost favours. The development set, with its untagged MPKV answers, shows the real risk.

### 21.4 Trade-offs and options (for owner decision; nothing changed)

1. **Crop filter:** the safest change measured. It brings big English development gains and costs nothing on these sets.
   - Risks not measured here:
     - passages that cover several crops but carry one tag;
     - questions that name a crop in passing (for example "intercrop with chickpea");
     - spelling variants missing from the lexicon.
   - It needs crop detection in the query, which would be new code.
2. **Crop boost:** use 0.1 at most. Larger values demote untagged university recommendations.
3. **Hindi keyword weight:** no setting gives the Hindi book's millet benefit without hurting other Hindi questions. Either keep the book out of production, or use about 0.2 and accept the losses.
   - Promising, untested: tag the Hindi book's chapters with crops (a registry change like the IIMR English manual), so a crop filter could keep millet passages away from questions about cotton, rice and other crops.
   - That needs a records-only re-index of `staging_hi` (embeddings reused, no API calls) and has not been done.
4. Combining any of these must be a separate, approved experiment.
5. All figures are **tuning or development results, not independent validation**. Each option should be confirmed on the held-out set (still empty, waiting for an independent reviewer) before any production change.

### 21.5 Complete per-question ranks (added 2026-12-17 in the final handoff check; generated from the results file)

Ranks are the position of the first relevant passage. They are generated from `data/eval/results/2026-12-17_experiments_hindi_weight_and_crop.json`, and the §21.2–§21.3 summary figures were re-checked against the same file.

Hindi keyword weight, `staging_hi`: rank of the first relevant passage per Hindi question (– = none in the index)

| Question | Group | Topic | 0.4 | 0.3 | 0.2 | 0.1 | 0.0 | `staging` without book (0.4) |
|---|---|---|---|---|---|---|---|---|
| t27 | other | brinjal_shoot_fruit_borer | 38 | 32 | 27 | 16 | 11 | 6 |
| t28 | other | chickpea_pod_borer | 120 | 116 | 110 | 102 | 90 | 63 |
| t29 | other | groundnut_leaf_spot | 98 | 89 | 87 | 79 | 74 | 45 |
| t30 | other | rice_blast | 137 | 131 | 118 | 111 | 103 | 65 |
| t31 | other | cotton_pink_bollworm | 40 | 28 | 19 | 9 | 4 | 1 |
| t32 | other | cotton_whitefly | 32 | 18 | 11 | 4 | 1 | 1 |
| t33 | millet | pearl_millet_sowing | 5 | 5 | 4 | 4 | 3 | 148 |
| t34 | millet | sorghum_shoot_fly | 2 | 3 | 4 | 11 | 17 | 55 |
| t35 | millet | finger_millet_blast | 1 | 1 | 1 | 1 | 7 | 28 |
| t36 | millet | kodo_millet_fertilizer | 6 | 7 | 9 | 24 | 46 | 200 |
| t37 | millet | foxtail_millet_varieties | 36 | 30 | 21 | 19 | 14 | 7 |
| t38 | millet | barnyard_millet_weeds | 1 | 1 | 1 | 1 | 1 | 61 |
| t39 | millet | millet_primary_processing | 1 | 1 | 1 | 1 | 2 | 18 |
| t40 | millet | millet_bakery_products | 1 | 1 | 1 | 1 | 1 | 5 |
| hi01 | other | soybean_stem_fly | 56 | 44 | 34 | 27 | 19 | 6 |
| hi03 | other | soybean_rust | 29 | 22 | 17 | 9 | 4 | 4 |
| hi05 | other | sugarcane_weed_control | 49 | 29 | 19 | 11 | 5 | 3 |
| hi06 | other | chickpea_pod_borer | 15 | 3 | 1 | 1 | 1 | 1 |

Crop variants: every question whose rank changed in any variant (weight 0.4). No question had a relevant passage removed by the filter.

| Index / set | Question | Lang | Detected crop | none | filter | boost 0.05 | boost 0.1 | boost 0.2 |
|---|---|---|---|---|---|---|---|---|
| staging / tuning | t02 | en | Chickpea | 3 | 3 | 3 | 2 | 1 |
| staging / tuning | t03 | en | Chickpea | 2 | 2 | 2 | 2 | 1 |
| staging / tuning | t06 | en | Rice | 17 | 4 | 10 | 5 | 2 |
| staging / tuning | t11 | en | Cotton | 2 | 2 | 2 | 1 | 1 |
| staging / tuning | t13 | en | Cotton | 3 | 2 | 2 | 2 | 2 |
| staging / tuning | t18 | en | Kodo millet | 9 | 4 | 6 | 5 | 3 |
| staging / tuning | t27 | hi | Brinjal | 6 | 4 | 4 | 4 | 4 |
| staging / tuning | t28 | hi | Chickpea | 63 | 24 | 4 | 2 | 2 |
| staging / tuning | t29 | hi | Groundnut | 45 | 32 | 2 | 1 | 1 |
| staging / tuning | t30 | hi | Rice | 65 | 21 | 4 | 2 | 2 |
| staging / tuning | t33 | hi | Pearl millet | 148 | 112 | 16 | 2 | 2 |
| staging / tuning | t34 | hi | Sorghum | 55 | 9 | 3 | 1 | 1 |
| staging / tuning | t35 | hi | Finger millet | 28 | 18 | 6 | 3 | 3 |
| staging / tuning | t36 | hi | Kodo millet | 200 | 171 | 43 | 3 | 1 |
| staging / tuning | t37 | hi | Foxtail millet | 7 | 3 | 2 | 1 | 1 |
| staging / tuning | t38 | hi | Barnyard millet | 61 | 8 | 1 | 1 | 1 |
| staging / tuning | t41 | mr | Brinjal | 18 | 11 | 7 | 7 | 5 |
| staging / tuning | t42 | mr | Chickpea | 25 | 13 | 6 | 5 | 4 |
| staging / tuning | t43 | mr | Rice | 140 | 52 | 34 | 8 | 6 |
| staging / tuning | t44 | mr | Cotton | 3 | 3 | 2 | 2 | 2 |
| staging / tuning | t45 | mr | Finger millet | 117 | 43 | 40 | 15 | 4 |
| staging / tuning | t47 | mr | Rice | 23 | 6 | 3 | 1 | 1 |
| staging / dev | en05 | en | Soybean | 3 | 2 | 2 | 2 | 2 |
| staging / dev | en06 | en | Soybean | 3 | 1 | 2 | 1 | 1 |
| staging / dev | en07 | en | Soybean | 6 | 1 | 2 | 1 | 1 |
| staging / dev | hi01 | hi | Soybean | 6 | 1 | 1 | 1 | 1 |
| staging / dev | hi03 | hi | Soybean | 4 | 4 | 1 | 1 | 1 |
| staging / dev | hi06 | hi | Chickpea | 1 | 1 | 1 | 1 | 34 |
| staging / dev | mr02 | mr | Soybean | 33 | 6 | 5 | 4 | 4 |
| staging / dev | mr07 | mr | Chickpea | 3 | 2 | 3 | 4 | 29 |
| staging_hi / tuning | t02 | en | Chickpea | 3 | 3 | 3 | 2 | 1 |
| staging_hi / tuning | t03 | en | Chickpea | 2 | 2 | 2 | 2 | 1 |
| staging_hi / tuning | t06 | en | Rice | 17 | 4 | 10 | 5 | 2 |
| staging_hi / tuning | t11 | en | Cotton | 2 | 2 | 2 | 1 | 1 |
| staging_hi / tuning | t13 | en | Cotton | 3 | 2 | 2 | 2 | 2 |
| staging_hi / tuning | t18 | en | Kodo millet | 9 | 4 | 6 | 5 | 3 |
| staging_hi / tuning | t27 | hi | Brinjal | 38 | 36 | 30 | 26 | 13 |
| staging_hi / tuning | t28 | hi | Chickpea | 120 | 81 | 62 | 43 | 17 |
| staging_hi / tuning | t29 | hi | Groundnut | 98 | 85 | 56 | 34 | 24 |
| staging_hi / tuning | t30 | hi | Rice | 137 | 93 | 64 | 48 | 29 |
| staging_hi / tuning | t31 | hi | Cotton | 40 | 40 | 26 | 16 | 9 |
| staging_hi / tuning | t32 | hi | Cotton | 32 | 32 | 19 | 10 | 6 |
| staging_hi / tuning | t37 | hi | Foxtail millet | 36 | 32 | 28 | 19 | 11 |
| staging_hi / tuning | t41 | mr | Brinjal | 28 | 21 | 7 | 7 | 5 |
| staging_hi / tuning | t42 | mr | Chickpea | 40 | 28 | 10 | 5 | 4 |
| staging_hi / tuning | t43 | mr | Rice | 183 | 95 | 61 | 14 | 6 |
| staging_hi / tuning | t44 | mr | Cotton | 4 | 4 | 2 | 2 | 2 |
| staging_hi / tuning | t45 | mr | Finger millet | 51 | 37 | 51 | 18 | 4 |
| staging_hi / tuning | t47 | mr | Rice | 45 | 28 | 13 | 1 | 1 |
| staging_hi / dev | en05 | en | Soybean | 3 | 2 | 2 | 2 | 2 |
| staging_hi / dev | en06 | en | Soybean | 3 | 1 | 2 | 1 | 1 |
| staging_hi / dev | en07 | en | Soybean | 6 | 1 | 2 | 1 | 1 |
| staging_hi / dev | hi01 | hi | Soybean | 56 | 51 | 40 | 28 | 17 |
| staging_hi / dev | hi03 | hi | Soybean | 29 | 29 | 19 | 14 | 5 |
| staging_hi / dev | hi06 | hi | Chickpea | 15 | 15 | 15 | 15 | 24 |
| staging_hi / dev | mr02 | mr | Soybean | 56 | 29 | 12 | 4 | 4 |
| staging_hi / dev | mr07 | mr | Chickpea | 3 | 2 | 3 | 4 | 29 |

Notes on these tables:

- **t37** (foxtail millet varieties) is a millet question that the Hindi book makes **worse** (rank 7 without the book, 36 with it).
- **t06** (English rice blast): at boost 0.2 the top passage is MPKV 2025 #32 ("leaf blast disease of paddy"). That is a correct answer missing from the labels (§20.5, point 6), so t06's ranks in every variant understate retrieval.

### 21.6 Limitations of these experiments

1. **Tuning and development data only.** No held-out evaluation has been run (§19.10). Each option's results may be optimistic.
2. **Small samples.** There are 4 Hindi development, 6 non-millet Hindi tuning and 8 millet tuning questions. One question moving can change a subset's MRR@10 by up to 0.25.
3. **Possible bias in the crop lexicon.** The assistant wrote it from the catalog crop list and common names, but had already seen the evaluation questions.
4. **Lenient labels that name only selected documents** (§19.10). They favour crop-tagged documents, which inflates the boost's tuning gains. The t06 gap is a known example.
5. **Only one variable changed at a time.** The keyword weight was changed for Hindi only, and crop handling was tested at weight 0.4 only. Combinations were not tested.
6. **Risks of the crop filter that these sets cannot show:**
   - passages about several crops that carry one tag;
   - questions that mention a crop in passing;
   - crop names missing from the lexicon;
   - untagged documents (MPKV, PDKV, DBSKKV, the Hindi book), which the filter cannot help.
7. **Corrected crop-detection issue:** the first run's Marathi false matches (वरी inside वरील, 9 questions tagged proso millet) were found before any metric was read. Fixes: वरी was removed, and every term must now start a word (Devanagari terms may still carry case endings such as भातावरील). That run was discarded.

### 21.7 Current decisions (owner, 2026-12-17)

| Item | Decision |
|---|---|
| Crop filtering | **Strongest candidate, but NOT approved for production.** It is only in the scratchpad experiment script, not in `search.py`. |
| Hindi keyword weight 0.2 | **Only an experimental compromise.** Not adopted; `KEYWORD_WEIGHT` stays 0.4 for every language. |
| Hindi IIMR millets book | **Remains excluded from production** (experimental registry and `staging/index_hi` only). |
| Crop boosting | **Not currently recommended**: it demotes untagged correct answers (hi06 1 → 34 at 0.2). |
| Held-out evaluation | **Not done.** `data/eval/heldout_queries.json` is empty and waits for an independent reviewer (`data/eval/heldout_instructions.md`). |
| Production | **Unchanged:** index of 274 chunks built 2026-12-16 (`chunks.jsonl` SHA-256 starts `a3128ab4e70ab5a8`); `app.py` not changed in Stages 2–3; `KEYWORD_WEIGHT = 0.4`. |

## 22. Status and next steps for the next session (2026-12-17)

> **Superseded on 2026-12-17 by §23–§24. Start at §24.** Kept for history.

Read §19 (chunker and staging), §20 (staging evaluation) and §21 (ranking experiments) first. Owner's deadline: **4 PM, 17 Dec 2026**, stated by the owner earlier in the project.

### 22.1 Where things stand

| Area | State |
|---|---|
| Production index | 274 chunks, 3 PDFs (MPKV 2026 en/mr, soybean IPM), built 2026-12-16. Not rebuilt since. |
| App (`app.py`) | Unchanged since the Streamlit integration (§10). It still reads the production index. |
| Configuration | `KEYWORD_WEIGHT = 0.4`, BM25 k1 1.2, b 0.75. No crop handling in `search.py`. |
| Chunker and registry | Stage 2 changes approved (§19). The registry holds entries for 13 approved documents, inert until their PDFs are placed in `data/raw/`. Soybean front matter is excluded (takes effect on the next production rebuild: 100 → 92 chunks). |
| Staging | `data/processed/staging/index` (2,031 chunks, 16 documents) and `index_hi` (2,247, + the Hindi book). Both built with real Param 2 embeddings; git-ignored. |
| Evaluation sets | Development 23 (`retrieval_queries.json`), tuning 49 (`tuning_queries.json`, not independent), held-out **empty**. |
| API use so far in Stage 3 | 176 requests, 431,547 prompt tokens, 0 failures (§20.2). The experiments in §21 used 0 requests. |
| Tests | 149 passing (`.\.kisansetu\Scripts\python.exe -m pytest tests -q`). |
| Git | Nothing committed since the initial commit (`9274be5`). Many changes and new files are uncommitted; `data/` is untracked. Candidate PDFs are kept out of git by `data/raw/` in `.gitignore` and by `data/corpus_staging/.gitignore` (`*.pdf`). Commit or push only with the owner's explicit approval. |

### 22.2 Pending owner decisions

1. **Production ingestion of the 13 approved English documents.** Staging shows large English coverage gains (tuning hybrid MRR@10 0.732), with some cross-crop confusion and weaker cross-language results for the old documents (§20.5).
2. **Crop filter:** whether to implement it in the product, first as a staging-evaluated change. If approved, it needs query crop detection (new code in the retrieval path) and tests. It is not approved yet.
3. **Hindi book:** stays out of production. Optional experiment: crop tags for its chapters, then retest the filter (records-only re-index of `staging_hi`, 0 API calls).
4. **Combination experiment** (for example crop filter + Hindi weight 0.2): only if approved, and evaluated separately.
5. **Held-out evaluation:** find an independent Hindi speaker (Marathi too, ideally), collect questions using `heldout_instructions.md`, add relevance rules before seeing results, then score the candidates once.
6. **Commit:** whether and what to commit. Never commit PDFs or `.env`.

### 22.3 Recommended next steps (each needs owner approval)

1. Decide items 1–2 above.
2. If ingestion is approved:
   - copy the 13 PDFs from `data/corpus_staging` to their registry paths in `data/raw/` (mapping in `data/metadata/staging_corpus.json`, key → value);
   - back up the production index;
   - run `build_index.py --dry-run`, then `build_index.py --reuse-from data\processed\staging\index data\processed\index`. Every chunk already has a staging embedding, so the expected number of new API calls is 0. The dry run shows the exact plan.
   - Then rerun the development evaluation, the tests and an app smoke test.
3. If the crop filter is approved: implement it behind a setting, add tests, evaluate it on staging (0 API calls), and confirm on held-out questions when available.
4. Other older open items (§14): README, demo script, `source_url` for the original documents, native-speaker review of the Hindi and Marathi queries, Marathi text fix (no OCR allowed without approval).

### 22.4 Rules that remain in force

Only BharatGen Param 2 embeddings in the product; no LLMs, other embedding models, rerankers, OCR or font conversion; no browser speech features; never expose or change `.env` or API keys; no UI redesign; no deployment; no commits or pushes without explicit approval; no production rebuild without approval; never mix experimental embeddings or results into production; never present tuning results as independent.

## 23. Crop filter: implementation and staging evaluation (2026-12-17) ✅ implemented and tested, ⚠️ tuning/development evidence only, **off in production**

Approved by the owner on 2026-12-17 with these conditions:

- implement the filter behind a setting, with existing behaviour unchanged when it is off;
- evaluate it thoroughly on staging;
- protect production: no index change, no settings change, no ingestion, no change to the Hindi book's status, no commit or push.

API use was explicitly not a constraint.

### 23.1 What was built

| File | Change |
|---|---|
| `src/retrieval/crops.py` (new) | `detect_crops(query)`: a fixed English/Hindi/Marathi word list (no model). It covers the 18 crop tags used by the registries, plus 8 major crops that no passage is tagged with yet (sugarcane, wheat, maize, onion, tomato, pigeonpea, green gram, black gram). Matching rules are in its docstring. |
| `src/retrieval/search.py` | `Retriever(..., crop_filter=settings.CROP_FILTER)`. With the filter on and a crop named, `rank()` leaves out passages tagged **only** with crops the question does not name. A question naming only an untagged crop (e.g. sugarcane) keeps only untagged passages. Untagged passages are always kept, and scores are not changed. `Ranking.crops` and `SearchResponse.crops` report the crops used. With the filter off, ranking is byte-for-byte as before. |
| `config/settings.py` | `CROP_FILTER = False` (new; production behaviour unchanged). `KEYWORD_WEIGHT` is still 0.4. |
| `scripts/evaluate_retrieval.py` | `--crop-filter / --no-crop-filter`. Per question it records `crops` and `relevant_excluded` (relevant passages the filter left out). |
| `scripts/crop_filter_experiments.py` (new) | Staging experiment harness: every variant × 3 staging indexes × 3 question sets. It reads cached vectors only and fails if an API client is created. |
| `data/eval/crop_stress_queries.json` (new) | 38 stress questions (17 en, 11 hi, 10 mr) in 6 groups (§23.3). **Tuning-class, not independent.** |
| `data/metadata/experimental_documents_croptags.json` (new) | The Hindi book with per-chapter crop tags (staging only). |
| `data/processed/staging/index_hi_crops` (new, git-ignored) | `staging/index_hi` with the Hindi book's crop tags. Same chunk IDs, texts and vectors (max difference 1.5e-8); only `crops` (169 of 216 book passages) and `section` changed. 0 API calls. |
| Tests | `tests/test_crops.py` (new), 6 crop-filter tests in `test_retrieval.py`, stress set added to the set-separation test in `test_staging.py`. **198 passed** (was 149). |

**Detection rules:**

- English terms match whole words only, with an optional plural.
- Devanagari terms must start a word and may carry case endings, but must not run on into a conjunct: "धान" does not match "धान्य".
- Listed look-alike words never match ("ऊसर", barren land, is not "ऊस").
- The longest overlapping term wins: "छोटी कंगनी" is browntop, not foxtail; "मूंगफली" is groundnut, not green gram.
- Ambiguous words are left out: bare "gram", "वारी", "वरई", "सोया", "मका", "नरमा", "corn". A missed crop means no filtering, which is the safe failure.

**Lexicon changes made from detection lists, before any metric was read:**

- (1) Marathi oblique stems "कापस" (कापसाच्या) and "भुईमुग" (भुईमुगाच्या) were added after s15 showed no detection.
- (2) "मका" (matches मकान) and "नरमा" (matches नरमाई) were dropped, and "ऊसर" was excluded, after reviewing short Devanagari prefixes.

On all 72 tuning and development questions, detection of tagged crops is identical to the §21 experiment lexicon.

### 23.2 Method

- **Indexes** (all staging):
  - `staging`: 16 documents, no Hindi documents.
  - `staging_hi`: + the Hindi book, untagged.
  - `staging_hi_crops`: + the Hindi book with chapter crop tags.
- **Question sets** (none independent):
  - tuning (49);
  - development (23; labels name only the 3 production documents);
  - crop stress (38, new).
- **Primary mode:** hybrid, as the app runs. Semantic-only is reported too.
- **Main variants:**
  - `base`: the current production configuration;
  - `filter_tagged_only`: the round-1 implementation, where only tagged crops trigger the filter (= §21 "filter");
  - **`filter` (final)**: tagged and untagged crop names both trigger it;
  - `penalty p`: other-crop passages lose p on the min-max scaled score instead of being removed;
  - Hindi keyword weight 0.3 to 0.0, alone and with the filter.
- **Reproduction checks:**
  - With the filter off, all 8 saved §20 runs are reproduced exactly (ranks and top-1 passages).
  - `filter_tagged_only` and the Hindi-weight runs reproduce §21 exactly.
  - The final product filter reproduces the experimental "named" variant on all 9 index × set combinations.
- **Relevance labels:** stress labels were written and checked for non-empty matches **before** any stress question was embedded or scored. No label in any set was changed after seeing results.
- **API use:**
  - 38 requests (the stress questions, once each), 748 prompt tokens, 0 failures or retries.
  - The `index_hi_crops` build and every experiment run made 0 requests.
- **Results files:**
  - `data/eval/results/2026-12-17_crop_filter_experiments.json` (180 runs, with per-question ranks, top-5 passages with crop tags, and exclusions);
  - `2026-12-17_production_dev_crop_filter.json`.

### 23.3 The crop stress set (written to probe the filter)

| Group | n | What it probes |
|---|---|---|
| single_crop | 4 | One tagged crop, answer in that crop's guide |
| multi_crop | 9 | Two crops (intercropping, pests shared by two crops) |
| untagged_answer | 10 | Crop is tagged elsewhere, but the answer is an untagged university recommendation |
| incidental | 3 | A crop word used in passing ("chana flour" in a sugarcane sett treatment; "rice fallow" for sorghum) |
| generic_technique | 5 | A crop is named, but the technique (sticky traps, bird perches, Trichogramma cards) is described mainly in **other** crops' guides: the false-exclusion risk |
| sugarcane | 7 | No passage is tagged sugarcane; the demo crop |

The labels are lenient and name selected documents only. For the generic group, any passage describing the technique counts as relevant, whichever crop guide it is in; this is a judgement call. The Hindi and Marathi wording was written by a non-native speaker.

### 23.4 Results: production configuration vs final crop filter (hybrid, MRR@10 with Hit@1 / Hit@3 / Hit@5)

**Pooled over all 110 questions** (tuning + development + stress):

| Index | Variant | all (110) | en (56) | hi (29) | mr (25) |
|---|---|---|---|---|---|
| `staging` | base | 0.609 (0.51/0.69/0.73) | 0.828 (0.73/0.93/0.95) | 0.430 (0.34/0.45/0.55) | 0.327 (0.20/0.44/0.44) |
| `staging` | filter, tagged crops only | 0.634 (0.53/0.70/0.76) | 0.832 (0.73/0.91/0.96) | 0.491 (0.41/0.52/0.62) | 0.357 (0.20/0.44/0.48) |
| `staging` | **filter (final)** | **0.647** (0.54/0.72/0.77) | 0.845 (0.75/0.93/0.96) | 0.496 (0.41/0.52/0.62) | 0.378 (0.20/0.48/0.52) |
| `staging` | penalty 0.2 | 0.663 (0.55/0.73/0.79) | 0.876 (0.79/0.95/1.00) | 0.496 (0.41/0.52/0.62) | 0.378 (0.20/0.48/0.52) |
| `staging_hi` | base | 0.547 (0.46/0.62/0.65) | 0.828 | 0.209 (0.17/0.21/0.28) | 0.311 |
| `staging_hi` | filter (final) | 0.558 (0.47/0.62/0.66) | 0.845 | 0.209 (0.17/0.21/0.28) | 0.319 |
| `staging_hi_crops` | base | 0.547 (0.46/0.62/0.65) | 0.828 | 0.209 (0.17/0.21/0.28) | 0.311 |
| `staging_hi_crops` | **filter (final)** | **0.698** (0.58/0.78/0.83) | 0.845 (0.75/0.93/0.96) | **0.694** (0.59/0.76/0.83) | 0.372 (0.20/0.48/0.52) |
| `staging_hi_crops` | penalty 0.2 | 0.622 (0.51/0.69/0.75) | 0.876 | 0.348 (0.24/0.38/0.48) | 0.372 |

**Per set and language, `staging` (the 16 English-corpus documents planned for production):**

| Set | Variant | all | en | hi | mr |
|---|---|---|---|---|---|
| tuning (49: 26/14/9) | base | 0.480 (0.37/0.57/0.61) | 0.732 (0.58/0.89/0.92) | 0.179 (0.14/0.14/0.21) | 0.218 (0.11/0.33/0.33) |
| | filter | 0.521 (0.39/0.61/0.69) | 0.782 (0.61/0.92/1.00) | 0.216 (0.14/0.21/0.36) | 0.241 (0.11/0.33/0.33) |
| dev (23: 13/4/6) | base | 0.736 (0.65/0.83/0.87) | 0.833 (0.77/0.92/0.92) | 0.438 (0.25/0.50/0.75) | 0.722 (0.67/0.83/0.83) |
| | filter | **0.866** (0.78/0.91/0.96) | 0.962 (0.92/1.00/1.00) | 0.688 (0.50/0.75/1.00) | 0.778 (0.67/0.83/0.83) |
| stress (38: 17/11/10) | base | 0.699 (0.60/0.76/0.79) | 0.971 (0.94/1.00/1.00) | 0.745 (0.64/0.82/0.91) | 0.188 (0.00/0.30/0.30) |
| | filter | 0.678 (0.58/0.74/0.76) | 0.853 (0.82/0.88/0.88) | 0.784 (0.73/0.82/0.82) | 0.263 (0.00/0.40/0.50) |

**Same, `staging_hi_crops` (with the crop-tagged Hindi book):**

| Set | Variant | all | en | hi | mr |
|---|---|---|---|---|---|
| tuning | base | 0.522 (0.41/0.61/0.67) | 0.732 | 0.348 (0.29/0.36/0.43) | 0.188 |
| | filter | 0.634 (0.51/0.73/0.80) | 0.782 | 0.625 (0.57/0.64/0.71) | 0.222 |
| dev | base | 0.659 (0.61/0.74/0.74) | 0.833 | **0.000** (0.00/0.00/0.00) | 0.722 |
| | filter | 0.866 (0.78/0.91/0.96) | 0.962 | 0.688 (0.50/0.75/1.00) | 0.778 |
| stress | base | 0.512 (0.45/0.55/0.58) | 0.971 | 0.109 (0.09/0.09/0.18) | 0.175 |
| | filter | 0.678 (0.55/0.76/0.79) | 0.853 | 0.784 (0.64/0.91/0.91) | 0.263 |

**Stress set by group, `staging`** (MRR@10, Hit@5 in brackets):

| Variant | single (4) | multi (9) | untagged answer (10) | incidental (3) | generic technique (5) | sugarcane (7) |
|---|---|---|---|---|---|---|
| base | 0.456 (0.75) | 0.736 (0.78) | 0.713 (0.80) | 0.667 (0.67) | **0.700** (0.80) | 0.786 (0.86) |
| filter, tagged only | 0.781 (0.75) | 0.736 (0.78) | 0.738 (0.90) | 0.667 (0.67) | 0.125 (0.20) | 0.786 (0.86) |
| **filter (final)** | 0.781 (0.75) | 0.736 (0.78) | 0.738 (0.90) | 0.667 (0.67) | **0.125** (0.20) | **0.857** (1.00) |
| penalty 0.2 | 0.781 (0.75) | 0.736 (0.78) | 0.738 (0.90) | 0.667 (0.67) | 0.465 (0.60) | 0.857 (1.00) |

**Production index (274 passages, read only), development set:**

- With the filter, hybrid stays at **0.902**, with no rank changes.
- Semantic-only goes from 0.797 to 0.808.
- Turning the setting on today would be harmless on these questions.

### 23.5 Per-question changes (hybrid, rank of the first relevant passage, base → final filter; "–" = not in the ranking)

Only questions whose rank changed on at least one index are listed. "Excl." = relevant passages left out by the filter.

| Set | Q | Lang | Group / topic | Crops used | `staging` | `staging_hi` | `staging_hi_crops` | Excl. |
|---|---|---|---|---|---|---|---|---|
| tuning | t06 | en | rice blast | Rice | 17 → 4 | 17 → 4 | 17 → 4 | |
| tuning | t13 | en | cotton weeds | Cotton | 3 → 2 | 3 → 2 | 3 → 2 | |
| tuning | t18 | en | kodo fertilizer | Kodo millet | 9 → 4 | 9 → 4 | 9 → 4 | |
| tuning | t23 | en | onion thrips | Onion | 4 → 1 | 4 → 1 | 4 → 1 | |
| tuning | t27 | hi | brinjal borer | Brinjal | 6 → 4 | 38 → 36 | 38 → 4 | |
| tuning | t28 | hi | chickpea pod borer | Chickpea | 63 → 24 | 120 → 81 | 120 → 25 | |
| tuning | t29 | hi | groundnut leaf spot | Groundnut | 45 → 32 | 98 → 85 | 98 → 33 | |
| tuning | t30 | hi | rice blast | Rice | 65 → 21 | 137 → 93 | 137 → 21 | |
| tuning | t31 | hi | pink bollworm | Cotton | 1 → 1 | 40 → 40 | 40 → 1 | |
| tuning | t32 | hi | cotton whitefly | Cotton | 1 → 1 | 32 → 32 | 32 → 1 | |
| tuning | t33 | hi | pearl millet sowing | Pearl millet | 148 → 112 | 5 → 5 | 5 → 1 | |
| tuning | t34 | hi | sorghum shoot fly | Sorghum | 55 → 9 | 2 → 2 | 2 → 2 | |
| tuning | t35 | hi | ragi blast | Finger millet | 28 → 18 | 1 → 1 | 1 → 1 | |
| tuning | t36 | hi | kodo fertilizer | Kodo millet | 200 → 171 | 6 → 6 | 6 → 1 | |
| tuning | t37 | hi | foxtail varieties | Foxtail millet | 7 → 3 | 36 → 32 | 36 → 17 | |
| tuning | t38 | hi | barnyard weeds | Barnyard millet | 61 → 8 | 1 → 1 | 1 → 1 | |
| tuning | t41 | mr | brinjal borer | Brinjal | 18 → 11 | 28 → 21 | 28 → 11 | |
| tuning | t42 | mr | chickpea wilt | Chickpea | 25 → 13 | 40 → 28 | 40 → 13 | |
| tuning | t43 | mr | rice blast | Rice | 140 → 52 | 183 → 95 | 183 → 52 | |
| tuning | t44 | mr | pink bollworm | Cotton | 3 → 3 | 4 → 4 | 4 → 3 | |
| tuning | t45 | mr | ragi blast | Finger millet | 117 → 43 | 51 → 37 | 51 → 23 | |
| tuning | t47 | mr | rice stem borer | Rice | 23 → 6 | 45 → 28 | 45 → 6 | |
| tuning | t49 | mr | sugarcane drip | Sugarcane | 8 → 6 | 9 → 7 | 9 → 6 | |
| dev | en05 | en | soybean yellow mosaic | Soybean | 3 → 2 | 3 → 2 | 3 → 2 | |
| dev | en06 | en | soybean stem fly | Soybean | 3 → 1 | 3 → 1 | 3 → 1 | |
| dev | en07 | en | soybean pheromone traps | Soybean | 6 → 1 | 6 → 1 | 6 → 1 | |
| dev | hi01 | hi | soybean stem fly | Soybean | 6 → 1 | 56 → 51 | 56 → 1 | |
| dev | hi03 | hi | soybean rust | Soybean | 4 → 4 | 29 → 29 | 29 → 4 | |
| dev | hi05 | hi | sugarcane weeds | Sugarcane | 3 → 2 | 49 → 48 | 49 → 2 | |
| dev | hi06 | hi | chickpea drone spraying | Chickpea | 1 → 1 | 15 → 15 | 15 → 1 | |
| dev | mr02 | mr | soybean stem fly | Soybean | 33 → 6 | 56 → 29 | 56 → 6 | |
| dev | mr07 | mr | chickpea pod borer | Chickpea | 3 → 2 | 3 → 2 | 3 → 2 | |
| stress | s04 | hi | untagged answer | Cotton | 1 → 1 | 20 → 20 | 20 → 1 | |
| stress | s06 | hi | untagged answer | Soybean | 2 → 2 | 14 → 14 | 14 → 2 | |
| stress | s07 | mr | untagged answer | Rice | 11 → 4 | 26 → 19 | 26 → 4 | |
| stress | s09 | hi | untagged answer | Chickpea | 1 → 1 | 54 → 54 | 54 → 2 | |
| stress | s12 | mr | multi crop | Pigeonpea, Soybean | 8 → 8 | 11 → 11 | 11 → 8 | |
| stress | s14 | hi | multi crop | Cotton, Green gram, Soybean | 1 → 1 | 19 → 19 | 19 → 1 | |
| stress | s17 | hi | multi crop | Brinjal, Cotton | 1 → 1 | 27 → 27 | 27 → 1 | |
| stress | s20 | en | generic technique (sticky traps, soybean) | Soybean | 1 → 2 | 1 → 2 | 1 → 2 | 11 |
| stress | s21 | hi | generic technique (sticky traps, soybean) | Soybean | 1 → 8 | 12 → 38 | 12 → 8 | 11 |
| stress | s22 | en | generic technique (bird perches, groundnut) | Groundnut | **1 → –** | 1 → – | 1 → – | 9 |
| stress | s23 | mr | generic technique (bird perches, groundnut) | Groundnut | **14 → –** | 14 → – | 14 → – | 9 |
| stress | s24 | en | generic technique (Trichogramma, soybean) | Soybean | 2 → 14 | 2 → 14 | 2 → 14 | 31 |
| stress | s27 | hi | incidental (rice fallow sorghum) | Rice, Sorghum | 36 → 13 | 1 → 1 | 1 → 1 | |
| stress | s29 | hi | sugarcane white grub | Sugarcane | 1 → 1 | 32 → 32 | 32 → 1 | |
| stress | s30 | mr | sugarcane white grub | Sugarcane | 16 → 2 | 27 → 13 | 27 → 2 | |
| stress | s33 | hi | sugarcane pokkah boeng | Sugarcane | 1 → 1 | 37 → 37 | 37 → 1 | |
| stress | s36 | hi | rice stem borer | Rice | 2 → 1 | 39 → 38 | 39 → 1 | |
| stress | s38 | hi | pearl millet downy mildew | Pearl millet | 5 → 1 | 5 → 5 | 5 → 2 | |

**Reading the table:**

- Outside the generic-technique group, the final filter **never moved a relevant passage down and never excluded one**, on any index or set (110 questions × 3 indexes).
- The 5 generic-technique questions are the only regressions.

### 23.6 False exclusions, irrelevant results, and where the filter cannot operate

**False exclusions:**

- Only the 5 generic-technique stress questions are affected, with 71 relevant passages excluded in total:
  - the groundnut guide never mentions bird perches;
  - the soybean guide never mentions yellow sticky traps or Trichogramma.
- The filter therefore hides advice that exists only in other crops' guides. For s22 and s23 the answer disappears completely.
- There are 0 exclusions in the tuning and development sets.

**Irrelevant results** ("other-crop passages": tagged only with crops the question does not name), counted in the top 5 over all questions that name a tagged crop:

| Index | base | final filter |
|---|---|---|
| `staging` | 112 | **0** |
| `staging_hi` | 56 | 0 |
| `staging_hi_crops` | 179 | 0 |

**Where the filter cannot operate:**

1. **No crop named:** 8 tuning and 8 development questions, where ranking is unchanged.
2. **Answer passages untagged:** MPKV, PDKV and DBSKKV recommendations (530 English + 89 Marathi passages in staging) and 47 Hindi book passages (front page, processing chapters) carry no crop.
   - For questions whose relevant passages are all untagged (11 tuning, 15 development, 23 stress), the filter can only remove competitors; it never helped by keeping the answer.
   - It never hurt these questions either.
3. **Crop named but untagged anywhere** (sugarcane, wheat, onion, pigeonpea, green gram): the filter keeps only untagged passages. This helped every such question (t23, t49, hi05, s29, s30, s33) and hurt none.
4. **Lexicon misses:** spelling variants, transliterations and regional names not in the list mean no filtering, so ranking is unchanged.
5. **Generic techniques:** see "False exclusions" above.

### 23.7 Improvements explored (step 3)

1. **Untagged crop names** ("named"): adopted in the product.
   - Before: only tagged crops triggered the filter, so sugarcane questions were unaffected and the Hindi book still won them in `staging_hi_crops` (hi05 49, s29 32, s33 37).
   - After: never worse than the round-1 filter on any question. Sugarcane group 0.786 → 0.857 (`staging`) and 0.500 → 0.857 (`staging_hi_crops`).
2. **Crop penalty** instead of removal (p = 0.1, 0.2, 0.3): **not adopted.**
   - On `staging` it recovers part of the generic group (0.125 → 0.465–0.550) and keeps 12 other-crop passages in the top 5.
   - With the Hindi book it fails: Hindi pooled 0.694 → 0.279–0.451. The book's same-language keyword scores are far larger than any small penalty.
   - The penalty depends on the score scale, and its only measured gains are on the 5 questions written to expose this weakness.
3. **Crop tags for the Hindi book's 15 chapters** (`staging_hi_crops`): the biggest single gain measured.
   - Hindi pooled MRR@10: 0.209 (book, no filter) → **0.694**, against 0.430 with no book at all.
   - With the filter, the book costs nothing on development or stress questions: identical to `staging`, hi 0.688 and 0.784.
   - It adds large millet gains: tuning hi 0.216 → 0.625; t33 112 → 1, t36 171 → 1, t35 18 → 1.
   - Remaining losses against no book: t37 3 → 17, t28 24 → 25, t29 32 → 33, s09 1 → 2, s38 1 → 2.
4. **Hindi keyword weight combined with the filter** (`staging_hi_crops`, Hindi questions pooled):
   - 0.4: 0.694; 0.3: 0.711; 0.2: 0.682; 0.1: 0.630; 0.0: 0.593.
   - No consistent gain, so `KEYWORD_WEIGHT` stays 0.4 (0.3 vs 0.4 is within one question).
   - On `staging` (no Hindi documents) the weight has no effect.

### 23.8 Limitations

1. **No independent evaluation.** All three sets were written by the development assistant, and the stress set was written specifically to probe the filter. The held-out set is still empty.
2. **Small groups:** for example 5 generic, 7 sugarcane, 4 Hindi development questions. One question moves a group's MRR@10 by up to 0.25.
3. **Lenient labels** that name selected documents. For the generic group, "relevant" covers any crop guide describing the technique (a judgement call).
4. **The lexicon was written by the assistant**, who had seen the questions. Hindi and Marathi terms need native-speaker review. Two additions were made after seeing detection lists (not metrics).
5. **Hindi questions that name no crop** are barely represented: only t39 and t40, both millet processing, both helped by the book. How the crop-tagged book affects general Hindi questions (e.g. pesticide safety, soil testing) is **unmeasured**.
6. **Marathi hybrid on the stress set is weak** (0.263, against 0.523 semantic + filter): Marathi keyword matching favours the garbled MPKV 2026 Marathi passages over English answers. This is independent of the filter and was not changed.
7. **Display (not evaluated):** the app does not yet tell the farmer that passages about other crops were left out. `SearchResponse.crops` makes a one-line notice possible (a UI change, not made).

### 23.9 State after this stage

- **Production:** unchanged.
  - `chunks.jsonl` SHA-256 starts `a3128ab4e70ab5a8`; built 2026-12-16T16:47:33Z.
  - `KEYWORD_WEIGHT = 0.4`; `CROP_FILTER = False`.
  - `app.py` not modified.
  - The Hindi book is not in production.
  - The 13 approved documents are not in `data/raw`.
- **Staging:** `index` and `index_hi` unchanged; `index_hi_crops` added.
- **Git:** no commits or pushes.

## 24. Status, recommendation and next steps (2026-12-17)

> **Superseded on 2026-12-17 by §25** (the owner approved §24.1.1 with the CICR guide held, kept the Hindi book out, rejected §24.1.4). Kept for history.

### 24.1 Recommendation (awaiting owner approval; nothing below has been done)

1. **Approve production ingestion of the 13 English documents with the crop filter on** (`CROP_FILTER = True`).
   - Evidence (tuning/development only):
     - on the planned 16-document corpus, development MRR@10 0.736 → **0.866**;
     - English tuning 0.732 → 0.782;
     - all 110 questions pooled 0.609 → 0.647;
     - other-crop passages in the top 5: 112 → 0;
     - the filter is harmless on today's production index (0.902 unchanged).
   - Known cost: general-technique advice that exists only in another crop's guide is hidden (5 of 5 probes; e.g. bird perches for groundnut).
   - Development is still below today's 3-document production (0.902), because a larger corpus distracts and the development labels only name the 3 original documents.
2. **Hindi book: the owner's decision; the evidence has changed.**
   - With chapter crop tags and the filter, Hindi pooled MRR@10 is 0.694, against 0.496 without the book, at no measured cost on development or stress questions.
   - Against it:
     - about 20% of its words are extracted wrongly (shown to farmers with a warning, like the Marathi MPKV text);
     - general Hindi questions naming no crop are unmeasured (§23.8.5);
     - its copyright statement has not been checked (§24.3);
     - all evidence is tuning-class.
   - **My recommendation:** keep it out of the hackathon production unless the owner accepts these risks explicitly. If accepted, ingest it only with the chapter tags (`experimental_documents_croptags.json` moved into the production registry) and the filter on.
3. **Do not adopt** the crop penalty or a lower Hindi keyword weight.
4. **Optional, needs approval (a UI change):** show "Showing passages about Cotton and general sources" when `SearchResponse.crops` is not empty, so hidden other-crop passages are not a silent surprise.

### 24.2 If ingestion is approved: steps

1. Back up `data/processed/index`, `documents.json` and the eval files.
2. Copy the 13 PDFs from `data/corpus_staging` to their registry paths (`data/metadata/staging_corpus.json`).
3. `build_index.py --dry-run`, then `build_index.py --reuse-from data\processed\staging\index data\processed\index`. **0 new API calls expected**, as every passage has a staging embedding.
4. Set `CROP_FILTER = True` in `config/settings.py`.
5. Rerun:
   - the development evaluation (expected to match `staging` + filter: 0.866, since the same 16 documents give the same passages);
   - `pytest`;
   - an app smoke test, including the three demo questions (sugarcane: the filter keeps only untagged passages there).
6. Update the catalog-dependent UI checks (the library will list 16 documents and about 18 crops).

### 24.3 Outstanding licensing checks (before any public demo, hosted app or public repository)

PDFs are never committed (`data/raw/`, `data/corpus_staging/*.pdf` are git-ignored). Showing verbatim passages in a public app is still distribution of excerpts. Open items:

| Source | Documents | Status | Check needed |
|---|---|---|---|
| ICAR-CICR | Cotton guide, North Zone | Says "not to be reproduced … without permission of ICAR-CICR" | Ask for permission, or confirm that short attributed excerpts are acceptable (check ICAR's open-access policy; not verified) |
| DPPQ&S / NIPHM / NCIPM | Soybean (production), cotton, rice, chickpea, groundnut, brinjal IPM packages | "© 2014 DPPQ&S" or no statement; no circulation restriction found | Check the reuse terms on the ppqs.gov.in / niphm.gov.in websites |
| NIPHM | Sugarcane, onion, redgram, wheat; tomato (withdrawn) | "For internal circulation only / Not for sale" | Stay excluded unless reuse is cleared |
| MPKV Rahuri | Recommendations 2023–2026 (en, and mr 2026 in production) | No statement found in the text | Check the MPKV website policy |
| PDKV Akola, DBSKKV Dapoli | Recommendations 2023/2025, 2018 | No statement found | Check the websites |
| ICAR-IIMR | GAP manual (en); Hindi millets book | GAP: no statement found. **Hindi book: never scanned for a statement** (its text extraction is faulty) | Read its citation page (PDF p. 3) by eye; check the IIMR policy |
| All | — | Website reuse policies were not checked for any publisher (§16.4, §17) | One pass over all six publishers before any public release |

### 24.4 Other pending items

- **Held-out evaluation:** still empty (`heldout_instructions.md`). Needs an independent Hindi speaker (Marathi ideally) before any figure is presented as validated.
- **Native-speaker review:** the Hindi and Marathi questions and the crop lexicon's Hindi and Marathi terms.
- **Commit decision:** nothing is committed since `9274be5`. Code, registries and eval sets live only in the working tree, and `scripts/crop_filter_experiments.py` and `src/retrieval/crops.py` are untracked.
- **Older items (§14):** README, demo script, `source_url` for the original documents, Marathi text fix (no OCR without an organiser ruling).

## 25. Production integration: 15-document corpus with the crop filter (2026-12-17) ✅ built, tested and evaluated, ⚠️ development/tuning evidence only (superseded as the starting point by §26)

### 25.1 Owner decisions (2026-12-17)

1. Enable `CROP_FILTER` in production.
2. Promote the 13 approved English documents **except the ICAR-CICR cotton guide** ("not to be reproduced … without permission of ICAR-CICR"). It stays in `data/corpus_staging` until permission is established.
3. The Hindi IIMR millets book stays out of production (extraction errors, unresolved copyright).
4. `KEYWORD_WEIGHT` stays 0.4 for every language.
5. No score penalty, no crop boost, no crop-filter notice in the app. The Streamlit UI is unchanged.
6. No deployment, commit or push.

### 25.2 What was done (all observed)

1. **Checked the files against the handoff** before any change: production was 274 chunks, 3 PDFs, `chunks.jsonl` SHA-256 `a3128ab4e70ab5a8…`, `CROP_FILTER = False`, `KEYWORD_WEIGHT = 0.4`. The CICR guide was one of the 13 approved documents. The Hindi book was listed only in the experimental registries. No contradictions.
2. **Backup:** `data/processed/backups/2026-12-17_pre_production_expansion/`. It holds the 274-chunk index, every `data/metadata/*.json`, all of `data/eval/` (including results), `config/settings.py` and the query cache, with `SHA256SUMS` (26 files). The index files were byte-compared with the originals.
3. **PDFs:** the 12 promoted PDFs were copied from `data/corpus_staging` to their registry paths under `data/raw` (mapping in `staging_corpus.json`). For each, four SHA-256 values match: the `corpus_staging` original, the `staging/raw` copy, the new `data/raw` copy and the hash recorded in `staging/index`. None is on the exclusion list. Not copied: the CICR guide and the Hindi book. The CICR registry entry stays in `documents.json`. It has no effect while its PDF is absent, because the loader reads only the PDFs present in `data/raw`.
4. **Dry run, then build:** `build_index.py --reuse-from data\processed\staging\index data\processed\index`. Plan: 1,790 chunks, 1,790 reusable, **0 to embed**. Build: 1,790 chunks, dimension 2048, **0 API requests**, 0 errors, 1.2 s. Embeddings are reused by exact chunk-text hash with the same model, so re-embedding would produce the same vectors.
5. **Comparison with staging:** the new index equals `staging/index` minus the 241 CICR passages. It has the same chunk IDs in the same order and no record field differs. Vectors differ by at most 1.5e-8 (re-normalisation rounding). New `chunks.jsonl` SHA-256: `4d6cc2c23ce8c822…`; `built_at` 2026-12-16T21:46:44Z (17 Dec, 03:16 IST).
6. **`config/settings.py`:** `CROP_FILTER = True`. Nothing else changed.

### 25.3 Production corpus (15 documents, 1,790 passages)

| Document | Lang | Pages | Empty | Passages | Strategy |
|---|---|---|---|---|---|
| MPKV Recommendations 2023 / 2024 / 2025 / 2026 (en) | en | 13 / 14 / 8 / 12 | 0 | 77 / 99 / 62 / 85 | numbered_recommendations |
| MPKV Recommendations 2026 (mr) | mr | 19 | 0 | 89 | numbered_recommendations |
| PDKV Recommendations 2023 / 2025 | en | 8 / 15 | 0 | 69 / 83 | numbered_recommendations |
| DBSKKV Recommendations 2018 | en | 8 | 0 | 55 | numbered_recommendations |
| IPM packages: soybean / cotton / rice / chickpea / groundnut / brinjal | en | 56 / 94 / 53 / 56 / 64 / 88 | 11 / 6 / 6 / 9 / 11 / 6 | 92 / 206 / 98 / 96 / 109 / 135 | default |
| ICAR-IIMR millets GAP manual | en | 147 | 12 | 435 | chapters |
| **Total** | | **655** | **61** | **1,790** | |

- Languages: en 1,701, mr 89, **hi 0** (the app still says there are no Hindi documents).
- Topics: pest_disease 955, crop_cultivation 235, fertilizer_nutrient 100, irrigation 53, **weather_advisory 0**, no topic 447.
- 18 crops are tagged: 12 millets (IIMR chapters), plus Brinjal, Chickpea, Cotton, Groundnut, Rice and Soybean. The 8 university recommendation documents are untagged.
- `source_url` is filled in for 12 documents. It is still `null` for MPKV 2026 en/mr and soybean (§14). Brinjal has no publication year, so its cards omit "Published", as designed.

### 25.4 Tests: **199 passed** (was 198)

The first run after the change gave 195 passed and 3 failed. All 3 failures came from the approved state change, so each test was updated to the new expected state. No other check was removed:

- `test_retrieval.py`: `test_crop_filter_is_off_by_default…` became `test_crop_filter_follows_settings_and_off_changes_nothing`. It asserts `CROP_FILTER is True`, that the Retriever default follows it, and, with `crop_filter=False`, the same unchanged ranking as before.
- `test_staging.py`: "approved candidates are not in production yet" became "the 12 promoted candidates are in `data/raw`; the CICR guide and the Hindi book are not". It is skipped if `data/raw` is absent.
- `test_app.py` (Marathi warning test): the question "ऊस तण" names sugarcane, so the fixture's Tomato-tagged passage is now left out. The card count goes from 4 to 3, and the test asserts that the tomato passage is absent. The warning assertions are unchanged.
- **New** `test_index_integration.py::test_production_corpus_is_the_approved_one`: the index holds exactly the 15 approved `doc_id`s, with no CICR, no experimental document and no Hindi passage.

### 25.5 Evaluation (0 API calls; all question vectors cached). Not independent (§19.10)

Files: `data/eval/results/2026-12-17_production15_{dev_crop_filter,dev_no_filter,tuning_crop_filter,stress_crop_filter}.json`.

**Development set (23), hybrid** (MRR@10, Hit@1 / Hit@3 / Hit@5):

| Index | all | en (13) | hi (4) | mr (6) |
|---|---|---|---|---|
| Previous production (274, no filter) | 0.902 (0.83 / 0.96 / 1.00) | 0.962 | 0.875 | 0.792 |
| New production, filter off | 0.736 (0.65 / 0.83 / 0.87) | 0.833 | 0.438 | 0.722 |
| **New production, filter on (shipped)** | **0.866** (0.78 / 0.91 / 0.96) | 0.962 | 0.688 | 0.778 |
| §23 `staging` + filter (16 documents) | 0.866 | 0.962 | 0.688 | 0.778 |

- The shipped result is identical, question by question, to §23 staging + filter: the development labels never name the CICR guide.
- Against the previous production index, the changed questions are: hi01 2 → **1**, hi03 1 → 4, hi05 1 → 2, mr02 4 → 6. The development labels name only the 3 original documents, so the new documents can only distract on this set (§20.4).

**Tuning (49) and stress (38) sets, hybrid, filter on:**

| Set | New production (15) | §23 `staging` + filter (16) |
|---|---|---|
| tuning, all | 0.448 | 0.521 |
| tuning without t11–t14 (45) | 0.487 (en 0.792, hi 0.168, mr 0.241) | 0.512 (en 0.811, hi 0.216, mr 0.241) |
| stress (38) | 0.666 | 0.678 |

- **t11–t14** (English cotton questions) have **no relevant passage left**: their labels name only the CICR guide. This is lost coverage from holding the guide, not a ranking change.
- The other changes all come from the missing CICR passages: t31 (Hindi pink bollworm) 1 → 3, t18 4 → 3, t23 1 → 2, s16 1 → 2, s24 14 → 12, s37 8 → 6. No relevant passage was excluded by the filter outside the known generic-technique questions (§23.6; s24 still loses 28).

### 25.6 Application smoke tests (real index, real Param 2 API; `AppTest` drives `app.py`)

19 searches, run through the app's own `handle_search`: en/hi/mr × sugarcane, soybean, cotton, rice and millet, plus missing-source cases. Across all of them, observed:

- **No exceptions.** 5 cards per search, and each card is the passage the backend returned, in the same order (checked by PDF page).
- Every card shows its PDF page (checked on every card) and its source box (title, institution, file name; every index record has a title and an institution, per the integration test). "Published" appears whenever a year is known (all documents except brinjal).
- The Marathi extraction warning appeared on exactly the Marathi cards. "Found across languages" appeared on exactly the cards in another language.
- The "No Hindi documents" notice appeared on every Hindi search.
- "Open the original source" links appear only for documents with a `source_url`.
- **Crop filter:** in every search that named a crop, the crop was detected (Sugarcane, Soybean, Cotton, Rice, Finger millet, Pearl millet, Sorghum, Tomato). **0** passages tagged only with another crop reached the top 5.
- **Missing sources:**
  - Weather topic → "No sources for this topic yet", no search.
  - Empty question → "Please type your question".
  - Tomato question (no tomato guide since its withdrawal) → only untagged university passages, including MPKV 2023 #23 (tomato grafting) and PDKV 2025 #34 (sap-sucking pests on chilli, brinjal and tomato). There is still no "not covered" notice (known gap, §18.1).
  - A question naming no crop ("pesticide storage") → unfiltered, with generic safety passages from several IPM guides.
- **Library section:** "15 documents, 1790 passages"; English 14 documents, Marathi 1, Hindi "no documents yet"; 18 crop-specific guides; "8 other documents cover many crops". No CICR, no Hindi book.

**Demo questions** (§15), rank of MPKV 2026 recommendation #1 (sugarcane weed control) with All topics:

| Question | Previous production (274) | New, filter off | **New, filter on (shipped)** | New, filter on, topic "Crop Cultivation" |
|---|---|---|---|---|
| English "How can farmers control weeds in sugarcane?" | 1 | 5 | **5** | 2 |
| Hindi "गन्ने की फसल में खरपतवार…" | 5 | 28 | **5** | **1** |
| Marathi "ऊस पिकातील तणांचे नियंत्रण…" | 1 | 2 | **2** | 2 |

- English: ranks 1–4 are other sugarcane recommendations from MPKV 2023–2025: white grub control (#38 2023, #44 2024, #31 2025) and the Phule supercane nursery (2023 #2). They are on-crop but not about weeds.
- The filter does not cause the English drop (rank 5 either way). In Hindi, the filter is what keeps the answer at 5 instead of 28.
- No ranking change was made (owner decision: no boosts or penalties). For the live demo, choosing the "Crop Cultivation" topic raises the answer to 2 (en) and 1 (hi). Alternatively, demonstrate the Marathi question.

Other observations (no change made, relevance not labelled):

- English soybean, cotton, rice and finger-millet questions return passages from the matching crop guides.
- Hindi and Marathi questions often rank garbled MPKV 2026 Marathi passages or loosely related university recommendations first (for example, Marathi rice blast and sorghum shoot fly; Hindi pearl-millet sowing). This matches the known Hindi/Marathi weakness (§20.5, §23.8.6).

### 25.7 Project-structure cleanup ✅ done (owner-approved, 2026-12-17)

Every removed file was 0 bytes. None was imported or referenced by code, tests, scripts or configuration (checked with a search before and after removal). `ui/pages/` was not Streamlit page routing, which only uses a `pages/` folder next to `app.py`.

| Removed | Type |
|---|---|
| `ui/__init__.py` | empty file (git-tracked) |
| `ui/components/`, `ui/pages/`, then `ui/` | empty folders |
| `src/utils/helpers.py`, `src/utils/__init__.py`, then `src/utils/` | empty files (git-tracked), folder |
| `src/citations/source_formatter.py`, `src/citations/__init__.py`, then `src/citations/` | empty files (git-tracked), folder. Removed under the owner's condition "only if completely empty and unreferenced"; citation formatting lives in `app.py` |
| `data/raw/imd/` | empty folder (weather bulletins were rejected, §16.3) |

- **Kept:** the empty package markers `config/__init__.py`, `src/__init__.py`, `src/{embeddings,ingestion,retrieval}/__init__.py`; `README.md` (empty, still to be written).
- **Not changed:** the module docstring of `config/settings.py` still mentions "citations" as a future consumer of settings. It is a comment, not a dependency, and the file was left alone.
- **Verified after removal (observed):**
  - every `src` module imports, and all scripts compile;
  - `pytest tests` → **199 passed**;
  - `CROP_FILTER True`, `KEYWORD_WEIGHT 0.4`, production `chunks.jsonl` SHA-256 unchanged (`4d6cc2c2…`);
  - `streamlit run app.py` (headless, port 8599): `/_stcore/health` → `ok`, `/` → HTTP 200, no warnings in the log; the server was stopped afterwards;
  - the 19-search live smoke test (§25.6) was rerun on the real API: 0 exceptions, and the top 5 of all 19 searches are identical to the run before the cleanup.
- Git shows the 5 removed tracked files as deletions. Nothing was committed.

### 25.8 Known limitations (current production)

1. **No independent evaluation.** All figures come from development, tuning or stress sets written by the assistant. The held-out set is still empty.
2. **Demo question in English:** the right answer is rank 5 with All topics (§25.6).
3. **The crop filter hides general techniques** that exist only in other crops' guides (bird perches for groundnut, sticky traps and Trichogramma for soybean; §23.6). The app does not say that passages were filtered (owner decision).
4. **Cotton coverage is reduced** without the CICR guide (t11–t14 have no labelled answer).
5. **Hindi:** no Hindi documents. Hindi questions rely on cross-language matching (development hi 0.688, tuning hi 0.168).
6. **Marathi:** the only Marathi document has garbled extracted text (DV-Surekh fonts). It is shown with a warning and it dominates Marathi keyword matching.
7. **No "topic not covered" notice** for crops with no documents (e.g. tomato).
8. Licensing checks (§24.3) remain open for all publishers before any public release.

### 25.9 Remaining tasks

1. Owner: review this report and approve any commit. Nothing has been committed since `9274be5`. Never commit PDFs or `.env`.
2. CICR: ask ICAR-CICR for permission. Once granted, copy the PDF (mapping in `staging_corpus.json`), update `test_production_corpus_is_the_approved_one` and the `held` set in `test_staging.py`, rebuild (0 API calls expected; its embeddings are in `staging/index`) and rerun the evaluation.
3. Demo script (with the topic choice for the English demo question) and `README.md`.
4. Licensing pass (§24.3); held-out questions from an independent Hindi/Marathi speaker; native-speaker review of the crop lexicon.
5. Rollback, if ever needed: restore `data/processed/backups/2026-12-17_pre_production_expansion/index/` to `data/processed/index/`, set `CROP_FILTER = False`, and remove the 12 PDFs from `data/raw`. Their originals stay in `data/corpus_staging`.

### 25.10 Search context indicator ✅ implemented and tested (owner-approved feature, 2026-12-17)

A compact row above the search results, in the question's language, showing what this search was run with: the question language, crops named in the question, and the topic, but only if one was chosen in the Topic filter. **Presentation only.** It does not affect retrieval, ranking, the crop filter, Param 2 calls, the index, the registry, `config/settings.py` or the result cards.

**Owner decision (2026-12-17):** a topic is shown only when it is **explicitly selected** in the Topic filter, labelled "(selected filter)". No topic is inferred from the question, because no topic detection exists in the codebase and none was added. With "All topics" there is no topic line.

**Where the values come from** (`app.py`; no new dependency, model or API call):

| Value | Source | Omitted when |
|---|---|---|
| Question language | The "Language of your question" selection (the language passed to retrieval), **confirmed by the question's script**: Latin letters must be ≥ 75% of the letters for English, and Devanagari ≥ 75% for Hindi or Marathi (`query_script`, `confirmed_query_language`). Devanagari cannot tell Hindi from Marathi, so the selection decides between them. | The script disagrees with the selection, is mixed, or the question has no letters. The labels then fall back to **English** and no language line is shown. |
| Crop(s) | `src.retrieval.crops.detect_crops(query)`: the same strict word list the crop filter uses, reused unchanged (ambiguous words such as bare "gram" are not in it). The plural label is used for several crops. Names are translated from `CONTEXT_CROP_NAMES`; crops without a translation there (e.g. Fonio, Teff, some millets in Marathi) keep their English tag name. | No crop is detected. |
| Topic | The Topic filter selection, labelled "(selected filter)" / "(चुना गया फ़िल्टर)" / "(निवडलेला फिल्टर)". | "All topics". |

- **Labels:** English "Search context", Hindi "खोज का संदर्भ", Marathi "शोध संदर्भ", with Language / भाषा, Crop / फसल / पीक, Topic / विषय.
- A one-line note says the context comes from the question and filters and that not every passage is necessarily about these values.
- The `lang` attribute is set. All values are HTML-escaped.
- **When it appears:** after a search that ran, above the summary chips and the result cards. It does not appear before a search, for an empty question, for a topic with no sources, on a service error, or when nothing is confirmed.
- **No stale values:** it is computed per search from that search's own inputs. Nothing is kept in session state.
- **Styling:** it reuses `.ks-chip` with the theme's green-50 tint (`.ks-context*` CSS). There is no new page or widget.
- **Hindi and Marathi wording** (labels, the note, crop and topic names) was written by the assistant and **has not been reviewed by a native speaker** (§14).

**Verification (observed):**

- **Tests: 229 passed** (was 199).
  - New `tests/test_search_context.py` (23): English, Hindi and Marathi labels; language confirmation and the English fallback (script mismatch, mixed, no letters); display language follows the question; crops equal `detect_crops`; plural; no or ambiguous crop omitted; untranslated crop keeps its English name; "All topics" shows no topic even when the question names one; a selected topic is labelled as selected; nothing to show → no indicator; escaping; label tables complete.
  - 7 new AppTest cases in `tests/test_app.py` (6 functions; the three-language test is parametrized): the indicator in each language, placed above the summary and the cards; selected topic with an uncertain language; no stale values across two searches in one session; no indicator before a search, for an empty question or for a topic without sources; result cards identical to `result_card()` over a direct `Retriever.search`, with one embedding call per search.
  - All existing tests unchanged and passing.
- **Live run** (real index, real Param 2 API, 19 searches from §25.6): 0 exceptions; **all 19 top-5 lists identical** to the runs before the feature; the cards still match the backend.
  - The indicator showed the expected language and crop in all three languages, for example "शोध संदर्भ · भाषा: मराठी · पीक: कापूस", "खोज का संदर्भ · भाषा: हिंदी · फसल: बाजरा", and "Topic: Irrigation Practices (selected filter)".
  - The weather topic (no sources) showed no indicator; the pesticide-storage question showed the language only.
- **Unchanged:** production `chunks.jsonl` SHA-256 still `4d6cc2c2…`. `src/`, `scripts/`, `config/settings.py` and `data/metadata/` have no modification time later than 03:16 (before this work). `CROP_FILTER True`, `KEYWORD_WEIGHT 0.4`.
- **Visual check:** the indicator's own markup and CSS were rendered in a static page and captured with headless Edge. The indicator is one compact row of light-green chips under a small green "SEARCH CONTEXT" label, with a muted one-line note, above the existing summary chips. It has not been checked in an interactive browser session after a real search.

**Limitations (by design):**

1. Hindi and Marathi share a script, so between them the indicator relies on the user's selection.
2. Romanised Hindi or Marathi ("soybean me keede") counts as Latin, so with Hindi or Marathi selected the language is uncertain (English labels, no language line).
3. No inferred topic (owner decision).
4. Crops outside the `crops.py` word list, or its deliberately excluded ambiguous words, are not shown.

### 25.11 Search context indicator: browser verification and wording corrections ✅ (2026-12-17)

**Browser verification (observed).** The app was started with the normal command (`.\.kisansetu\Scripts\python.exe -m streamlit run app.py`, plus `--server.headless true`) and driven in Microsoft Edge (headless) through the Chrome DevTools Protocol. Typing, clicks on the Search button and choices in the real selectboxes were real browser input events. The run used the real production index and the real Param 2 API (11 query requests). No dependency was installed; the driver script, logs and screenshots were kept outside the repository (assistant's temporary scratchpad). The run was on the wording **before** the corrections below.

| # | Check | Result |
|---|---|---|
| 1 | No indicator before any search | PASS |
| 2 | No indicator for an empty query | PASS ("Please type your question" only) |
| 3 | English "soybean pest management", All topics | PASS: `Language: English · Crop: Soybean`, no topic line |
| 4 | Indicator above the summary chips and the result cards | PASS: measured page positions were indicator 782 px, summary 854 px, first card ≥ 901 px, in every search |
| 5 | Topic "Pest and Disease Management" selected | PASS: `Topic: Pest and Disease Management (selected filter)` |
| 6 | Hindi Devanagari soybean question, topic still selected | PASS: Hindi heading, `फसल: सोयाबीन`, `विषय: कीट एवं रोग प्रबंधन (चुना गया फ़िल्टर)`, `lang="hi"` |
| 7 | Hindi cotton question, All topics | PASS: `फसल: कपास`, no topic line |
| 8 | Marathi sugarcane question, All topics | PASS: `शोध संदर्भ · भाषा: मराठी · पीक: ऊस`, no topic line |
| 9 | Marathi rice question, topic Irrigation selected | PASS: `पीक: भात · विषय: सिंचन (निवडलेला फिल्टर)` |
| 10 | No stale values: an English question naming no crop | PASS: language only; no crop or topic from the previous search |
| 11 | Two crops ("intercropping cotton with soybean") | PASS: `Crops: Cotton, Soybean` |
| 12 | Hindi selected, English text | PASS: English labels, no language line, `Crop: Cotton` (designed fallback) |
| 13 | Empty query right after results | PASS: indicator gone |
| 14 | Weather topic (no sources) | PASS: only "No sources for this topic yet" |
| 15 | Service error (a second app instance whose process environment had an invalid key; `.env` not touched) | PASS: only "The search service is not responding"; no indicator, no exception |

Every search returned 5 cards with no Streamlit exception. Devanagari rendered cleanly in the screenshots. Afterwards, the checksums of `app.py`, `config/settings.py`, the production index and `documents.json`, and the Git status, were unchanged.

**Optional checks not run:**

1. Phone-width responsiveness: only desktop width (1366 px) was checked.
2. A service error immediately after a successful search in the same session: this needs the API to fail mid-session. Checks 13 and 14 show that the indicator clears after results.

**Approved wording corrections (owner, after reviewing the complete translation table with ChatGPT):**

| # | Where (`app.py`) | Before | After |
|---|---|---|---|
| 1 | `CONTEXT_LANGUAGE_NAMES["hi"]["hi"]` (the Hindi indicator's name for Hindi) | हिंदी | **हिन्दी**, matching the language selector and summary chip |
| 2 | `CONTEXT_TEXT["mr"]["note"]` | … प्रत्येक उतारा याच विषयी असेलच असे नाही. | … प्रत्येक उतारा **याच विषयाशी संबंधित** असेलच असे नाही. |
| 3 | `CONTEXT_CROP_NAMES["mr"]["Maize"]` (new entry) | Maize (English fallback) | **मका** |

- All other translations are unchanged, including वांगी.
- `CONTEXT_LANGUAGE_NAMES["mr"]["hi"]` (the Marathi name for Hindi) stays हिंदी. It is never displayed, because a Marathi indicator only ever names Marathi.
- Crop detection is unchanged: मका is still not a detection term (it is the start of मकान). The display name is used when Maize is detected by an existing term, e.g. मक्का in a Marathi question.
- Tests:
  - new `test_search_context.py::test_approved_wording_corrections` covers all three corrections;
  - the two assertions that expected हिंदी (`test_hindi_labels` and the Hindi case of `test_app.py::test_search_context_in_the_questions_language`) now expect हिन्दी.
- **Full suite: 230 passed** (was 229).
- Not changed: retrieval, ranking, crop detection, topic logic, Param 2, citations, sources and the production index.
- The Hindi and Marathi wording is still not reviewed by a native speaker (§14).

## 26. Submission documentation: `evaluation/` package and root `README.md` (2026-12-17) ✅ written, verified, owner-reviewed and pushed — **Start here**

Documentation only. No application code, retrieval behaviour, configuration, dependencies, index, source documents, registry or `data/eval/` file was changed (checked by SHA-256 over 130 protected files before and after). **No API calls** were made by any step. Committed and pushed with owner approval (§26.4).

### 26.1 `evaluation/` (root-level evaluation package; organisers confirmed a separate folder is acceptable)

- **Contents:**
  - `README.md`, written for evaluators;
  - `SHA256SUMS.txt`;
  - `queries/`: copies of the 5 query files in `data/eval/` (identical apart from line endings, see §26.4), the held-out set still empty;
  - `results/shipped/`: the 3 `production15_*_crop_filter` result files;
  - `results/shipped/top5/`: newly generated top-5 outputs (`development_top5.json`, `tuning_top5.json`, `crop_stress_top5.json`, `all_sets_top5.csv`, 550 rows);
  - `results/comparison/`: `production15_dev_no_filter`, `2026-12-16_after_tomato_removal`;
  - `results/history/`: `2026-12-16_before_old_index`, `2026-12-16_after`;
  - `scripts/`.
- **Deliberately left out:** the staging results and the two experiment logs (`*_experiments_*.json`). They involve the CICR guide and the Hindi book, which are not in the product. They stay in `data/eval/results/`.
- **`scripts/export_top5.py`:**
  - uses the product's `Retriever.rank` and `scripts/evaluate_retrieval.py`'s own functions, with cached question vectors;
  - disables `Param2Client` creation and all HTTP requests, so it makes 0 API calls;
  - refuses to run unless `CROP_FILTER = True`, `KEYWORD_WEIGHT = 0.4` and `chunks.jsonl` SHA-256 is `4d6cc2c2…`;
  - recomputes every rank and stops if any differs from the saved result files;
  - writes passage ID, document, PDF page and scores, with **no passage text**;
  - output is deterministic (byte-identical on rerun).
- **`scripts/verify_evaluation.py`** (standard library only; runs without the index or a key) checks:
  - the checksums;
  - byte identity of the copies with `data/eval/`;
  - every stored metric recomputed from the per-question ranks (0 mismatches);
  - top-5 consistency.

  A deliberately tampered copy fails 3 checks, as intended. Current result: **ALL CHECKS PASSED**.
- **Owner decisions:**
  - disclose that the development, tuning and stress questions were written by the AI coding assistant used during development;
  - describe the Windows paths inside the result files (`D:\KisanSetu\...`) as development-machine paths;
  - never present development, tuning or stress results as independent validation.
- **Approved README corrections, applied:** the §2 cross-reference (§5.3 → §5.4), the comparison-folder tree comment, and "English retrieval shows the strongest results across the evaluated language subsets".

### 26.2 Root `README.md` (was empty)

- **Audience:** hackathon evaluators. Product-focused, with evaluation details linked to `evaluation/README.md`.
- **Sections:** problem, solution, features, architecture diagram, Param 2 integration, retrieval methodology (exact formula, crop filter, topic filter), languages, example questions, evaluation highlights, every model/API call, tech stack, structure, setup, data sources, future scope, credits.
- **Owner decisions:**
  - Solo participant **Abhishek Khale**; repository https://github.com/Abhilitcode/KisanSetu (public, reachable).
  - **No licence** is claimed (there is no LICENSE file).
  - One acknowledgement line for AI coding assistance during development, stating it is not part of the product.
  - Development-set figures (MRR@10 0.866, Hit@5 0.96) are labelled as development results, not independent validation.
  - Question languages (en/hi/mr) are kept distinct from corpus languages (en 1,701, mr 89, hi 0).
  - No future LLM-answer or translation claims.
- **Example questions:** only real shipped top-1 results from `evaluation/results/shipped/top5/` (en03, en11, hi01, s36, s38, mr06).
- **Data-source table:**
  - all 15 documents, with the exact `data/raw/` save path for each;
  - 14 direct official PDF links. On 2026-12-17 each was checked to respond, and its total size (HTTP Content-Range) equals the indexed file.
  - MPKV 2026 Marathi is linked only to the institutional page `https://mpkv.ac.in/Research/ResearchTechRecomm`, labelled as such, because its exact file was size-matched only in §16.1.
- **Validated:**
  - all relative links, anchors and repository paths in the README exist;
  - `build_index.py --dry-run` runs (0 requests planned for the current index);
  - `pytest tests -q`: **230 passed**;
  - `verify_evaluation.py`: all checks passed;
  - `streamlit run app.py` (headless, port 8599): health `ok`, `/` 200, no log warnings, server stopped afterwards;
  - `.env.example` contains only `PARAM2_API_KEY=`.
- **Not tested:** a fresh clone, `pip install` and full index build on a clean machine (needs the PDFs and about 112 Param 2 requests).

### 26.3 Findings recorded during this work (no change made)

1. **`requirements.txt` is now plain ASCII with CRLF**, not UTF-16 as §9 and §13 say. Those notes are outdated.
2. **Unused packages:** `onnxruntime`, `pymupdf4llm` and `pymupdf_layout` are in `requirements.txt`, but no code imports them. The README states this. Removing them is an owner decision, and would be a separate, tested change.
3. **Registry `source_url` is still `null`** for MPKV 2026 en/mr and soybean. The official URLs for MPKV 2026 en (`…/20261027_115327_5b42efd8f990e9156cab3c7d463b64f9.pdf`) and soybean (`https://niphm.gov.in/IPMPackages/Soyabean.pdf`) are verified by SHA-256 in `data/corpus_staging/source_manifest.json` and by size. Filling them in would change the registry, the index records and the cards, so it is left for an owner decision.
4. **No screenshots** are in the repository. The owner may add one of a real search.

### 26.4 Git state and line-ending fix (pushed)

- **Commit `822a2ac`** "Add project documentation and reproducible evaluation package" was pushed to `origin/main` (https://github.com/Abhilitcode/KisanSetu). It contains only `README.md` and the 20 files of `evaluation/`. The owner reviewed both READMEs first.
- **Line-ending fix, made before that commit (owner-approved):**
  - Why: the repository has `core.autocrlf=true` and no `.gitattributes`, so Git stores LF and checks out CRLF or LF depending on the platform. 13 evaluation files had CRLF in the working tree, so raw-byte checksums would have failed after a clone.
  - `verify_evaluation.py` now normalises CRLF and CR to LF before hashing, and before comparing the copies with `data/eval/`.
  - `SHA256SUMS.txt` was regenerated over the normalised content.
  - `evaluation/README.md` says "identical apart from line endings" instead of "byte-identical".
  - No data, query, result or metric content changed.
  - Verified on the working tree; in simulated all-LF, all-CRLF and mixed checkouts; and on the exact staged blobs: all checks pass. A tampered metric still fails 4 checks. A result file downloaded from GitHub matches its checksum.
- **`PROJECT_HANDOFF.md`** was pushed in the next commit, at the owner's request. GitHub previously had only the 16 Dec version from `9274be5`.
- **Still local and untracked (never committed):** `data/corpus_staging/*_v1.*`, `verification_raw*.json`, the two `data/eval/results/*experiments*.json`, and `scripts/crop_filter_experiments.py`.
- Never commit PDFs or `.env`.

### 26.5 Next steps (each needs owner approval)

1. Decide whether the remaining untracked files (§26.4) should ever be committed. They are not needed by the app, the README or `evaluation/`.
2. **Optional:**
   - remove the unused packages from `requirements.txt` (rerun the tests);
   - fill the 3 verified `source_url`s (records-only rebuild, 0 API calls);
   - add an app screenshot to the README.
3. **Still open from earlier:**
   - the held-out evaluation set (independent Hindi/Marathi speakers);
   - native-speaker review;
   - CICR permission;
   - the licensing pass (§24.3);
   - the demo script.

---

### Change log

| Date | Change |
|---|---|
| 2026-12-16 | Initial foundation: `config/settings.py`, `app.py` UI shell, this handoff document. |
| 2026-12-16 | Farmer-facing UI redesign: rewrote `app.py` (header, hero, search card, empty state and notices, topic cards, footer); added `.streamlit/config.toml` theme. No backend changes. |
| 2026-12-16 | Backend Phase 1: implemented `param2_client.py`, `document_loader.py`, `chunking.py`, `vector_store.py`, `search.py`, `scripts/build_index.py`; added `data/metadata/documents.json`; extended `config/settings.py`; added 3 test files (25 tests). Built the index (4 PDFs, 347 chunks, dim 2048). `app.py` unchanged. |
| 2026-12-16 | Step 1 retrieval improvements: `numbered_recommendations` chunking for MPKV with section headings → topics (registry), `src/retrieval/lexical.py` (BM25), `Retriever.search(language=...)` with same-language keyword matching, `src/retrieval/catalog.py`, `scripts/evaluate_retrieval.py` + `data/eval/retrieval_queries.json` (28 queries). Index rebuilt: 440 chunks. MRR@10 0.662 → 0.821 on the labelled set (not independently validated). Tests: 44 passing. `.env.example` now lists `PARAM2_API_KEY=`. No UI changes. |
| 2026-12-16 | Streamlit integration: `app.py` calls `Retriever.search` (cached index, language + topic), renders result cards with sources and Marathi warnings, ranking-details expander, topic counts, library coverage section, friendly errors. `search.py`: `topic` filter, `crops` on results, `load_retriever(store=...)`, re-exported `Param2Error`. `chunking.py`/`document_loader.py`: per-recommendation topic overrides and `crops`. `catalog.py`: crops. Registry: #46 override in both MPKV editions, `crops` for the IPM guides. Index rebuilt with 0 API calls (3 topic changes). New tests `test_app.py`, `test_index_integration.py`; 80 passing. Evaluation unchanged (MRR@10 0.821). |
| 2026-12-16 | Dataset expansion assessment (§16): research only; no downloads, no index or code changes. Verified candidate URLs by HTML listings and 1 KB range requests. Recorded the owner's three-language live-test results (§15). |
| 2026-12-16 | Corpus collection and verification (§17): 16 PDFs staged in `data/corpus_staging/`, new `scripts/verify_corpus.py`, manifest and verification report. No ingestion, index, UI or `.env` changes. Tests: 80 passing. |
| 2026-12-16 | Corpus reconciliation v2 (§17): inventories matched, 29 more PDFs downloaded (45 staged), manifest rebuilt with five states, licence scan of full text (tomato in index is restricted). No ingestion. |
| 2026-12-17 | Chunker improvements (§19): low-quote items, heading joining, numbering options, `chapters` strategy, per-document page exclusions and `ignored_text`; registry entries for the 13 approved documents; soybean front matter excluded. MPKV 2026 byte-for-byte unchanged. Staging workflow: `prepare_staging.py`, staging options and embedding plan in `build_index.py`, `--queries` in `evaluate_retrieval.py`, Param 2 usage counters, tuning and held-out query files. Tests 91 → 149. Production index, app and `.env` unchanged; no API calls. |
| 2026-12-17 | Staging retrieval evaluation (§20): built `staging/index` (2,031 chunks) and `staging/index_hi` (2,247) and scored 49 tuning and 23 development questions. 176 API requests (113 + 14 + 49), 431,547 prompt tokens, 0 failures or retries. English tuning hybrid MRR@10 0.732; the Hindi book helps millet questions but hurts other Hindi questions. Production index, app and `.env` unchanged; no commits. |
| 2026-12-17 | Ranking experiments on staging (§21), run separately with 0 API calls and no index, app, config or label changes. Hindi keyword weight 0.4 → 0.0: Hindi development 0.000 → 0.362, millet 0.608 → 0.372, no weight wins both. Crop filter: no relevant passage removed, English development 0.833 → 0.962. Crop boost 0.2 demotes untagged correct answers (hi06 1 → 34). Tests 149. |
| 2026-12-17 | Final handoff check: §21 verified against the results file and extended (§21.5 complete per-question ranks, §21.6 limitations, §21.7 current owner decisions); new §22 (status, pending decisions, next steps, rules); header, §14 and a pointer in §15 updated. Documentation only: no code, index, registry or result changes; no commits. |
| 2026-12-17 | Crop filter (§23): `src/retrieval/crops.py` (en/hi/mr lexicon incl. untagged crops), `Retriever(crop_filter=...)` behind `settings.CROP_FILTER = False`, `--crop-filter` in `evaluate_retrieval.py`, `scripts/crop_filter_experiments.py`, 38-question crop stress set (tuning-class), Hindi book chapter crop tags in a separate experimental registry and staging index `index_hi_crops` (0 API calls). 38 API requests (stress questions), 748 prompt tokens, 0 failures. Filter off reproduces all saved results exactly. Tests 149 → 198. Production index, settings values, app, Hindi book status unchanged; no commits. New §24 (start here). |
| 2026-12-17 | Production integration (§25): backup `data/processed/backups/2026-12-17_pre_production_expansion/`; 12 approved PDFs copied to `data/raw` (SHA-256 verified; CICR guide held, Hindi book excluded); index rebuilt to 15 documents / 1,790 passages with 0 API calls (identical to `staging/index` minus CICR); `CROP_FILTER = True`. Development MRR@10 0.902 → 0.866 (= staging + filter). 3 tests updated to the new state, 1 corpus guard test added: 199 passed. Live app smoke test (19 searches, en/hi/mr): no exceptions, 0 other-crop passages in the top 5; English demo answer now rank 5 (2 with the Crop Cultivation topic). Cleanup proposed, not done. No UI change; no commits. |
| 2026-12-17 | Project cleanup (§25.7, owner-approved): removed the empty `ui/` package (with empty `components/`, `pages/`), `src/utils/`, `src/citations/` and `data/raw/imd/`. No references found. Tests 199 passed; app launches and the 19-search smoke test is unchanged. Production index, settings and app untouched; no commits. |
| 2026-12-17 | Search context indicator (§25.10): `app.py` shows the question language (selection confirmed by script, English fallback), crops from `detect_crops` and the explicitly selected topic above the results, in English, Hindi or Marathi; no topic inference (owner decision). New `tests/test_search_context.py` (23) + 7 AppTest cases: 229 passed. Live 19-search run: top 5 unchanged. Retrieval, ranking, crop filter, Param 2, index, registry and settings unchanged; no commits. |
| 2026-12-17 | Search context indicator (§25.11): 15 desktop checks in a real (headless Edge) browser after real searches, all PASS; phone width and an error right after a successful search remain optional. Three owner-approved wording corrections in `app.py`: Hindi हिंदी → हिन्दी; Marathi note "याच विषयी" → "याच विषयाशी संबंधित"; Marathi Maize → मका. Tests updated and added: 230 passed. Retrieval, crop detection, index and settings unchanged; no commits. |
| 2026-12-17 | Submission documentation (§26): root-level `evaluation/` package (copied query and result files, identical apart from line endings; top-5 outputs generated with 0 API calls; `verify_evaluation.py`, all checks pass; evaluator README with AI-authorship disclosure) and root `README.md` (product overview, Param 2 integration, every model call, setup, 15 verified source links, credits: Abhishek Khale; no licence claimed). Tests 230 passed; app health ok. No code, config, dependency, index or `data/eval` changes. Line-ending-normalised checksums (§26.4). Pushed as `822a2ac` (README + `evaluation/`), then this handoff in a separate commit. |
