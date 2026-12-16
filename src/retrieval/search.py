"""Search over the persisted index.

    query -> Param 2 embedding -> cosine similarity against every stored chunk
          (+ BM25 keyword score for chunks in the query's language)
          -> top-k original passages with full source metadata

No answer is generated, no passage is summarised or translated. Cross-lingual
matching (e.g. a Hindi query finding an English passage) relies entirely on
Param 2 placing equivalent meanings close together: keyword matching is only
applied to passages written in the query's language (see lexical.py and
settings.KEYWORD_WEIGHT).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import numpy as np

from config import settings
# Param2Error is re-exported so the UI can handle service failures without
# importing the embedding client itself.
from src.embeddings.param2_client import Param2Client, Param2Error  # noqa: F401
from src.retrieval.crops import detect_crops
from src.retrieval.lexical import BM25Index, min_max, scale_to_max
from src.retrieval.vector_store import VectorStore, VectorStoreError


class QueryEmbedder(Protocol):
    model: str

    def embed_query(self, text: str) -> np.ndarray: ...


@dataclass(frozen=True)
class SearchResult:
    rank: int  # 1 = best
    # Ranking score: what results are ordered by. With keyword matching it is
    # the combined 0-1 value, relative to this query only; without it, it
    # equals `similarity`.
    score: float
    similarity: float  # Param 2 cosine similarity between query and passage
    keyword_score: float | None  # 0-1 BM25 score scaled per query; None if keyword matching was not applied
    text: str  # Original passage, unaltered
    chunk_id: str
    doc_id: str
    title: str | None
    institution: str | None
    language: str | None
    page: int | None
    publication_year: int | None
    source_url: str | None
    file_name: str | None
    categories: tuple[str, ...] | None
    extraction_note: str | None
    section: str | None = None  # Section heading as printed in the source, if known
    crops: tuple[str, ...] | None = None  # Crops the whole document is about, if listed


@dataclass(frozen=True)
class SearchResponse:
    query: str
    language: str | None = None  # Query language given by the caller
    topic: str | None = None  # Topic filter given by the caller (None = all chunks)
    keyword_matching: bool = False  # True if keyword scores were combined into the ranking
    # Crops named in the query that were used to leave out passages tagged with
    # other crops (empty = no crop filtering applied).
    crops: tuple[str, ...] = ()
    results: list[SearchResult] = field(default_factory=list)
    embedding_latency_ms: float = 0.0
    search_latency_ms: float = 0.0

    @property
    def total_latency_ms(self) -> float:
        return self.embedding_latency_ms + self.search_latency_ms


@dataclass(frozen=True)
class Ranking:
    """Scores for every chunk (row order) and the row order of the ranking.

    With crop filtering, `order` leaves out the rows of passages tagged with
    other crops; scores of the remaining rows are unchanged."""

    order: np.ndarray
    score: np.ndarray
    similarity: np.ndarray
    keyword: np.ndarray | None  # None if keyword matching was not applied
    crops: frozenset[str] = frozenset()  # Crops used for filtering (empty = no filtering)


class Retriever:
    """Top-k retrieval over a VectorStore: Param 2 similarity, plus same-language keyword matching."""

    def __init__(self, store: VectorStore, embedder: QueryEmbedder, keyword_weight: float = settings.KEYWORD_WEIGHT,
                 crop_filter: bool = settings.CROP_FILTER) -> None:
        index_model = store.info.get("model")
        if index_model and index_model != embedder.model:
            raise VectorStoreError(
                f"Index was built with model {index_model!r} but the query embedder uses {embedder.model!r}. "
                "Rebuild the index."
            )
        if not 0 <= keyword_weight <= 1:
            raise ValueError("keyword_weight must be between 0 and 1.")
        self.store = store
        self.embedder = embedder
        self.keyword_weight = keyword_weight
        self.crop_filter = crop_filter
        self._row_crops = [frozenset(r.get("crops") or ()) for r in store.records]
        # One keyword index per document language, over that language's chunks only.
        rows_by_language: dict[str, list[int]] = {}
        for row, record in enumerate(store.records):
            if record.get("language"):
                rows_by_language.setdefault(record["language"], []).append(row)
        self._keyword_indexes = {
            language: (
                np.array(rows),
                BM25Index([store.records[r]["text"] for r in rows], k1=settings.BM25_K1, b=settings.BM25_B),
            )
            for language, rows in rows_by_language.items()
        }

    def search(self, query: str, top_k: int = settings.TOP_K, language: str | None = None,
               topic: str | None = None) -> SearchResponse:
        """Search the index. `language` is the query's language code (e.g. "mr");
        it enables keyword matching against passages in that language.

        `topic` (a settings.CATEGORIES key) keeps only passages tagged with that
        topic; passages without a topic are excluded. Ranking is computed over
        all passages first, so filtering never changes a passage's score."""
        query = query.strip()
        if not query:
            raise ValueError("Query is empty.")
        if language is not None and language not in settings.SUPPORTED_LANGUAGES:
            raise ValueError(f"Unsupported language {language!r}.")
        if topic is not None and topic not in settings.CATEGORIES:
            raise ValueError(f"Unsupported topic {topic!r}.")

        start = time.perf_counter()
        query_vector = self.embedder.embed_query(query)
        embedded = time.perf_counter()
        ranking = self.rank(query_vector, query, language)
        order = ranking.order
        if topic is not None:
            order = order[self._topic_mask(topic)[order]]
        rows = order[: max(top_k, 0)]
        results = [self._to_result(rank, int(row), ranking) for rank, row in enumerate(rows, start=1)]
        finished = time.perf_counter()

        return SearchResponse(
            query=query,
            language=language,
            topic=topic,
            keyword_matching=ranking.keyword is not None,
            crops=tuple(sorted(ranking.crops)),
            results=results,
            embedding_latency_ms=(embedded - start) * 1000,
            search_latency_ms=(finished - embedded) * 1000,
        )

    def rank(self, query_vector: np.ndarray, query: str, language: str | None = None) -> Ranking:
        """Score and order every chunk. Used by search() and by the evaluation script.

        With crop filtering on, passages tagged only with crops the query does not
        name are left out of `order` (see query_crops); untagged passages stay."""
        if len(self.store) == 0:
            empty = np.zeros(0)
            return Ranking(order=empty.astype(int), score=empty, similarity=empty, keyword=None)
        similarity = self.store.similarities(query_vector).astype(np.float64)
        keyword_index = self._keyword_indexes.get(language) if language and self.keyword_weight > 0 else None
        keyword = None
        score = similarity
        if keyword_index is not None:
            rows, index = keyword_index
            keyword = np.zeros(len(self.store))
            keyword[rows] = scale_to_max(index.scores(query))
            score = (1 - self.keyword_weight) * min_max(similarity) + self.keyword_weight * keyword
        order = np.argsort(-score, kind="stable")
        crops = self.query_crops(query)
        if crops:
            order = order[self._crop_mask(crops)[order]]
        return Ranking(order=order, score=score, similarity=similarity, keyword=keyword, crops=crops)

    def query_crops(self, query: str) -> frozenset[str]:
        """Crops named in the query (see crops.py); empty if crop filtering is off or none is named.

        A named crop counts even if no passage is tagged with it: a question about
        sugarcane only, with no sugarcane tags, keeps the untagged passages and
        leaves out those tagged with other crops."""
        if not self.crop_filter:
            return frozenset()
        return detect_crops(query)

    def _crop_mask(self, crops: frozenset[str]) -> np.ndarray:
        """True for passages kept for a query about `crops`: untagged, or sharing a crop with it."""
        return np.array([not row or bool(row & crops) for row in self._row_crops], dtype=bool)

    def _topic_mask(self, topic: str) -> np.ndarray:
        """True for chunks tagged with `topic`, in row order."""
        return np.array([topic in (r.get("categories") or ()) for r in self.store.records], dtype=bool)

    def _to_result(self, rank: int, row: int, ranking: Ranking) -> SearchResult:
        r = self.store.records[row]
        categories = r.get("categories")
        return SearchResult(
            rank=rank,
            score=round(float(ranking.score[row]), 6),
            similarity=round(float(ranking.similarity[row]), 6),
            keyword_score=None if ranking.keyword is None else round(float(ranking.keyword[row]), 6),
            text=r["text"],
            chunk_id=r["chunk_id"],
            doc_id=r["doc_id"],
            title=r.get("title"),
            institution=r.get("institution"),
            language=r.get("language"),
            page=r.get("page"),
            publication_year=r.get("publication_year"),
            source_url=r.get("source_url"),
            file_name=r.get("file_name"),
            categories=tuple(categories) if categories else None,
            extraction_note=r.get("extraction_note"),
            section=r.get("section"),
            crops=tuple(r["crops"]) if r.get("crops") else None,
        )


def load_retriever(index_dir: Path | None = None, store: VectorStore | None = None) -> Retriever:
    """A retriever over the persisted index, with a Param 2 client configured from .env.

    Pass an already-loaded `store` to reuse it; otherwise the index is read
    from `index_dir` (default settings.INDEX_DIR). Loading never embeds
    passages: their vectors come from the index."""
    if store is None:
        store = VectorStore.load(index_dir or settings.INDEX_DIR)
    return Retriever(store, Param2Client.from_env())
