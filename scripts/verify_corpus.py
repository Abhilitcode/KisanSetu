"""Verify candidate source PDFs before ingestion (text quality only; no OCR, no models).

For every PDF under the given folder, reports per document and per page:
- page count, characters per page, empty and image-only pages;
- script mix (Devanagari vs Latin letters);
- Devanagari well-formedness: dependent vowel signs / virama that do not follow a
  consonant (a typical symptom of legacy-font PDFs such as DV-Surekh and Kruti Dev),
  replacement and private-use characters;
- a common-word rate: the share of word tokens that are frequent function words of the
  expected language (Hindi, Marathi or English). Garbled text scores low.

Thresholds are heuristics, calibrated on the existing corpus (the MPKV 2026 Marathi
PDF is a known-garbled control). Results are written as JSON; nothing is ingested.

Usage (from the project root):
    .\\.kisansetu\\Scripts\\python.exe -I -X utf8 scripts\\verify_corpus.py data\\corpus_staging --out report.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import pymupdf

EMPTY_PAGE_CHARS = 40  # same definition of "empty" as build_index.py's report

# Unicode Devanagari classes
CONSONANT = re.compile(r"[क-हक़-य़ॸ-ॿ]")
DEPENDENT = set(chr(c) for c in range(0x093E, 0x094D)) | {"ॢ", "ॣ"}  # matras
VIRAMA = "्"
NUKTA = "़"
SIGNS = {"ँ", "ं", "ः"}  # candrabindu, anusvara, visarga
DEVA_LETTER = re.compile(r"[ऀ-ॿ]")
LATIN_LETTER = re.compile(r"[A-Za-z]")
WORD = re.compile(r"[ऀ-ॿ]+|[A-Za-z]+")

COMMON = {
    "hi": set("के की का में है हैं और से को लिए पर एवं या यह इस भी तथा करें किया होता होती जाता जाती द्वारा कि साथ जो नहीं तक प्रति".split()),
    "mr": set("व आणि या हे आहे आहेत करावी करावा करावे करण्यात येते मध्ये असे तसेच प्रति पिकाच्या साठी त्या ही ते च्या चा ची चे शिफारस करण्याची".split()),
    "en": set("the of and to in a for is are be with on by as or at from that this it per should which".split()),
}


def page_stats(text: str) -> dict:
    deva = len(DEVA_LETTER.findall(text))
    latin = len(LATIN_LETTER.findall(text))
    bad_marks = 0
    marks = 0
    prev = " "
    for ch in text:
        if ch in DEPENDENT or ch == VIRAMA:
            marks += 1
            # a matra or virama must follow a consonant (or a nukta after one)
            if not (CONSONANT.match(prev) or prev == NUKTA):
                bad_marks += 1
        prev = ch
    words = WORD.findall(text)
    return {
        "chars": len(text.strip()),
        "deva": deva,
        "latin": latin,
        "marks": marks,
        "bad_marks": bad_marks,
        "replacement": text.count("�"),
        "private_use": sum(1 for ch in text if 0xE000 <= ord(ch) <= 0xF8FF),
        "words": [w.lower() for w in words],
    }


def common_rate(words: list[str], lang: str) -> float:
    script_words = [w for w in words if (DEVA_LETTER.match(w) if lang in ("hi", "mr") else LATIN_LETTER.match(w))]
    if not script_words:
        return 0.0
    return sum(w in COMMON[lang] for w in script_words) / len(script_words)


def junk_share(st: dict) -> float:
    return (st["private_use"] + st["replacement"]) / max(st["chars"], 1)


def classify_page(st: dict, lang: str, has_images: bool) -> str:
    if st["chars"] < EMPTY_PAGE_CHARS:
        return "image_only" if has_images else "empty"
    letters = st["deva"] + st["latin"]
    if lang in ("hi", "mr"):
        if st["deva"] < 0.3 * max(letters, 1):
            # mostly Latin: legacy-font garbage, or an English page (tables, references)
            return "latin_only" if common_rate(st["words"], "en") >= 0.08 else "garbled"
        bad = st["bad_marks"] / max(st["marks"], 1)
        if junk_share(st) > 0.02 or bad > 0.05:
            return "garbled"
        if common_rate(st["words"], lang) < 0.03 and len(st["words"]) >= 30:
            return "suspect"
        return "ok"
    # English
    if st["latin"] < 0.5 * max(letters, 1):
        return "garbled"
    if junk_share(st) > 0.02:  # private-use glyphs are often just symbol-font bullets
        return "garbled"
    if common_rate(st["words"], "en") < 0.04 and len(st["words"]) >= 30:
        return "suspect"  # often tables; reviewed by hand
    return "ok"


def verify(path: Path, lang: str) -> dict:
    out: dict = {"file": path.as_posix(), "language": lang, "bytes": path.stat().st_size,
                 "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    try:
        doc = pymupdf.open(path)
    except Exception as exc:  # corrupt or not a PDF
        out.update(status="FAIL", error=f"open failed: {exc}")
        return out
    out["encrypted"] = bool(doc.needs_pass)
    if doc.needs_pass:
        out.update(status="FAIL", error="password protected")
        return out
    out["pages"] = doc.page_count
    out["pdf_metadata"] = {k: v for k, v in (doc.metadata or {}).items() if v}
    fonts: set[str] = set()
    pages = []
    totals = {"marks": 0, "bad_marks": 0, "words": []}
    for i, page in enumerate(doc, start=1):
        text = page.get_text("text")
        st = page_stats(text)
        has_images = bool(page.get_images(full=False))
        status = classify_page(st, lang, has_images)
        for f in page.get_fonts():
            fonts.add(f[3])
        totals["marks"] += st["marks"]
        totals["bad_marks"] += st["bad_marks"]
        totals["words"].extend(st["words"])
        pages.append({"page": i, "status": status, "chars": st["chars"], "deva": st["deva"],
                      "latin": st["latin"], "bad_mark_rate": round(st["bad_marks"] / max(st["marks"], 1), 4),
                      "common_rate": round(common_rate(st["words"], lang), 3),
                      "sample": re.sub(r"\s+", " ", text.strip())[:160]})
    doc.close()
    counts: dict[str, int] = {}
    for p in pages:
        counts[p["status"]] = counts.get(p["status"], 0) + 1
    content = [p for p in pages if p["status"] not in ("empty", "image_only")]
    good = [p for p in content if p["status"] in ("ok", "latin_only")]
    out["fonts"] = sorted(fonts)
    out["page_status_counts"] = counts
    out["text_pages"] = len(content)
    out["good_text_share"] = round(len(good) / max(len(content), 1), 3)
    out["text_page_share"] = round(len(content) / max(len(pages), 1), 3)
    out["bad_mark_rate"] = round(totals["bad_marks"] / max(totals["marks"], 1), 4)
    out["common_rate"] = round(common_rate(totals["words"], lang), 3)
    out["total_chars"] = sum(p["chars"] for p in pages)
    # document verdict
    if not content or out["total_chars"] < 500:
        status = "FAIL"
    elif out["good_text_share"] >= 0.9 and out["text_page_share"] >= 0.6:
        status = "PASS"
    elif out["good_text_share"] >= 0.5:
        status = "PARTIAL"
    else:
        status = "FAIL"
    out["status"] = status
    out["pages_detail"] = pages
    return out


def language_of(path: Path, root: Path, default: str | None) -> str:
    first = path.relative_to(root).parts[0]
    if first in COMMON:
        return first
    if default:
        return default
    raise SystemExit(f"Cannot tell the language of {path}; put it under en/, hi/ or mr/ or pass --lang")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--lang", choices=sorted(COMMON), help="language for files not under en/hi/mr")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    root = args.folder
    files = sorted(p for p in root.rglob("*") if p.suffix.lower() == ".pdf")
    results = [verify(p, language_of(p, root, args.lang)) for p in files]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in results:
        print(f"{r['status']:8} {r.get('pages', '-'):>4}p good={r.get('good_text_share', '-'):<5} "
              f"bad_mark={r.get('bad_mark_rate', '-'):<7} common={r.get('common_rate', '-'):<6} "
              f"{r.get('page_status_counts', r.get('error'))}  {r['file']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
