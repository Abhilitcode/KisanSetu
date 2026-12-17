"""Export the top-5 retrieval outputs of the shipped KisanSetu configuration.

For every question in the development, tuning and crop-stress sets, this script
ranks the production index with the product's own `Retriever.rank` (the code the
app uses) and writes the top 5 passages: passage ID, source document, PDF page,
ranking score, Param 2 similarity, keyword score and whether the passage matches
the question's relevance labels. Passage text is NOT written.

Guarantees:
- **Zero API calls.** Question vectors are read from the existing query cache
  (`data/processed/eval_cache/query_embeddings.npz`, read only). Creating a
  Param 2 client or sending any HTTP request raises an error and stops the run.
- **Shipped configuration only.** The run stops unless `CROP_FILTER` is True,
  `KEYWORD_WEIGHT` is 0.4 and the production index is the 15-document,
  1,790-passage index (`chunks.jsonl` SHA-256 checked).
- **Consistent with the saved results.** For each set, the ranks of the first
  relevant passage are recomputed with `scripts/evaluate_retrieval.py`'s own
  `evaluate()` and compared with the saved result file in `results/shipped/`;
  any difference stops the run.
- Nothing outside `evaluation/results/shipped/top5/` is written.

Usage (from the project root; needs the production index and query cache,
both git-ignored, see evaluation/README.md):
    .kisansetu\\Scripts\\python.exe evaluation\\scripts\\export_top5.py
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = EVAL_DIR.parent
for p in (PROJECT_ROOT, PROJECT_ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np  # noqa: E402
import requests  # noqa: E402

from config import settings  # noqa: E402
from src.embeddings import param2_client  # noqa: E402


# --- Zero-API guard: installed before anything else can create a client. ---
def _no_api(*_args, **_kwargs):
    raise RuntimeError("export_top5.py must not call the Param 2 API or open any HTTP connection.")


param2_client.Param2Client.__init__ = _no_api  # type: ignore[method-assign]
requests.Session.request = _no_api  # type: ignore[method-assign]

import evaluate_retrieval as ev  # noqa: E402  (scripts/evaluate_retrieval.py, unchanged)
from src.retrieval.search import Retriever  # noqa: E402
from src.retrieval.vector_store import VectorStore  # noqa: E402

# Shipped production state (PROJECT_HANDOFF.md §25).
EXPECTED_CHUNKS = 1790
EXPECTED_CHUNKS_SHA256 = "4d6cc2c23ce8c822e153a23c31d78fbde2e1ca3930178a87ea0c8ff52bc89975"
EXPECTED_KEYWORD_WEIGHT = 0.4
TOP_N = 5

SETS = [
    # (name, query file in evaluation/queries, saved shipped result file)
    ("development", "retrieval_queries.json", "2026-12-17_production15_dev_crop_filter.json"),
    ("tuning", "tuning_queries.json", "2026-12-17_production15_tuning_crop_filter.json"),
    ("crop_stress", "crop_stress_queries.json", "2026-12-17_production15_stress_crop_filter.json"),
]
OUT_DIR = EVAL_DIR / "results" / "shipped" / "top5"
COMPARED_FIELDS = ("id", "first_relevant_rank", "top1_chunk", "relevant_in_index", "crops", "relevant_excluded")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def check_shipped_configuration() -> VectorStore:
    problems = []
    if settings.CROP_FILTER is not True:
        problems.append(f"CROP_FILTER is {settings.CROP_FILTER!r}, expected True")
    if settings.KEYWORD_WEIGHT != EXPECTED_KEYWORD_WEIGHT:
        problems.append(f"KEYWORD_WEIGHT is {settings.KEYWORD_WEIGHT}, expected {EXPECTED_KEYWORD_WEIGHT}")
    chunks_sha = sha256_file(settings.INDEX_DIR / "chunks.jsonl")
    if chunks_sha != EXPECTED_CHUNKS_SHA256:
        problems.append(f"production chunks.jsonl SHA-256 is {chunks_sha}, expected {EXPECTED_CHUNKS_SHA256}")
    store = VectorStore.load(settings.INDEX_DIR)
    if len(store) != EXPECTED_CHUNKS:
        problems.append(f"index has {len(store)} passages, expected {EXPECTED_CHUNKS}")
    if problems:
        raise SystemExit("Not the shipped configuration:\n  " + "\n  ".join(problems))
    return store


def cached_vectors(texts: list[str]) -> np.ndarray:
    """Question vectors from the existing cache (read only). Any missing vector stops the run."""
    with np.load(ev.QUERY_CACHE) as npz:
        cache = {k: npz[k] for k in npz.files}
    keys = [ev._cache_key(settings.PARAM2_MODEL, settings.PARAM2_QUERY_INSTRUCTION, t) for t in texts]
    missing = [t for t, k in zip(texts, keys) if k not in cache]
    if missing:
        raise SystemExit(f"{len(missing)} question vector(s) not in the cache; refusing to call the API: {missing[:3]}")
    return np.vstack([cache[k] for k in keys])


def r6(x) -> float | None:
    return None if x is None else round(float(x), 6)


def export_set(retriever: Retriever, name: str, query_file: str, result_file: str, csv_rows: list[dict]) -> dict:
    queries, topics = ev.load_eval_set(EVAL_DIR / "queries" / query_file)
    vectors = cached_vectors([q.query for q in queries])

    # 1. Recompute with the evaluation script's own code and compare with the saved shipped result.
    recomputed = ev.evaluate(retriever, queries, topics, vectors, mode="hybrid")
    saved = json.loads((EVAL_DIR / "results" / "shipped" / result_file).read_text(encoding="utf-8"))
    saved_rows = saved["results"]["hybrid"]["per_query"]
    for new, old in zip(recomputed["per_query"], saved_rows, strict=True):
        for field in COMPARED_FIELDS:
            if new[field] != old[field]:
                raise SystemExit(f"{name}/{new['id']}: {field} {new[field]!r} differs from saved {old[field]!r}")
    if recomputed["summary"] != saved["results"]["hybrid"]["summary"]:
        raise SystemExit(f"{name}: recomputed summary differs from the saved result file")

    # 2. Top-5 outputs from Retriever.rank (hybrid: the question's language is passed, as in the app).
    store = retriever.store
    out_queries = []
    for q, vec, row in zip(queries, vectors, recomputed["per_query"], strict=True):
        ranking = retriever.rank(vec, q.query, q.language)
        mask = ev.relevance_mask(store, topics[q.topic])
        top = []
        for pos, idx in enumerate(ranking.order[:TOP_N], start=1):
            idx = int(idx)
            rec = store.records[idx]
            item = {
                "rank": pos,
                "chunk_id": rec["chunk_id"],
                "doc_id": rec["doc_id"],
                "document_title": rec.get("title"),
                "institution": rec.get("institution"),
                "passage_language": rec.get("language"),
                "pdf_page": rec.get("page"),
                "score": r6(ranking.score[idx]),
                "param2_similarity": r6(ranking.similarity[idx]),
                "keyword_score": None if ranking.keyword is None else r6(ranking.keyword[idx]),
                "relevant": bool(mask[idx]),
            }
            top.append(item)
            csv_rows.append({"set": name, "query_id": q.id, "query_language": q.language, "query": q.query,
                             **{k: item[k] for k in ("rank", "chunk_id", "doc_id", "pdf_page", "passage_language",
                                                     "score", "param2_similarity", "keyword_score", "relevant")}})
        if top and top[0]["chunk_id"] != row["top1_chunk"]:
            raise SystemExit(f"{name}/{q.id}: top-1 passage differs from the evaluation result")
        out_queries.append({
            "id": q.id, "language": q.language, "topic": q.topic, "query": q.query,
            "crops_used_by_filter": row["crops"],
            "relevant_in_index": row["relevant_in_index"],
            "first_relevant_rank": row["first_relevant_rank"],
            "top5": top,
        })

    payload = {
        "_about": ("Top-5 retrieval outputs of the shipped KisanSetu configuration for the "
                   f"{name} question set. Generated by evaluation/scripts/export_top5.py with the product's "
                   "Retriever.rank and cached Param 2 question vectors (0 API calls). Passage text is not "
                   "included; passages are identified by chunk_id, document and PDF page. 'score' is the "
                   "ranking score, relative to one question only; it is not a confidence. 'relevant' "
                   "follows the set's relevance labels. Not an independent evaluation: see evaluation/README.md."),
        "question_set": name,
        "queries_file": f"evaluation/queries/{query_file}",
        "summary_file": f"evaluation/results/shipped/{result_file}",
        "configuration": {
            "mode": "hybrid (question language passed, as in the app)",
            "keyword_weight": settings.KEYWORD_WEIGHT,
            "crop_filter": settings.CROP_FILTER,
            "model": settings.PARAM2_MODEL,
            "top_n": TOP_N,
        },
        "index": {
            "chunk_count": len(store),
            "built_at": store.info.get("built_at"),
            "chunks_jsonl_sha256": EXPECTED_CHUNKS_SHA256,
            "documents": len(store.info.get("documents", [])),
        },
        "api_requests": 0,
        "summary": recomputed["summary"],
        "queries": out_queries,
    }
    out = OUT_DIR / f"{name}_top5.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{name:<12} {len(queries):>3} questions  MRR@10 {recomputed['summary']['all']['mrr@10']:.3f}  "
          f"(matches saved result)  -> {out.relative_to(PROJECT_ROOT)}")
    return payload


def main() -> int:
    store = check_shipped_configuration()
    retriever = Retriever(store, ev._CachedQueries())  # defaults = settings: KEYWORD_WEIGHT 0.4, CROP_FILTER True
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    csv_rows: list[dict] = []
    for name, query_file, result_file in SETS:
        export_set(retriever, name, query_file, result_file, csv_rows)
    csv_path = OUT_DIR / "all_sets_top5.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:  # BOM so spreadsheets show Devanagari
        writer = csv.DictWriter(fh, fieldnames=list(csv_rows[0]))
        writer.writeheader()
        writer.writerows(csv_rows)
    print(f"{len(csv_rows)} rows -> {csv_path.relative_to(PROJECT_ROOT)}")
    print("API requests sent: 0 (client creation and HTTP are disabled in this script)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
