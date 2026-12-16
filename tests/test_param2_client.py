"""Param2Client tests with a fake HTTP session (no network, no real key)."""

import numpy as np
import pytest

from src.embeddings.param2_client import Param2Client, Param2Error

FAKE_KEY = "test-key-not-real-123456"


class FakeResponse:
    def __init__(self, status_code=200, body=None, text=""):
        self.status_code = status_code
        self._body = body
        self.text = text

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


class FakeSession:
    """Answers each POST with a deterministic embedding per input text."""

    def __init__(self, dim=4, reject_lists=False, responses=None):
        self.dim = dim
        self.reject_lists = reject_lists
        self.responses = list(responses or [])
        self.calls = []

    def post(self, url, headers, json, timeout):
        self.calls.append({"headers": headers, "json": json})
        if self.responses:
            return self.responses.pop(0)
        inputs = json["input"]
        if isinstance(inputs, list) and self.reject_lists:
            return FakeResponse(400, text="input must be a string")
        texts = inputs if isinstance(inputs, list) else [inputs]
        data = [{"index": i, "embedding": [float(len(t)), float(i), 1.0, 0.5][: self.dim]} for i, t in enumerate(texts)]
        return FakeResponse(200, {"data": list(reversed(data))})  # Out of order on purpose


def make_client(session, **kwargs):
    return Param2Client(FAKE_KEY, session=session, max_retries=0, **kwargs)


def test_request_format_matches_reference_api():
    session = FakeSession()
    make_client(session).embed_query("namaste")
    call = session.calls[0]
    assert call["headers"]["Authorization"] == f"Bearer {FAKE_KEY}"
    assert call["json"] == {"model": "param2-embedding", "input": "namaste"}


def test_batch_results_are_reordered_by_index():
    session = FakeSession()
    vectors = make_client(session, batch_size=8).embed_documents(["a", "bbb", "cc"])
    assert vectors.shape == (3, 4)
    assert vectors[:, 0].tolist() == [1.0, 3.0, 2.0]  # len(text) of a, bbb, cc in input order
    assert len(session.calls) == 1


def test_falls_back_to_single_requests_when_batches_rejected():
    session = FakeSession(reject_lists=True)
    client = make_client(session, batch_size=8)
    vectors = client.embed_documents(["a", "bb"])
    assert vectors.shape == (2, 4)
    assert client.batch_supported is False


def test_query_instruction_is_prepended_when_configured():
    session = FakeSession()
    make_client(session, query_instruction="query: ").embed_query("x")
    assert session.calls[0]["json"]["input"] == "query: x"


@pytest.mark.parametrize(
    "body",
    [{"error": "bad"}, {"data": []}, {"data": [{"embedding": []}]}, {"data": [{"embedding": ["a", "b"]}]}],
)
def test_malformed_responses_raise(body):
    session = FakeSession(responses=[FakeResponse(200, body)])
    with pytest.raises(Param2Error):
        make_client(session).embed_query("x")


def test_http_error_raises_without_leaking_key():
    session = FakeSession(responses=[FakeResponse(401, text="unauthorized")])
    client = make_client(session)
    with pytest.raises(Param2Error) as err:
        client.embed_query("x")
    assert "401" in str(err.value)
    assert FAKE_KEY not in str(err.value)
    assert FAKE_KEY not in repr(client)


def test_inconsistent_dimensions_raise():
    session = FakeSession(
        responses=[FakeResponse(200, {"data": [{"embedding": [1.0, 2.0]}]}), FakeResponse(200, {"data": [{"embedding": [1.0]}]})]
    )
    client = make_client(session)
    client.embed_query("a")
    with pytest.raises(Param2Error):
        client.embed_query("b")


def test_empty_text_and_missing_key_are_rejected(monkeypatch):
    with pytest.raises(ValueError):
        make_client(FakeSession()).embed_query("   ")
    with pytest.raises(Param2Error):
        Param2Client("")
    assert np.asarray(make_client(FakeSession()).embed_documents([])).size == 0
