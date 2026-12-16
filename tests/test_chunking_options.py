"""Regression tests for the chunker changes of 2026-12-17 (owner-approved changes A-E).

A  opening low quotation mark „ starts a recommendation
B  heading-like paragraphs stay with the paragraph they introduce (default and chapters strategies)
C  item_markers, numbering_restart_headings, inline_headings, whole_pages
D  chapters strategy: chapter titles, start_text, per-chapter crops and topics, subsection topics
E  excluded_pages and ignored_text (explicit, per document), and the exclusion guard alongside them
All synthetic: no real PDFs needed.
"""

import json
from dataclasses import replace

import pymupdf
import pytest

from config import settings
from src.ingestion.chunking import (CHAPTERS, NUMBERED_RECOMMENDATIONS, chunk_document, is_heading_like,
                                    pack_paragraphs)
from src.ingestion.document_loader import (DocumentInfo, LoadedDocument, Page, build_document_info, file_sha256,
                                           load_all)
from src.retrieval.catalog import build_catalog


def make_doc(pages, chunking=None, language="en", **options):
    """pages: list of paragraph lists (page numbers 1..n), or dict {page number: paragraphs}."""
    if isinstance(pages, list):
        pages = {i + 1: p for i, p in enumerate(pages)}
    info = DocumentInfo(doc_id="doc", file_name="doc.pdf", relative_path="x/doc.pdf", title="T", institution="I",
                        language=language, chunking=chunking, **options)
    return LoadedDocument(info=info, page_count=max(pages), pages=[Page(n, p) for n, p in sorted(pages.items())])


def starts(chunks):
    return [c.text.split(" ")[0] for c in chunks]


# ---------------------------------------------------------------------------
# A. Opening quotation marks
# ---------------------------------------------------------------------------
def test_low_opening_quotation_mark_starts_a_recommendation():
    doc = make_doc([["Agril. Engineering",
                     "1. Mobile irrigation scheduling app is recommended. "
                     "2. „MPKV developed package of improved farm implements‟ is recommended for horticulture. "
                     "3. „MPKV developed package of improved farm implements‟ is recommended for sugarcane."]],
                   NUMBERED_RECOMMENDATIONS, section_headings={"Agril. Engineering": None})
    chunks = chunk_document(doc)
    assert starts(chunks) == ["1.", "2.", "3."]
    assert chunks[1].text.startswith("2. „MPKV") and "sugarcane" not in chunks[1].text


# ---------------------------------------------------------------------------
# B. Headings stay with the paragraph they introduce
# ---------------------------------------------------------------------------
LONG = "Grey mildew appears as white powdery patches on the lower leaf surface. " * 12  # ~860 chars


def test_heading_is_joined_with_its_paragraph_not_left_at_a_chunk_end():
    paragraphs = ["Earlier text about wilt management in the field. " * 16, "Grey Mildew", LONG]
    old = pack_paragraphs(paragraphs)  # Behaviour without joining (still used by numbered_recommendations)
    assert old[0].endswith("\nGrey Mildew")  # The heading used to close the previous chunk
    new = pack_paragraphs(paragraphs, join_short_headings=True)
    assert new[1].startswith("Grey Mildew\nGrey mildew appears")
    assert not any(c.endswith("Grey Mildew") for c in new)
    assert "\n".join(new) == "\n".join(old)  # Only the boundary moved; no text changed


def test_heading_before_an_over_long_paragraph_is_not_left_alone():
    paragraphs = ["Helicoverpa caterpillar Description of Insect Stages", "Eggs are spherical and laid singly. " * 50]
    chunks = pack_paragraphs(paragraphs, join_short_headings=True)
    assert chunks[0].startswith("Helicoverpa caterpillar Description of Insect Stages\nEggs are spherical")
    assert all(len(c) <= settings.CHUNK_MAX_CHARS for c in chunks)
    assert not any(is_heading_like(c) for c in chunks)


def test_heading_only_page_section_is_merged_in_default_strategy():
    doc = make_doc([["PREFACE", "Pests are major biotic constraints to food security. " * 5],
                    ["Annexure-VI", "Pesticides banned in India", "A. Banned for manufacture: " + "Aldicarb, " * 60]])
    chunks = chunk_document(doc)
    assert not any(is_heading_like(c.text) for c in chunks)
    assert chunks[0].text.startswith("PREFACE\nPests are")


def test_heading_at_page_end_stays_on_its_page():
    doc = make_doc([["Some advice on sowing time and seed rate. " * 3, "Weed Management"], ["Hand weeding twice."]])
    chunks = chunk_document(doc)
    assert chunks[0].page == 1 and chunks[0].text.endswith("Weed Management")  # Chunks never cross pages
    assert chunks[1].page == 2


def test_sentences_and_number_cells_are_not_headings():
    assert is_heading_like("Grey Mildew") and is_heading_like("PREFACE")
    assert not is_heading_like("Apply neem oil at 5 ml per litre.")
    assert not is_heading_like("1.25") and not is_heading_like("x" * 101)


# ---------------------------------------------------------------------------
# C. Recommendation numbering options
# ---------------------------------------------------------------------------
def test_numbers_without_full_stop():
    doc = make_doc([["1 For higher yield sow in June. 2 It is recommended to apply 80 kg N. "
                     "Split 20% 20 DAS 30.0 and 25% 40 DAS 37.5 kg. 3 Dr. PDKV developed a seed drill."]],
                   NUMBERED_RECOMMENDATIONS, item_markers=("none",))
    chunks = chunk_document(doc)
    assert starts(chunks) == ["1", "2", "3"]
    assert "20 DAS" in chunks[1].text and "40 DAS" in chunks[1].text  # Table values, not items


def test_numbers_with_parenthesis_and_full_stop_in_one_document():
    doc = make_doc([["1) Cinnamon variety Konkan Tej. 2) Nutmeg variety Konkan Swad.", "3. Rice variety Karjat 9."]],
                   NUMBERED_RECOMMENDATIONS, item_markers=("dot", "paren"))
    assert starts(chunk_document(doc)) == ["1)", "2)", "3."]


def test_default_english_markers_ignore_numbers_without_full_stop():
    doc = make_doc([["1. Apply FYM. 2 For higher yield sow early."]], NUMBERED_RECOMMENDATIONS)
    assert len(chunk_document(doc)) == 1


def test_invalid_item_markers_are_rejected():
    with pytest.raises(ValueError):
        chunk_document(make_doc([["1 Text."]], NUMBERED_RECOMMENDATIONS, item_markers=("roman",)))
    with pytest.raises(ValueError):
        chunk_document(make_doc([["१) मजकूर."]], NUMBERED_RECOMMENDATIONS, language="mr", item_markers=("paren",)))


DBSKKV_HEADINGS = {"Soil fertility and plant nutrition-": ("fertilizer_nutrient",),
                   "Rainfed and dryland field crops-": ("crop_cultivation",)}
DBSKKV_PAGE = ["Soil fertility and plant nutrition-", "1. It is recommended to apply FYM.", "2. Apply briquettes.",
               "Rainfed and dryland field crops-", "1. Grow rice hybrid Sahyadri-3.", "2. Use single bud sets."]


def test_numbering_restarts_under_listed_headings():
    doc = make_doc([DBSKKV_PAGE], NUMBERED_RECOMMENDATIONS, section_headings=DBSKKV_HEADINGS,
                   numbering_restart_headings=("Rainfed and dryland field crops-",))
    chunks = chunk_document(doc)
    assert starts(chunks) == ["1.", "2.", "1.", "2."]
    assert [c.categories for c in chunks] == [("fertilizer_nutrient",)] * 2 + [("crop_cultivation",)] * 2


def test_without_restart_a_repeated_number_does_not_split():
    doc = make_doc([DBSKKV_PAGE], NUMBERED_RECOMMENDATIONS, section_headings=DBSKKV_HEADINGS)
    assert starts(chunk_document(doc)) == ["1.", "2.", "1."]  # "2." under the second heading stays inside "1."


def test_restart_heading_must_be_a_listed_section_heading():
    doc = make_doc([DBSKKV_PAGE], NUMBERED_RECOMMENDATIONS, section_headings=DBSKKV_HEADINGS,
                   numbering_restart_headings=("Not a heading-",))
    with pytest.raises(ValueError):
        chunk_document(doc)


PDKV_HEADINGS = {"i Agronomy": ("crop_cultivation",), "ii Soil Science": ("fertilizer_nutrient",)}


def test_inline_heading_before_the_next_number_starts_a_section():
    doc = make_doc([["i Agronomy 1 For higher yield sow chickpea early. 2 Sow maize with pigeonpea is "
                     "recommended. ii Soil Science 3 For higher yield apply 75 % RDF."]],
                   NUMBERED_RECOMMENDATIONS, item_markers=("none",), inline_headings=True, section_headings=PDKV_HEADINGS)
    chunks = chunk_document(doc)
    assert starts(chunks) == ["1", "2", "3"]
    assert chunks[1].text.endswith("is recommended.")  # Heading removed from item 2
    assert [c.section for c in chunks] == ["i Agronomy", "i Agronomy", "ii Soil Science"]
    assert chunks[2].categories == ("fertilizer_nutrient",)


def test_inline_heading_needs_a_confirmed_next_number():
    # "ii Soil Science" is followed by 9, which is not the next recommendation, so it is ordinary text.
    doc = make_doc([["i Agronomy 1 Study of ii Soil Science 9 Kharif trials is recommended."]],
                   NUMBERED_RECOMMENDATIONS, item_markers=("none",), inline_headings=True, section_headings=PDKV_HEADINGS)
    (chunk,) = chunk_document(doc)
    assert "ii Soil Science 9 Kharif" in chunk.text and chunk.section == "i Agronomy"


def test_inline_headings_are_off_by_default():
    doc = make_doc([["i Agronomy 1 Sow early. 2 Sow maize is recommended. ii Soil Science 3 Apply RDF."]],
                   NUMBERED_RECOMMENDATIONS, item_markers=("none",), section_headings=PDKV_HEADINGS)
    chunks = chunk_document(doc)
    # Without inline_headings, neither heading is recognised (both are mid-paragraph): plain text.
    assert chunks[1].text.endswith("ii Soil Science") and all(c.section is None for c in chunks)


def test_whole_page_table_is_not_split_at_row_numbers():
    table = ["1) Varieties released", "Grain yield: 31.8 q/ha. Moderately resistant to shoot",
             "1. Sorghum (Rabi): PDKV Shashvat", "fly and stem borer.", "Grain yield: 31.8 q/ha. Early",
             "2. Finger millet PDKV Aadishree", "maturing (100-105 days)."]
    doc = make_doc([table], NUMBERED_RECOMMENDATIONS, item_markers=("dot",), whole_pages=(1,),
                   section_headings={"1) Varieties released": ("crop_cultivation",)})
    (chunk,) = chunk_document(doc)
    assert "fly and stem borer." in chunk.text and "2. Finger millet" in chunk.text
    assert chunk.categories == ("crop_cultivation",)


def test_restart_heading_ends_the_whole_page_table():
    page = ["8 PDKV Mini Besan Mill Capacity 50 kg/h.", "PDKV tractor operated dryer is",
            "9 PDKV mobile dryer for soybean", "3) Crop Production Technology Recommendations:",
            "A Agricultural Botany 1 Dr. PDKV developed micro propagation. 2 Bacillus isolates are recommended."]
    headings = {"2) Implements": None, "3) Crop Production Technology Recommendations:": None, "A Agricultural Botany": None}
    doc = make_doc({6: ["2) Implements", "7 PDKV Light Trap for pests."], 7: page}, NUMBERED_RECOMMENDATIONS,
                   item_markers=("none",), whole_pages=(6, 7), inline_headings=True, section_headings=headings,
                   numbering_restart_headings=("2) Implements", "3) Crop Production Technology Recommendations:"))
    page7 = [c for c in chunk_document(doc) if c.page == 7]
    assert [c.text[:5] for c in page7] == ["8 PDK", "1 Dr.", "2 Bac"]
    assert "PDKV tractor operated dryer is" in page7[0].text and "9 PDKV mobile dryer" in page7[0].text
    assert page7[1].section == "A Agricultural Botany"


# ---------------------------------------------------------------------------
# D. Chapters strategy
# ---------------------------------------------------------------------------
CHAPTER_LIST = (
    {"first_page": 2, "title": "CHAPTER 1: INTRODUCTION"},
    {"first_page": 3, "title": "CHAPTER 2: Pearl millet", "crops": ["Pearl millet"]},
    {"first_page": 5, "title": "CHAPTER 3. Sorghum", "crops": ["Sorghum"]},  # Page 5 has no usable text
    {"first_page": 6, "title": "Integrated Disease management", "start_text": "Integrated Disease",
     "categories": ["pest_disease"]},
)
SUBSECTIONS = {"Soil": ("crop_cultivation",), "Manure and fertilizers": ("fertilizer_nutrient",),
               "Disease management": ("pest_disease",), "Yield": None}


def chapter_doc():
    return make_doc({
        1: ["Foreword text before any chapter, about millets in general and their importance."],
        2: ["CHAPTER 1: INTRODUCTION", "Millets are small-seeded cereals grown in drylands."],
        3: ["CHAPTER 2: Pearl millet", "Pearl millet is a hardy crop of arid regions.",
            "Yield (kg/ha) % irrigated area", "Soil Pearl millet grows on light sandy soils.",
            "Manure and fertilizers", "Apply 40-20-20 kg NPK per hectare."],
        4: ["Disease management Downy mildew is controlled by seed treatment with metalaxyl.",
            "Yield Grain yield is 2 to 3 t/ha."],
        6: ["Sorghum is grown in kharif and rabi.", "Integrated Disease management in cotton",
            "Use resistant hybrids and remove infected plants."],
    }, CHAPTERS, categories=None, chapters=CHAPTER_LIST, subsection_headings=SUBSECTIONS)


def test_chapters_give_title_crops_and_subsection_topics():
    chunks = chunk_document(chapter_doc())

    def chunk(prefix):
        (match,) = [c for c in chunks if c.text.startswith(prefix)]
        return match

    foreword = chunk("Foreword text")
    assert foreword.section is None and foreword.crops is None
    intro = chunk("CHAPTER 1: INTRODUCTION")
    assert intro.section == "CHAPTER 1: INTRODUCTION" and intro.crops is None and intro.categories is None
    pearl_intro = chunk("CHAPTER 2: Pearl millet")
    assert pearl_intro.categories is None and "Yield (kg/ha)" in pearl_intro.text  # Table header: not a subsection
    assert chunk("Soil Pearl millet").categories == ("crop_cultivation",)
    assert chunk("Manure and fertilizers").categories == ("fertilizer_nutrient",)
    assert chunk("Disease management").categories == ("pest_disease",)  # Topic carries to the next page
    assert chunk("Disease management").section == "CHAPTER 2: Pearl millet"
    assert chunk("Yield Grain yield").categories is None
    assert all(c.crops == ("Pearl millet",) for c in chunks if c.section == "CHAPTER 2: Pearl millet")


def test_chapter_starting_on_an_empty_page_and_mid_page_start_text():
    chunks = chunk_document(chapter_doc())
    page6 = [c for c in chunks if c.page == 6]
    assert page6[0].section == "CHAPTER 3. Sorghum" and page6[0].crops == ("Sorghum",)  # First page (5) was empty
    assert page6[0].categories is None  # A new chapter resets the topic
    assert page6[1].section == "Integrated Disease management" and page6[1].categories == ("pest_disease",)
    assert page6[1].text.startswith("Integrated Disease management in cotton\nUse resistant")


def test_chapter_registry_errors_are_loud():
    with pytest.raises(ValueError):
        chunk_document(make_doc([["Text."]], CHAPTERS))  # No chapters listed
    bad = ({"first_page": 1, "title": "X", "start_text": "Not on the page"},)
    with pytest.raises(ValueError):
        chunk_document(make_doc([["Text."]], CHAPTERS, chapters=bad))


def test_catalog_collects_crops_from_all_chapters():
    records = [c.to_record() for c in chunk_document(chapter_doc())]
    catalog = build_catalog(records)
    assert catalog["documents"][0]["crops"] == ["Pearl millet", "Sorghum"]
    assert catalog["crops"] == ["Pearl millet", "Sorghum"]


def test_registry_fields_are_loaded_and_topic_keys_checked(tmp_path):
    entry = {"doc_id": "m", "chunking": "chapters", "excluded_pages": {"3": "Contents page."},
             "ignored_text": ["junk"], "item_markers": ["none"], "numbering_restart_headings": ["H-"],
             "inline_headings": True, "whole_pages": [1, 2], "chapters": [{"first_page": 4, "title": "C1",
                                                                          "categories": ["no_such_topic"]}],
             "subsection_headings": {"Soil": ["crop_cultivation"], "Yield": None}}
    info, warnings = build_document_info(tmp_path / "m.pdf", tmp_path, {"m.pdf": entry})
    assert info.excluded_pages == {3: "Contents page."} and info.ignored_text == ("junk",)
    assert info.item_markers == ("none",) and info.numbering_restart_headings == ("H-",)
    assert info.inline_headings is True and info.whole_pages == (1, 2)
    assert info.subsection_headings == {"Soil": ("crop_cultivation",), "Yield": None}
    assert any("no_such_topic" in w for w in warnings)


# ---------------------------------------------------------------------------
# E. Page exclusions, ignored text, and the exclusion guard
# ---------------------------------------------------------------------------
def make_pdf(path, pages):
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = pymupdf.open()
    for lines in pages:
        page = pdf.new_page()
        page.insert_text((72, 40), "RUNNING HEADER")
        for i, line in enumerate(lines):
            page.insert_text((72, 100 + i * 40), line)
    pdf.save(path)
    return path


PAGES = [["CONTENTS", "1. Introduction ........ 1", "2. Sowing and seed rate ........ 4"]] + [
    [f"Page {n} advice: irrigate wheat at crown root stage.", "bcvbvbcv" if n % 2 else "Apply 60 kg N per hectare."]
    for n in range(2, 7)]


@pytest.fixture
def raw_with_registry(tmp_path):
    make_pdf(tmp_path / "raw" / "inst" / "guide.pdf", PAGES)
    registry = tmp_path / "documents.json"

    def write(entry):
        registry.write_text(json.dumps({"documents": {"inst/guide.pdf": {"doc_id": "guide", **entry}}}),
                            encoding="utf-8")
        return registry
    return tmp_path / "raw", write, tmp_path


def test_excluded_pages_are_dropped_and_other_pages_unchanged(raw_with_registry):
    raw, write, tmp = raw_with_registry
    (plain,) = load_all(raw, write({}), tmp / "none.json")
    (doc,) = load_all(raw, write({"excluded_pages": {"1": "Contents page.", "9": "Typo."}}), tmp / "none.json")
    assert doc.excluded_pages == [1] and 1 not in doc.empty_pages
    assert [p.number for p in doc.pages] == [2, 3, 4, 5, 6]
    assert {p.number: p.paragraphs for p in doc.pages} == {p.number: p.paragraphs for p in plain.pages if p.number != 1}
    assert any("excluded_pages not in the PDF: [9]" in w for w in doc.warnings)
    assert all(c.page != 1 for c in chunk_document(doc))


def test_ignored_text_removes_exact_paragraphs_only(raw_with_registry):
    raw, write, tmp = raw_with_registry
    (doc,) = load_all(raw, write({"ignored_text": ["bcvbvbcv"]}), tmp / "none.json")
    texts = [p for page in doc.pages for p in page.paragraphs]
    assert "bcvbvbcv" not in texts and any("crown root" in t for t in texts)
    (plain,) = load_all(raw, write({}), tmp / "none.json")
    assert "bcvbvbcv" in [p for page in plain.pages for p in page.paragraphs]  # Nothing removed unless listed


def test_exclusion_guard_still_refuses_documents_with_page_settings(raw_with_registry):
    raw, write, tmp = raw_with_registry
    exclusions = tmp / "excluded.json"
    exclusions.write_text(json.dumps({"documents": [{"sha256": file_sha256(raw / "inst" / "guide.pdf"),
                                                      "doc_ids": [], "title": "Restricted"}]}), encoding="utf-8")
    (doc,) = load_all(raw, write({"excluded_pages": {"1": "Contents page."}, "ignored_text": ["bcvbvbcv"]}), exclusions)
    assert doc.excluded and doc.pages == [] and doc.page_count == 0  # Never read
    assert doc.excluded_pages == []


def test_no_page_is_removed_without_a_registry_entry(raw_with_registry):
    raw, write, tmp = raw_with_registry
    (doc,) = load_all(raw, write({}), tmp / "none.json")
    assert doc.excluded_pages == [] and doc.pages[0].number == 1  # The contents page stays unless listed
