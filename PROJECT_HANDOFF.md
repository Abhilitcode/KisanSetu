# KisanSetu — Project Handoff

> **Purpose of this document.** This is the single source of truth for continuity between the project owner and any coding assistant (Claude, ChatGPT or others). Read it fully before making changes. Update it at meaningful milestones. Never record a feature as done unless it is implemented, and never record a test result that was not actually observed.

| | |
|---|---|
| **Last updated** | 2026-12-16 |
| **Current phase** | Phase 1: KisanSetu 1.0 (BharatGen Embeddathon 2026 prototype) |
| **Current milestone** | Farmer-facing UI redesign complete (follows the foundation milestone) |
| **Retrieval status** | **Not connected.** Waiting for the official Param 2 API documentation. |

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
| BharatGen **Param 2 Embedding is the only AI model** allowed in the product | All embedding goes through one Param 2 client (`src/embeddings/param2_client.py`, not yet written) |
| **No LLMs** | No answer generation, summarisation or chat |
| **No alternative embedding models** | No sentence-transformers, OpenAI embeddings, etc. |
| **No reranking models** | Ranking comes from vector similarity only (non-model heuristics allowed) |
| **No AI translation models** | No machine translation of queries or passages |
| AI coding assistants may help **develop** the product, not be **part of** it | No assistant APIs in runtime code |

**Behavioural rules:**

- Param 2 produces embeddings for retrieval. It does **not** generate or translate text.
- Never fabricate agricultural recommendations or search results.
- Show retrieved source passages. Never present output as if an LLM generated it.
- **The official API is unknown.** Endpoint, authentication method, model identifier, request and response schema, rate limits and embedding dimension have **not** been received. Do not assume any of them.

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

**Listed in `requirements.txt`** (pinned; presence confirmed in the file, individual imports not verified except Streamlit). Relevant ones:

| Package | Intended use |
|---|---|
| `streamlit==1.68.0` | Web UI |
| `pymupdf==2.2`, `pymupdf4llm==2.2`, `pymupdf_layout==2.2` | PDF text extraction for ingestion |
| `numpy==2.5.5`, `pandas==3.1.2` | Vector maths, metadata handling |
| `requests==2.34.2` | HTTP calls to the Param 2 API (once known) |
| `python-dotenv==1.2.4` | Loading secrets from `.env` |
| `pytest==9.2.0` | Tests |
| `onnxruntime==1.32.0` | Present, unused (see compliance note, §5) |

**Not yet decided:** the vector store. No FAISS or vector-database package is installed, although `.gitignore` already anticipates `*.faiss` / `*.index` files. A NumPy-based cosine-similarity store would cover a hackathon-sized corpus with no extra dependency (see §11).

## 8. Project Architecture and Module Responsibilities

```
KisanSetu/
├── app.py                         # Streamlit entry point (UI only)          ✅
├── .streamlit/
│   └── config.toml                # Visual theme (colours, font, radius)    ✅
├── config/
│   ├── __init__.py                # (empty)
│   └── settings.py                # Central configuration                    ✅
├── src/
│   ├── ingestion/
│   │   ├── document_loader.py     # Load source docs + metadata             📋 empty stub
│   │   └── chunking.py            # Split documents into passages           📋 empty stub
│   ├── embeddings/
│   │   └── param2_client.py       # The ONLY Param 2 API integration point   ⏳ empty stub
│   ├── retrieval/
│   │   ├── vector_store.py        # Store/load vectors, similarity search   📋 empty stub
│   │   └── search.py              # Query → embed → search → results        📋 empty stub
│   ├── citations/
│   │   └── source_formatter.py    # Turn chunk metadata into citations      📋 empty stub
│   └── utils/helpers.py           # Shared small utilities                  📋 empty stub
├── scripts/build_index.py         # Offline: ingest → embed → save index    📋 empty stub
├── tests/test_retrieval.py        # Retrieval tests                         📋 empty stub
├── ui/                            # components/, pages/ (empty)             📋 reserved
├── data/
│   ├── raw/                       # Original source documents (empty)
│   ├── processed/                 # Chunks, embeddings, index (git-ignored)
│   └── metadata/                  # Document/source metadata (empty)
├── requirements.txt, .gitignore, .env.example (empty), README.md (empty)
└── .kisansetu/                    # Virtual environment (git-ignored)
```

**Intended data flow (📋 planned):**

```
Offline:  data/raw → document_loader → chunking → param2_client.embed → vector_store.save
                                     ↘ metadata (institution, title, lang, page, URL, category)
Online:   app.py → retrieval.search(query, language, category, top_k)
                 → param2_client.embed(query) → vector_store.search → citations.format → app.py
```

**Module rules:**

- **`app.py`** handles presentation only. It must never import `param2_client` or make HTTP calls. It will call **one** retrieval function. `handle_search()` in `app.py` is that integration point.
- **`app.py` structure** (all UI code stays in this one file for now):
  - Sections, in page order: `render_header` → `render_hero` → `render_search` → `render_results` → `render_topics` → `render_footer`.
  - `handle_search` sits inside `render_results`.
  - Helpers:
    - `html()` renders static HTML, joining lines so Markdown never turns indented HTML into code blocks. **User text must go through `html.escape`.**
    - `notice()` draws the info and warning cards.
    - `icon()` returns an inline SVG.
  - `TOPIC_CARDS` holds the farmer-facing short titles, descriptions and icons per category key. `settings.CATEGORIES` still decides which categories exist.
  - `CUSTOM_CSS` adds layout and card styling only. Colours, fonts and corner radius come from `.streamlit/config.toml`.
- **Session state keys:**
  - `header_language` and `search_language` are kept in sync by callbacks.
  - `topic` is set by the topic selector or by "Choose topic" on a card.
- **`config/settings.py`** holds non-secret constants and paths only. Paths resolve from the file's own location (`Path(__file__).resolve().parent.parent`), not the working directory.
- **`src/embeddings`**: all embedding-provider specifics (URL, auth, payload) live here, behind a small interface such as `embed(texts) -> list[vector]`. 2.0 can add other providers next to it.
- **`src/retrieval`** knows nothing about HTTP or Param 2. It receives vectors and returns ranked chunks.
- **`src/citations`** formats provenance from metadata. It never invents fields: a missing field is shown as unavailable.
- **Secrets** come from environment variables via `.env` (git-ignored); `.env.example` will list variable names once the API is known.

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

> `requirements.txt` is encoded as **UTF-16 LE** (typical of `pip freeze > requirements.txt` in Windows PowerShell). A fresh `pip install -r` from it has **not** been verified. See §13.

## 10. Implementation Progress

| Item | Status | Notes |
|---|---|---|
| Project folder scaffold (empty stubs) | ✅ exists | Created by the project owner before this milestone |
| `config/settings.py` | ✅ Implemented & tested | App name, tagline, version, languages, categories, `TOP_K = 5`, project and data paths |
| `app.py` farmer-facing UI (redesign) | ✅ Implemented & tested | Header (logo, tagline, links, language selector); hero ("Knowledge for every farmer."); search card (large question box, Search button, language + topic selectors); results area; 5 topic cards with "Choose topic"; footer with source-verification disclaimer. Responsive. |
| `.streamlit/config.toml` theme | ✅ Implemented & tested | Light forest-green theme; server log showed no config warnings |
| Search behaviour | ✅ Implemented & tested (placeholder) | Before searching: empty state. Empty question → amber "Please type your question" notice. Otherwise a "Search is coming soon" notice that names Param 2 and repeats the question, language and topic (HTML-escaped). **No results, scores or fake data.** |
| Document collection / corpus | ⏳ Pending | No documents in `data/raw/` |
| Ingestion (loading, chunking, metadata) | 📋 Planned | |
| Param 2 embedding client | ⏳ Blocked | Waiting for official API documentation |
| Vector store & search | 📋 Planned | Store choice pending (§11) |
| Citation formatting | 📋 Planned | |
| Result card rendering in UI | 📋 Planned | Each result must show: passage (verbatim), source institution, document title, original language, page/section (if available), source URL (if available), other metadata. The old `RESULT_FIELDS` list was removed from the UI in the redesign; this row is now the record of the required fields. |
| Automated test suite | 📋 Planned | `tests/test_retrieval.py` is empty |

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

No automated test file has been added to `tests/` yet; the AppTest scripts were run ad hoc, outside the repo.

## 11. Technical Decisions and Rationale

| # | Decision | Rationale |
|---|---|---|
| D1 | Modular `src/` packages (ingestion, embeddings, retrieval, citations) | Each can evolve independently for 2.0 (hybrid search, reranking, multiple embedders) |
| D2 | UI never calls the embedding API directly; one integration point (`handle_search`) | Swap or extend retrieval without touching the UI |
| D3 | Plain module-level constants in `settings.py` (no pydantic or config framework) | Simple, no extra dependency; easy to upgrade later if config grows |
| D4 | Languages and categories as `key → label` dicts | Stable keys for metadata and filters; labels editable without breaking stored data |
| D5 | Paths resolved from `__file__` with `pathlib` | Works no matter which directory the app is launched from |
| D6 | Language selector means *the language of the query*. No result-language filtering in the UI yet | Without translation, cross-lingual matching depends on Param 2's multilingual embedding behaviour, which is unverified. Decide on filtering once the API is tested. |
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
| D11 (open) | Vector store: NumPy cosine similarity vs FAISS | NumPy needs no new dependency and is adequate for a small corpus. FAISS is not installed. Decide once the corpus size and embedding dimension are known. |

## 12. Future Development Roadmap

**Phase 1 (hackathon), in order:**
1. Collect a small, high-quality corpus per language and category, with metadata.
2. Ingestion: load PDFs (PyMuPDF), chunk, attach metadata.
3. Param 2 client, as soon as the API documentation arrives.
4. Build the index offline (`scripts/build_index.py`).
5. Search + citations, wired into `handle_search`.
6. Design and render result cards in the redesigned style, showing the fields listed in §10 ("Result card rendering in UI").
7. Basic tests and a demo script.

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

- **Search does not work yet.** Retrieval is not implemented; the app shows an informational notice only.
- **Param 2 API unknown.** Endpoint, auth, model ID, schema, dimension and limits are all unknown.
- **No corpus yet.** `data/raw/` and `data/metadata/` are empty.
- **`requirements.txt` is UTF-16 LE.** Pip usually handles BOM-marked UTF-16, but some tools (and diffs) expect UTF-8. Consider re-saving it as UTF-8 (needs the owner's approval; that file was outside this milestone's scope).
- **`requirements.txt` is a full `pip freeze`** (includes transitive dependencies). Fine for reproducibility; harder to read.
- **Cross-lingual retrieval quality is unverified** (e.g. a Marathi query matching an English passage). It depends on Param 2.
- **The UI text is in English only.** Interface localisation would need human-written strings (AI translation is not permitted in Phase 1).
- **Not a git repository yet.** There is no version history.
- **Windows console encoding:** printing Devanagari text from Python scripts in the default console can raise `UnicodeEncodeError` (cp1252). Set `PYTHONIOENCODING=utf-8` when running scripts that print Hindi or Marathi. The Streamlit UI is unaffected.
- `.env.example` and `README.md` are empty.
- **UI depends on Streamlit internals to a small degree.** CSS uses `st-key-*` container classes and `data-testid` attributes. A future Streamlit upgrade could change these and break some styling (functionality would still work). Re-check visually after upgrading Streamlit.
- **Fonts load from Google Fonts** in the user's browser. Offline, text falls back to the system font. Inter has no Devanagari, so Hindi and Marathi text uses the system's Devanagari font.
- **The header links** (Search, Topics, About) are in-page anchor links. They are hidden on screens narrower than 640px.
- **The topic cards change their container key when selected** (`ks_topic_*` → `ks_topicsel_*`) to get the highlighted style. This works, but it relies on the CSS attribute-prefix selector.

## 14. Pending Tasks

- [ ] ⏳ Receive the official Param 2 API documentation (endpoint, auth, model ID, schema, dimension, limits).
- [ ] Fill in `.env.example` with the required variable names once known.
- [ ] Select and download source documents. Record the institution, title, language, URL and category for each.
- [ ] Define the metadata schema (file format in `data/metadata/`).
- [ ] Implement `document_loader.py` and `chunking.py`.
- [ ] Implement `param2_client.py`.
- [ ] Decide on the vector store (D11) and implement `vector_store.py`.
- [ ] Implement `search.py` and `source_formatter.py`.
- [ ] Implement `scripts/build_index.py`.
- [ ] Connect `handle_search` in `app.py` to retrieval and render result cards.
- [ ] Write tests in `tests/`, including AppTest-based UI tests (search states, topic cards, language sync, HTML escaping), matching the ad-hoc checks in §10.
- [ ] Owner to review the redesigned UI in a real browser, on desktop and on a phone.
- [ ] Write `README.md`.
- [ ] Optional (owner decision): `git init`; re-encode `requirements.txt` as UTF-8.

## 15. Next Steps

1. **Corpus first:** collecting and annotating documents does not depend on the API and is the longest task. Start it now.
2. **Define the metadata schema and ingestion** (loader + chunker), testable without embeddings.
3. **When the API documentation arrives:** implement `param2_client.py`, run a small embedding smoke test, record the real API details in §5 and §7 of this document, then build the index.
4. **Wire search into the UI** via `handle_search`, then update §10 with what was actually tested.

---

### Change log

| Date | Change |
|---|---|
| 2026-12-16 | Initial foundation: `config/settings.py`, `app.py` UI shell, this handoff document. |
| 2026-12-16 | Farmer-facing UI redesign: rewrote `app.py` (header, hero, search card, empty state and notices, topic cards, footer); added `.streamlit/config.toml` theme. No backend changes. |
