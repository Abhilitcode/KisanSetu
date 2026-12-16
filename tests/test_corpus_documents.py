"""Regression tests on the real candidate documents (dry-run results of 2026-12-17).

The 13 English candidates are still in data/corpus_staging (not yet in data/raw; listed in
data/metadata/staging_corpus.json). Each is loaded
with the registry entry of the path it will have under data/raw, exactly as load_all() would,
including the exclusion check. Skipped when the PDFs are absent (they are not in git).
"""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from config import settings
from src.ingestion.chunking import _item_pattern, chunk_document
from src.ingestion.document_loader import (build_document_info, file_sha256, find_exclusion, load_all,
                                           load_document, load_exclusions, load_registry)

STAGING = settings.DATA_DIR / "corpus_staging"
# Planned path under data/raw (registry key) -> staged file, from the staging manifest
PLANNED = json.loads((settings.METADATA_DIR / "staging_corpus.json").read_text(encoding="utf-8"))["approved"]
needs_staging = pytest.mark.skipif(not all((STAGING / f).exists() for f in PLANNED.values()),
                                   reason="staged candidate PDFs not present (not in git)")
_cache: dict[str, tuple] = {}


def load(planned: str):
    """(LoadedDocument, chunks) for a staged file under its planned registry entry."""
    if planned not in _cache:
        info, warnings = build_document_info(settings.RAW_DATA_DIR / planned, settings.RAW_DATA_DIR, load_registry())
        path = STAGING / PLANNED[planned]
        info = replace(info, sha256=file_sha256(path))
        assert not warnings, warnings
        assert find_exclusion(info, load_exclusions()) is None
        doc = load_document(path, info)
        assert not doc.errors and not doc.warnings, doc.errors + doc.warnings
        _cache[planned] = (doc, chunk_document(doc))
    return _cache[planned]


def item_starts(planned: str, first_page: int = 1) -> list[tuple[str | None, int]]:
    """(section, number) of every chunk that begins with a recommendation number."""
    doc, chunks = load(planned)
    pattern = _item_pattern(doc.info)
    return [(c.section, int(m.group(1))) for c in chunks if c.page >= first_page and (m := pattern.match(c.text))]


@needs_staging
@pytest.mark.parametrize("planned, count, sub_list_starts", [
    ("mpkv/recommendations_2023/mpkv_recommendations_2023_en.pdf", 69, []),
    # Page 8 opens with "2. Use of sorghum flour ...", item 2 of the recipe list inside #41 (continued from page 7).
    ("mpkv/recommendations_2024/mpkv_recommendations_2024_en.pdf", 92, [2]),
    ("mpkv/recommendations_2025/mpkv_recommendations_2025_en.pdf", 58, []),
    ("pdkv/recommendations_2023/pdkv_recommendations_2023_en.pdf", 58, []),
])
def test_every_recommendation_starts_its_own_chunk_once_in_order(planned, count, sub_list_starts):
    first = 4 if planned.startswith("pdkv") else 1  # PDKV 2023 pages 1-3: tables (whole pages)
    advancing, other, last = [], [], 0
    for _, n in item_starts(planned, first):
        if last < n <= last + 5:  # Same running-sequence rule as the chunker
            advancing.append(n)
            last = n
        else:
            other.append(n)
    assert advancing == list(range(1, count + 1))
    assert other == sub_list_starts


@needs_staging
def test_mpkv_2023_recommendations_opening_with_low_quotes():
    _, chunks = load("mpkv/recommendations_2023/mpkv_recommendations_2023_en.pdf")
    for number in (52, 53, 56):
        (chunk,) = [c for c in chunks if c.text.startswith(f"{number}. „")]
        assert f"{number + 1}. " not in chunk.text
    assert next(c for c in chunks if c.text.startswith("56. „")).section == "Soil Water Conservation"


@needs_staging
def test_pdkv_2025_inline_headings_and_numbering():
    starts = item_starts("pdkv/recommendations_2025/pdkv_recommendations_2025_en.pdf", first_page=7)
    # Page 7 opens with implement rows 8-9 (kept whole, in the implements section); skip them.
    numbers = [n for section, n in starts if not section.startswith("2) Released Farm")]
    # #59 begins with a number ("59 83.33 percent of the farmers ..."), so it stays inside #58's chunk.
    assert numbers == [n for n in range(1, 71) if n != 59]
    sections = dict((n, s) for s, n in starts)
    assert sections[1] == "A Agricultural Botany" and sections[11] == "ii Soil Science"
    assert sections[25] == "iii Floriculture" and sections[43] == "ii Irrigation & Drainage Engg."
    assert sections[56] == "i Agricultural Extension Education"


@needs_staging
def test_dbskkv_numbering_restarts_and_continues_as_printed():
    by_section: dict = {}
    for section, number in item_starts("dbskkv/recommendations_2018/dbskkv_recommendations_2018_en.pdf", 2):
        by_section.setdefault(section, []).append(number)
    assert by_section == {
        "Soil fertility and plant nutrition-": [1, 2, 3], "Rainfed and dryland field crops-": [1, 2, 3],
        "Integrated Farming System-": [1, 2, 3], "Micronutrients-": [1], "B) Horticulture:": [1, 2, 3, 4, 5],
        "C) Animal and Fisheries Sciences :": list(range(1, 10)), "Plant, Animal and Fish Biotecnology-": [1],
        "Food Science and Technology-": list(range(2, 14)), "Agricultural Entomology-": [1, 2, 3, 4],
        # "F) Agricultural Engineering –" is directly followed by its first sub-heading (page 7).
        "Agril Processing Engineering-(Farm Structure and EOS)": [1, 2, 3],
        "Soil and water conservation Engineering-": [4, 5], "Farm Machinery and Power-": [1],
        "Agril. Economics-": [1, 2, 3],
    }


@needs_staging
def test_variety_and_implement_tables_are_kept_whole():
    _, pdkv25 = load("pdkv/recommendations_2025/pdkv_recommendations_2025_en.pdf")
    for page in range(1, 7):
        table = [c for c in pdkv25 if c.page == page and c.section in
                 ("1) Varieties released", "2) Released Farm implements/machineries S.N. Released")]
        assert len(table) == 1, page
    (rows,) = [c for c in pdkv25 if c.page == 7 and c.section.startswith("2) Released Farm")]
    assert "8 PDKV Mini Besan Mill" in rows.text and "PDKV tractor operated dryer is" in rows.text \
        and "9 PDKV mobile dryer" in rows.text
    varieties = next(c for c in pdkv25 if c.page == 1 and c.section == "1) Varieties released")
    assert "1. Sorghum (Rabi)" in varieties.text and "2. Finger millet" in varieties.text
    assert varieties.categories == ("crop_cultivation",)

    _, dbskkv = load("dbskkv/recommendations_2018/dbskkv_recommendations_2018_en.pdf")
    (varieties,) = [c for c in dbskkv if c.section == "Crop Varieties developed by the University :"]
    assert "1) Cinnamon" in varieties.text and "3) Rice" in varieties.text

    _, pdkv23 = load("pdkv/recommendations_2023/pdkv_recommendations_2023_en.pdf")
    assert len([c for c in pdkv23 if c.page in (1, 2)]) == 4  # Title, field crops, horticulture, implements
    # Page 3 (1,684 characters) is longer than CHUNK_MAX_CHARS and is split at a paragraph boundary.
    assert len([c for c in pdkv23 if c.page == 3]) == 2


CICR = "icar/cicr/cotton_guide_north_zone_en.pdf"
IIMR = "icar/iimr/millets_gap_manual_en.pdf"


@needs_staging
def test_cicr_chapters_titles_topics_and_exclusions():
    doc, chunks = load(CICR)
    titles = [c["title"] for c in doc.info.chapters]
    assert len(titles) == 33 and list(dict.fromkeys(c.section for c in chunks)) == titles  # 31 chapters + 2 annexures
    assert all(c.crops == ("Cotton",) for c in chunks)
    assert doc.excluded_pages == [2, 3, 4, 5, 6, 7, 150] and not {2, 3, 4, 5, 6, 7, 150} & {c.page for c in chunks}
    by_title = {c.section: c.categories for c in chunks}
    assert by_title["Nutrient Management in Cotton"] == ("fertilizer_nutrient",)
    assert by_title["Irrigation and Drainage"] == ("irrigation",)
    assert by_title["Weeds Identification and Management"] == ("pest_disease",)
    assert by_title["Introduction"] is None
    page132 = [c.section for c in chunks if c.page == 132]
    assert page132[0] == "Management of Viral Diseases in Cotton" and page132[-1] == "Integrated Disease management in Cotton"


@needs_staging
def test_iimr_chapters_have_crop_tags_and_subsection_topics():
    doc, chunks = load(IIMR)
    crops = {c.section: c.crops for c in chunks}
    assert len(crops) == 13 and crops["CHAPTER 1: INTRODUCTION"] is None
    assert crops["CHAPTER 2: Pearl millet"] == ("Pearl millet",) and crops["CHAPTER 13: Job’s tear"] == ("Job’s tear",)
    assert len({c for cs in crops.values() if cs for c in cs}) == 12
    for chapter in ("CHAPTER 2: Pearl millet", "CHAPTER 3. Sorghum", "CHAPTER 4: Finger millet"):
        topics = {t for c in chunks if c.section == chapter for t in c.categories or ()}
        assert topics == {"crop_cultivation", "fertilizer_nutrient", "irrigation", "pest_disease"}, chapter
    for prefix, topic in [("Manure and fertilizers", "fertilizer_nutrient"), ("Weed management", "pest_disease"),
                          ("Disease management", "pest_disease"), ("Sowing windows", "crop_cultivation")]:
        hits = [c for c in chunks if c.text.startswith(prefix)]
        assert hits and all(c.categories == (topic,) for c in hits), prefix
    assert not any("bcvbvbcv" in c.text for c in chunks)
    assert doc.excluded_pages == [2, 3, 6, 8, 9, 10, 11, 12, 14, 144, 145, 146]


@needs_staging
@pytest.mark.parametrize("planned, excluded", [
    ("ppqs/ipm_packages/cotton_ipm_package.pdf", [2, 3, 6, 8, 9]),
    ("ppqs/ipm_packages/rice_ipm_package.pdf", [2, 3, 6, 8, 9]),
    ("ppqs/ipm_packages/chickpea_ipm_package.pdf", [3, 4, 7, 9, 10]),
    ("ppqs/ipm_packages/groundnut_ipm_package.pdf", [3, 4, 7, 9, 10]),
    ("ppqs/ipm_packages/brinjal_ipm_package.pdf", [1, 2, 6, 7, 88]),
])
def test_ipm_packages_front_matter_excluded_and_no_contents_passages(planned, excluded):
    doc, chunks = load(planned)
    assert doc.excluded_pages == excluded
    assert not any("CONTENTS" in c.text[:20] or "Citation" in c.text[:200] for c in chunks)
    assert all(c.categories == ("pest_disease",) and c.crops for c in chunks)


SOYBEAN = "ppqs/ipm_packages/soybean_ipm_package.pdf"


@pytest.mark.skipif(not (settings.RAW_DATA_DIR / SOYBEAN).exists(), reason="soybean PDF not present")
def test_soybean_front_matter_excluded_and_headings_joined():
    (doc,) = [d for d in load_all() if d.info.doc_id == "ppqs_soybean_ipm"]
    chunks = chunk_document(doc)
    assert doc.excluded_pages == [3, 4, 7, 9]
    assert len(chunks) == 92  # Was 100: 10 front-matter passages removed, headings joined (see handoff)
    assert not {3, 4, 7, 9} & {c.page for c in chunks}
    assert not any(c.text.startswith("Annexure-VI") and len(c.text) < 100 for c in chunks)
