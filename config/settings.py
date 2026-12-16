"""Central configuration for KisanSetu.

All application-wide constants live here so that other modules (UI, ingestion,
retrieval, citations) import them from one place instead of hardcoding values.

Paths are resolved relative to this file, never the current working directory,
so the app behaves the same regardless of where it is launched from.

Secrets (API keys, endpoints) do NOT belong here. They will be read from
environment variables (see .env.example) once the embedding service is known.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Application identity
# ---------------------------------------------------------------------------
APP_NAME = "KisanSetu"
APP_TAGLINE = "Trusted agricultural knowledge, in your language"
APP_VERSION = "1.0.0-dev"

# ---------------------------------------------------------------------------
# Languages
# Mapping of ISO 639-1 code -> display label (English name + native script).
# The code is what downstream modules (ingestion metadata, retrieval filters)
# should store and compare; the label is for display only.
# ---------------------------------------------------------------------------
SUPPORTED_LANGUAGES: dict[str, str] = {
    "en": "English",
    "hi": "हिन्दी (Hindi)",
    "mr": "मराठी (Marathi)",
}
DEFAULT_LANGUAGE = "en"

# ---------------------------------------------------------------------------
# Agricultural knowledge categories
# Mapping of stable identifier -> display label. Identifiers are intended for
# document metadata and retrieval filtering; labels may change freely.
# ---------------------------------------------------------------------------
CATEGORIES: dict[str, str] = {
    "crop_cultivation": "Crop Cultivation and Sowing",
    "pest_disease": "Pest and Disease Management",
    "fertilizer_nutrient": "Fertilizer and Nutrient Management",
    "irrigation": "Irrigation Practices",
    "weather_advisory": "Weather-Based Agricultural Advisories",
}

# ---------------------------------------------------------------------------
# Retrieval defaults
# ---------------------------------------------------------------------------
TOP_K = 5  # Number of passages returned per search.

# ---------------------------------------------------------------------------
# Filesystem paths
# This file lives at <project_root>/config/settings.py, so the project root is
# two levels up from the resolved file path.
# ---------------------------------------------------------------------------
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent

DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"  # Original source documents (PDFs, etc.)
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"  # Chunks, embeddings, indexes
METADATA_DIR: Path = DATA_DIR / "metadata"  # Source/document metadata records

DOCUMENT_REGISTRY: Path = METADATA_DIR / "documents.json"  # Per-PDF source metadata
# Withdrawn or restricted documents that must never be indexed (matched by file
# SHA-256 or registry doc_id). build_index.py refuses to build if one is in data/raw.
EXCLUDED_DOCUMENTS: Path = METADATA_DIR / "excluded_documents.json"
INDEX_DIR: Path = PROCESSED_DATA_DIR / "index"  # Persisted vector index (git-ignored)
ENV_FILE: Path = PROJECT_ROOT / ".env"  # Local secrets (git-ignored)

# ---------------------------------------------------------------------------
# Param 2 embedding service
# Values from the BharatGen Techfest '26 "Param Embeddings Lab" notebook:
# OpenAI-style POST {"model", "input"} with a Bearer token, response
# data[i].embedding. The API key itself is read from the environment.
# ---------------------------------------------------------------------------
PARAM2_API_URL = "https://api-3cf4b59f.bharatgen.com/v1/embeddings"
PARAM2_MODEL = "param2-embedding"
PARAM2_API_KEY_ENV = "PARAM2_API_KEY"  # Name of the env variable, not the key
PARAM2_TIMEOUT_SECONDS = 60
PARAM2_BATCH_SIZE = 16  # Texts per request when the API accepts lists
PARAM2_MAX_RETRIES = 3  # For rate limits (429), server errors and timeouts
# The reference notebook documents no query instruction or prefix: queries and
# documents are embedded the same way. Set this only if BharatGen documents one.
PARAM2_QUERY_INSTRUCTION = ""

# ---------------------------------------------------------------------------
# Chunking (characters). Chunks follow paragraph boundaries within one page
# so every chunk has a single, exact page reference.
# ---------------------------------------------------------------------------
CHUNK_TARGET_CHARS = 1000  # Aim for chunks around this size
CHUNK_MAX_CHARS = 1600  # Hard upper limit
CHUNK_MIN_CHARS = 200  # Smaller trailing pieces merge into the previous chunk
MIN_PAGE_CHARS = 40  # Pages with less text are treated as empty

# ---------------------------------------------------------------------------
# Ranking. Param 2 cosine similarity is combined with BM25 keyword scores for
# passages in the query's own language. Per query, similarity is min-max scaled
# to 0-1 and BM25 is divided by its maximum:
#     score = (1 - KEYWORD_WEIGHT) * semantic + KEYWORD_WEIGHT * keyword
# Passages in other languages get keyword 0, so cross-language matching relies
# on Param 2 alone. 0.4 was chosen on the 28-query evaluation set
# (data/eval/retrieval_queries.json); 0.3-0.5 scored similarly. Set to 0 to
# rank by Param 2 similarity only.
# ---------------------------------------------------------------------------
KEYWORD_WEIGHT = 0.4
BM25_K1 = 1.2
BM25_B = 0.75

# Crop filter (src/retrieval/crops.py). When on, and the question names a crop,
# passages tagged ONLY with other crops are left out (for a crop no passage is
# tagged with, such as sugarcane, every tagged passage is left out). Untagged
# passages (e.g. university recommendations covering many crops) are always
# kept, and scores are not changed. Off: ranking exactly as before.
# Evaluated on staging (PROJECT_HANDOFF.md §23); enabled in production on
# 2026-12-17 with the 15-document corpus (owner-approved, §25).
CROP_FILTER = True
