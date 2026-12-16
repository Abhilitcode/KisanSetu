"""Staging workflow for the retrieval evaluation (2026-12-17): no network, no production changes.

Covers the staging options of build_index.py (and its refusal to write a staging
corpus into the production index), several registries in load_all, the copy plan
of prepare_staging.py, the Param 2 usage counters, the shipped staging manifest
and the separation of the tuning, held-out and development query sets.
"""

import json
import sys

import numpy as np
import pymupdf
import pytest

from config import settings
from src.embeddings.param2_client import Param2Client
from src.ingestion.chunking import chunk_document
from src.ingestion.document_loader import load_all, load_registry
from src.retrieval.vector_store import VectorStore

sys.path.insert(0, str(settings.PROJECT_ROOT / "scripts"))
import build_index  # noqa: E402
import evaluate_retrieval  # noqa: E402
import prepare_staging  # noqa: E402

EVAL_DIR = settings.DATA_DIR / "eval"


def make_pdf(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = pymupdf.open()
    page = pdf.new_page()
    for line in range(6):
        page.insert_text((72, 100 + line * 40), f"{text} line {line}: spray neem seed kernel extract.")
    pdf.save(path)
    return path


def write_registry(path, entries):
    path.write_text(json.dumps({"documents": entries}), encoding="utf-8")
    return path


@pytest.fixture
def staging(tmp_path):
    raw = tmp_path / "raw"
    make_pdf(raw / "a" / "one.pdf", "First guide")
    make_pdf(raw / "b" / "two.pdf", "Second guide")
    main = write_registry(tmp_path / "documents.json", {"a/one.pdf": {"doc_id": "one", "title": "One"}})
    extra = write_registry(tmp_path / "experimental.json", {"b/two.pdf": {"doc_id": "two_experimental", "language": "hi"}})
    return raw, main, extra


def no_api_no_save(monkeypatch):
    monkeypatch.setattr(build_index.Param2Client, "from_env",
                        classmethod(lambda cls, **kw: pytest.fail("API client created")))
    monkeypatch.setattr(build_index.VectorStore, "save", lambda self, d: pytest.fail("index saved"))


# --- load_all with several registries ---------------------------------------------------------

def test_load_all_merges_registries(staging):
    raw, main, extra = staging
    assert {d.info.relative_path: d.info.doc_id for d in load_all(raw, main)}["b/two.pdf"] != "two_experimental"
    docs = {d.info.relative_path: d.info for d in load_all(raw, [main, extra])}
    assert docs["a/one.pdf"].doc_id == "one" and docs["b/two.pdf"].doc_id == "two_experimental"
    assert docs["b/two.pdf"].language == "hi"


def test_load_all_rejects_a_path_in_two_registries(staging, tmp_path):
    raw, main, _ = staging
    clash = write_registry(tmp_path / "clash.json", {"a/one.pdf": {"doc_id": "other"}})
    with pytest.raises(ValueError, match="a/one.pdf"):
        load_all(raw, [main, clash])


# --- build_index.py staging options -------------------------------------------------------------

@pytest.mark.parametrize("extra_args", [["--raw-dir", "RAW"], ["--registry", "MAIN", "EXTRA"],
                                        ["--raw-dir", "RAW", "--index-dir", str(settings.INDEX_DIR)]])
def test_staging_corpus_is_never_written_to_the_production_index(staging, monkeypatch, capsys, extra_args):
    raw, main, extra = staging
    args = [{"RAW": str(raw), "MAIN": str(main), "EXTRA": str(extra)}.get(a, a) for a in extra_args]
    monkeypatch.setattr(build_index, "load_all", lambda *a: pytest.fail("documents loaded"))
    no_api_no_save(monkeypatch)
    monkeypatch.setattr(sys, "argv", ["build_index.py", *args])
    assert build_index.main() == 1
    assert "cannot be written to the production index" in capsys.readouterr().out


def test_staging_dry_run_reports_the_embedding_plan_and_saves_nothing(staging, tmp_path, monkeypatch, capsys):
    raw, main, extra = staging
    chunks = [c for d in load_all(raw, [main, extra]) for c in chunk_document(d)]
    assert len(chunks) == 2
    reuse_dir = tmp_path / "previous_index"  # Holds the first chunk only, embedded with the same model
    VectorStore.build(np.ones((1, 4)), [chunks[0].to_record()], model=settings.PARAM2_MODEL).save(reuse_dir)
    index_dir = tmp_path / "staging_index"
    no_api_no_save(monkeypatch)
    monkeypatch.setattr(sys, "argv", ["build_index.py", "--raw-dir", str(raw), "--registry", str(main), str(extra),
                                      "--index-dir", str(index_dir), "--reuse-from", str(reuse_dir), "--dry-run"])
    assert build_index.main() == 0
    out = capsys.readouterr().out
    characters = f"{len(chunks[1].text):,} characters"
    assert f"Embedding plan: 2 chunks, 1 reusable" in out and f"1 to embed ({characters})" in out
    assert "about 1 batch requests" in out and "Dry run" in out
    assert not index_dir.exists()


def test_reuse_ignores_indexes_of_another_model(tmp_path):
    VectorStore.build(np.ones((1, 4)), [{"chunk_id": "x", "text_hash": "h1", "text": "t"}],
                      model="another-model").save(tmp_path / "other")
    VectorStore.build(np.ones((1, 4)), [{"chunk_id": "y", "text_hash": "h2", "text": "u"}],
                      model=settings.PARAM2_MODEL).save(tmp_path / "same")
    reuse = build_index.previous_embeddings(settings.PARAM2_MODEL, [tmp_path / "other", tmp_path / "same",
                                                                    tmp_path / "missing"])
    assert set(reuse) == {"h2"}


# --- prepare_staging.py ---------------------------------------------------------------------------

@pytest.fixture
def candidates(tmp_path):
    raw = tmp_path / "raw"
    make_pdf(raw / "prod" / "p.pdf", "Production")
    cand = tmp_path / "corpus_staging"
    make_pdf(cand / "en" / "A.pdf", "Approved")
    make_pdf(cand / "hi" / "H.pdf", "Hindi")
    manifest = {"approved": {"inst/a.pdf": "en/A.pdf"}, "experimental": {"hi/H.pdf": "hi/H.pdf"}}
    return raw, cand, manifest


def test_staging_plan_keeps_the_experimental_document_out_of_the_approved_corpus(candidates, tmp_path):
    raw, cand, manifest = candidates
    folders = prepare_staging.plan(manifest, raw, cand)
    assert sorted(folders["raw"]) == ["inst/a.pdf", "prod/p.pdf"]
    assert sorted(folders["raw_hi"]) == ["hi/H.pdf", "inst/a.pdf", "prod/p.pdf"]
    target = tmp_path / "out" / "raw"
    make_pdf(target / "stale.pdf", "Left over from an earlier run")
    prepare_staging.copy_folder(folders["raw"], target)
    assert sorted(p.relative_to(target).as_posix() for p in target.rglob("*.pdf")) == ["inst/a.pdf", "prod/p.pdf"]


def test_staging_plan_rejects_missing_sources_and_clashing_paths(candidates):
    raw, cand, manifest = candidates
    with pytest.raises(FileNotFoundError):
        prepare_staging.plan({**manifest, "approved": {"inst/a.pdf": "en/missing.pdf"}}, raw, cand)
    with pytest.raises(ValueError, match="prod/p.pdf"):
        prepare_staging.plan({**manifest, "approved": {"prod/p.pdf": "en/A.pdf"}}, raw, cand)


# --- Param 2 usage counters --------------------------------------------------------------------------

class UsageSession:
    def __init__(self, status=(200,)):
        self.status = list(status)

    def post(self, url, headers, json, timeout):
        texts = json["input"] if isinstance(json["input"], list) else [json["input"]]
        code = self.status.pop(0) if self.status else 200

        class Response:
            status_code = code
            text = "busy"

            @staticmethod
            def json():
                return {"data": [{"index": i, "embedding": [1.0, 2.0]} for i in range(len(texts))],
                        "usage": {"prompt_tokens": 3 * len(texts), "total_tokens": 3 * len(texts), "note": "x"}}
        return Response()


def test_client_counts_requests_including_retries_and_sums_usage(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    client = Param2Client("test-key-not-real-123456", session=UsageSession(status=(503, 200)), max_retries=1,
                          batch_size=2)
    client.embed_documents(["a", "b", "c"])  # Batch of 2 (retried once) + batch of 1
    assert client.requests_sent == 3
    assert client.usage == {"prompt_tokens": 9, "total_tokens": 9}


# --- Shipped staging manifest and query sets -------------------------------------------------------

def test_staging_manifest_matches_the_registries():
    manifest = json.loads(prepare_staging.MANIFEST.read_text(encoding="utf-8"))
    production = load_registry()
    experimental = load_registry(settings.METADATA_DIR / "experimental_documents.json")
    assert len(manifest["approved"]) == 13 and set(manifest["approved"]) <= set(production)
    assert set(manifest["experimental"]) == set(experimental) and not set(experimental) & set(production)
    in_raw = {p.relative_to(settings.RAW_DATA_DIR).as_posix() for p in settings.RAW_DATA_DIR.rglob("*.pdf")}
    if not in_raw:
        pytest.skip("data/raw is not present")
    # Promoted on 2026-12-17 (PROJECT_HANDOFF.md §25): the 12 approved candidates except the CICR guide,
    # which stays staged until reproduction permission is established. The Hindi book stays out.
    held = {"icar/cicr/cotton_guide_north_zone_en.pdf"}
    assert in_raw & set(manifest["approved"]) == set(manifest["approved"]) - held
    assert not in_raw & held
    assert not in_raw & set(manifest["experimental"])


def _query_sets():
    return {name: evaluate_retrieval.load_eval_set(EVAL_DIR / name)
            for name in ("retrieval_queries.json", "tuning_queries.json", "heldout_queries.json",
                         "crop_stress_queries.json")}


def test_query_sets_are_separate_and_well_formed():
    sets = _query_sets()
    known_docs = {e["doc_id"] for path in (settings.DOCUMENT_REGISTRY, settings.METADATA_DIR / "experimental_documents.json")
                  for e in load_registry(path).values()}
    texts = {}
    for name, (queries, topics) in sets.items():
        assert len({q.id for q in queries}) == len(queries), name
        assert {q.language for q in queries} <= set(settings.SUPPORTED_LANGUAGES), name
        assert {rule["doc_id"] for rules in topics.values() for rule in rules} <= known_docs, name
        texts[name] = {q.query.strip().lower() for q in queries}
    names = list(texts)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert not texts[a] & texts[b], (a, b)
    tuning, _ = sets["tuning_queries.json"]
    assert {q.language for q in tuning} == {"en", "hi", "mr"}
    about = json.loads((EVAL_DIR / "tuning_queries.json").read_text(encoding="utf-8"))["_about"]
    assert "NOT an independent evaluation" in about
    stress = json.loads((EVAL_DIR / "crop_stress_queries.json").read_text(encoding="utf-8"))
    assert "NOT INDEPENDENT" in stress["_about"]
    assert set(stress["groups"]) == {q.id for q in sets["crop_stress_queries.json"][0]}


def test_empty_heldout_set_stops_before_loading_an_index_or_calling_the_api(monkeypatch, capsys):
    monkeypatch.setattr(evaluate_retrieval.VectorStore, "load", classmethod(lambda cls, d: pytest.fail("index loaded")))
    monkeypatch.setattr(evaluate_retrieval, "embed_queries", lambda *a, **k: pytest.fail("API called"))
    monkeypatch.setattr(sys, "argv", ["evaluate_retrieval.py", "--queries", str(EVAL_DIR / "heldout_queries.json")])
    if evaluate_retrieval.load_eval_set(EVAL_DIR / "heldout_queries.json")[0]:
        pytest.skip("held-out questions have been added")
    assert evaluate_retrieval.main() == 1
    assert "No queries" in capsys.readouterr().out
