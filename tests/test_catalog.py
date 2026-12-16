"""Dataset catalog tests: topics and languages with no indexed sources are reported as zero."""

from config import settings
from src.retrieval.catalog import build_catalog, format_catalog


def test_catalog_counts_and_zero_entries():
    records = [
        {"doc_id": "a", "language": "en", "categories": ["pest_disease"], "title": "A"},
        {"doc_id": "a", "language": "en", "categories": None, "title": "A"},
        {"doc_id": "b", "language": "mr", "categories": ["irrigation", "pest_disease"], "title": "B"},
    ]
    catalog = build_catalog(records)
    assert catalog["chunk_count"] == 3
    assert catalog["languages"] == {"en": 2, "hi": 0, "mr": 1}
    assert set(catalog["topics"]) == set(settings.CATEGORIES)
    assert catalog["topics"]["pest_disease"] == 2 and catalog["topics"]["weather_advisory"] == 0
    assert catalog["untagged_chunks"] == 1
    docs = {d["doc_id"]: d for d in catalog["documents"]}
    assert docs["a"]["chunks"] == 2 and docs["b"]["topics"] == {"irrigation": 1, "pest_disease": 1}
    text = "\n".join(format_catalog(catalog))
    assert "hi" in text and "no indexed sources" in text


def test_catalog_lists_crops_only_from_crop_specific_documents():
    records = [
        {"doc_id": "a", "language": "en", "categories": None, "crops": ["Soybean"]},
        {"doc_id": "b", "language": "en", "categories": None, "crops": ["Tomato"]},
        {"doc_id": "b", "language": "en", "categories": None, "crops": ["Tomato"]},
        {"doc_id": "c", "language": "mr", "categories": None, "crops": None},
    ]
    catalog = build_catalog(records)
    assert catalog["crops"] == ["Soybean", "Tomato"]
    docs = {d["doc_id"]: d for d in catalog["documents"]}
    assert docs["c"]["crops"] == [] and docs["b"]["crops"] == ["Tomato"]
    assert "Crop-specific documents: Soybean, Tomato" in format_catalog(catalog)


def test_catalog_without_crop_fields_reports_none():
    catalog = build_catalog([{"doc_id": "a", "language": "en", "categories": None}])
    assert catalog["crops"] == []
    assert "Crop-specific documents: none" in format_catalog(catalog)
