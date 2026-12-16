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
