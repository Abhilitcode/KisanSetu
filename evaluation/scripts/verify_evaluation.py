"""Verify the KisanSetu evaluation package. Standard library only; no index, API key or network needed.

Checks:
  1. Every file listed in evaluation/SHA256SUMS.txt matches its SHA-256.
  2. Copies of the original evaluation files are identical to data/eval/ apart
     from line endings (skipped if data/eval/ is not present).

Line endings: Git may convert line endings on checkout (CRLF on Windows, LF
elsewhere). Checksums and comparisons therefore use each file's content with
CRLF and CR normalised to LF, so the result is the same on every platform.
  3. Hit@1, Hit@3, Hit@5 and MRR@10 recomputed from the per-question ranks of
     every result file equal the summaries stored in it (both modes, all languages).
  4. The top-5 outputs agree with the shipped result files (same ranks, same top-1
     passage, relevance flags consistent with the first relevant rank), were made
     with the shipped configuration and 0 API calls, and contain no passage text.
  5. The held-out set is reported as empty or not.

Usage (from the project root):
    python evaluation\\scripts\\verify_evaluation.py
Exit code 0 if every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = EVAL_DIR.parent
ORIGINALS = PROJECT_ROOT / "data" / "eval"
SHIPPED = {
    "development": "2026-12-17_production15_dev_crop_filter.json",
    "tuning": "2026-12-17_production15_tuning_crop_filter.json",
    "crop_stress": "2026-12-17_production15_stress_crop_filter.json",
}
TOP5_FIELDS = {"rank", "chunk_id", "doc_id", "document_title", "institution", "passage_language", "pdf_page",
               "score", "param2_similarity", "keyword_score", "relevant"}

failures: list[str] = []


def check(ok: bool, message: str) -> None:
    if not ok:
        failures.append(message)
        print(f"  FAIL  {message}")


def normalized_bytes(path: Path) -> bytes:
    """File content with CRLF and CR line endings normalised to LF."""
    return path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def sha256(path: Path) -> str:
    """SHA-256 of the line-ending-normalised content (see module docstring)."""
    return hashlib.sha256(normalized_bytes(path)).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def metrics(rows: list[dict]) -> dict:
    ranks = [r["first_relevant_rank"] for r in rows]
    n = len(rows)
    out = {"n": n}
    for k in (1, 3, 5):
        out[f"hit@{k}"] = round(sum(1 for r in ranks if r is not None and r <= k) / n, 3)
    out["mrr@10"] = round(sum(1 / r for r in ranks if r is not None and r <= 10) / n, 3)
    return out


def summarise(rows: list[dict]) -> dict:
    out = {"all": metrics(rows)}
    for lang in sorted({r["language"] for r in rows}):
        out[lang] = metrics([r for r in rows if r["language"] == lang])
    return out


def check_checksums() -> None:
    print("1. SHA-256 checksums (SHA256SUMS.txt)")
    lines = [l for l in (EVAL_DIR / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    for line in lines:
        digest, rel = line.split(maxsplit=1)
        path = EVAL_DIR / rel.lstrip("*")
        check(path.is_file() and sha256(path) == digest, f"checksum mismatch or missing: {rel}")
    listed = {l.split(maxsplit=1)[1].lstrip("*") for l in lines}
    present = {p.relative_to(EVAL_DIR).as_posix() for p in EVAL_DIR.rglob("*")
               if p.is_file() and p.name != "SHA256SUMS.txt" and "__pycache__" not in p.parts}
    check(present == listed, f"files not covered by SHA256SUMS.txt: {sorted(present - listed)}; "
                             f"listed but absent: {sorted(listed - present)}")
    print(f"  {len(lines)} files checked")


def check_originals() -> None:
    print("2. Copies identical to data/eval/ (apart from line endings)")
    if not ORIGINALS.is_dir():
        print("  skipped: data/eval/ not present")
        return
    copies = list((EVAL_DIR / "queries").iterdir())
    copies += [p for p in (EVAL_DIR / "results").rglob("*.json") if "top5" not in p.parts]
    for copy in copies:
        original = (ORIGINALS if copy.parent.name == "queries" else ORIGINALS / "results") / copy.name
        check(original.is_file() and normalized_bytes(original) == normalized_bytes(copy),
              f"{copy.relative_to(EVAL_DIR).as_posix()} differs from {original.relative_to(PROJECT_ROOT).as_posix()}")
    print(f"  {len(copies)} copies compared")


def check_result_metrics() -> None:
    print("3. Metrics recomputed from per-question ranks")
    for path in sorted((EVAL_DIR / "results").rglob("*.json")):
        if "top5" in path.parts:
            continue
        data = load(path)
        for mode, res in data["results"].items():
            check(summarise(res["per_query"]) == res["summary"],
                  f"{path.relative_to(EVAL_DIR).as_posix()} [{mode}]: stored summary differs from recomputed")
        hybrid = data["results"]["hybrid"]["summary"]["all"]
        print(f"  {path.relative_to(EVAL_DIR).as_posix():<62} {data['chunk_count']:>5} passages  "
              f"hybrid MRR@10 {hybrid['mrr@10']:.3f}  Hit@5 {hybrid['hit@5']:.3f}  (n={hybrid['n']})")


def check_top5() -> None:
    print("4. Top-5 retrieval outputs")
    top5_dir = EVAL_DIR / "results" / "shipped" / "top5"
    csv_rows = list(csv.DictReader((top5_dir / "all_sets_top5.csv").open(encoding="utf-8-sig", newline="")))
    expected_csv = 0
    for name, result_file in SHIPPED.items():
        top = load(top5_dir / f"{name}_top5.json")
        shipped = load(EVAL_DIR / "results" / "shipped" / result_file)
        cfg, idx = top["configuration"], top["index"]
        check(cfg["crop_filter"] is True and cfg["keyword_weight"] == 0.4 and cfg["mode"].startswith("hybrid"),
              f"{name}: not the shipped configuration: {cfg}")
        check(idx["chunk_count"] == shipped["chunk_count"] == 1790, f"{name}: index size differs")
        check(idx["built_at"] == shipped["index_built_at"], f"{name}: index build time differs from the result file")
        check(shipped["crop_filter"] is True and shipped["keyword_weight"] == 0.4, f"{name}: result file config")
        check(top["api_requests"] == 0, f"{name}: api_requests is {top['api_requests']}")
        rows = shipped["results"]["hybrid"]["per_query"]
        check(top["summary"] == shipped["results"]["hybrid"]["summary"] == summarise(rows),
              f"{name}: top-5 summary differs from the shipped result file")
        check(len(top["queries"]) == len(rows), f"{name}: question count differs")
        for q, row in zip(top["queries"], rows):
            check(q["id"] == row["id"] and q["first_relevant_rank"] == row["first_relevant_rank"]
                  and q["top5"][0]["chunk_id"] == row["top1_chunk"], f"{name}/{q['id']}: differs from result file")
            check(len(q["top5"]) == 5 and all(set(t) == TOP5_FIELDS for t in q["top5"]),
                  f"{name}/{q['id']}: unexpected top-5 fields (passage text must not be included)")
            flags = [t["relevant"] for t in q["top5"]]
            first = q["first_relevant_rank"]
            if first is not None and first <= 5:  # nothing relevant before `first`, and `first` itself relevant
                consistent = not any(flags[: first - 1]) and flags[first - 1]
            else:  # first relevant passage below rank 5, or none in the ranking
                consistent = not any(flags)
            check(consistent, f"{name}/{q['id']}: relevance flags inconsistent with first relevant rank {first}")
        expected_csv += 5 * len(rows)
        print(f"  {name:<12} {len(rows):>3} questions x 5 passages: consistent with {result_file}")
    check(len(csv_rows) == expected_csv, f"CSV has {len(csv_rows)} rows, expected {expected_csv}")
    check("text" not in (csv_rows[0] if csv_rows else {}), "CSV contains a text column")
    print(f"  all_sets_top5.csv: {len(csv_rows)} rows")


def check_heldout() -> None:
    print("5. Held-out set")
    heldout = load(EVAL_DIR / "queries" / "heldout_queries.json")
    print(f"  heldout_queries.json: {len(heldout['queries'])} questions "
          f"({'empty: no independent held-out evaluation has been run' if not heldout['queries'] else 'present'})")


def main() -> int:
    for step in (check_checksums, check_originals, check_result_metrics, check_top5, check_heldout):
        step()
    print(f"\n{'ALL CHECKS PASSED' if not failures else f'{len(failures)} CHECK(S) FAILED'}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
