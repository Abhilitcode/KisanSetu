"""Keyword (lexical) scoring with BM25. No model, no extra dependency.

Used alongside Param 2 semantic similarity: exact words in a farmer's question
(crop, pest, chemical names) that also appear in a passage raise its rank.
Keyword matching only makes sense between texts in the same language, so the
retriever applies it only to passages in the query's language; cross-language
matching is left entirely to Param 2.

Tokens are lower-cased runs of Latin letters, digits and Devanagari characters
(danda punctuation excluded). There is no stemming or stop-word list: BM25's
inverse document frequency already gives common words little weight.
"""

from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np

_TOKEN = re.compile(r"[0-9a-zऀ-ॣ०-ॿ]+")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class BM25Index:
    """Okapi BM25 over a fixed list of texts."""

    def __init__(self, texts: list[str], k1: float = 1.2, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.size = len(texts)
        counts = [Counter(tokenize(t)) for t in texts]
        lengths = np.array([sum(c.values()) for c in counts], dtype=np.float64)
        average = lengths.mean() if self.size and lengths.mean() > 0 else 1.0
        self._length_norm = k1 * (1 - b + b * lengths / average)

        rows: dict[str, list[int]] = {}
        freqs: dict[str, list[int]] = {}
        for row, counter in enumerate(counts):
            for term, tf in counter.items():
                rows.setdefault(term, []).append(row)
                freqs.setdefault(term, []).append(tf)
        self._postings = {t: (np.array(rows[t]), np.array(freqs[t], dtype=np.float64)) for t in rows}
        self._idf = {t: math.log(1 + (self.size - len(r) + 0.5) / (len(r) + 0.5)) for t, r in rows.items()}

    def scores(self, query: str) -> np.ndarray:
        """BM25 score of every text for the query (0 where no query term occurs)."""
        out = np.zeros(self.size, dtype=np.float64)
        for term in set(tokenize(query)):
            posting = self._postings.get(term)
            if posting is None:
                continue
            rows, tf = posting
            out[rows] += self._idf[term] * tf * (self.k1 + 1) / (tf + self._length_norm[rows])
        return out


def scale_to_max(values: np.ndarray) -> np.ndarray:
    """Divide non-negative scores (BM25) by their maximum; all zeros stay zeros.
    Unlike min-max, a single matching passage still gets 1.0."""
    values = np.asarray(values, dtype=np.float64)
    top = values.max() if values.size else 0.0
    return values / top if top > 0 else np.zeros_like(values)


def min_max(values: np.ndarray) -> np.ndarray:
    """Scale to [0, 1]; a constant array becomes all zeros."""
    values = np.asarray(values, dtype=np.float64)
    if values.size == 0:
        return values
    span = values.max() - values.min()
    return (values - values.min()) / span if span > 0 else np.zeros_like(values)
