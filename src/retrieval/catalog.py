"""What the index actually contains: chunk counts per language, topic and document,
and the crops that documents are specifically about.

Every supported language and every topic from config/settings.py is listed,
including those with zero chunks, so callers (build report, UI) can say
honestly which ones have no indexed sources instead of offering them blindly.
"""

from __future__ import annotations

from collections import Counter

from config import settings


def build_catalog(records: list[dict]) -> dict:
    languages = Counter(r.get("language") for r in records)
    topics = Counter(k for r in records for k in (r.get("categories") or []))
    documents: dict[str, dict] = {}
    for r in records:
        doc = documents.setdefault(
            r["doc_id"],
            {
                "doc_id": r["doc_id"],
                "title": r.get("title"),
                "institution": r.get("institution"),
                "language": r.get("language"),
                "publication_year": r.get("publication_year"),
                "extraction_note": r.get("extraction_note"),
                "crops": [],
                "chunks": 0,
                "topics": Counter(),
            },
        )
        doc["chunks"] += 1
        # Crops are collected from all of a document's chunks, because a manual's
        # chapters can each be about a different crop (registry "chapters").
        for crop in r.get("crops") or []:
            if crop not in doc["crops"]:
                doc["crops"].append(crop)
        doc["topics"].update(r.get("categories") or [])
    return {
        "chunk_count": len(records),
        "languages": {code: languages.get(code, 0) for code in settings.SUPPORTED_LANGUAGES},
        "other_languages": {str(k): n for k, n in languages.items() if k not in settings.SUPPORTED_LANGUAGES},
        "topics": {key: topics.get(key, 0) for key in settings.CATEGORIES},
        "untagged_chunks": sum(1 for r in records if not r.get("categories")),
        # Crops named in the registry (per document or per chapter), in first-seen order.
        "crops": list(dict.fromkeys(c for d in documents.values() for c in d["crops"])),
        "documents": [{**d, "topics": dict(d["topics"])} for d in documents.values()],
    }


def format_catalog(catalog: dict) -> list[str]:
    """Plain-text lines for reports."""
    lines = ["Languages (chunks)"]
    for code, n in catalog["languages"].items():
        lines.append(f"  {code:<4}{n:>6}" + ("  <- no indexed sources" if n == 0 else ""))
    for code, n in catalog["other_languages"].items():
        lines.append(f"  {code:<4}{n:>6}  (not a supported language)")
    lines.append("Topics (chunks)")
    for key, n in catalog["topics"].items():
        lines.append(f"  {key:<22}{n:>6}" + ("  <- no indexed sources" if n == 0 else ""))
    lines.append(f"  {'(no topic)':<22}{catalog['untagged_chunks']:>6}")
    lines.append("Crop-specific documents: " + (", ".join(catalog.get("crops") or []) or "none"))
    return lines
