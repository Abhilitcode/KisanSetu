"""Exclusion guard: withdrawn or restricted documents can never be indexed.

Covers the loader (match by file SHA-256, even when renamed, or by registry
doc_id), build_index.py (refuses before any embedding or save), the shipped
exclusion list itself, and the current contents of data/raw.
"""

import json
import re
import shutil
import sys

import pymupdf
import pytest

from config import settings
from src.ingestion.document_loader import file_sha256, load_all, load_exclusions

sys.path.insert(0, str(settings.PROJECT_ROOT / "scripts"))
import build_index  # noqa: E402


def make_pdf(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = pymupdf.open()
    page = pdf.new_page()
    for line in range(6):
        page.insert_text((72, 100 + line * 40), f"{text} line {line}: spray neem seed kernel extract.")
    pdf.save(path)
    return path


@pytest.fixture
def corpus(tmp_path):
    raw = tmp_path / "raw"
    restricted = make_pdf(tmp_path / "staging" / "Restricted.pdf", "Restricted package")
    allowed = make_pdf(raw / "inst" / "allowed.pdf", "Allowed guide")
    registry = tmp_path / "documents.json"
    registry.write_text(json.dumps({"documents": {"inst/allowed.pdf": {"doc_id": "allowed", "title": "Allowed"}}}),
                        encoding="utf-8")
    exclusions = tmp_path / "excluded.json"
    exclusions.write_text(json.dumps({"documents": [{
        "sha256": file_sha256(restricted), "doc_ids": ["old_restricted_id"], "title": "Restricted package",
        "status": "withdrawn", "reason": "For internal circulation only.",
    }]}), encoding="utf-8")
    return raw, registry, exclusions, restricted


def test_non_excluded_document_loads_and_records_its_hash(corpus):
    raw, registry, exclusions, _ = corpus
    (doc,) = load_all(raw, registry, exclusions)
    assert doc.excluded is None and not doc.errors and doc.pages
    assert doc.info.sha256 == file_sha256(raw / "inst" / "allowed.pdf")


def test_excluded_file_is_refused_by_hash_even_when_renamed(corpus):
    raw, registry, exclusions, restricted = corpus
    shutil.copy(restricted, raw / "inst" / "innocent_name.pdf")
    docs = {d.info.file_name: d for d in load_all(raw, registry, exclusions)}
    bad = docs["innocent_name.pdf"]
    assert bad.excluded and "exclusion list" in bad.excluded and "Restricted package" in bad.excluded
    assert bad.errors == [bad.excluded]
    assert bad.pages == [] and bad.page_count == 0  # Never read
    assert docs["allowed.pdf"].excluded is None


def test_excluded_doc_id_is_refused_even_for_a_different_file(corpus):
    raw, registry, exclusions, _ = corpus
    make_pdf(raw / "inst" / "new_edition.pdf", "A different edition")
    entries = json.loads(registry.read_text(encoding="utf-8"))
    entries["documents"]["inst/new_edition.pdf"] = {"doc_id": "old_restricted_id"}
    registry.write_text(json.dumps(entries), encoding="utf-8")
    docs = {d.info.file_name: d for d in load_all(raw, registry, exclusions)}
    assert docs["new_edition.pdf"].excluded


def test_exclusion_entry_needs_an_identifier(tmp_path):
    bad = tmp_path / "excluded.json"
    bad.write_text(json.dumps({"documents": [{"title": "No identifier"}]}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_exclusions(bad)
    assert load_exclusions(tmp_path / "missing.json") == []


@pytest.mark.parametrize("argv", [["build_index.py"], ["build_index.py", "--dry-run"]])
def test_build_index_refuses_before_embedding_or_saving(corpus, monkeypatch, argv, capsys):
    raw, registry, exclusions, restricted = corpus
    shutil.copy(restricted, raw / "inst" / "restricted_copy.pdf")
    docs = load_all(raw, registry, exclusions)
    monkeypatch.setattr(build_index, "load_all", lambda *args: docs)
    monkeypatch.setattr(build_index.Param2Client, "from_env",
                        classmethod(lambda cls, **kw: pytest.fail("API client created")))
    monkeypatch.setattr(build_index.VectorStore, "save", lambda self, d: pytest.fail("index saved"))
    monkeypatch.setattr(sys, "argv", argv)
    assert build_index.main() == 1
    out = capsys.readouterr().out
    assert "Refusing to build" in out and "Index not changed" in out


# ---------------------------------------------------------------------------
# The shipped exclusion list and the current corpus
# ---------------------------------------------------------------------------
def test_shipped_exclusion_list_is_well_formed():
    entries = load_exclusions(settings.EXCLUDED_DOCUMENTS)
    assert entries, "exclusion list is missing or empty"
    for e in entries:
        assert re.fullmatch(r"[0-9a-f]{64}", e["sha256"]), e["title"]
        assert e["status"] in {"withdrawn", "held"}
        assert e["reason"] and e["evidence"]["text"] and e["evidence"]["page"] and e["decided"]
    assert len({e["sha256"] for e in entries}) == len(entries)
    # The restricted NIPHM packages identified on 2026-12-16 stay excluded.
    names = {n for e in entries for n in e["file_names"]}
    assert {"Tomato-R.pdf", "Sugarcane.pdf", "Onion.pdf", "Redgram.pdf", "Wheat.pdf"} <= names
    assert any("ppqs_tomato_ipm" in e["doc_ids"] and e["status"] == "withdrawn" for e in entries)


def test_registry_has_no_excluded_document():
    excluded_ids = {i for e in load_exclusions(settings.EXCLUDED_DOCUMENTS) for i in e.get("doc_ids") or ()}
    registry = json.loads(settings.DOCUMENT_REGISTRY.read_text(encoding="utf-8"))["documents"]
    assert not excluded_ids & {entry["doc_id"] for entry in registry.values()}


@pytest.mark.skipif(not settings.RAW_DATA_DIR.exists(), reason="data/raw not present")
def test_no_excluded_file_in_raw_data():
    hashes = {e["sha256"] for e in load_exclusions(settings.EXCLUDED_DOCUMENTS)}
    found = [p.name for p in settings.RAW_DATA_DIR.rglob("*.pdf") if file_sha256(p) in hashes]
    assert not found
