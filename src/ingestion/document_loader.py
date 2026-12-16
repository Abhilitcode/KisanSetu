"""Load source PDFs and their metadata.

Source metadata (title, institution, language, year, URL) comes from the
document registry (data/metadata/documents.json), not from the PDF's internal
metadata, which is often missing or wrong (e.g. "Cover page Soybean.eps").
A PDF with no registry entry is still loaded, but its unknown fields stay
None and a warning is recorded. Nothing is guessed.

A PDF on the exclusion list (data/metadata/excluded_documents.json: withdrawn
or restricted documents, matched by file SHA-256 or doc_id) is never read; it
is flagged so that scripts/build_index.py refuses to build.

Text is extracted with PyMuPDF, block by block, so paragraph boundaries are
kept for chunking. Page numbers are physical PDF pages, counted from 1.

Two registry fields remove text, and only where they are listed for a document:
"excluded_pages" (page number -> reason, e.g. a contents page) and
"ignored_text" (exact paragraph texts, e.g. extraction junk). Nothing is
removed by a general rule.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

import pymupdf

from config import settings

# A block that is only a page number (Arabic, Devanagari or Roman numerals).
_PAGE_NUMBER_BLOCK = re.compile(r"^[\s\d०-९]+$|^\s*[ivxlcdm]+\s*$", re.IGNORECASE)
_WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class DocumentInfo:
    """Source metadata for one document. None means unknown."""

    doc_id: str
    file_name: str
    relative_path: str
    title: str | None = None
    institution: str | None = None
    language: str | None = None
    publication_year: int | None = None
    source_url: str | None = None
    categories: tuple[str, ...] | None = None
    extraction_note: str | None = None
    # Optional chunking strategy (see src/ingestion/chunking.py); None = default.
    chunking: str | None = None
    # Section heading (verbatim, as extracted) -> topic keys, or None where no
    # topic applies. Used by heading-aware chunking strategies only.
    section_headings: dict[str, tuple[str, ...] | None] | None = None
    # Per-recommendation topic overrides, keyed by recommendation number ("46"):
    # topic keys, or None for no topic. Replaces the section's topics for that
    # recommendation only, where its content does not match its section.
    recommendation_topics: dict[str, tuple[str, ...] | None] | None = None
    # Crops the whole document is about (hand-entered in the registry), or None
    # when it is not specific to a few crops.
    crops: tuple[str, ...] | None = None
    # SHA-256 of the PDF file bytes (identifies the exact file; recorded in the index).
    sha256: str | None = None
    # Pages never indexed (front/back matter such as contents pages), listed explicitly
    # per document: page number -> reason. There is no automatic page removal.
    excluded_pages: dict[int, str] | None = None
    # Exact paragraph texts to drop wherever they occur (extraction junk), per document.
    ignored_text: tuple[str, ...] | None = None
    # Options of the numbered_recommendations strategy (see chunking.py):
    item_markers: tuple[str, ...] | None = None  # "dot" (12.), "paren" (12)), "none" (12 Text)
    numbering_restart_headings: tuple[str, ...] | None = None  # Headings after which numbering starts at 1
    inline_headings: bool = False  # Also accept a listed heading mid-paragraph, before the next number
    whole_pages: tuple[int, ...] | None = None  # Pages kept whole: numbers do not split them (tables)
    # Options of the chapters strategy (see chunking.py): chapter dicts with first_page,
    # title, and optional start_text, crops, categories; and subsection heading -> topics.
    chapters: tuple[dict, ...] | None = None
    subsection_headings: dict[str, tuple[str, ...] | None] | None = None


@dataclass
class Page:
    number: int  # 1-based physical page number
    paragraphs: list[str]

    @property
    def char_count(self) -> int:
        return sum(len(p) for p in self.paragraphs)


@dataclass
class LoadedDocument:
    info: DocumentInfo
    page_count: int = 0
    pages: list[Page] = field(default_factory=list)  # Pages with usable text only
    empty_pages: list[int] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    # Pages dropped because the registry lists them in excluded_pages (not counted as empty).
    excluded_pages: list[int] = field(default_factory=list)
    # Why the file matches the exclusion list, or None. Excluded files are not read.
    excluded: str | None = None


def load_registry(path: Path = settings.DOCUMENT_REGISTRY) -> dict[str, dict]:
    """Return registry entries keyed by path relative to the raw data directory."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        return json.load(fh).get("documents", {})


def load_exclusions(path: Path = settings.EXCLUDED_DOCUMENTS) -> list[dict]:
    """Entries of the exclusion list (withdrawn or restricted documents); [] if the file is absent."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        entries = json.load(fh).get("documents", [])
    for entry in entries:
        if not entry.get("sha256") and not entry.get("doc_ids"):
            raise ValueError(f"{path.name}: every entry needs a sha256 or doc_ids ({entry.get('title')!r}).")
    return entries


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def find_exclusion(info: DocumentInfo, exclusions: list[dict]) -> dict | None:
    """The exclusion entry matching this file's SHA-256 or its doc_id, if any."""
    for entry in exclusions:
        if (info.sha256 and entry.get("sha256") == info.sha256) or info.doc_id in (entry.get("doc_ids") or ()):
            return entry
    return None


def discover_pdfs(raw_dir: Path = settings.RAW_DATA_DIR) -> list[Path]:
    """All PDFs under the raw data directory, in a stable order."""
    return sorted(p for p in raw_dir.rglob("*") if p.suffix.lower() == ".pdf")


def build_document_info(path: Path, raw_dir: Path, registry: dict[str, dict]) -> tuple[DocumentInfo, list[str]]:
    """Combine the file's identity with its registry entry, if any."""
    relative = path.relative_to(raw_dir).as_posix()
    entry = registry.get(relative)
    warnings = []
    if entry is None:
        warnings.append(f"{relative}: no entry in {settings.DOCUMENT_REGISTRY.name}; source metadata unknown.")
        entry = {}
    categories = entry.get("categories")
    headings = entry.get("section_headings")
    if headings is not None:
        headings = {h: tuple(keys) if keys else None for h, keys in headings.items()}
        unknown = sorted({k for keys in headings.values() if keys for k in keys} - settings.CATEGORIES.keys())
        if unknown:
            warnings.append(f"{relative}: unknown topic keys in section_headings: {', '.join(unknown)}")
    overrides = entry.get("recommendation_topics")
    if overrides is not None:
        overrides = {str(n): tuple(keys) if keys else None for n, keys in overrides.items()}
        unknown = sorted({k for keys in overrides.values() if keys for k in keys} - settings.CATEGORIES.keys())
        if unknown:
            warnings.append(f"{relative}: unknown topic keys in recommendation_topics: {', '.join(unknown)}")
    crops = entry.get("crops")
    excluded_pages = entry.get("excluded_pages")
    if excluded_pages is not None:
        excluded_pages = {int(page): reason for page, reason in excluded_pages.items()}
    chapters = entry.get("chapters")
    subsections = entry.get("subsection_headings")
    if subsections is not None:
        subsections = {h: tuple(keys) if keys else None for h, keys in subsections.items()}
    topic_lists = [*(subsections or {}).values(), *(c.get("categories") for c in chapters or [])]
    unknown = sorted({k for keys in topic_lists if keys for k in keys} - settings.CATEGORIES.keys())
    if unknown:
        warnings.append(f"{relative}: unknown topic keys in chapters/subsection_headings: {', '.join(unknown)}")
    info = DocumentInfo(
        doc_id=entry.get("doc_id") or path.stem,
        file_name=path.name,
        relative_path=relative,
        title=entry.get("title"),
        institution=entry.get("institution"),
        language=entry.get("language"),
        publication_year=entry.get("publication_year"),
        source_url=entry.get("source_url"),
        categories=tuple(categories) if categories else None,
        extraction_note=entry.get("extraction_note"),
        chunking=entry.get("chunking"),
        section_headings=headings,
        recommendation_topics=overrides,
        crops=tuple(crops) if crops else None,
        excluded_pages=excluded_pages,
        ignored_text=tuple(entry["ignored_text"]) if entry.get("ignored_text") else None,
        item_markers=tuple(entry["item_markers"]) if entry.get("item_markers") else None,
        numbering_restart_headings=tuple(entry["numbering_restart_headings"])
        if entry.get("numbering_restart_headings") else None,
        inline_headings=bool(entry.get("inline_headings", False)),
        whole_pages=tuple(entry["whole_pages"]) if entry.get("whole_pages") else None,
        chapters=tuple(chapters) if chapters else None,
        subsection_headings=subsections,
    )
    return info, warnings


def clean_block(text: str) -> str:
    """Join a text block's lines and normalise whitespace."""
    return _WHITESPACE.sub(" ", text).strip()


def extract_page_paragraphs(page: pymupdf.Page) -> list[str]:
    """Text blocks of one page, in reading order.

    A number-only block at the very top or bottom of the page is treated as a
    page number and dropped; number-only blocks elsewhere (table cells) stay.
    """
    paragraphs = [
        text
        for block in page.get_text("blocks", sort=True)
        if block[6] == 0 and (text := clean_block(block[4]))  # 0 = text block
    ]
    while paragraphs and _PAGE_NUMBER_BLOCK.match(paragraphs[0]):
        paragraphs.pop(0)
    while paragraphs and _PAGE_NUMBER_BLOCK.match(paragraphs[-1]):
        paragraphs.pop()
    return paragraphs


def load_document(path: Path, info: DocumentInfo) -> LoadedDocument:
    """Extract the text of one PDF. Errors are recorded, not raised."""
    doc = LoadedDocument(info=info)
    try:
        pdf = pymupdf.open(path)
    except Exception as exc:  # PyMuPDF raises several exception types for bad files
        doc.errors.append(f"{info.relative_path}: cannot open PDF ({type(exc).__name__}: {exc})")
        return doc

    extracted: list[Page] = []
    with pdf:
        doc.page_count = pdf.page_count
        for index in range(pdf.page_count):
            number = index + 1
            try:
                extracted.append(Page(number=number, paragraphs=extract_page_paragraphs(pdf[index])))
            except Exception as exc:
                doc.errors.append(f"{info.relative_path} page {number}: extraction failed ({type(exc).__name__})")

    if info.ignored_text:  # Exact matches only, listed per document in the registry
        for page in extracted:
            page.paragraphs = [p for p in page.paragraphs if p not in info.ignored_text]

    # Running headers are found on all pages (as before excluded_pages existed), so that
    # excluding a page never changes the text of the other pages.
    headers = find_running_headers(extracted)
    excluded = info.excluded_pages or {}
    for page in extracted:
        if page.paragraphs and page.paragraphs[0] in headers:
            page.paragraphs.pop(0)
        if page.paragraphs and page.paragraphs[-1] in headers:
            page.paragraphs.pop()
        if page.number in excluded:
            doc.excluded_pages.append(page.number)
        elif page.char_count < settings.MIN_PAGE_CHARS:
            doc.empty_pages.append(page.number)
        else:
            doc.pages.append(page)
    missing = sorted(set(excluded) - {page.number for page in extracted})
    if missing:
        doc.warnings.append(f"{info.relative_path}: excluded_pages not in the PDF: {missing}")
    return doc


def find_running_headers(pages: list[Page], max_len: int = 100, min_share: float = 0.2) -> set[str]:
    """Short paragraphs that open or close many pages (running headers/footers such
    as "INTEGRATED PEST MANAGEMENT PACKAGE FOR SOYBEAN"). They add no content.

    Only the first and last paragraph of each page are considered, so repeated
    phrases inside the body text (e.g. a recurring sentence ending) are kept.
    """
    if len(pages) < 5:
        return set()
    counts: dict[str, int] = {}
    for page in pages:
        for paragraph in {page.paragraphs[0], page.paragraphs[-1]} if page.paragraphs else set():
            if len(paragraph) <= max_len:
                counts[paragraph] = counts.get(paragraph, 0) + 1
    threshold = max(3, int(len(pages) * min_share))
    return {p for p, n in counts.items() if n >= threshold}


def load_all(
    raw_dir: Path = settings.RAW_DATA_DIR,
    registry_path: Path | Sequence[Path] = settings.DOCUMENT_REGISTRY,
    exclusions_path: Path = settings.EXCLUDED_DOCUMENTS,
) -> list[LoadedDocument]:
    """Discover and load every PDF under the raw data directory.

    `registry_path` may list several registries (the staging index adds
    experimental_documents.json); a path may not be described in two of them.
    A PDF on the exclusion list (by file SHA-256 or doc_id) is not read: it is
    returned with `excluded` set and an error, so callers can refuse to index."""
    registry: dict[str, dict] = {}
    for path in [registry_path] if isinstance(registry_path, Path) else registry_path:
        entries = load_registry(path)
        duplicates = sorted(registry.keys() & entries.keys())
        if duplicates:
            raise ValueError(f"{path.name}: entries already in another registry: {duplicates}")
        registry.update(entries)
    exclusions = load_exclusions(exclusions_path)
    documents = []
    for path in discover_pdfs(raw_dir):
        info, warnings = build_document_info(path, raw_dir, registry)
        info = replace(info, sha256=file_sha256(path))
        entry = find_exclusion(info, exclusions)
        if entry is not None:
            reason = (f"{info.relative_path} is on the exclusion list ({entry.get('status', 'excluded')}: "
                      f"{entry.get('title') or entry.get('sha256')}; {entry.get('reason', 'no reason recorded')}). "
                      f"Remove it from {raw_dir.name}/. See {exclusions_path.name}.")
            doc = LoadedDocument(info=info, excluded=reason, errors=[reason])
        else:
            doc = load_document(path, info)
        doc.warnings.extend(warnings)
        documents.append(doc)
    return documents
