"""Integration tests on the real persisted index (skipped if it has not been built).

Query vectors are real Param 2 embeddings of labelled evaluation queries, read
from the evaluation cache, so no API call is made. These tests check wiring,
metadata and topic rules on the shipped data. They do not assert relevance:
that is measured by scripts/evaluate_retrieval.py.
"""

import hashlib
import json

import numpy as np
import pytest

from config import settings
from src.retrieval.catalog import build_catalog
from src.retrieval.search import Retriever, load_retriever
from src.retrieval.vector_store import VectorStore

QUERY_CACHE = settings.PROCESSED_DATA_DIR / "eval_cache" / "query_embeddings.npz"
QUERIES = settings.DATA_DIR / "eval" / "retrieval_queries.json"

pytestmark = pytest.mark.skipif(not (settings.INDEX_DIR / "chunks.jsonl").exists(), reason="index not built")


@pytest.fixture(scope="module")
def store():
    return VectorStore.load(settings.INDEX_DIR)


class CachedEmbedder:
    """Serves cached Param 2 query vectors; fails if anything else is embedded."""

    model = settings.PARAM2_MODEL

    def __init__(self):
        with np.load(QUERY_CACHE) as npz:
            self.cache = {k: npz[k] for k in npz.files}
        self.calls = 0

    def embed_query(self, text):
        self.calls += 1
        key = hashlib.sha256(f"{self.model}\x1f{settings.PARAM2_QUERY_INSTRUCTION}\x1f{text}".encode()).hexdigest()
        return self.cache[key]

    def embed_documents(self, texts):
        raise AssertionError("Passages must never be re-embedded at search time.")


def by_section(store, doc_id, section):
    return [r for r in store.records if r["doc_id"] == doc_id and r.get("section") == section]


def test_index_is_consistent(store):
    assert len(store) == store.vectors.shape[0] == store.info["chunk_count"]
    assert store.info["model"] == settings.PARAM2_MODEL
    assert len({r["chunk_id"] for r in store.records}) == len(store)
    assert all(r.get("title") and r.get("institution") and r.get("page") for r in store.records)


def test_index_contains_no_excluded_document(store):
    from src.ingestion.document_loader import load_exclusions
    exclusions = load_exclusions(settings.EXCLUDED_DOCUMENTS)
    hashes = {e["sha256"] for e in exclusions}
    doc_ids = {i for e in exclusions for i in e.get("doc_ids") or ()}
    documents = store.info["documents"]
    assert all(d.get("sha256") for d in documents), "index predates file hashes; rebuild it"
    assert not hashes & {d["sha256"] for d in documents}
    assert not doc_ids & {r["doc_id"] for r in store.records}
    # Every passage belongs to a document listed in the index summary.
    assert {r["doc_id"] for r in store.records} == {d["doc_id"] for d in documents}


PRODUCTION_DOC_IDS = {  # Owner-approved production corpus, 2026-12-17 (PROJECT_HANDOFF.md §25)
    "mpkv_recommendations_2026_en", "mpkv_recommendations_2026_mr", "ppqs_soybean_ipm",
    "mpkv_recommendations_2023_en", "mpkv_recommendations_2024_en", "mpkv_recommendations_2025_en",
    "pdkv_recommendations_2023_en", "pdkv_recommendations_2025_en", "dbskkv_recommendations_2018_en",
    "ppqs_cotton_ipm", "ppqs_rice_ipm", "ppqs_chickpea_ipm", "ppqs_groundnut_ipm", "niphm_brinjal_ipm",
    "iimr_millets_gap_manual_en",
}


def test_production_corpus_is_the_approved_one(store):
    doc_ids = {d["doc_id"] for d in store.info["documents"]}
    assert doc_ids == PRODUCTION_DOC_IDS
    # Held: the CICR guide (reproduction needs permission) and the Hindi millets book (extraction errors,
    # unresolved copyright) must not reach production.
    assert "cicr_cotton_guide_north_zone" not in doc_ids
    experimental = json.loads((settings.METADATA_DIR / "experimental_documents.json").read_text(encoding="utf-8"))
    assert not doc_ids & {e["doc_id"] for e in experimental["documents"].values()}
    assert not any(r["language"] == "hi" for r in store.records)


def test_catalog_reports_actual_coverage(store):
    catalog = build_catalog(store.records)
    for code, n in catalog["languages"].items():
        assert n == sum(1 for r in store.records if r["language"] == code)
    assert catalog["untagged_chunks"] == sum(1 for r in store.records if not r.get("categories"))
    # Crops come only from the registry's crop-specific documents.
    assert set(catalog["crops"]) == {c for r in store.records for c in (r.get("crops") or [])}


def test_mpkv_section_topic_mapping_and_headings_preserved(store):
    en = "mpkv_recommendations_2026_en"
    for section, topic in [("Agronomy", "crop_cultivation"), ("Horticulture", "crop_cultivation"),
                           ("Soil Science", "fertilizer_nutrient")]:
        chunks = by_section(store, en, section)
        assert chunks, section
        assert all(r["categories"] == [topic] for r in chunks), section


def test_recommendation_46_is_not_tagged_pest_disease_in_either_edition(store):
    en46 = [r for r in by_section(store, "mpkv_recommendations_2026_en", "Plant Pathology") if r["text"].startswith("46.")]
    mr46 = [r for r in store.records if r["doc_id"] == "mpkv_recommendations_2026_mr" and r["text"].startswith("४६)")]
    assert len(en46) == 1 and len(mr46) == 1
    assert en46[0]["categories"] is None and en46[0]["section"] == "Plant Pathology"
    assert mr46[0]["categories"] is None
    # Its Marathi continuation on the next page is untagged too.
    rows = [r["chunk_id"] for r in store.records]
    following = store.records[rows.index(mr46[0]["chunk_id"]) + 1]
    assert following["page"] == mr46[0]["page"] + 1 and following["categories"] is None
    # The other Plant Pathology recommendations keep their topic.
    others = [r for r in by_section(store, "mpkv_recommendations_2026_en", "Plant Pathology") if not r["text"].startswith("46.")]
    assert others and all(r["categories"] == ["pest_disease"] for r in others)


def test_marathi_chunks_carry_extraction_note(store):
    marathi = [r for r in store.records if r["language"] == "mr"]
    assert marathi and all(r.get("extraction_note") for r in marathi)
    assert not any(r.get("extraction_note") for r in store.records if r["language"] == "en")


@pytest.mark.skipif(not QUERY_CACHE.exists(), reason="evaluation query cache not present")
@pytest.mark.parametrize("language", ["en", "hi", "mr"])
def test_search_each_language_on_real_index_without_re_embedding(store, language):
    queries = json.loads(QUERIES.read_text(encoding="utf-8"))["queries"]
    query = next(q["query"] for q in queries if q["language"] == language)
    embedder = CachedEmbedder()
    response = Retriever(store, embedder).search(query, top_k=settings.TOP_K, language=language)
    assert embedder.calls == 1
    assert response.language == language and len(response.results) == settings.TOP_K
    # Keyword matching only where passages in the query's language exist.
    has_docs = any(r["language"] == language for r in store.records)
    assert response.keyword_matching == has_docs
    texts = {r["chunk_id"]: r["text"] for r in store.records}
    for result in response.results:
        assert result.text == texts[result.chunk_id]  # Verbatim from the index
        assert result.title and result.institution and result.page and result.language


@pytest.mark.skipif(not QUERY_CACHE.exists(), reason="evaluation query cache not present")
def test_topic_filter_on_real_index(store):
    queries = json.loads(QUERIES.read_text(encoding="utf-8"))["queries"]
    query = queries[0]["query"]
    retriever = Retriever(store, CachedEmbedder())
    for topic in settings.CATEGORIES:
        results = retriever.search(query, top_k=10, language="en", topic=topic).results
        assert all(topic in (r.categories or ()) for r in results)
        assert (len(results) > 0) == any(topic in (r.get("categories") or []) for r in store.records)


def test_load_retriever_reuses_a_given_store(store, monkeypatch):
    from src.embeddings.param2_client import Param2Client
    embedder = CachedEmbedder()
    monkeypatch.setattr(Param2Client, "from_env", classmethod(lambda cls, **kw: embedder))
    monkeypatch.setattr(VectorStore, "load", classmethod(lambda cls, d: pytest.fail("index reloaded")))
    assert load_retriever(store=store).store is store
