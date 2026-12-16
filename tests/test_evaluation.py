"""Evaluation harness tests: label matching, metrics and the integrity of the labelled set."""

import sys

from config import settings

sys.path.insert(0, str(settings.PROJECT_ROOT / "scripts"))
import evaluate_retrieval as ev  # noqa: E402


def test_relevance_rules():
    rules = [{"doc_id": "d", "pages": [2, 3], "pattern": "stem fly"}]
    assert ev.is_relevant({"doc_id": "d", "page": 2, "text": "Control of Stem Fly"}, rules)
    assert not ev.is_relevant({"doc_id": "d", "page": 4, "text": "stem fly"}, rules)
    assert not ev.is_relevant({"doc_id": "x", "page": 2, "text": "stem fly"}, rules)
    assert ev.is_relevant({"doc_id": "d", "page": 99, "text": "stem fly"}, [{**rules[0], "pages": None}])


def test_metrics():
    rows = [
        {"language": "en", "first_relevant_rank": 1},
        {"language": "en", "first_relevant_rank": 4},
        {"language": "hi", "first_relevant_rank": None},
        {"language": "hi", "first_relevant_rank": 20},
    ]
    summary = ev.summarise(rows)
    assert summary["all"]["hit@1"] == 0.25 and summary["all"]["hit@5"] == 0.5
    assert summary["all"]["mrr@10"] == round((1 + 0.25) / 4, 3)  # Ranks beyond 10 count as 0
    assert summary["hi"]["mrr@10"] == 0


def test_labelled_set_is_consistent():
    queries, topics = ev.load_eval_set()
    assert len({q.id for q in queries}) == len(queries)
    assert all(q.language in settings.SUPPORTED_LANGUAGES for q in queries)
    assert all(rule["pattern"] and rule["doc_id"] for rules in topics.values() for rule in rules)


def test_retired_questions_are_kept_but_never_scored():
    import json
    data = json.loads(ev.EVAL_FILE.read_text(encoding="utf-8"))
    retired = data.get("retired", {})
    queries, topics = ev.load_eval_set()
    active_ids = {q.id for q in queries}
    for q in retired.get("queries", []):
        assert q["id"] not in active_ids  # IDs are never reused
        assert q["topic"] in retired["topics"] and q["topic"] not in topics
    assert retired.get("reason") if retired.get("queries") else True
    # No active rule points at a withdrawn document.
    from src.ingestion.document_loader import load_exclusions
    withdrawn = {i for e in load_exclusions(settings.EXCLUDED_DOCUMENTS) for i in e.get("doc_ids") or ()}
    assert not withdrawn & {rule["doc_id"] for rules in topics.values() for rule in rules}
