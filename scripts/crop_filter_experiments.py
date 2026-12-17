"""Staging-only crop-filter experiments (2026-12-17). Reads cached query vectors; never calls the API.

Scores the product's own Retriever (src/retrieval/search.py, crop_filter=True) against the
baseline, alone and combined with a lower Hindi keyword weight, on the staging indexes:

    staging           16 documents (production 3 + the 13 approved), no Hindi documents
    staging_hi        + the Hindi millets book, untagged (as built for §20)
    staging_hi_crops  + the Hindi millets book with per-chapter crop tags (same vectors and texts)

and three question sets, none of them independent:

    tuning  data/eval/tuning_queries.json      (49)
    dev     data/eval/retrieval_queries.json   (23)
    stress  data/eval/crop_stress_queries.json (38, written to probe the crop filter)

Usage (project root):  python scripts/crop_filter_experiments.py data/eval/results/<name>.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import numpy as np  # noqa: E402

import evaluate_retrieval as ev  # noqa: E402
from config import settings  # noqa: E402
from src.embeddings import param2_client  # noqa: E402
from src.retrieval.crops import detect_crops  # noqa: E402
from src.retrieval.search import Retriever  # noqa: E402
from src.retrieval.vector_store import VectorStore  # noqa: E402


def _no_api(*_args, **_kwargs):
    raise RuntimeError("API calls are not allowed in this experiment.")


param2_client.Param2Client.from_env = classmethod(_no_api)
param2_client.Param2Client.__init__ = _no_api

STAGING = settings.PROCESSED_DATA_DIR / "staging"
INDEXES = {"staging": STAGING / "index", "staging_hi": STAGING / "index_hi",
           "staging_hi_crops": STAGING / "index_hi_crops"}
SETS = {"tuning": settings.DATA_DIR / "eval" / "tuning_queries.json",
        "dev": settings.DATA_DIR / "eval" / "retrieval_queries.json",
        "stress": settings.DATA_DIR / "eval" / "crop_stress_queries.json"}
BASE_WEIGHT = settings.KEYWORD_WEIGHT  # 0.4
HI_WEIGHTS = [0.3, 0.2, 0.1, 0.0]
# Fixed in §21 from topic names, before any result.
MILLET_TOPICS = {"pearl_millet_sowing", "sorghum_shoot_fly", "finger_millet_blast", "kodo_millet_fertilizer",
                 "foxtail_millet_varieties", "barnyard_millet_weeds", "millet_primary_processing",
                 "millet_bakery_products", "pearl_millet_downy_mildew"}
TOP = 5


# --- Round 2 (added after reading round-1 results; tuning-stage, experiment-only code) ------------------
# (a) "named": also recognise major crops that NO passage is tagged with. A question naming only such a crop
#     (e.g. sugarcane) then keeps only untagged passages: tagged passages are about other crops.
UNTAGGED_CROP_TERMS = {
    "Sugarcane": ("sugarcane", "sugar cane", "गन्ना", "गन्ने", "गन्नों", "ऊस", "उसा"),  # उसा: Marathi oblique (उसाच्या)
    "Wheat": ("wheat", "गेहूं", "गेहूँ", "गहू"),
    "Maize": ("maize", "मक्का", "मका"),
    "Onion": ("onion", "प्याज", "कांदा", "कांद्या"),
    "Tomato": ("tomato", "टमाटर", "टोमॅटो"),
    "Pigeonpea": ("pigeonpea", "pigeon pea", "red gram", "redgram", "tur", "arhar", "अरहर", "तूर", "तुअर", "तुरी"),
    "Green gram": ("green gram", "greengram", "moong", "मूंग", "मूग"),
    "Black gram": ("black gram", "blackgram", "urad", "उड़द", "उडद", "उडीद"),
}
# (b) "penalty p": passages tagged only with crops the question does not name lose p on the per-query
#     min-max scaled ranking score instead of being removed.
PENALTIES = [0.1, 0.2, 0.3]


def _untagged_patterns():
    import re
    from src.retrieval import crops as crop_module
    return [(re.compile(crop_module._term_pattern(t)), crop) for crop, terms in UNTAGGED_CROP_TERMS.items() for t in terms]


_UNTAGGED = None


def named_untagged(query: str) -> frozenset[str]:
    global _UNTAGGED
    if _UNTAGGED is None:
        _UNTAGGED = _untagged_patterns()
    from src.retrieval.crops import _normalise
    text = _normalise(query)
    return frozenset(crop for pattern, crop in _UNTAGGED if pattern.search(text))


def variants() -> dict[str, dict]:
    out = {"base": {"filter": False, "hi": BASE_WEIGHT, "mode": "hybrid"},
           "filter": {"filter": True, "hi": BASE_WEIGHT, "mode": "hybrid"},
           "sem": {"filter": False, "hi": BASE_WEIGHT, "mode": "semantic"},
           "sem_filter": {"filter": True, "hi": BASE_WEIGHT, "mode": "semantic"}}
    for w in HI_WEIGHTS:
        out[f"hi{w}"] = {"filter": False, "hi": w, "mode": "hybrid"}
        out[f"filter_hi{w}"] = {"filter": True, "hi": w, "mode": "hybrid"}
    # Round 1 product behaviour (only crops that passages are tagged with trigger the filter), kept for comparison.
    out["filter_tagged_only"] = {"filter": False, "hi": BASE_WEIGHT, "mode": "hybrid", "custom": "tagged",
                                 "penalty": None}
    out["named"] = {"filter": False, "hi": BASE_WEIGHT, "mode": "hybrid", "custom": "named", "penalty": None}
    for p in PENALTIES:
        out[f"penalty{p}"] = {"filter": False, "hi": BASE_WEIGHT, "mode": "hybrid", "custom": "tagged", "penalty": p}
        out[f"named_penalty{p}"] = {"filter": False, "hi": BASE_WEIGHT, "mode": "hybrid", "custom": "named",
                                    "penalty": p}
    return out


def custom_order(ranking, query: str, row_crops, indexed, how: str, penalty: float | None):
    """Experiment-only crop handling on an unfiltered ranking. Returns (order, crops used)."""
    named = detect_crops(query) & indexed
    if how == "named":
        named = named | named_untagged(query)
    if not named:
        return ranking.order, frozenset()
    mismatch = np.array([bool(c) and not c & named for c in row_crops])
    if penalty is None:  # hard filter
        order = ranking.order
        return order[~mismatch[order]], named
    score = ranking.score
    span = score.max() - score.min()
    scaled = (score - score.min()) / span if span > 0 else np.zeros_like(score)
    return np.argsort(-(scaled - penalty * mismatch), kind="stable"), named


def cached_vectors(queries) -> np.ndarray:
    with np.load(ev.QUERY_CACHE) as npz:
        cache = {k: npz[k] for k in npz.files}
    keys = [ev._cache_key(settings.PARAM2_MODEL, settings.PARAM2_QUERY_INSTRUCTION, q.query) for q in queries]
    missing = [q.id for q, k in zip(queries, keys) if k not in cache]
    if missing:
        raise RuntimeError(f"Query vectors not cached (run evaluate_retrieval.py first): {missing}")
    return np.vstack([cache[k] for k in keys])


def metrics(ranks: list[int | None]) -> dict:
    n = len(ranks)
    if not n:
        return {"n": 0}
    hit = lambda k: round(sum(1 for r in ranks if r is not None and r <= k) / n, 3)  # noqa: E731
    return {"n": n, "hit@1": hit(1), "hit@3": hit(3), "hit@5": hit(5),
            "mrr@10": round(sum(1 / r for r in ranks if r is not None and r <= 10) / n, 3)}


def summarise(rows: list[dict]) -> dict:
    out = {"all": metrics([r["rank"] for r in rows])}
    for lang in ("en", "hi", "mr"):
        out[lang] = metrics([r["rank"] for r in rows if r["language"] == lang])
    hi = [r for r in rows if r["language"] == "hi"]
    out["hi_millet"] = metrics([r["rank"] for r in hi if r["topic"] in MILLET_TOPICS])
    out["hi_other"] = metrics([r["rank"] for r in hi if r["topic"] not in MILLET_TOPICS])
    for group in sorted({r["group"] for r in rows if r.get("group")}):
        out[f"group:{group}"] = metrics([r["rank"] for r in rows if r.get("group") == group])
    # Crop confusion: top-5 passages tagged only with crops the question does not name (questions naming a crop).
    named = [r for r in rows if r["named_crops"]]
    out["other_crop_in_top5"] = {"questions": len(named), "passages": sum(r["other_crop_top5"] for r in named)}
    out["relevant_excluded"] = {"questions": sum(1 for r in rows if r["relevant_excluded"]),
                                "passages": sum(r["relevant_excluded"] for r in rows)}
    return out


def run() -> dict:
    result = {"config": {"base_keyword_weight": BASE_WEIGHT, "hi_weights": HI_WEIGHTS, "bm25_k1": settings.BM25_K1,
                         "bm25_b": settings.BM25_B, "variants": variants(), "top": TOP},
              "indexes": {}, "runs": {}}
    for iname, idir in INDEXES.items():
        store = VectorStore.load(idir)
        row_crops = [frozenset(r.get("crops") or ()) for r in store.records]
        indexed = frozenset().union(*row_crops)
        result["indexes"][iname] = {"dir": str(idir), "chunks": len(store), "built_at": store.info.get("built_at"),
                                    "tagged": sum(1 for c in row_crops if c), "crops": sorted(indexed)}
        retrievers = {(f, w): Retriever(store, ev._CachedQueries(), keyword_weight=w, crop_filter=f)
                      for f in (False, True) for w in {BASE_WEIGHT, *HI_WEIGHTS}}
        for sname, spath in SETS.items():
            data = json.loads(spath.read_text(encoding="utf-8"))
            groups = data.get("groups", {})
            queries, topics = ev.load_eval_set(spath)
            vectors = cached_vectors(queries)
            masks = {t: ev.relevance_mask(store, rules) for t, rules in topics.items()}
            for vname, v in variants().items():
                rows = []
                for q, vec in zip(queries, vectors):
                    weight = v["hi"] if q.language == "hi" else BASE_WEIGHT
                    retriever = retrievers[(v["filter"], weight)]
                    ranking = retriever.rank(vec, q.query, q.language if v["mode"] == "hybrid" else None)
                    order, mask, used = ranking.order, masks[q.topic], ranking.crops
                    if v.get("custom"):
                        order, used = custom_order(ranking, q.query, row_crops, indexed, v["custom"], v["penalty"])
                    hits = np.flatnonzero(mask[order])
                    named = detect_crops(q.query) & indexed
                    top = [int(i) for i in order[:TOP]]
                    rows.append({
                        "id": q.id, "language": q.language, "topic": q.topic, "group": groups.get(q.id),
                        "named_crops": sorted(named), "crops_used": sorted(used),
                        "rank": int(hits[0]) + 1 if hits.size else None,
                        "relevant_in_index": int(mask.sum()),
                        "relevant_excluded": int(mask.sum() - mask[order].sum()),
                        "relevant_tagged": int(sum(1 for i in np.flatnonzero(mask) if row_crops[i])),
                        "other_crop_top5": sum(1 for i in top if named and row_crops[i] and not row_crops[i] & named),
                        "top5": [{"chunk": store.records[i]["chunk_id"], "crops": sorted(row_crops[i]),
                                  "relevant": bool(mask[i])} for i in top],
                    })
                result["runs"][f"{iname}|{sname}|{vname}"] = {"summary": summarise(rows), "rows": rows}
    return result


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    out = Path(sys.argv[1])
    payload = run()
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"saved {out} ({len(payload['runs'])} runs)")
