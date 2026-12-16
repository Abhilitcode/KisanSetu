"""Local vector store: a NumPy matrix plus chunk records.

For a corpus of a few hundred to a few thousand chunks, exact cosine
similarity over an in-memory matrix is fast (well under a millisecond per
query) and needs no extra dependency. Vectors are L2-normalised when the
store is built, so cosine similarity is a single matrix-vector product.

On-disk layout (directory, default data/processed/index/):
    vectors.npy      float32 array, shape (n_chunks, dim), L2-normalised
    chunks.jsonl     one chunk record (text + metadata) per line, same order
    index_info.json  model, dimension, counts, build time, documents

Saving writes a new directory and then swaps it in, so an interrupted build
never leaves a half-written index behind.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

VECTORS_FILE = "vectors.npy"
CHUNKS_FILE = "chunks.jsonl"
INFO_FILE = "index_info.json"


class VectorStoreError(RuntimeError):
    """Raised when an index is missing, inconsistent or unusable."""


def normalize_rows(vectors: np.ndarray) -> np.ndarray:
    """L2-normalise each row; zero rows are rejected."""
    vectors = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=-1, keepdims=True)
    if np.any(norms == 0):
        raise VectorStoreError("Cannot normalise a zero vector.")
    return vectors / norms


@dataclass
class VectorStore:
    vectors: np.ndarray  # (n, dim), L2-normalised
    records: list[dict]  # Chunk records aligned with vectors
    info: dict

    def __post_init__(self) -> None:
        if self.vectors.ndim != 2 or self.vectors.shape[0] != len(self.records):
            raise VectorStoreError(
                f"Vectors {self.vectors.shape} do not match {len(self.records)} chunk records."
            )
        ids = [r["chunk_id"] for r in self.records]
        if len(ids) != len(set(ids)):
            raise VectorStoreError("Duplicate chunk_id values in the index.")

    @classmethod
    def build(cls, vectors: np.ndarray, records: list[dict], *, model: str, extra_info: dict | None = None) -> VectorStore:
        """Create a store from raw (unnormalised) embeddings."""
        vectors = normalize_rows(vectors)
        info = {
            "model": model,
            "dimension": int(vectors.shape[1]) if vectors.size else 0,
            "chunk_count": len(records),
            "normalized": True,
            "similarity": "cosine",
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            **(extra_info or {}),
        }
        return cls(vectors=vectors, records=records, info=info)

    @property
    def dimension(self) -> int:
        return int(self.vectors.shape[1])

    def __len__(self) -> int:
        return len(self.records)

    def similarities(self, query_vector: np.ndarray) -> np.ndarray:
        """Cosine similarity of the query to every chunk, in row order."""
        query = np.asarray(query_vector, dtype=np.float32).reshape(-1)
        if query.shape[0] != self.dimension:
            raise VectorStoreError(f"Query dimension {query.shape[0]} does not match index dimension {self.dimension}.")
        return self.vectors @ normalize_rows(query[None, :])[0]

    def search(self, query_vector: np.ndarray, top_k: int) -> list[tuple[int, float]]:
        """Return (row index, cosine similarity) for the top_k most similar chunks."""
        if len(self) == 0 or top_k <= 0:
            return []
        scores = self.similarities(query_vector)
        k = min(top_k, len(scores))
        top = np.argpartition(-scores, k - 1)[:k]
        top = top[np.argsort(-scores[top], kind="stable")]
        return [(int(i), float(scores[i])) for i in top]

    def embeddings_by_hash(self) -> dict[str, np.ndarray]:
        """Map text_hash -> stored (normalised) vector, for reuse on rebuild."""
        return {r["text_hash"]: self.vectors[i] for i, r in enumerate(self.records) if r.get("text_hash")}

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------
    def save(self, directory: Path) -> None:
        directory = Path(directory)
        staging = directory.with_name(directory.name + ".tmp")
        backup = directory.with_name(directory.name + ".old")
        for leftover in (staging, backup):
            if leftover.exists():
                shutil.rmtree(leftover)
        staging.mkdir(parents=True)

        np.save(staging / VECTORS_FILE, self.vectors)
        with (staging / CHUNKS_FILE).open("w", encoding="utf-8") as fh:
            for record in self.records:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        with (staging / INFO_FILE).open("w", encoding="utf-8") as fh:
            json.dump(self.info, fh, ensure_ascii=False, indent=2)

        if directory.exists():
            directory.rename(backup)
        staging.rename(directory)
        if backup.exists():
            shutil.rmtree(backup)

    @classmethod
    def load(cls, directory: Path) -> VectorStore:
        directory = Path(directory)
        paths = [directory / name for name in (VECTORS_FILE, CHUNKS_FILE, INFO_FILE)]
        missing = [p.name for p in paths if not p.exists()]
        if missing:
            raise VectorStoreError(
                f"No usable index at {directory} (missing {', '.join(missing)}). "
                "Build it with: python scripts/build_index.py"
            )
        vectors = np.load(paths[0])
        with paths[1].open(encoding="utf-8") as fh:
            records = [json.loads(line) for line in fh if line.strip()]
        with paths[2].open(encoding="utf-8") as fh:
            info = json.load(fh)
        return cls(vectors=vectors, records=records, info=info)
