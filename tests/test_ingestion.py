"""Document loading and chunking tests, using a PDF generated on the fly."""

import json

import pymupdf
import pytest

from config import settings
from src.ingestion.chunking import _split_long, chunk_document, pack_paragraphs
from src.ingestion.document_loader import load_all


def test_pack_paragraphs_respects_limits():
    paragraphs = [f"Paragraph {i}. " + "word " * 60 for i in range(10)]  # ~320 chars each
    chunks = pack_paragraphs(paragraphs, target=1000, max_chars=1600, min_chars=200)
    assert all(len(c) <= 1600 for c in chunks)
    assert "".join(chunks).replace("\n", "") == "".join(paragraphs)  # Nothing lost or altered


def test_long_paragraph_splits_on_sentences():
    sentence = "Spray neem oil at five ml per litre. "
    pieces = _split_long(sentence * 80, 500)
    assert all(len(p) <= 500 for p in pieces)
    assert all(p.endswith(".") for p in pieces)


def test_small_tail_merges_into_previous_chunk():
    chunks = pack_paragraphs(["a" * 900, "b" * 50], target=1000, max_chars=1600, min_chars=200)
    assert len(chunks) == 1 or len(chunks[-1]) >= 200


@pytest.fixture
def raw_dir(tmp_path):
    raw = tmp_path / "raw" / "inst"
    raw.mkdir(parents=True)
    pdf = pymupdf.open()
    for i in range(6):
        page = pdf.new_page()
        page.insert_text((72, 40), "RUNNING HEADER")
        if i != 2:  # Page 3 is left empty
            for line in range(8):
                page.insert_text((72, 100 + line * 60), f"Page {i + 1} line {line}: irrigate wheat at crown root stage.")
        page.insert_text((300, 800), str(i + 1))
    pdf.save(raw / "sample.pdf")

    registry = tmp_path / "documents.json"
    registry.write_text(
        json.dumps({"documents": {"inst/sample.pdf": {"doc_id": "sample", "title": "Sample", "institution": "Inst", "language": "en", "publication_year": 2020}}}),
        encoding="utf-8",
    )
    return tmp_path / "raw", registry


def test_load_and_chunk_preserves_metadata(raw_dir):
    raw, registry = raw_dir
    (doc,) = load_all(raw, registry)
    assert doc.page_count == 6
    assert doc.empty_pages == [3]
    assert not doc.errors

    chunks = chunk_document(doc)
    assert chunks
    assert {c.page for c in chunks} == {1, 2, 4, 5, 6}
    for c in chunks:
        assert c.title == "Sample" and c.institution == "Inst" and c.language == "en" and c.publication_year == 2020
        assert "RUNNING HEADER" not in c.text  # Repeated header removed
        assert not c.text.strip().isdigit()
        assert len(c.text) <= settings.CHUNK_MAX_CHARS
    assert len({c.chunk_id for c in chunks}) == len(chunks)


def test_unregistered_pdf_has_unknown_metadata(raw_dir, tmp_path):
    raw, _ = raw_dir
    (doc,) = load_all(raw, tmp_path / "missing.json")
    assert doc.info.title is None and doc.info.language is None and doc.info.institution is None
    assert doc.warnings


def test_corrupt_pdf_is_reported_not_raised(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "broken.pdf").write_bytes(b"not a pdf")
    (doc,) = load_all(raw, tmp_path / "none.json")
    assert doc.errors and doc.pages == []


# ---------------------------------------------------------------------------
# numbered_recommendations strategy (MPKV recommendation lists)
# ---------------------------------------------------------------------------
from src.ingestion.chunking import NUMBERED_RECOMMENDATIONS, _ITEM_START  # noqa: E402
from src.ingestion.document_loader import DocumentInfo, LoadedDocument, Page, build_document_info  # noqa: E402

EN_HEADINGS = {
    "Natural Resource Management": None,
    "Agronomy": ("crop_cultivation",),
    "Soil Science": ("fertilizer_nutrient",),
    "Horticulture": ("crop_cultivation",),
}


def numbered_doc(pages, language="en", headings=None):
    info = DocumentInfo(
        doc_id="recs", file_name="recs.pdf", relative_path="x/recs.pdf", title="Recommendations",
        institution="University", language=language, publication_year=2026,
        chunking=NUMBERED_RECOMMENDATIONS, section_headings=headings if headings is not None else EN_HEADINGS,
    )
    return LoadedDocument(info=info, page_count=len(pages), pages=[Page(i + 1, p) for i, p in enumerate(pages)])


def test_numbered_recommendations_one_chunk_per_item_with_sections():
    doc = numbered_doc([
        [
            "Research Recommendations 2026",
            "Natural Resource Management Agronomy",
            "1. Pre-emergence herbicide for sugarcane weed control. 2. Intercropping is recommended, viz., 1. Variety X and 2. Variety Y.",
            "Monetary returns are higher. Soil Science",
            "3. Apply 75:30:30 NPK to kharif sesame.",
        ],
        [
            "Table: fertilizer schedule for kharif sesame, weeks 1 to 4",
            "Horticulture (20%) is part of the farm plan. 4. High density planting of fig at 5.0 x 2.5 m. Horticulture",
            "5. Mulching in muskmelon.",
        ],
    ])
    chunks = chunk_document(doc)
    texts = [c.text for c in chunks]

    # Each numbered item starts its own chunk; the sub-list inside item 2 does not split it.
    starts = [t for t in texts if t[:2] in ("1.", "2.", "3.", "4.", "5.")]
    assert [t[:2] for t in starts] == ["1.", "2.", "3.", "4.", "5."]
    item2 = next(t for t in texts if t.startswith("2."))
    assert "1. Variety X and 2. Variety Y." in item2 and "Monetary returns are higher." in item2

    # Headings are removed from passage text and kept verbatim as the section.
    assert not any(t.rstrip().endswith(("Soil Science", "Horticulture", "Agronomy")) for t in texts)
    by_start = {c.text[:2]: c for c in chunks}
    assert by_start["1."].section == "Agronomy" and by_start["1."].categories == ("crop_cultivation",)
    assert by_start["3."].section == "Soil Science" and by_start["3."].categories == ("fertilizer_nutrient",)
    # "Horticulture (20%)" inside a sentence is not a heading; the section carries across pages.
    assert by_start["4."].section == "Soil Science" and by_start["4."].page == 2
    assert by_start["5."].section == "Horticulture"
    # Text before the first heading has no section and keeps the document's categories (None).
    title = next(c for c in chunks if c.text.startswith("Research Recommendations"))
    assert title.section is None and title.categories is None

    # Page-bounded, unique IDs, document metadata preserved.
    assert len({c.chunk_id for c in chunks}) == len(chunks)
    assert all(c.title == "Recommendations" and c.institution == "University" and c.language == "en" for c in chunks)
    assert {c.page for c in chunks} == {1, 2}


def test_numbered_recommendations_marathi_markers():
    doc = numbered_doc(
        [["कृषिविद्या", "१) ऊसातील तण नियंत्रणासाठी शिफारस. २) तीळ पिकासाठी खत मात्रा."]],
        language="mr",
        headings={"कृषिविद्या": ("crop_cultivation",)},
    )
    chunks = chunk_document(doc)
    assert [c.text[:2] for c in chunks] == ["१)", "२)"]
    assert all(c.section == "कृषिविद्या" and c.categories == ("crop_cultivation",) for c in chunks)


def test_recommendation_topic_override_applies_to_item_and_its_continuation():
    doc = numbered_doc([
        ["Plant Pathology", "1. Seed treatment against wilt disease.", "2. Bacterial consortium for sodic soil."],
        ["continued: apply 20 litres of the consortium per hectare with 500 litres of water.", "3. Spray for powdery mildew."],
    ], headings={"Plant Pathology": ("pest_disease",)})
    doc.info = DocumentInfo(**{**doc.info.__dict__, "recommendation_topics": {"2": None}})
    by_start = {c.text[:2]: c for c in chunk_document(doc)}
    # The section heading is preserved; only item 2 (and its next-page continuation) loses the section topic.
    assert all(c.section == "Plant Pathology" for c in by_start.values())
    assert by_start["1."].categories == ("pest_disease",)
    assert by_start["2."].categories is None
    assert by_start["co"].categories is None and by_start["co"].page == 2
    assert by_start["3."].categories == ("pest_disease",)


def test_recommendation_topic_override_matches_devanagari_numbers_and_can_retag():
    doc = numbered_doc(
        [["पीक संरक्षण", "१) रोग व्यवस्थापन. २) चोपण जमिनीची सुधारणा."]],
        language="mr", headings={"पीक संरक्षण": ("pest_disease",)},
    )
    doc.info = DocumentInfo(**{**doc.info.__dict__, "recommendation_topics": {"2": ("fertilizer_nutrient",)}})
    chunks = chunk_document(doc)
    assert [c.categories for c in chunks] == [("pest_disease",), ("fertilizer_nutrient",)]


def test_heading_ends_the_current_recommendation_for_overrides():
    doc = numbered_doc([["Plant Pathology", "1. Consortium for sodic soil. Soil Science", "Intro text of the next section."]],
                       headings={"Plant Pathology": ("pest_disease",), "Soil Science": ("fertilizer_nutrient",)})
    doc.info = DocumentInfo(**{**doc.info.__dict__, "recommendation_topics": {"1": None}})
    intro = next(c for c in chunk_document(doc) if c.text.startswith("Intro"))
    assert intro.section == "Soil Science" and intro.categories == ("fertilizer_nutrient",)


def test_registry_crops_and_overrides_are_loaded(tmp_path):
    from src.ingestion.document_loader import build_document_info
    pdf = tmp_path / "a.pdf"
    registry = {"a.pdf": {"doc_id": "a", "crops": ["Tomato"], "recommendation_topics": {"46": None, "7": ["nope"]}}}
    info, warnings = build_document_info(pdf, tmp_path, registry)
    assert info.crops == ("Tomato",)
    assert info.recommendation_topics == {"46": None, "7": ("nope",)}
    assert any("recommendation_topics" in w and "nope" in w for w in warnings)


def test_tiny_fragment_joins_next_piece():
    doc = numbered_doc([["Total 1.00 100", "6. Plantation of bamboo species is recommended."]])
    (chunk,) = chunk_document(doc)
    assert chunk.text == "Total 1.00 100\n6. Plantation of bamboo species is recommended."


def test_unknown_chunking_strategy_is_rejected():
    doc = numbered_doc([["1. Something."]])
    doc.info = DocumentInfo(**{**doc.info.__dict__, "chunking": "no_such_strategy"})
    with pytest.raises(ValueError):
        chunk_document(doc)


def test_registry_unknown_topic_key_warns(tmp_path):
    pdf = tmp_path / "a.pdf"
    registry = {"a.pdf": {"doc_id": "a", "section_headings": {"Agronomy": ["not_a_topic"]}}}
    info, warnings = build_document_info(pdf, tmp_path, registry)
    assert info.section_headings == {"Agronomy": ("not_a_topic",)}
    assert any("not_a_topic" in w for w in warnings)


MPKV = {
    "mpkv_recommendations_2026_en": "mpkv/recommendations_2026/mpkv_recommendations_2026_en.pdf",
    "mpkv_recommendations_2026_mr": "mpkv/recommendations_2026/mpkv_recommendations_2026_mr.pdf",
}


@pytest.mark.skipif(
    not all((settings.RAW_DATA_DIR / p).exists() for p in MPKV.values()),
    reason="MPKV source PDFs not present (data/raw is not in git)",
)
def test_real_mpkv_documents_split_into_all_78_recommendations():
    """Regression check on the real PDFs: every recommendation found once, in order, and both
    language editions (same numbering) get the same topic for every recommendation."""
    topics_by_language = {}
    for doc in load_all():
        if doc.info.doc_id not in MPKV:
            continue
        pattern = _ITEM_START[doc.info.language]
        found = {}
        last = 0
        for chunk in chunk_document(doc):
            # Numbers that advance the running sequence start recommendations; others are
            # sub-lists or table rows inside one. A chunk must hold at most one recommendation.
            starts = []
            for line in chunk.text.split("\n"):
                match = pattern.match(line)
                if match and last < int(match.group(1)) <= last + 5:
                    last = int(match.group(1))
                    starts.append(last)
            assert len(starts) <= 1, f"{chunk.chunk_id} holds recommendations {starts}"
            for number in starts:
                found[number] = chunk.categories
        assert sorted(found) == list(range(1, 79)), doc.info.doc_id
        topics_by_language[doc.info.language] = found
    assert topics_by_language["en"] == topics_by_language["mr"]
