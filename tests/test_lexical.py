"""BM25 keyword scoring tests."""

import numpy as np

from src.retrieval.lexical import BM25Index, min_max, tokenize


def test_tokenize_latin_and_devanagari_without_danda():
    assert tokenize("Stem Fly। तना मक्खी, नियंत्रण।") == ["stem", "fly", "तना", "मक्खी", "नियंत्रण"]
    assert tokenize("75:30:30 N:P2O5") == ["75", "30", "30", "n", "p2o5"]


def test_bm25_prefers_matching_and_rarer_terms():
    texts = ["girdle beetle control in soybean", "soybean rust spray", "soybean sowing time", "tomato fruit borer"]
    index = BM25Index(texts)
    scores = index.scores("girdle beetle soybean")
    assert int(np.argmax(scores)) == 0
    assert scores[3] == 0  # No query term
    # "girdle" (1 document) outweighs "soybean" (3 documents).
    assert index.scores("girdle")[0] > index.scores("soybean")[1]


def test_bm25_no_match_and_empty_query_give_zeros():
    index = BM25Index(["alpha beta", "gamma"])
    assert not index.scores("delta").any()
    assert not index.scores("").any()


def test_min_max():
    assert np.allclose(min_max(np.array([2.0, 4.0, 3.0])), [0, 1, 0.5])
    assert not min_max(np.array([5.0, 5.0])).any()


def test_scale_to_max_keeps_single_match():
    from src.retrieval.lexical import scale_to_max
    assert np.allclose(scale_to_max(np.array([0.0, 2.0, 1.0])), [0, 1, 0.5])
    assert np.allclose(scale_to_max(np.array([3.0])), [1.0])  # min-max would give 0
    assert not scale_to_max(np.zeros(3)).any()
