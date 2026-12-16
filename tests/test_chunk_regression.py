"""MPKV 2026 chunk output must stay byte-for-byte identical to the saved baseline.

The baseline (tests/fixtures/mpkv_2026_chunk_baseline.json) was recorded on 2026-12-17
from the chunker as it was before changes A-E. A difference here is a regression to be
explained and approved, never accepted by re-recording the baseline.
"""

import hashlib
import json
from pathlib import Path

import pytest

from config import settings
from src.ingestion.chunking import chunk_document
from src.ingestion.document_loader import load_all

BASELINE = json.loads((Path(__file__).parent / "fixtures" / "mpkv_2026_chunk_baseline.json").read_text(encoding="utf-8"))
FILES = [
    "mpkv/recommendations_2026/mpkv_recommendations_2026_en.pdf",
    "mpkv/recommendations_2026/mpkv_recommendations_2026_mr.pdf",
]


def record_hash(obj) -> str:
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


@pytest.mark.skipif(
    not all((settings.RAW_DATA_DIR / f).exists() for f in FILES),
    reason="MPKV source PDFs not present (data/raw is not in git)",
)
@pytest.mark.parametrize("doc_id", sorted(BASELINE["documents"]))
def test_mpkv_2026_chunks_identical_to_baseline(doc_id):
    expected = BASELINE["documents"][doc_id]
    (doc,) = [d for d in load_all() if d.info.doc_id == doc_id]
    assert doc.info.sha256 == expected["file_sha256"], "the source PDF itself changed"
    records = [c.to_record() for c in chunk_document(doc)]
    actual = [{"chunk_id": r["chunk_id"], "hash": record_hash(r)} for r in records]
    # Compare per chunk first, so a failure names the chunks that differ.
    differing = [e["chunk_id"] for a, e in zip(actual, expected["records"]) if a != e]
    assert len(records) == expected["chunks"], f"chunk count {len(records)} != {expected['chunks']}"
    assert not differing, f"chunks differ from the baseline: {differing}"
    assert record_hash(records) == expected["all"]
