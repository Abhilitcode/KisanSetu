"""Crop names in a question (no model, a fixed word list).

Passages carry crop tags only where the registry lists them (`crops`: a whole
crop-specific document, or a chapter of a multi-crop manual). This module finds
which crops a question names, so the retriever can leave out passages tagged
ONLY with crops the question does not name (see Retriever and settings.CROP_FILTER).
Untagged passages (university recommendations covering many crops) are always kept.

The lexicon has two parts, used the same way:
- crops that passages are tagged with (keys = the tags exactly as in the registry);
- major crops that no passage is tagged with yet (sugarcane, wheat, onion, ...).
  A question naming only such a crop keeps only untagged passages, because every
  tagged passage is about another crop. If a document is later tagged with one of
  these names, it is matched automatically.

Matching rules (kept strict on purpose, to avoid false matches):

- English and other Latin-script terms match whole words only, case-insensitive,
  with an optional plural "s"/"es" ("chickpeas"). Spaces or hyphens may separate
  the words of a multi-word term ("pearl-millet").
- Devanagari terms must start a word and may carry a case ending
  ("कपाशीवरील", "भाताच्या"), but must not run on into a conjunct or take a nukta:
  "धान" (paddy) does not match "धान्य" (grain).
- Listed look-alike words never count (EXCLUDED_WORDS: "ऊसर", barren land, is not "ऊस").
- When terms overlap, the longest one wins: "छोटी कंगनी" (browntop millet)
  does not also count as "कंगनी" (foxtail millet); "मूंगफली" (groundnut) is not "मूंग".
- Ambiguous words are left out rather than guessed: bare "gram" (also in "green
  gram", "black gram", "gram pod borer" and grams as a unit), Marathi "वारी"
  and "वरई" (local names used for more than one millet), Hindi "सोया" (also
  "slept"), "मका" (prefix of "मकान", house), "नरमा" (prefix of "नरमाई"), "corn".
  A missed crop only means no filtering, which is the safe failure.
"""

from __future__ import annotations

import re
import unicodedata

CROP_TERMS: dict[str, tuple[str, ...]] = {
    "Cotton": ("cotton", "kapas", "कपास", "कपाशी", "कापूस", "कापस"),  # कापस: oblique stem (कापसाच्या)
    "Rice": ("rice", "paddy", "धान", "चावल", "भात"),
    "Chickpea": ("chickpea", "chick pea", "bengal gram", "chana", "चना", "चने", "हरभरा", "हरभऱ्या", "हरबरा"),
    "Groundnut": ("groundnut", "peanut", "मूंगफली", "मूँगफली", "भुईमूग", "भुईमुग"),  # भुईमुग: oblique (भुईमुगाच्या)
    "Brinjal": ("brinjal", "eggplant", "aubergine", "बैंगन", "वांगी", "वांगे", "वांग्या"),
    "Soybean": ("soybean", "soyabean", "soya bean", "soy bean", "soya", "soy", "सोयाबीन"),
    "Pearl millet": ("pearl millet", "bajra", "bajri", "बाजरा", "बाजरे", "बाजरी"),
    "Sorghum": ("sorghum", "jowar", "jowari", "ज्वार", "जवार", "जुआर"),
    "Finger millet": ("finger millet", "ragi", "nachni", "nagli", "रागी", "मंडुआ", "मडुआ", "मंडुवा",
                      "नाचणी", "नाचनी", "नागली"),
    "Foxtail millet": ("foxtail millet", "kangni", "कंगनी", "काकुन", "राळा"),
    "Little millet": ("little millet", "kutki", "कुटकी"),
    "Proso millet": ("proso millet", "चेना"),
    "Kodo millet": ("kodo millet", "kodo", "कोदो", "कोदों", "कोद्रा", "कोदरा"),
    "Barnyard millet": ("barnyard millet", "sanwa", "सावां", "सांवा", "झंगोरा", "भगर"),
    "Browntop millet": ("browntop millet", "brown top millet", "browntop", "छोटी कंगनी"),
    "Fonio": ("fonio",),
    "Teff": ("teff",),
    "Job’s tear": ("job's tears", "job's tear", "adlay"),
    # Not tagged in any document yet (see module docstring).
    "Sugarcane": ("sugarcane", "sugar cane", "गन्ना", "गन्ने", "गन्नों", "ऊस", "उसा"),  # उसा: Marathi oblique (उसाच्या)
    "Wheat": ("wheat", "गेहूं", "गेहूँ", "गहू"),
    "Maize": ("maize", "मक्का"),
    "Onion": ("onion", "प्याज", "कांदा", "कांद्या"),
    "Tomato": ("tomato", "टमाटर", "टोमॅटो"),
    "Pigeonpea": ("pigeonpea", "pigeon pea", "red gram", "redgram", "tur", "arhar", "अरहर", "तूर", "तुअर", "तुरी"),
    "Green gram": ("green gram", "greengram", "moong", "मूंग", "मूग"),
    "Black gram": ("black gram", "blackgram", "urad", "उड़द", "उडद", "उडीद"),
}

# Words that start like a crop term but are something else.
EXCLUDED_WORDS: tuple[str, ...] = ("ऊसर",)

_DEVANAGARI = "ऀ-ॿ"
_VIRAMA_OR_NUKTA = "़्"


def _normalise(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold().replace("’", "'")


def _term_pattern(term: str) -> str:
    term = _normalise(term)
    if re.search(f"[{_DEVANAGARI}]", term):
        return rf"(?<![\w{_DEVANAGARI}]){re.escape(term)}(?![{_VIRAMA_OR_NUKTA}])"
    body = r"[\s\-]+".join(re.escape(word) for word in term.split())
    return rf"(?<![\w{_DEVANAGARI}]){body}(?:e?s)?(?![\w{_DEVANAGARI}])"


_EXCLUDED = tuple(_normalise(word) for word in EXCLUDED_WORDS)

# (compiled pattern, crop), longest term first.
_PATTERNS: list[tuple[re.Pattern, str]] = sorted(
    ((re.compile(_term_pattern(term)), crop) for crop, terms in CROP_TERMS.items() for term in terms),
    key=lambda item: -len(item[0].pattern),
)


def detect_crops(query: str) -> frozenset[str]:
    """Crops named in `query` (empty if none). Longest match wins where terms overlap."""
    text = _normalise(query)
    matches = [(m.start(), m.end(), crop) for pattern, crop in _PATTERNS for m in pattern.finditer(text)
               if not any(text.startswith(word, m.start()) for word in _EXCLUDED)]
    matches.sort(key=lambda m: (-(m[1] - m[0]), m[0]))
    taken: list[tuple[int, int]] = []
    found = set()
    for start, end, crop in matches:
        if any(start < t_end and t_start < end for t_start, t_end in taken):
            continue
        taken.append((start, end))
        found.add(crop)
    return frozenset(found)
