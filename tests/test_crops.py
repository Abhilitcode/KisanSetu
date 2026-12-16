"""Crop-name detection in questions (src/retrieval/crops.py): English, Hindi, Marathi and edge cases."""

import json

import pytest

from config import settings
from src.retrieval.crops import CROP_TERMS, detect_crops


@pytest.mark.parametrize("query, crops", [
    # English, whole words, plural, case, hyphen
    ("How to control stem fly in soybean?", {"Soybean"}),
    ("Pink bollworm in COTTON", {"Cotton"}),
    ("Pod borer of chickpeas", {"Chickpea"}),
    ("Bengal gram wilt", {"Chickpea"}),
    ("Pearl-millet sowing time", {"Pearl millet"}),
    ("Rice blast and paddy stem borer", {"Rice"}),
    ("Fertilizer dose for kodo millet", {"Kodo millet"}),
    ("Job’s tears cultivation", {"Job’s tear"}),
    # Hindi
    ("सोयाबीन में तना मक्खी का नियंत्रण", {"Soybean"}),
    ("कपास में गुलाबी सुंडी", {"Cotton"}),
    ("धान में झोंका रोग", {"Rice"}),
    ("चने में फली छेदक", {"Chickpea"}),
    ("रागी में ब्लास्ट रोग", {"Finger millet"}),
    ("सावां में खरपतवार", {"Barnyard millet"}),
    # Marathi, with case endings attached
    ("कपाशीवरील गुलाबी बोंडअळी", {"Cotton"}),
    ("भातावरील करपा रोग", {"Rice"}),
    ("हरभऱ्यावरील घाटेअळी", {"Chickpea"}),
    ("भुईमूगावरील टिक्का रोग", {"Groundnut"}),
    ("वांग्यावरील शेंडे व फळ पोखरणारी अळी", {"Brinjal"}),
    ("बीटी कापसाच्या जोड ओळीत", {"Cotton"}),  # Oblique stem of कापूस
    ("भुईमुगाच्या शेंगा", {"Groundnut"}),
    # Several crops
    ("Intercropping soybean with cotton", {"Soybean", "Cotton"}),
    ("ज्वार और बाजरा की बुआई", {"Sorghum", "Pearl millet"}),
    # Crops no passage is tagged with yet
    ("Weed control in sugarcane", {"Sugarcane"}),
    ("ऊस पिकातील तणांचे नियंत्रण", {"Sugarcane"}),
    ("उसातील हुमणी", {"Sugarcane"}),
    ("गन्ने में खरपतवार", {"Sugarcane"}),
    ("तूर आणि सोयाबीन आंतरपीक", {"Pigeonpea", "Soybean"}),
    ("Thrips in onion", {"Onion"}),
    ("Green gram and black gram yellow mosaic", {"Green gram", "Black gram"}),  # Not chickpea ("gram")
    ("मूंगफली में टिक्का रोग", {"Groundnut"}),  # Longest match: not also मूंग (green gram)
])
def test_detects_crops(query, crops):
    assert detect_crops(query) == crops


@pytest.mark.parametrize("query", [
    "ऊसर भूमि का सुधार",  # Barren land, not sugarcane (EXCLUDED_WORDS)
    "मकान के पास खेत",  # "मका" is not in the lexicon (prefix of मकान)
    "How many pheromone traps per hectare?",
    "Apply 2 gram per litre of water",  # Bare "gram" is ambiguous: never a crop
    "Price of seed",  # "rice" inside a word
    "Cottonseed cake as manure",  # "cotton" inside a word
    "धान्य साठवणूक",  # "धान्य" (grain) is not "धान" (paddy)
    "millet processing",  # Millets in general: no specific crop
    "",
])
def test_ignores_non_crop_words(query):
    assert detect_crops(query) == frozenset()


def test_longest_match_wins_for_overlapping_names():
    assert detect_crops("छोटी कंगनी की खेती") == {"Browntop millet"}  # Not also foxtail (कंगनी)
    assert detect_crops("कंगनी की खेती") == {"Foxtail millet"}
    assert detect_crops("pearl millet and finger millet") == {"Pearl millet", "Finger millet"}


def _registry_crop_tags(path):
    tags = set()
    for entry in json.loads(path.read_text(encoding="utf-8"))["documents"].values():
        tags.update(entry.get("crops") or ())
        for chapter in entry.get("chapters") or ():
            tags.update(chapter.get("crops") or ())
    return tags


def test_every_registry_crop_tag_can_be_detected():
    # A tag the lexicon does not know could never be matched by a question.
    tags = _registry_crop_tags(settings.DOCUMENT_REGISTRY)
    for name in ("experimental_documents.json", "experimental_documents_croptags.json"):
        if (settings.METADATA_DIR / name).exists():
            tags |= _registry_crop_tags(settings.METADATA_DIR / name)
    assert tags <= set(CROP_TERMS), sorted(tags - set(CROP_TERMS))
