"""KisanSetu — Streamlit entry point.

Responsibilities of this file are limited to presentation:
    * page layout, branding and styling
    * collecting the user's search inputs
    * rendering retrieved passages with their sources

It deliberately contains no embedding, ranking or API logic. `handle_search`
is the single place where the UI calls the retrieval layer (src/retrieval).
The index is loaded once per server process (st.cache_resource) and never
rebuilt or re-embedded by the app; only the question is embedded per search.
Passages are shown exactly as stored in the index: never translated,
summarised or rewritten.

Colours, fonts and corner radius come from .streamlit/config.toml; the CSS
below only adds layout and card styling that the theme cannot express.

Run with:  streamlit run app.py
"""

import re
from dataclasses import dataclass
from html import escape

import streamlit as st

from config import settings
from src.retrieval.catalog import build_catalog
from src.retrieval.crops import detect_crops
from src.retrieval.search import Param2Error, Retriever, SearchResponse, SearchResult, load_retriever
from src.retrieval.vector_store import VectorStore, VectorStoreError

ALL_TOPICS = "all"

# ---------------------------------------------------------------------------
# Icons: inline SVG paths from the Lucide icon set (ISC licence), drawn with
# currentColor so CSS controls their colour.
# ---------------------------------------------------------------------------
_ICON_PATHS = {
    "leaf": '<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/>'
    '<path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/>',
    "sprout": '<path d="M7 20h10"/><path d="M10 20c5.5-2.5.8-6.4 3-10"/>'
    '<path d="M9.5 9.4c1.1.8 1.8 2.2 2.3 3.7-2 .4-3.5.4-4.8-.3-1.2-.6-2.3-1.9-3-4.2 2.8-.5 4.4 0 5.5.8z"/>'
    '<path d="M14.1 6a7 7 0 0 0-1.1 4c1.9-.1 3.3-.6 4.3-1.4 1-1 1.6-2.3 1.7-4.6-2.7.1-4 1-4.9 2z"/>',
    "bug": '<path d="m8 2 1.88 1.88"/><path d="M14.12 3.88 16 2"/><path d="M9 7.13v-1a3.003 3.003 0 1 1 6 0v1"/>'
    '<path d="M12 20c-3.3 0-6-2.7-6-6v-3a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v3c0 3.3-2.7 6-6 6"/>'
    '<path d="M12 20v-9"/><path d="M6.53 9C4.6 8.8 3 7.1 3 5"/><path d="M6 13H2"/>'
    '<path d="M3 21c0-2.1 1.7-3.9 3.8-4"/><path d="M20.97 5c0 2.1-1.6 3.8-3.5 4"/>'
    '<path d="M22 13h-4"/><path d="M17.2 17c2.1.1 3.8 1.9 3.8 4"/>',
    "flask": '<path d="M10 2v7.527a2 2 0 0 1-.211.896L4.72 20.55a1 1 0 0 0 .9 1.45h12.76a1 1 0 0 0 .9-1.45l-5.069-10.127A2 2 0 0 1 14 9.527V2"/>'
    '<path d="M8.5 2h7"/><path d="M7 16h10"/>',
    "droplets": '<path d="M7 16.3c2.2 0 4-1.83 4-4.05 0-1.16-.57-2.26-1.71-3.19S7.29 6.75 7 5.3c-.29 1.45-1.14 2.84-2.29 3.76S3 11.1 3 12.25c0 2.22 1.8 4.05 4 4.05z"/>'
    '<path d="M12.56 6.6A10.97 10.97 0 0 0 14 3.02c.5 2.5 2 4.9 4 6.5s3 3.5 3 5.5a6.98 6.98 0 0 1-11.91 4.97"/>',
    "cloud_sun": '<path d="M12 2v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="M20 12h2"/>'
    '<path d="m19.07 4.93-1.41 1.41"/><path d="M15.947 12.65a4 4 0 0 0-5.925-4.128"/>'
    '<path d="M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6Z"/>',
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>'
    '<path d="m9 12 2 2 4-4"/>',
    "book": '<path d="M12 7v14"/>'
    '<path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "alert": '<circle cx="12" cy="12" r="10"/><path d="M12 8v4"/><path d="M12 16h.01"/>',
}


def icon(name: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{_ICON_PATHS[name]}</svg>'
    )


# Farmer-facing presentation of each category. Keys match settings.CATEGORIES,
# which remains the source of truth for which categories exist.
TOPIC_CARDS = {
    "crop_cultivation": ("Crop Cultivation", "Sowing time, seed selection, land preparation and crop care.", "sprout"),
    "pest_disease": ("Pest and Disease Management", "Identifying and controlling pests, diseases and weeds.", "bug"),
    "fertilizer_nutrient": ("Fertilizer and Nutrients", "Soil health, fertilizer doses and nutrient deficiencies.", "flask"),
    "irrigation": ("Irrigation Practices", "Watering schedules, drip and sprinkler systems.", "droplets"),
    "weather_advisory": ("Weather Advisories", "Farming guidance for rainfall, temperature and the season.", "cloud_sun"),
}

# ---------------------------------------------------------------------------
# Search context indicator: what this search was run with, shown above the
# results in the question's language. Presentation only: it reuses the crop
# word list the retriever uses (crops.py) and the user's own selections, and
# never changes what is retrieved. Nothing is guessed: an uncertain value is
# left out. The Hindi and Marathi wording below has not been reviewed by a
# native speaker.
# ---------------------------------------------------------------------------
CONTEXT_TEXT = {
    "en": {"title": "Search context", "language": "Language", "crop": "Crop", "crops": "Crops",
           "topic": "Topic", "selected": "selected filter",
           "note": "From your question and filters. Not every passage is necessarily about these."},
    "hi": {"title": "खोज का संदर्भ", "language": "भाषा", "crop": "फसल", "crops": "फसलें",
           "topic": "विषय", "selected": "चुना गया फ़िल्टर",
           "note": "आपके प्रश्न और चुने गए फ़िल्टर के आधार पर। ज़रूरी नहीं कि हर अंश इन्हीं के बारे में हो।"},
    "mr": {"title": "शोध संदर्भ", "language": "भाषा", "crop": "पीक", "crops": "पिके",
           "topic": "विषय", "selected": "निवडलेला फिल्टर",
           "note": "तुमच्या प्रश्नावर व निवडलेल्या फिल्टरवर आधारित. प्रत्येक उतारा याच विषयाशी संबंधित असेलच असे नाही."},
}
CONTEXT_LANGUAGE_NAMES = {
    "en": {"en": "English", "hi": "Hindi", "mr": "Marathi"},
    "hi": {"en": "अंग्रेज़ी", "hi": "हिन्दी", "mr": "मराठी"},
    "mr": {"en": "इंग्रजी", "hi": "हिंदी", "mr": "मराठी"},
}
# Topic names per display language; English uses topic_label().
CONTEXT_TOPIC_NAMES = {
    "hi": {"crop_cultivation": "फसल की खेती", "pest_disease": "कीट एवं रोग प्रबंधन",
           "fertilizer_nutrient": "उर्वरक एवं पोषक तत्व", "irrigation": "सिंचाई",
           "weather_advisory": "मौसम आधारित सलाह"},
    "mr": {"crop_cultivation": "पीक लागवड", "pest_disease": "कीड व रोग व्यवस्थापन",
           "fertilizer_nutrient": "खते व अन्नद्रव्ये", "irrigation": "सिंचन",
           "weather_advisory": "हवामान आधारित सल्ला"},
}
# Crop names (keys = crops.py tags) per display language. A crop missing here is
# shown with its English name rather than an uncertain translation.
CONTEXT_CROP_NAMES = {
    "hi": {"Cotton": "कपास", "Rice": "धान", "Chickpea": "चना", "Groundnut": "मूंगफली", "Brinjal": "बैंगन",
           "Soybean": "सोयाबीन", "Pearl millet": "बाजरा", "Sorghum": "ज्वार", "Finger millet": "रागी",
           "Foxtail millet": "कंगनी", "Little millet": "कुटकी", "Kodo millet": "कोदो", "Barnyard millet": "सांवा",
           "Sugarcane": "गन्ना", "Wheat": "गेहूं", "Maize": "मक्का", "Onion": "प्याज", "Tomato": "टमाटर",
           "Pigeonpea": "अरहर", "Green gram": "मूंग", "Black gram": "उड़द"},
    "mr": {"Cotton": "कापूस", "Rice": "भात", "Chickpea": "हरभरा", "Groundnut": "भुईमूग", "Brinjal": "वांगी",
           "Soybean": "सोयाबीन", "Pearl millet": "बाजरी", "Sorghum": "ज्वारी", "Finger millet": "नाचणी",
           "Kodo millet": "कोद्रा", "Sugarcane": "ऊस", "Wheat": "गहू", "Maize": "मका", "Onion": "कांदा",
           "Tomato": "टोमॅटो",
           "Pigeonpea": "तूर", "Green gram": "मूग", "Black gram": "उडीद"},
}
# Which question languages each script can confirm. Devanagari cannot tell
# Hindi from Marathi, so for those the selected language is used once the
# script agrees with it.
_SCRIPT_LANGUAGES = {"latin": {"en"}, "devanagari": {"hi", "mr"}}
_SCRIPT_SHARE = 0.75  # A script must make up at least this share of the question's letters


def query_script(query: str) -> str | None:
    """'latin' or 'devanagari' if one clearly dominates the question's letters, else None."""
    devanagari = len(re.findall(r"[ऀ-ॿ]", query))
    latin = len(re.findall(r"[A-Za-z]", query))
    total = devanagari + latin
    if not total:
        return None
    if devanagari >= _SCRIPT_SHARE * total:
        return "devanagari"
    if latin >= _SCRIPT_SHARE * total:
        return "latin"
    return None


def confirmed_query_language(query: str, selected_language: str) -> str | None:
    """The selected question language if the question's script agrees with it, else None (uncertain)."""
    script = query_script(query)
    if script and selected_language in _SCRIPT_LANGUAGES[script]:
        return selected_language
    return None


@dataclass(frozen=True)
class SearchContext:
    display_language: str  # Language of the indicator's labels (English if the query language is uncertain)
    language: str | None  # Confirmed question language, or None if uncertain (then not shown)
    crops: tuple[str, ...]  # Crops named in the question (crops.py), sorted; empty if none
    selected_topic: str | None  # Topic chosen in the Topic filter; None for All topics (no topic is inferred)


def search_context(query: str, selected_language: str, topic: str) -> SearchContext:
    """Context for one search, computed from this search's inputs only (nothing kept between searches)."""
    language = confirmed_query_language(query, selected_language)
    return SearchContext(
        display_language=language or "en",
        language=language,
        crops=tuple(sorted(detect_crops(query))),
        selected_topic=None if topic == ALL_TOPICS else topic,
    )


def search_context_html(context: SearchContext) -> str:
    """The indicator's markup, or "" if there is nothing confirmed to show."""
    lang = context.display_language
    text = CONTEXT_TEXT[lang]
    chips = []
    if context.language:
        name = CONTEXT_LANGUAGE_NAMES[lang][context.language]
        chips.append(f'<span class="ks-chip">{text["language"]}: <b>{escape(name)}</b></span>')
    if context.crops:
        names = ", ".join(CONTEXT_CROP_NAMES.get(lang, {}).get(c, c) for c in context.crops)
        label = text["crops"] if len(context.crops) > 1 else text["crop"]
        chips.append(f'<span class="ks-chip">{label}: <b>{escape(names)}</b></span>')
    if context.selected_topic:
        key = context.selected_topic
        name = CONTEXT_TOPIC_NAMES.get(lang, {}).get(key) or topic_label(key)
        chips.append(f'<span class="ks-chip">{text["topic"]}: <b>{escape(name)}</b> ({text["selected"]})</span>')
    if not chips:
        return ""
    return (
        f'<div class="ks-context" lang="{lang}">'
        f'<span class="ks-context-title">{text["title"]}</span>{"".join(chips)}'
        f'<div class="ks-context-note">{text["note"]}</div>'
        "</div>"
    )


CUSTOM_CSS = """
<style>
:root {
  --ks-green: #1F5132;
  --ks-green-600: #2D6A45;
  --ks-green-50: #E9F1EA;
  --ks-green-100: #D3E4D6;
  --ks-ink: #18261D;
  --ks-ink-2: #3A4A40;
  --ks-muted: #5E6B62;
  --ks-line: #E2DDD0;
  --ks-surface: #FFFFFF;
  --ks-sand: #F3F0E7;
  --ks-amber: #9A6212;
  --ks-amber-50: #FBF3E4;
}
.block-container { max-width: 1120px; padding-top: 1.25rem; padding-bottom: 1.5rem; }

/* Header */
.st-key-ks_header { border-bottom: 1px solid var(--ks-line); padding-bottom: 0.9rem; }
.ks-brand { display: flex; align-items: center; gap: 0.75rem; }
.ks-logo { width: 42px; height: 42px; border-radius: 12px; background: var(--ks-green); color: #fff;
           display: grid; place-items: center; flex-shrink: 0; }
.ks-logo svg { width: 22px; height: 22px; }
.ks-brand-name { font-size: 1.3rem; font-weight: 700; color: var(--ks-ink); line-height: 1.15; letter-spacing: -0.01em; }
.ks-brand-tag { font-size: 0.82rem; color: var(--ks-muted); line-height: 1.3; }
.ks-nav { display: flex; justify-content: flex-end; gap: 1.75rem; }
.ks-nav a { color: var(--ks-ink-2) !important; text-decoration: none !important; font-weight: 500; font-size: 0.95rem; }
.ks-nav a:hover { color: var(--ks-green) !important; }

/* Hero */
.ks-hero { text-align: center; padding: 3.25rem 0 2rem; }
.ks-eyebrow { display: inline-flex; align-items: center; gap: 0.45rem; background: var(--ks-green-50);
              color: var(--ks-green); border: 1px solid var(--ks-green-100); border-radius: 999px;
              padding: 0.35rem 0.9rem; font-size: 0.85rem; font-weight: 600; }
.ks-eyebrow svg { width: 15px; height: 15px; }
.ks-h1 { font-size: clamp(2.3rem, 5.2vw, 3.7rem); font-weight: 700; color: var(--ks-ink);
         letter-spacing: -0.03em; line-height: 1.08; margin: 1.25rem 0 0.6rem; }
.ks-hero-sub { font-size: clamp(1.2rem, 2.4vw, 1.55rem); font-weight: 600; color: var(--ks-green); margin: 0; }
.ks-hero-desc { max-width: 640px; margin: 1rem auto 0; font-size: 1.07rem; line-height: 1.65; color: var(--ks-ink-2); }

/* Search card */
.st-key-ks_search { background: var(--ks-surface); border: 1px solid var(--ks-line); border-radius: 20px;
                    padding: 1.6rem 1.75rem 1.4rem; max-width: 880px; margin: 0 auto;
                    box-shadow: 0 18px 40px -24px rgba(31, 81, 50, 0.35); }
.st-key-ks_search [data-testid="stTextInput"] input { font-size: 1.08rem; min-height: 3.1rem; }
.st-key-ks_search [data-testid="stFormSubmitButton"] button { min-height: 3.1rem; font-weight: 600; font-size: 1rem; }
.st-key-ks_search label p { font-weight: 600; color: var(--ks-ink-2); }

/* Section headings */
.ks-section-head { margin: 3.25rem 0 1.1rem; }
.ks-kicker { font-size: 0.78rem; font-weight: 700; letter-spacing: 0.09em; text-transform: uppercase; color: var(--ks-green-600); }
.ks-section-title { font-size: 1.6rem; font-weight: 700; color: var(--ks-ink); letter-spacing: -0.02em; margin-top: 0.2rem; }

/* Topic cards (containers keyed ks_topic_* / ks_topicsel_* when selected) */
[class*="st-key-ks_topic"] { background: var(--ks-surface); border: 1px solid var(--ks-line); border-radius: 16px;
                             padding: 1.15rem 1.1rem 0.5rem; height: 100%;
                             transition: border-color 0.15s ease, box-shadow 0.15s ease; }
[class*="st-key-ks_topic"]:hover { border-color: var(--ks-green-100); box-shadow: 0 10px 24px -18px rgba(31, 81, 50, 0.45); }
[class*="st-key-ks_topicsel_"] { border-color: var(--ks-green); box-shadow: 0 0 0 1px var(--ks-green) inset; }
.ks-icon { width: 44px; height: 44px; border-radius: 12px; background: var(--ks-green-50); color: var(--ks-green);
           display: grid; place-items: center; margin-bottom: 0.85rem; }
.ks-icon svg { width: 22px; height: 22px; }
.ks-topic-title { font-size: 1rem; font-weight: 650; color: var(--ks-ink); line-height: 1.3; min-height: 2.6em; }
.ks-topic-desc { font-size: 0.88rem; color: var(--ks-muted); line-height: 1.5; margin-top: 0.35rem; min-height: 6em; }

/* Results */
.ks-empty { background: var(--ks-sand); border-radius: 16px; padding: 2.5rem 1.5rem; text-align: center; }
.ks-empty .ks-icon { margin: 0 auto 0.9rem; background: var(--ks-surface); }
.ks-empty-title { font-size: 1.1rem; font-weight: 650; color: var(--ks-ink); }
.ks-empty-text { max-width: 520px; margin: 0.4rem auto 0; color: var(--ks-muted); line-height: 1.6; }
.ks-notice { display: flex; gap: 1rem; align-items: flex-start; background: var(--ks-surface);
             border: 1px solid var(--ks-line); border-left: 4px solid var(--ks-green);
             border-radius: 16px; padding: 1.3rem 1.5rem; }
.ks-notice .ks-icon { margin: 0; }
.ks-notice-warn { border-left-color: var(--ks-amber); }
.ks-notice-warn .ks-icon { background: var(--ks-amber-50); color: var(--ks-amber); }
.ks-notice-title { font-size: 1.08rem; font-weight: 650; color: var(--ks-ink); }
.ks-notice-text { color: var(--ks-ink-2); line-height: 1.6; margin-top: 0.25rem; }
.ks-chips { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.85rem; }
.ks-chip { background: var(--ks-sand); border-radius: 999px; padding: 0.3rem 0.8rem; font-size: 0.86rem; color: var(--ks-ink-2); }
.ks-chip b { color: var(--ks-ink); font-weight: 600; }

/* Search context indicator (above the results) */
.ks-context { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem; margin-bottom: 0.6rem; }
.ks-context-title { font-size: 0.78rem; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase;
                    color: var(--ks-green-600); margin-right: 0.15rem; }
.ks-context .ks-chip { background: var(--ks-green-50); border: 1px solid var(--ks-green-100); }
.ks-context-note { flex-basis: 100%; font-size: 0.8rem; color: var(--ks-muted); }

/* Result cards */
.ks-summary { margin-bottom: 1rem; }
.ks-summary .ks-chips { margin-top: 0; }
.ks-result { background: var(--ks-surface); border: 1px solid var(--ks-line); border-radius: 16px;
             padding: 1.25rem 1.5rem; margin-bottom: 1rem; }
.ks-result-head { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem; margin-bottom: 0.85rem; }
.ks-rank { width: 30px; height: 30px; border-radius: 999px; background: var(--ks-green); color: #fff;
           display: grid; place-items: center; font-weight: 700; font-size: 0.9rem; flex-shrink: 0; }
.ks-tag { background: var(--ks-sand); border-radius: 999px; padding: 0.25rem 0.75rem; font-size: 0.84rem; color: var(--ks-ink-2); }
.ks-tag b { color: var(--ks-ink); font-weight: 600; }
.ks-tag-cross { background: var(--ks-green-50); color: var(--ks-green); border: 1px solid var(--ks-green-100); }
.ks-passage { font-size: 1.02rem; line-height: 1.7; color: var(--ks-ink); border-left: 3px solid var(--ks-green-100);
              padding: 0.1rem 0 0.1rem 1rem; overflow-wrap: anywhere; }
.ks-result-warn { display: flex; gap: 0.5rem; align-items: flex-start; background: var(--ks-amber-50); color: var(--ks-amber);
                  border-radius: 10px; padding: 0.6rem 0.8rem; margin-top: 0.9rem; font-size: 0.88rem; line-height: 1.5; }
.ks-result-warn svg { width: 16px; height: 16px; flex-shrink: 0; margin-top: 0.15rem; }
.ks-source { background: var(--ks-sand); border-radius: 12px; padding: 0.85rem 1rem; margin-top: 0.9rem; font-size: 0.9rem;
             color: var(--ks-ink-2); line-height: 1.55; }
.ks-source-label { font-size: 0.72rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--ks-green-600); }
.ks-source-title { font-weight: 650; color: var(--ks-ink); margin: 0.15rem 0 0.2rem; }
.ks-source a { color: var(--ks-green) !important; font-weight: 600; }
.ks-topic-count { font-size: 0.8rem; font-weight: 600; color: var(--ks-green-600); margin-top: 0.5rem; }
.ks-topic-count-none { color: var(--ks-amber); }

/* Library coverage */
.ks-coverage { background: var(--ks-surface); border: 1px solid var(--ks-line); border-radius: 16px; padding: 1.25rem 1.5rem; }
.ks-coverage-row { color: var(--ks-ink-2); line-height: 1.6; margin-bottom: 0.6rem; }
.ks-coverage-row b { color: var(--ks-ink); }
.ks-doc-list { margin: 0.25rem 0 0; padding-left: 1.1rem; color: var(--ks-ink-2); line-height: 1.6; font-size: 0.92rem; }

/* Footer */
.ks-footer { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 1rem 2rem;
             border-top: 1px solid var(--ks-line); margin-top: 3.5rem; padding-top: 1.5rem; }
.ks-footer .ks-logo { width: 34px; height: 34px; border-radius: 10px; }
.ks-footer .ks-logo svg { width: 18px; height: 18px; }
.ks-footer-note { max-width: 560px; font-size: 0.86rem; color: var(--ks-muted); line-height: 1.6; }

@media (max-width: 640px) {
  .ks-nav { display: none; }
  .ks-hero { padding: 2rem 0 1.25rem; }
  .st-key-ks_search { padding: 1.1rem 1rem 1rem; }
  .ks-section-head { margin-top: 2.5rem; }
  .ks-notice { padding: 1.1rem; }
  .ks-result { padding: 1rem; }
  .ks-topic-title, .ks-topic-desc { min-height: 0; }
}
</style>
"""


def html(markup: str) -> None:
    """Render trusted, static HTML.

    Lines are joined so Markdown never treats indented HTML as a code block.
    Any user-provided text must be passed through `escape` before use here.
    """
    st.markdown(" ".join(line.strip() for line in markup.splitlines() if line.strip()), unsafe_allow_html=True)


def topic_label(key: str) -> str:
    if key == ALL_TOPICS:
        return "All topics"
    return TOPIC_CARDS.get(key, (settings.CATEGORIES[key],))[0]


def language_label(code: str | None) -> str:
    if not code:
        return "Not recorded"
    return settings.SUPPORTED_LANGUAGES.get(code, code)


def plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


# ---------------------------------------------------------------------------
# Index and retriever: loaded once per server process, shared by all sessions.
# Nothing here embeds passages; vectors come from the persisted index.
# Failures are not cached, so a fixed index or API key is picked up on retry.
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Loading the document library...")
def get_store() -> VectorStore:
    return VectorStore.load(settings.INDEX_DIR)


@st.cache_resource(show_spinner=False)
def get_catalog() -> dict:
    return build_catalog(get_store().records)


@st.cache_resource(show_spinner=False)
def get_retriever() -> Retriever:
    return load_retriever(store=get_store())


def catalog_or_none() -> dict | None:
    """The dataset catalog, or None if the index is not available."""
    try:
        return get_catalog()
    except VectorStoreError:
        return None


def topic_option_label(key: str) -> str:
    label = topic_label(key)
    catalog = catalog_or_none()
    if key != ALL_TOPICS and catalog is not None and catalog["topics"].get(key, 0) == 0:
        return f"{label} (no sources yet)"
    return label


# ---------------------------------------------------------------------------
# State and callbacks
# The language appears in the header and in the search card; both widgets are
# kept in sync. Topic cards set the search card's topic selector.
# ---------------------------------------------------------------------------
def init_state() -> None:
    st.session_state.setdefault("header_language", settings.DEFAULT_LANGUAGE)
    st.session_state.setdefault("search_language", settings.DEFAULT_LANGUAGE)
    st.session_state.setdefault("topic", ALL_TOPICS)


def _language_from_header() -> None:
    st.session_state.search_language = st.session_state.header_language


def _language_from_search() -> None:
    st.session_state.header_language = st.session_state.search_language


def _select_topic(key: str) -> None:
    st.session_state.topic = key


# ---------------------------------------------------------------------------
# Page sections
# ---------------------------------------------------------------------------
def render_header() -> None:
    with st.container(key="ks_header"):
        brand, nav, lang = st.columns([5, 4, 2], vertical_alignment="center")
        with brand:
            html(f"""
                <div class="ks-brand">
                  <div class="ks-logo">{icon("leaf")}</div>
                  <div>
                    <div class="ks-brand-name">{settings.APP_NAME}</div>
                    <div class="ks-brand-tag">{settings.APP_TAGLINE}</div>
                  </div>
                </div>
            """)
        with nav:
            html("""
                <nav class="ks-nav">
                  <a href="#search">Search</a>
                  <a href="#topics">Topics</a>
                  <a href="#about">About</a>
                </nav>
            """)
        with lang:
            st.selectbox(
                "Language",
                options=list(settings.SUPPORTED_LANGUAGES),
                format_func=settings.SUPPORTED_LANGUAGES.get,
                key="header_language",
                on_change=_language_from_header,
                label_visibility="collapsed",
            )


def render_hero() -> None:
    html(f"""
        <section class="ks-hero">
          <span class="ks-eyebrow">{icon("shield")} Agricultural knowledge search</span>
          <div class="ks-h1">Knowledge for every farmer.</div>
          <div class="ks-hero-sub">In your language. From trusted sources.</div>
          <div class="ks-hero-desc">
            Ask a farming question in English, Hindi or Marathi. KisanSetu searches
            trusted agricultural publications and shows you the original passages,
            together with where they came from, so you always know the source.
          </div>
        </section>
    """)


def render_search() -> tuple[bool, str, str, str]:
    """Render the search card. Returns (submitted, query, language, topic)."""
    html('<div id="search"></div>')
    with st.container(key="ks_search"):
        with st.form("search_form", border=False):
            query_col, button_col = st.columns([5, 1.2], vertical_alignment="bottom")
            with query_col:
                query = st.text_input(
                    "What would you like to know?",
                    placeholder="For example: When should wheat be sown?",
                    max_chars=500,
                )
            with button_col:
                submitted = st.form_submit_button(
                    "Search",
                    type="primary",
                    icon=":material/search:",
                    width="stretch",
                    on_click=_language_from_search,
                )

            lang_col, topic_col = st.columns(2)
            with lang_col:
                language = st.selectbox(
                    "Language of your question",
                    options=list(settings.SUPPORTED_LANGUAGES),
                    format_func=settings.SUPPORTED_LANGUAGES.get,
                    key="search_language",
                )
            with topic_col:
                topic = st.selectbox(
                    "Topic",
                    options=[ALL_TOPICS, *settings.CATEGORIES],
                    format_func=topic_option_label,
                    key="topic",
                )

    return submitted, query.strip(), language, topic


def render_topics() -> None:
    html("""
        <div id="topics" class="ks-section-head">
          <div class="ks-kicker">Browse by topic</div>
          <div class="ks-section-title">What do you need help with?</div>
        </div>
    """)
    catalog = catalog_or_none()
    columns = st.columns(len(settings.CATEGORIES))
    for column, key in zip(columns, settings.CATEGORIES):
        title, description, icon_name = TOPIC_CARDS.get(key, (settings.CATEGORIES[key], "", "leaf"))
        selected = st.session_state.topic == key
        count = ""
        if catalog is not None:
            n = catalog["topics"].get(key, 0)
            count = (f'<div class="ks-topic-count">{plural(n, "passage")} in the library</div>' if n
                     else '<div class="ks-topic-count ks-topic-count-none">No sources in the library yet</div>')
        with column, st.container(key=f"ks_topicsel_{key}" if selected else f"ks_topic_{key}"):
            html(f"""
                <div class="ks-icon">{icon(icon_name)}</div>
                <div class="ks-topic-title">{title}</div>
                <div class="ks-topic-desc">{description}</div>
                {count}
            """)
            st.button(
                "Selected" if selected else "Choose topic",
                key=f"topic_btn_{key}",
                type="tertiary",
                icon=":material/check:" if selected else ":material/arrow_forward:",
                icon_position="right",
                on_click=_select_topic,
                args=(key,),
                disabled=selected,
            )


def notice(kind: str, icon_name: str, title: str, body: str, chips: str = "") -> None:
    html(f"""
        <div class="ks-notice ks-notice-{kind}">
          <div class="ks-icon">{icon(icon_name)}</div>
          <div>
            <div class="ks-notice-title">{title}</div>
            <div class="ks-notice-text">{body}</div>
            {chips}
          </div>
        </div>
    """)


def search_chips(query: str, language: str, topic: str, extra: str = "") -> str:
    return (
        '<div class="ks-chips">'
        f'<span class="ks-chip">Question: <b>{escape(query)}</b></span>'
        f'<span class="ks-chip">Language: <b>{escape(language_label(language))}</b></span>'
        f'<span class="ks-chip">Topic: <b>{escape(topic_label(topic))}</b></span>'
        f"{extra}"
        "</div>"
    )


def result_card(result: SearchResult, query_language: str) -> str:
    """One retrieved passage with its source. Every value is escaped; the
    passage is shown verbatim (line breaks kept), never translated."""
    tags = [f'<span class="ks-tag">Original language: <b>{escape(language_label(result.language))}</b></span>']
    if result.language and result.language != query_language:
        tags.append('<span class="ks-tag ks-tag-cross">Found across languages</span>')
    if result.categories:
        topics = ", ".join(topic_label(k) if k in settings.CATEGORIES else k for k in result.categories)
        tags.append(f'<span class="ks-tag">Topic: <b>{escape(topics)}</b></span>')

    passage = escape(result.text).replace("\n", "<br>")
    warning = ""
    if result.extraction_note:
        warning = (
            f'<div class="ks-result-warn">{icon("alert")}<div><b>Text may contain errors.</b> '
            f"{escape(result.extraction_note)} Please check the original PDF page before acting on it.</div></div>"
        )

    meta = [escape(result.institution or "Institution not recorded")]
    if result.publication_year:
        meta.append(f"Published {result.publication_year}")
    if result.page:
        meta.append(f"PDF page {result.page}")
    details = []
    if result.section:
        details.append(f"<div>Section in the document: <b>{escape(result.section)}</b></div>")
    if result.file_name:
        details.append(f"<div>File: {escape(result.file_name)}</div>")
    url = result.source_url or ""
    if url.startswith(("https://", "http://")):
        details.append(f'<div><a href="{escape(url, quote=True)}" target="_blank" rel="noopener">Open the original source</a></div>')

    return f"""
        <div class="ks-result">
          <div class="ks-result-head"><span class="ks-rank">{result.rank}</span>{"".join(tags)}</div>
          <div class="ks-passage" lang="{escape(result.language or "", quote=True)}">{passage}</div>
          {warning}
          <div class="ks-source">
            <div class="ks-source-label">Source</div>
            <div class="ks-source-title">{escape(result.title or "Title not recorded")}</div>
            <div>{" · ".join(meta)}</div>
            {"".join(details)}
          </div>
        </div>
    """


def render_ranking_details(response: SearchResponse) -> None:
    """Scores for reviewers. They order this one search; they are not confidence."""
    with st.expander("How these results were ranked"):
        st.caption(
            "Param 2 similarity compares the meaning of your question and of the passage. "
            + ("Keyword match counts shared words, for passages in your question's language only. "
               "Ranking score combines the two. " if response.keyword_matching else
               "No passages in your question's language are indexed, so ranking uses Param 2 similarity only. ")
            + "These numbers only compare passages within this search. They are not a measure "
            "of confidence or correctness."
        )
        st.table([
            {
                "Rank": r.rank,
                "Document": r.title or r.doc_id,
                "PDF page": r.page,
                "Language": language_label(r.language),
                "Param 2 similarity": f"{r.similarity:.3f}",
                "Keyword match": "-" if r.keyword_score is None else f"{r.keyword_score:.2f}",
                "Ranking score": f"{r.score:.3f}",
            }
            for r in response.results
        ])


def handle_search(query: str, language: str, topic: str) -> None:
    """Respond to a search request: the UI's single call into retrieval."""
    if not query:
        notice("warn", "alert", "Please type your question",
               "Write your farming question in the search box above, then press Search.")
        return

    try:
        catalog = get_catalog()
    except VectorStoreError:
        notice("warn", "alert", "The document library is not ready",
               "The search index has not been built on this computer, so there is nothing to search yet. "
               "Build it with <b>python scripts/build_index.py</b>, then search again.",
               search_chips(query, language, topic))
        return

    topic_key = None if topic == ALL_TOPICS else topic
    if topic_key and catalog["topics"].get(topic_key, 0) == 0:
        notice("warn", "alert", "No sources for this topic yet",
               f"The library does not contain any documents about {escape(topic_label(topic_key))} yet, "
               "so KisanSetu has no passages to show. Choose <b>All topics</b> to search every document.",
               search_chips(query, language, topic))
        return

    try:
        with st.spinner("Searching trusted sources..."):
            response = get_retriever().search(query, top_k=settings.TOP_K, language=language, topic=topic_key)
    except Param2Error:
        notice("warn", "alert", "The search service is not responding",
               "KisanSetu could not reach the BharatGen Param 2 service that understands your question. "
               "Please try again in a minute.",
               search_chips(query, language, topic))
        return
    except ValueError as exc:
        notice("warn", "alert", "This search could not be run", escape(str(exc)), search_chips(query, language, topic))
        return

    context = search_context_html(search_context(query, language, topic))
    if context:
        html(context)

    seconds = response.total_latency_ms / 1000
    timing = (f'<span class="ks-chip">Search time: <b>{seconds:.2f} s</b> '
              f"(Param 2 {response.embedding_latency_ms:.0f} ms, ranking {response.search_latency_ms:.0f} ms)</span>")
    html(f'<div class="ks-summary">{search_chips(query, language, topic, timing)}</div>')

    if catalog["languages"].get(language, 0) == 0:
        name = escape(language_label(language))
        notice("info", "book", f"No {name} documents in the library yet",
               f"Your question was matched by meaning to passages in other languages. "
               "They are shown in their original language, without translation.")
        html('<div style="height:1rem"></div>')

    if not response.results:
        notice("warn", "alert", "No passages found",
               "No indexed passage matched this search. Try other words or choose All topics.")
        return

    for result in response.results:
        html(result_card(result, language))
    render_ranking_details(response)


def render_results(submitted: bool, query: str, language: str, topic: str) -> None:
    html("""
        <div id="results" class="ks-section-head">
          <div class="ks-kicker">Results</div>
          <div class="ks-section-title">Trusted passages</div>
        </div>
    """)
    if submitted:
        handle_search(query, language, topic)
        return

    html(f"""
        <div class="ks-empty">
          <div class="ks-icon">{icon("book")}</div>
          <div class="ks-empty-title">Your results will appear here</div>
          <div class="ks-empty-text">
            Ask a question above. Each result is a passage from a published source,
            shown with the organisation and document it came from.
          </div>
        </div>
    """)


def render_coverage() -> None:
    """What the library actually contains, derived from the loaded index."""
    catalog = catalog_or_none()
    if catalog is None:
        return
    docs = catalog["documents"]
    languages = []
    for code, n in catalog["languages"].items():
        n_docs = sum(1 for d in docs if d["language"] == code)
        label = escape(language_label(code))
        languages.append(f"<b>{label}</b>: {plural(n_docs, 'document')}, {plural(n, 'passage')}" if n
                         else f"<b>{label}</b>: no documents yet (questions are matched to other languages)")
    topics = [f"{escape(topic_label(k))}: {n if n else 'none yet'}" for k, n in catalog["topics"].items()]
    topics.append(f"No topic: {catalog['untagged_chunks']}")
    crops = ", ".join(escape(c) for c in catalog["crops"]) or "none"
    general = sum(1 for d in docs if not d["crops"])
    def doc_item(d: dict) -> str:
        parts = [f"<b>{escape(d['title'] or d['doc_id'])}</b>", escape(d["institution"] or "Institution not recorded")]
        if d["publication_year"]:
            parts.append(str(d["publication_year"]))
        parts += [escape(language_label(d["language"])), plural(d["chunks"], "passage")]
        return f"<li>{' · '.join(parts)}</li>"

    doc_items = "".join(doc_item(d) for d in docs)
    html(f"""
        <div id="library" class="ks-section-head">
          <div class="ks-kicker">What we search</div>
          <div class="ks-section-title">The document library</div>
        </div>
        <div class="ks-coverage">
          <div class="ks-coverage-row">{plural(len(docs), 'document')}, {plural(catalog['chunk_count'], 'passage')}.</div>
          <div class="ks-coverage-row">Document languages: {" · ".join(languages)}</div>
          <div class="ks-coverage-row">Passages per topic: {" · ".join(topics)}</div>
          <div class="ks-coverage-row">Crop-specific guides: <b>{crops}</b>{
              f". {plural(general, 'other document')} cover many crops and are not tagged by crop" if general else ""}.</div>
          <ul class="ks-doc-list">{doc_items}</ul>
        </div>
    """)


def render_footer() -> None:
    html(f"""
        <div id="about" class="ks-footer">
          <div class="ks-brand">
            <div class="ks-logo">{icon("leaf")}</div>
            <div>
              <div class="ks-brand-name" style="font-size:1.05rem">{settings.APP_NAME}</div>
              <div class="ks-brand-tag">Bridging farmers and trusted agricultural knowledge</div>
            </div>
          </div>
          <div class="ks-footer-note">
            {settings.APP_NAME} shows passages from published sources and does not create
            farming advice of its own. Always check the original source, and confirm
            recommendations with your local Krishi Vigyan Kendra or agriculture officer.
          </div>
        </div>
    """)


def main() -> None:
    st.set_page_config(
        page_title=f"{settings.APP_NAME} | Agricultural Knowledge Search",
        page_icon="🌾",
        layout="wide",
    )
    st.html(CUSTOM_CSS)
    init_state()

    render_header()
    render_hero()
    submitted, query, language, topic = render_search()
    # Results sit directly under the search card so feedback is visible
    # without scrolling past the topic cards.
    render_results(submitted, query, language, topic)
    render_topics()
    render_coverage()
    render_footer()


if __name__ == "__main__":
    main()
