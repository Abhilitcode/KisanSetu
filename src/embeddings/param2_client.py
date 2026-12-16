"""Client for the BharatGen Param 2 embedding API.

This module is the only place in KisanSetu that talks to the embedding
service. Everything else works with plain NumPy vectors.

API contract (from the BharatGen Techfest '26 "Param Embeddings Lab"):
    POST {PARAM2_API_URL}
    Authorization: Bearer <key>
    {"model": "param2-embedding", "input": "<text>" | ["<text>", ...]}
    -> {"data": [{"embedding": [...], "index": 0?}, ...], "usage": {...}}

Batch input (a list) is used when the server accepts it. If a batch request
is rejected or returns the wrong number of vectors, the client falls back to
one text per request for the rest of its lifetime.

The API key is never logged, printed or included in error messages.
"""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Sequence

import numpy as np
import requests
from dotenv import load_dotenv

from config import settings

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class Param2Error(RuntimeError):
    """Raised when the embedding service cannot produce valid embeddings."""


class Param2Client:
    """Embeds documents and queries with Param 2."""

    def __init__(
        self,
        api_key: str,
        *,
        url: str = settings.PARAM2_API_URL,
        model: str = settings.PARAM2_MODEL,
        timeout: float = settings.PARAM2_TIMEOUT_SECONDS,
        batch_size: int = settings.PARAM2_BATCH_SIZE,
        max_retries: int = settings.PARAM2_MAX_RETRIES,
        query_instruction: str = settings.PARAM2_QUERY_INSTRUCTION,
        session: requests.Session | None = None,
    ) -> None:
        if not api_key or not api_key.strip():
            raise Param2Error("Param 2 API key is empty.")
        self._api_key = api_key.strip()
        self.url = url
        self.model = model
        self.timeout = timeout
        self.batch_size = max(1, batch_size)
        self.max_retries = max(0, max_retries)
        self.query_instruction = query_instruction
        self._session = session or requests.Session()
        self.batch_supported: bool | None = None  # Unknown until first batch call
        self.dimension: int | None = None
        # Usage tracking (read-only counters): HTTP requests sent, including retries,
        # and the numeric fields of each response's "usage" object, summed.
        self.requests_sent = 0
        self.usage: dict[str, int] = {}

    @classmethod
    def from_env(cls, **kwargs) -> Param2Client:
        """Create a client using the key from the environment or the project's .env file."""
        load_dotenv(settings.ENV_FILE, override=False)
        key = os.getenv(settings.PARAM2_API_KEY_ENV, "")
        if not key.strip():
            raise Param2Error(
                f"Environment variable {settings.PARAM2_API_KEY_ENV} is not set. "
                f"Add it to {settings.ENV_FILE.name} in the project root."
            )
        return cls(key, **kwargs)

    def __repr__(self) -> str:  # Never expose the key.
        return f"Param2Client(model={self.model!r}, url={self.url!r})"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        """Embed passages for indexing. Returns an array of shape (len(texts), dim)."""
        texts = [self._validate_text(t) for t in texts]
        if not texts:
            return np.empty((0, self.dimension or 0), dtype=np.float32)
        vectors: list[np.ndarray] = []
        for start in range(0, len(texts), self.batch_size):
            vectors.extend(self._embed_many(texts[start : start + self.batch_size]))
        return np.vstack(vectors)

    def embed_query(self, text: str) -> np.ndarray:
        """Embed a search query. Returns a vector of shape (dim,)."""
        text = self._validate_text(text)
        if self.query_instruction:
            text = f"{self.query_instruction}{text}"
        return self._embed_one(text)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    @staticmethod
    def _validate_text(text: str) -> str:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Cannot embed empty text.")
        return text

    def _embed_many(self, texts: list[str]) -> list[np.ndarray]:
        if len(texts) == 1 or self.batch_supported is False:
            return [self._embed_one(t) for t in texts]
        try:
            vectors = self._parse(self._post(texts), expected=len(texts))
            self.batch_supported = True
            return vectors
        except Param2Error as exc:
            if self.batch_supported:  # Batching worked before: this is a real failure.
                raise
            logger.warning("Batch embedding not accepted (%s); using one text per request.", exc)
            self.batch_supported = False
            return [self._embed_one(t) for t in texts]

    def _embed_one(self, text: str) -> np.ndarray:
        return self._parse(self._post(text), expected=1)[0]

    def _post(self, payload_input: str | list[str]) -> dict:
        headers = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        payload = {"model": self.model, "input": payload_input}
        last_error = "unknown error"
        for attempt in range(self.max_retries + 1):
            self.requests_sent += 1
            try:
                response = self._session.post(self.url, headers=headers, json=payload, timeout=self.timeout)
            except requests.RequestException as exc:
                last_error = f"network error: {type(exc).__name__}"
            else:
                if response.status_code == 200:
                    try:
                        body = response.json()
                    except ValueError as exc:
                        raise Param2Error("Param 2 returned a non-JSON response.") from exc
                    usage = body.get("usage") if isinstance(body, dict) else None
                    if isinstance(usage, dict):
                        for key, value in usage.items():
                            if isinstance(value, int) and not isinstance(value, bool):
                                self.usage[key] = self.usage.get(key, 0) + value
                    return body
                last_error = f"HTTP {response.status_code}: {response.text[:300]}"
                if response.status_code not in _RETRYABLE_STATUS:
                    raise Param2Error(f"Param 2 request failed ({last_error})")
            if attempt < self.max_retries:
                delay = 2**attempt
                logger.warning("Param 2 request failed (%s); retrying in %ss.", last_error, delay)
                time.sleep(delay)
        raise Param2Error(f"Param 2 request failed after {self.max_retries + 1} attempts ({last_error})")

    def _parse(self, body: dict, expected: int) -> list[np.ndarray]:
        data = body.get("data") if isinstance(body, dict) else None
        if not isinstance(data, list):
            raise Param2Error(f"Malformed Param 2 response: no 'data' list (keys: {list(body)[:5]}).")
        if len(data) != expected:
            raise Param2Error(f"Param 2 returned {len(data)} embeddings for {expected} inputs.")
        if all(isinstance(item, dict) and isinstance(item.get("index"), int) for item in data):
            data = sorted(data, key=lambda item: item["index"])

        vectors = []
        for item in data:
            embedding = item.get("embedding") if isinstance(item, dict) else None
            if not isinstance(embedding, list) or not embedding:
                raise Param2Error("Malformed Param 2 response: missing or empty 'embedding'.")
            try:
                vector = np.asarray(embedding, dtype=np.float32)
            except (TypeError, ValueError) as exc:
                raise Param2Error("Malformed Param 2 response: non-numeric embedding.") from exc
            if vector.ndim != 1 or not np.all(np.isfinite(vector)):
                raise Param2Error("Malformed Param 2 response: invalid embedding values.")
            if self.dimension is None:
                self.dimension = vector.shape[0]
            elif vector.shape[0] != self.dimension:
                raise Param2Error(
                    f"Inconsistent embedding dimension: got {vector.shape[0]}, expected {self.dimension}."
                )
            vectors.append(vector)
        return vectors
