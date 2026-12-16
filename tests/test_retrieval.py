"""Vector store and retrieval tests with a fake query embedder (no network)."""

import numpy as np
import pytest

from src.retrieval.search import Retriever
from src.retrieval.vector_store import VectorStore, VectorStoreError


def record(i, **extra):
    return {
        "chunk_id": f"doc:p{i}:c{i}",
        "text": f"passage {i}",
        "text_hash": f"h{i}",
        "doc_id": "doc",
        "page": i,
        "title": "Title",
        "institution": "Inst",
        "language": "en",
        "publication_year": 2014,
        "source_url": None,
        "file_name": "doc.pdf",
        "categories": ["pest_disease"],
        "extraction_note": None,
        **extra,
    }


@pytest.fixture
def store():
    vectors = np.array([[1, 0, 0], [0, 1, 0], [0.9, 0.1, 0], [0, 0, 5]], dtype=np.float32)
    return VectorStore.build(vectors, [record(i) for i in range(4)], model="param2-embedding")


class FakeEmbedder:
    model = "param2-embedding"

    def __init__(self, vector):
        self.vector = np.asarray(vector, dtype=np.float32)
        self.queries = []

    def embed_query(self, text):
        self.queries.append(text)
        return self.vector


def test_vectors_are_normalised_and_search_ranks_by_cosine(store):
    assert np.allclose(np.linalg.norm(store.vectors, axis=1), 1.0)
    hits = store.search(np.array([2.0, 0.0, 0.0]), top_k=2)
    assert [i for i, _ in hits] == [0, 2]
    assert hits[0][1] == pytest.approx(1.0)


def test_top_k_larger_than_store(store):
    assert len(store.search(np.array([1.0, 1.0, 1.0]), top_k=50)) == 4


def test_dimension_mismatch_raises(store):
    with pytest.raises(VectorStoreError):
        store.search(np.array([1.0, 0.0]), top_k=1)


def test_save_and_load_roundtrip(store, tmp_path):
    index_dir = tmp_path / "index"
    store.save(index_dir)
    store.save(index_dir)  # Rerun replaces, never appends
    loaded = VectorStore.load(index_dir)
    assert len(loaded) == len(store)
    assert loaded.records == store.records
    assert np.allclose(loaded.vectors, store.vectors)
    assert loaded.info["model"] == "param2-embedding"
    assert not (tmp_path / "index.tmp").exists() and not (tmp_path / "index.old").exists()


def test_missing_index_gives_clear_error(tmp_path):
    with pytest.raises(VectorStoreError, match="build_index"):
        VectorStore.load(tmp_path / "nothing")


def test_duplicate_chunk_ids_rejected():
    with pytest.raises(VectorStoreError):
        VectorStore.build(np.eye(2), [record(1), record(1)], model="m")


def test_retriever_returns_ranked_passages_with_metadata(store):
    response = Retriever(store, FakeEmbedder([1, 0.05, 0])).search("  how to control pests?  ", top_k=3)
    assert response.query == "how to control pests?"
    assert [r.rank for r in response.results] == [1, 2, 3]
    scores = [r.score for r in response.results]
    assert scores == sorted(scores, reverse=True)
    top = response.results[0]
    assert top.text == "passage 0" and top.page == 0 and top.institution == "Inst"
    assert top.categories == ("pest_disease",)
    assert response.embedding_latency_ms >= 0 and response.total_latency_ms >= response.search_latency_ms


def test_retriever_rejects_empty_query_and_model_mismatch(store):
    with pytest.raises(ValueError):
        Retriever(store, FakeEmbedder([1, 0, 0])).search("   ")
    other = FakeEmbedder([1, 0, 0])
    other.model = "some-other-model"
    with pytest.raises(VectorStoreError):
        Retriever(store, other)


# ---------------------------------------------------------------------------
# Same-language keyword matching
# ---------------------------------------------------------------------------
@pytest.fixture
def mixed_store():
    # Row 0 is semantically closest to the query vector [1, 0, 0]; rows 1 and 2 are farther.
    vectors = np.array([[1, 0, 0], [0.6, 0.8, 0], [0.6, 0.8, 0]], dtype=np.float32)
    records = [
        record(0, text="general crop advice", language="en"),
        record(1, text="ऊसातील तण नियंत्रण", language="mr", section="कृषिविद्या"),
        record(2, text="ऊसातील तण नियंत्रण", language="en"),  # Same words, but an English-tagged passage
    ]
    return VectorStore.build(vectors, records, model="param2-embedding")


def test_keyword_matching_only_boosts_passages_in_query_language(mixed_store):
    retriever = Retriever(mixed_store, FakeEmbedder([1, 0, 0]), keyword_weight=0.6)
    response = retriever.search("ऊसातील तण", top_k=3, language="mr")
    assert response.keyword_matching and response.language == "mr"
    assert [r.chunk_id for r in response.results][0] == "doc:p1:c1"  # Marathi passage lifted by keywords
    by_id = {r.chunk_id: r for r in response.results}
    assert by_id["doc:p1:c1"].keyword_score == 1.0
    assert by_id["doc:p2:c2"].keyword_score == 0.0  # Other-language passage gets no keyword credit
    assert by_id["doc:p1:c1"].section == "कृषिविद्या"
    assert all(-1 <= r.similarity <= 1 for r in response.results)


def test_without_language_or_without_documents_in_it_ranking_is_semantic(mixed_store):
    retriever = Retriever(mixed_store, FakeEmbedder([1, 0, 0]), keyword_weight=0.6)
    for language in (None, "hi"):  # No Hindi passages in the store
        response = retriever.search("ऊसातील तण", top_k=3, language=language)
        assert not response.keyword_matching
        assert response.results[0].chunk_id == "doc:p0:c0"
        assert all(r.keyword_score is None and r.score == r.similarity for r in response.results)


def test_keyword_weight_zero_disables_keyword_matching(mixed_store):
    response = Retriever(mixed_store, FakeEmbedder([1, 0, 0]), keyword_weight=0).search("ऊसातील", language="mr")
    assert not response.keyword_matching and response.results[0].chunk_id == "doc:p0:c0"


def test_invalid_language_and_weight_rejected(mixed_store):
    retriever = Retriever(mixed_store, FakeEmbedder([1, 0, 0]))
    with pytest.raises(ValueError):
        retriever.search("query", language="xx")
    with pytest.raises(ValueError):
        Retriever(mixed_store, FakeEmbedder([1, 0, 0]), keyword_weight=1.5)


# ---------------------------------------------------------------------------
# Topic filtering
# ---------------------------------------------------------------------------
@pytest.fixture
def topic_store():
    vectors = np.array([[1, 0, 0], [0.9, 0.1, 0], [0.8, 0.2, 0], [0.7, 0.3, 0]], dtype=np.float32)
    records = [
        record(0, categories=None),  # Untagged, and the closest passage
        record(1, categories=["crop_cultivation"], section="Horticulture"),
        record(2, categories=["pest_disease"]),
        record(3, categories=["crop_cultivation", "irrigation"]),
    ]
    return VectorStore.build(vectors, records, model="param2-embedding")


def test_topic_filter_keeps_only_tagged_passages_and_excludes_untagged(topic_store):
    retriever = Retriever(topic_store, FakeEmbedder([1, 0, 0]))
    response = retriever.search("query", top_k=5, topic="crop_cultivation")
    assert response.topic == "crop_cultivation"
    assert [r.chunk_id for r in response.results] == ["doc:p1:c1", "doc:p3:c3"]
    assert [r.rank for r in response.results] == [1, 2]
    assert response.results[0].section == "Horticulture"  # Original heading preserved


def test_no_topic_includes_untagged_passages(topic_store):
    response = Retriever(topic_store, FakeEmbedder([1, 0, 0])).search("query", top_k=5)
    assert response.topic is None
    assert response.results[0].chunk_id == "doc:p0:c0" and response.results[0].categories is None
    assert len(response.results) == 4


def test_topic_filter_does_not_change_scores(topic_store):
    retriever = Retriever(topic_store, FakeEmbedder([1, 0, 0]))
    everything = {r.chunk_id: r.score for r in retriever.search("query", top_k=5).results}
    filtered = retriever.search("query", top_k=5, topic="pest_disease").results
    assert [(r.chunk_id, r.score) for r in filtered] == [("doc:p2:c2", everything["doc:p2:c2"])]


def test_topic_with_no_passages_returns_empty_and_unknown_topic_rejected(topic_store):
    retriever = Retriever(topic_store, FakeEmbedder([1, 0, 0]))
    assert retriever.search("query", topic="weather_advisory").results == []
    with pytest.raises(ValueError):
        retriever.search("query", topic="all")


def test_result_carries_crops(topic_store):
    topic_store.records[0]["crops"] = ["Tomato"]
    top = Retriever(topic_store, FakeEmbedder([1, 0, 0])).search("query", top_k=1).results[0]
    assert top.crops == ("Tomato",)


# ---------------------------------------------------------------------------
# Crop filtering (settings.CROP_FILTER; off by default)
# ---------------------------------------------------------------------------
@pytest.fixture
def crop_store():
    vectors = np.array([[1, 0, 0], [0.9, 0.1, 0], [0.8, 0.2, 0], [0.7, 0.3, 0], [0.6, 0.4, 0]], dtype=np.float32)
    records = [
        record(0, crops=["Cotton"]),  # Closest passage, about another crop
        record(1, crops=None),  # Untagged (e.g. a university recommendation)
        record(2, crops=["Soybean"]),
        record(3, crops=["Chickpea"]),
        record(4, crops=["Soybean", "Chickpea"]),
    ]
    return VectorStore.build(vectors, records, model="param2-embedding")


def ids(response):
    return [r.chunk_id for r in response.results]


def test_crop_filter_follows_settings_and_off_changes_nothing(crop_store):
    from config import settings
    assert settings.CROP_FILTER is True  # Enabled in production on 2026-12-17 (PROJECT_HANDOFF.md §25)
    assert Retriever(crop_store, FakeEmbedder([1, 0, 0])).crop_filter is True
    retriever = Retriever(crop_store, FakeEmbedder([1, 0, 0]), crop_filter=False)
    response = retriever.search("stem fly in soybean", top_k=5)
    assert response.crops == () and len(response.results) == 5
    assert ids(response)[0] == "doc:p0:c0"


def test_crop_filter_drops_other_crops_keeps_untagged_and_scores(crop_store):
    plain = Retriever(crop_store, FakeEmbedder([1, 0, 0]))
    filtered = Retriever(crop_store, FakeEmbedder([1, 0, 0]), crop_filter=True)
    scores = {r.chunk_id: r.score for r in plain.search("stem fly in soybean", top_k=5).results}
    response = filtered.search("stem fly in soybean", top_k=5)
    assert response.crops == ("Soybean",)
    assert ids(response) == ["doc:p1:c1", "doc:p2:c2", "doc:p4:c4"]  # Cotton and chickpea-only rows left out
    assert [r.rank for r in response.results] == [1, 2, 3]
    assert all(r.score == scores[r.chunk_id] for r in response.results)


def test_crop_filter_multi_crop_query_keeps_every_named_crop(crop_store):
    response = Retriever(crop_store, FakeEmbedder([1, 0, 0]), crop_filter=True).search(
        "pod borer in chickpea after cotton", top_k=5)
    assert response.crops == ("Chickpea", "Cotton")
    assert ids(response) == ["doc:p0:c0", "doc:p1:c1", "doc:p3:c3", "doc:p4:c4"]


def test_crop_filter_ignores_queries_without_a_crop(crop_store):
    retriever = Retriever(crop_store, FakeEmbedder([1, 0, 0]), crop_filter=True)
    for query in ("how to use pheromone traps", "millet processing", "2 gram per litre"):
        response = retriever.search(query, top_k=5)
        assert response.crops == () and len(response.results) == 5


def test_crop_filter_for_a_crop_nobody_is_tagged_with_keeps_only_untagged(crop_store):
    # No passage is tagged Sugarcane: every tagged passage is about another crop.
    response = Retriever(crop_store, FakeEmbedder([1, 0, 0]), crop_filter=True).search(
        "उसातील हुमणी नियंत्रण", top_k=5, language="mr")
    assert response.crops == ("Sugarcane",) and ids(response) == ["doc:p1:c1"]
    # With a tagged crop as well, that crop's passages stay too (intercropping questions).
    response = Retriever(crop_store, FakeEmbedder([1, 0, 0]), crop_filter=True).search(
        "intercropping pigeonpea with soybean", top_k=5)
    assert response.crops == ("Pigeonpea", "Soybean")
    assert ids(response) == ["doc:p1:c1", "doc:p2:c2", "doc:p4:c4"]


def test_crop_filter_with_language_and_topic(crop_store):
    crop_store.records[2]["categories"] = ["irrigation"]
    response = Retriever(crop_store, FakeEmbedder([1, 0, 0]), crop_filter=True).search(
        "सोयाबीन में सिंचाई", top_k=5, language="hi", topic="irrigation")
    assert response.crops == ("Soybean",) and ids(response) == ["doc:p2:c2"]


def test_rank_order_excludes_filtered_rows_only(crop_store):
    retriever = Retriever(crop_store, FakeEmbedder([1, 0, 0]), crop_filter=True)
    ranking = retriever.rank(np.array([1.0, 0, 0]), "कापूस गुलाबी बोंडअळी", "mr")
    assert ranking.crops == frozenset({"Cotton"})
    assert sorted(ranking.order.tolist()) == [0, 1]
    assert ranking.score.shape == (5,)  # Scores still cover every passage
