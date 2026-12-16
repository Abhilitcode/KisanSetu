"""Measure retrieval quality on the labelled query set.

Reads data/eval/retrieval_queries.json, embeds each query with Param 2
(cached, so reruns make no API calls), ranks every chunk in an index with the
product's own Retriever.rank and reports, per query, the rank of the first
relevant passage, plus Hit@1, Hit@3, Hit@5 and MRR@10 overall and per query
language. Two modes are scored:
    semantic  Param 2 similarity only (language not passed)
    hybrid    what the app does: query language passed, so keyword matching
              is combined for passages in that language

Relevance comes from (doc_id, pages, regex) rules, not chunk IDs, so the
same labels can score an index built with different chunking.

Usage (from the project root):
    .kisansetu\\Scripts\\python.exe scripts\\evaluate_retrieval.py
    .kisansetu\\Scripts\\python.exe scripts\\evaluate_retrieval.py --json data\\eval\\results\\<name>.json
    .kisansetu\\Scripts\\python.exe scripts\\evaluate_retrieval.py --keyword-weight 0.3   # try another weight
    .kisansetu\\Scripts\\python.exe scripts\\evaluate_retrieval.py --index-dir data\\processed\\staging\\index ^
        --queries data\\eval\\tuning_queries.json      # staging index, tuning set

Query sets (data/eval/): retrieval_queries.json (development set of 16 Dec; the
keyword weight was chosen on it), tuning_queries.json (written from passages
already read: for tuning only) and heldout_queries.json (independently written;
see heldout_instructions.md). Score them separately; never merge them.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np  # noqa: E402

from config import settings  # noqa: E402
from src.retrieval.search import Retriever  # noqa: E402
from src.retrieval.vector_store import VectorStore  # noqa: E402

EVAL_FILE = settings.DATA_DIR / "eval" / "retrieval_queries.json"
QUERY_CACHE = settings.PROCESSED_DATA_DIR / "eval_cache" / "query_embeddings.npz"
CUTOFFS = (1, 3, 5)
MRR_DEPTH = 10

MODES = ("semantic", "hybrid")


@dataclass(frozen=True)
class EvalQuery:
    id: str
    language: str
    topic: str
    query: str


def load_eval_set(path: Path = EVAL_FILE) -> tuple[list[EvalQuery], dict[str, list[dict]]]:
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    queries = [EvalQuery(**q) for q in data["queries"]]
    topics = data["topics"]
    unknown = {q.topic for q in queries} - topics.keys()
    if unknown:
        raise ValueError(f"Queries reference unknown topics: {sorted(unknown)}")
    return queries, topics


def is_relevant(record: dict, rules: list[dict]) -> bool:
    for rule in rules:
        if record.get("doc_id") != rule["doc_id"]:
            continue
        if rule.get("pages") is not None and record.get("page") not in rule["pages"]:
            continue
        if re.search(rule["pattern"], record.get("text", ""), re.IGNORECASE):
            return True
    return False


def relevance_mask(store: VectorStore, rules: list[dict]) -> np.ndarray:
    return np.array([is_relevant(r, rules) for r in store.records], dtype=bool)


class _CachedQueries:
    """Stands in for the embedder: evaluation passes precomputed query vectors to Retriever.rank."""

    model = settings.PARAM2_MODEL

    def embed_query(self, text: str) -> np.ndarray:  # pragma: no cover - never called
        raise RuntimeError("Evaluation uses cached query vectors.")


def _cache_key(model: str, instruction: str, text: str) -> str:
    return hashlib.sha256(f"{model}\x1f{instruction}\x1f{text}".encode()).hexdigest()


def embed_queries(texts: list[str], cache_path: Path = QUERY_CACHE) -> np.ndarray:
    """Embed queries with Param 2, reusing cached vectors for unchanged text."""
    from src.embeddings.param2_client import Param2Client

    model, instruction = settings.PARAM2_MODEL, settings.PARAM2_QUERY_INSTRUCTION
    cache: dict[str, np.ndarray] = {}
    if cache_path.exists():
        with np.load(cache_path) as npz:
            cache = {k: npz[k] for k in npz.files}
    keys = [_cache_key(model, instruction, t) for t in texts]
    missing = [i for i, k in enumerate(keys) if k not in cache]
    if missing:
        client = Param2Client.from_env()
        try:
            for i in missing:
                cache[keys[i]] = client.embed_query(texts[i])
        finally:  # Keep what was embedded even if a later request fails
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            np.savez(cache_path, **cache)
            print(f"API requests sent: {client.requests_sent} (including retries); "
                  f"usage {client.usage or 'not reported'}")
    print(f"Query embeddings: {len(texts) - len(missing)} cached, {len(missing)} from the API")
    return np.vstack([cache[k] for k in keys])


def evaluate(
    retriever: Retriever,
    queries: list[EvalQuery],
    topics: dict[str, list[dict]],
    query_vectors: np.ndarray,
    mode: str = "hybrid",
) -> dict:
    """Score one mode. first_relevant_rank is 1-based; None if no relevant chunk exists in the index."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    store = retriever.store
    per_query = []
    for q, vec in zip(queries, query_vectors):
        mask = relevance_mask(store, topics[q.topic])
        ranking = retriever.rank(vec, q.query, q.language if mode == "hybrid" else None)
        order = ranking.order
        hits = np.flatnonzero(mask[order])
        first = int(hits[0]) + 1 if hits.size else None
        per_query.append({
            "id": q.id,
            "language": q.language,
            "topic": q.topic,
            "query": q.query,
            "relevant_in_index": int(mask.sum()),
            "first_relevant_rank": first,
            "top1_chunk": store.records[int(order[0])]["chunk_id"] if order.size else None,
            # Crop filter only: crops used, and relevant passages it left out.
            "crops": sorted(ranking.crops),
            "relevant_excluded": int(mask.sum() - mask[order].sum()),
        })
    return {"mode": mode, "per_query": per_query, "summary": summarise(per_query)}


def _metrics(rows: list[dict]) -> dict:
    ranks = [r["first_relevant_rank"] for r in rows]
    out = {"n": len(rows)}
    for k in CUTOFFS:
        out[f"hit@{k}"] = round(sum(1 for r in ranks if r is not None and r <= k) / len(rows), 3)
    out[f"mrr@{MRR_DEPTH}"] = round(
        sum(1 / r for r in ranks if r is not None and r <= MRR_DEPTH) / len(rows), 3
    )
    return out


def summarise(per_query: list[dict]) -> dict:
    summary = {"all": _metrics(per_query)}
    for lang in sorted({r["language"] for r in per_query}):
        summary[lang] = _metrics([r for r in per_query if r["language"] == lang])
    return summary


def print_report(results: dict[str, dict]) -> None:
    modes = list(results)
    print("\nPer query: rank of the first relevant passage ('-' = beyond the whole index)")
    print(f"  {'id':<6}" + "".join(f"{m:>10}" for m in modes) + f"{'#rel':>6}  query")
    first = results[modes[0]]["per_query"]
    for i, row in enumerate(first):
        ranks = [results[m]["per_query"][i]["first_relevant_rank"] for m in modes]
        print(f"  {row['id']:<6}" + "".join(f"{r if r is not None else '-':>10}" for r in ranks)
              + f"{row['relevant_in_index']:>6}  {row['query']}")
    for mode in modes:
        print(f"\nSummary ({mode})")
        print(f"  {'subset':<8}{'n':>4}" + "".join(f"{'hit@' + str(k):>8}" for k in CUTOFFS) + f"{'mrr@' + str(MRR_DEPTH):>9}")
        for subset, m in results[mode]["summary"].items():
            print(f"  {subset:<8}{m['n']:>4}" + "".join(f"{m[f'hit@{k}']:>8.3f}" for k in CUTOFFS)
                  + f"{m[f'mrr@{MRR_DEPTH}']:>9.3f}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--index-dir", type=Path, default=settings.INDEX_DIR)
    parser.add_argument("--keyword-weight", type=float, default=settings.KEYWORD_WEIGHT)
    parser.add_argument("--queries", type=Path, default=EVAL_FILE, help="query set to score")
    parser.add_argument("--crop-filter", action=argparse.BooleanOptionalAction, default=settings.CROP_FILTER,
                        help="leave out passages tagged with crops the question does not name")
    parser.add_argument("--json", type=Path, help="Also write the full result as JSON")
    args = parser.parse_args()

    queries, topics = load_eval_set(args.queries)
    if not queries:
        print(f"No queries in {args.queries}. Nothing to evaluate.")
        return 1
    store = VectorStore.load(args.index_dir)
    retriever = Retriever(store, _CachedQueries(), keyword_weight=args.keyword_weight, crop_filter=args.crop_filter)
    vectors = embed_queries([q.query for q in queries])
    results = {mode: evaluate(retriever, queries, topics, vectors, mode) for mode in MODES}

    empty = [r["id"] for r in results["semantic"]["per_query"] if r["relevant_in_index"] == 0]
    if empty:
        print(f"WARNING: no relevant chunk in this index for: {', '.join(empty)} (check labels)")
    print(f"Index: {args.index_dir} ({len(store)} chunks, built {store.info.get('built_at')}); "
          f"queries: {args.queries.name} ({len(queries)}); keyword weight {args.keyword_weight}; "
          f"crop filter {'on' if args.crop_filter else 'off'}")
    print_report(results)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "index_dir": str(args.index_dir),
            "queries_file": str(args.queries),
            "chunk_count": len(store),
            "index_built_at": store.info.get("built_at"),
            "keyword_weight": args.keyword_weight,
            "crop_filter": args.crop_filter,
            "results": results,
        }
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
