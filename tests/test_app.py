"""Streamlit UI tests (streamlit.testing.v1.AppTest), offline.

A small index is written to a temporary directory and the Param 2 client is
replaced by a fake query embedder, so the app runs its real wiring
(get_store -> load_retriever -> Retriever.search) without network access.
"""

from pathlib import Path

import numpy as np
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from config import settings
from src.embeddings.param2_client import Param2Client, Param2Error
from src.retrieval.vector_store import VectorStore

APP = str(Path(__file__).resolve().parent.parent / "app.py")
MR_NOTE = "The PDF uses legacy fonts, so some Devanagari characters in the extracted text are wrong."


def record(i, text, language, categories, **extra):
    return {
        "chunk_id": f"d{i}:p{i + 1}:c0",
        "text": text,
        "text_hash": f"h{i}",
        "doc_id": f"d{i}",
        "page": i + 1,
        "title": f"Document {i}",
        "institution": f"Institute {i}",
        "language": language,
        "publication_year": 2026,
        "source_url": None,
        "file_name": f"d{i}.pdf",
        "categories": categories,
        "extraction_note": None,
        "section": None,
        "crops": None,
        **extra,
    }


RECORDS = [
    record(0, "Sugarcane weed control: apply herbicide <b>pre-emergence</b>.\nThen hoe at 30 days.", "en",
           ["crop_cultivation"], section="Agronomy"),
    record(1, "ऊसातील तण नियंत्रण शिफारस", "mr", ["crop_cultivation"], section="कृषिविद्या", extraction_note=MR_NOTE),
    record(2, "Tomato fruit borer: release Trichogramma.", "en", ["pest_disease"], crops=["Tomato"],
           source_url="https://example.org/tomato.pdf"),
    record(3, "Sodic soil reclamation with a bacterial consortium.", "en", None, section="Plant Pathology"),
]
VECTORS = np.array([[1, 0, 0, 0], [0.9, 0.1, 0, 0], [0.5, 0.5, 0, 0], [0.95, 0, 0.05, 0]], dtype=np.float32)


class FakeEmbedder:
    model = "param2-embedding"

    def __init__(self):
        self.queries = []
        self.fail = False

    def embed_query(self, text):
        if self.fail:
            raise Param2Error("service down")
        self.queries.append(text)
        return np.array([1, 0, 0, 0], dtype=np.float32)

    def embed_documents(self, texts):  # The app must never embed passages
        raise AssertionError("The app tried to re-embed passages.")


@pytest.fixture
def env(tmp_path, monkeypatch):
    index_dir = tmp_path / "index"
    VectorStore.build(VECTORS, [dict(r) for r in RECORDS], model="param2-embedding").save(index_dir)
    monkeypatch.setattr(settings, "INDEX_DIR", index_dir)
    embedder = FakeEmbedder()
    monkeypatch.setattr(Param2Client, "from_env", classmethod(lambda cls, **kw: embedder))
    loads = []
    real_load = VectorStore.load.__func__
    monkeypatch.setattr(VectorStore, "load", classmethod(lambda cls, d: loads.append(d) or real_load(cls, d)))
    st.cache_resource.clear()
    yield embedder, loads
    st.cache_resource.clear()


def run_app():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    return at


def search(at, query, language="en", topic="all"):
    at.text_input[0].set_value(query)
    at.selectbox(key="search_language").set_value(language)
    at.selectbox(key="topic").set_value(topic)
    next(b for b in at.button if b.label == "Search").click()
    at.run()
    assert not at.exception
    return at


def page_html(at):
    return "\n".join(m.value for m in at.markdown)


def test_first_render_shows_dataset_coverage_from_the_index(env):
    at = run_app()
    text = page_html(at)
    assert "Your results will appear here" in text
    assert "No sources in the library yet" in text  # weather_advisory has 0 passages
    assert "2 passages in the library" in text  # crop_cultivation
    assert "no documents yet" in text  # Hindi: no documents, not claimed
    assert "Crop-specific guides: <b>Tomato</b>" in text
    options = at.selectbox(key="topic").options
    assert any("Weather Advisories (no sources yet)" == o for o in options)


@pytest.mark.parametrize("language, query", [
    ("en", "How can farmers control weeds in sugarcane?"),
    ("hi", "गन्ने की फसल में खरपतवार को कैसे नियंत्रित करें?"),
    ("mr", "ऊस पिकातील तणांचे नियंत्रण कसे करावे?"),
])
def test_search_in_each_language_shows_original_passages_with_sources(env, language, query):
    embedder, _ = env
    at = search(run_app(), query, language)
    assert embedder.queries == [query]  # The question is embedded once, unchanged
    text = page_html(at)
    # Passages verbatim (HTML-escaped, line breaks kept), with source attribution.
    assert "Sugarcane weed control: apply herbicide &lt;b&gt;pre-emergence&lt;/b&gt;.<br>Then hoe at 30 days." in text
    assert "ऊसातील तण नियंत्रण शिफारस" in text
    assert "Document 0" in text and "Institute 0" in text and "PDF page 1" in text and "Published 2026" in text
    assert "Section in the document: <b>Agronomy</b>" in text
    assert "Original language: <b>English</b>" in text and "Original language: <b>मराठी (Marathi)</b>" in text
    assert "Search time:" in text
    if language == "hi":
        assert "No हिन्दी (Hindi) documents in the library yet" in text
    else:
        assert "documents in the library yet" not in text
    if language != "en":
        assert "Found across languages" in text
    assert "confidence" not in text.lower().replace("not a measure of confidence", "")


def test_marathi_results_carry_the_extraction_warning_and_others_do_not(env):
    at = search(run_app(), "ऊस तण", "mr")
    cards = [m.value for m in at.markdown if 'class="ks-result"' in m.value]
    # The question names sugarcane (ऊस), which no passage is tagged with, so with the production crop filter
    # the Tomato-tagged passage is left out and the 3 untagged passages remain.
    assert len(cards) == 3 and all("Tomato fruit borer" not in c for c in cards)
    marathi = [c for c in cards if "ऊसातील" in c]
    assert len(marathi) == 1 and "Text may contain errors" in marathi[0] and MR_NOTE in marathi[0]
    assert all("Text may contain errors" not in c for c in cards if c not in marathi)


def test_topic_filter_excludes_untagged_and_other_topics(env):
    at = search(run_app(), "weeds", "en", "crop_cultivation")
    text = page_html(at)
    assert "Sugarcane weed control" in text and "ऊसातील" in text
    assert "Sodic soil reclamation" not in text  # Untagged
    assert "Tomato fruit borer" not in text  # Other topic
    assert "Topic: <b>Crop Cultivation</b>" in text


def test_all_topics_includes_untagged_passages(env):
    text = page_html(search(run_app(), "weeds", "en", "all"))
    assert "Sodic soil reclamation" in text
    assert "Section in the document: <b>Plant Pathology</b>" in text


def test_topic_without_sources_says_so_and_does_not_search(env):
    embedder, _ = env
    text = page_html(search(run_app(), "rain forecast", "en", "weather_advisory"))
    assert "No sources for this topic yet" in text
    assert embedder.queries == []


def test_source_url_shown_only_when_present(env):
    text = page_html(search(run_app(), "tomato", "en", "pest_disease"))
    assert 'href="https://example.org/tomato.pdf"' in text
    text = page_html(search(run_app(), "weeds", "en", "crop_cultivation"))
    assert "Open the original source" not in text


def test_index_is_loaded_once_and_never_re_embedded(env):
    embedder, loads = env
    at = run_app()
    for query in ("first question", "second question", "third question"):
        search(at, query)
    assert len(loads) == 1  # Cached across reruns
    assert embedder.queries == ["first question", "second question", "third question"]
    run_app()  # A new session reuses the cached index
    assert len(loads) == 1


def test_empty_question_shows_prompt_without_searching(env):
    embedder, _ = env
    at = run_app()
    next(b for b in at.button if b.label == "Search").click()
    at.run()
    assert "Please type your question" in page_html(at) and embedder.queries == []


def test_service_failure_shows_friendly_message(env):
    embedder, _ = env
    embedder.fail = True
    text = page_html(search(run_app(), "weeds"))
    assert "The search service is not responding" in text
    assert "service down" not in text


def test_missing_index_shows_build_instructions(env, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "INDEX_DIR", tmp_path / "missing")
    st.cache_resource.clear()
    text = page_html(search(run_app(), "weeds"))
    assert "The document library is not ready" in text and "build_index.py" in text


def test_query_text_is_escaped(env):
    text = page_html(search(run_app(), "<script>alert(1)</script> weeds"))
    assert "<script>" not in text and "&lt;script&gt;" in text


def test_ranking_details_are_labelled_as_not_confidence(env):
    at = search(run_app(), "weeds")
    assert len(at.expander) == 1 and at.expander[0].label == "How these results were ranked"
    caption = " ".join(c.value for c in at.caption)
    assert "not a measure of confidence" in caption


# --- Search context indicator (above the results) -------------------------------------------------

def context_html(at):
    blocks = [m.value for m in at.markdown if 'class="ks-context"' in m.value]
    assert len(blocks) <= 1
    return blocks[0] if blocks else ""


@pytest.mark.parametrize("language, query, title, expected", [
    ("en", "How can farmers control weeds in sugarcane?", "Search context",
     ["Language: <b>English</b>", "Crop: <b>Sugarcane</b>"]),
    ("hi", "गन्ने की फसल में खरपतवार को कैसे नियंत्रित करें?", "खोज का संदर्भ",
     ["भाषा: <b>हिन्दी</b>", "फसल: <b>गन्ना</b>"]),
    ("mr", "ऊस पिकातील तणांचे नियंत्रण कसे करावे?", "शोध संदर्भ",
     ["भाषा: <b>मराठी</b>", "पीक: <b>ऊस</b>"]),
])
def test_search_context_in_the_questions_language(env, language, query, title, expected):
    at = search(run_app(), query, language)
    ctx = context_html(at)
    assert title in ctx and f'lang="{language}"' in ctx and all(e in ctx for e in expected)
    # Shown above the summary and the result cards.
    values = [m.value for m in at.markdown]
    first_card = next(i for i, v in enumerate(values) if 'class="ks-result"' in v)
    summary = next(i for i, v in enumerate(values) if 'class="ks-summary"' in v)
    assert values.index(ctx) < summary < first_card


def test_search_context_selected_topic_and_uncertain_language(env):
    # Devanagari question with English selected: language uncertain -> English labels, no language line.
    ctx = context_html(search(run_app(), "ऊस तण", "en", "crop_cultivation"))
    assert "Search context" in ctx and "Language:" not in ctx
    assert "Crop: <b>Sugarcane</b>" in ctx
    assert "Topic: <b>Crop Cultivation</b> (selected filter)" in ctx


def test_search_context_has_no_stale_values(env):
    at = run_app()
    ctx = context_html(search(at, "सोयाबीन में तना मक्खी", "hi", "pest_disease"))
    assert "फसल: <b>सोयाबीन</b>" in ctx and "चुना गया फ़िल्टर" in ctx
    ctx = context_html(search(at, "weeds", "en", "all"))  # Same session, new question and filters
    assert "Language: <b>English</b>" in ctx
    assert "Crop" not in ctx and "Topic" not in ctx and "सोयाबीन" not in ctx and "खोज" not in ctx


def test_search_context_only_after_a_search(env):
    at = run_app()
    assert context_html(at) == ""  # Before any search
    next(b for b in at.button if b.label == "Search").click()
    at.run()
    assert context_html(at) == ""  # Empty question
    assert context_html(search(run_app(), "rain forecast", "en", "weather_advisory")) == ""  # Not searched


def test_search_context_leaves_results_and_citations_unchanged(env):
    import app as ui
    from src.retrieval.search import Retriever
    embedder, _ = env
    at = search(run_app(), "ऊस तण", "mr", "all")
    cards = [m.value for m in at.markdown if 'class="ks-result"' in m.value]
    assert embedder.queries == ["ऊस तण"]  # The indicator makes no extra embedding call
    store = VectorStore.load(settings.INDEX_DIR)
    response = Retriever(store, FakeEmbedder()).search("ऊस तण", top_k=settings.TOP_K, language="mr")
    expected = [" ".join(line.strip() for line in ui.result_card(r, "mr").splitlines() if line.strip())
                for r in response.results]
    assert cards == expected  # Same passages, order and source details as the retrieval layer returns
    assert all("ks-context" not in c for c in cards)
