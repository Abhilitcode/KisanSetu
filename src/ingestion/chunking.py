"""Split loaded documents into searchable chunks.

Strategy:
    * Chunks never cross a page boundary, so every chunk cites one exact page.
    * Paragraphs (PDF text blocks) are packed together up to CHUNK_TARGET_CHARS.
    * A paragraph longer than CHUNK_MAX_CHARS is split at sentence ends
      (".", "?", "!", "।"), and at word boundaries only as a last resort.
    * A trailing piece shorter than CHUNK_MIN_CHARS is merged into the previous
      chunk of the same page when the result stays within CHUNK_MAX_CHARS.

A document can select another strategy in the registry ("chunking"):

    numbered_recommendations
        For recommendation lists such as the MPKV "Research Recommendations".
        One chunk per numbered recommendation ("12. ..." in English, "१२) ..."
        in Marathi), still within one page. A number only starts a new
        recommendation if it advances the document's running sequence (by at
        most _MAX_NUMBER_GAP), so sub-lists inside a recommendation ("viz.,
        1. MPKV released variety ...") do not split it. Section headings listed
        in the registry are recognised only as the trailing text of a paragraph
        (that is where PyMuPDF places them), removed from the passage text and
        stored verbatim in the chunk's "section" field. The chunk's categories
        come from the registry's heading -> topic mapping, unless the registry
        overrides them for that recommendation number ("recommendation_topics");
        an override also applies to the recommendation's continuation on the
        next page.

        Optional registry settings, for lists laid out differently from MPKV:
          item_markers                "dot" (12. Text), "paren" (12) Text), "none" (12 Text);
                                      English only. Default: "dot" (en), "paren" (mr).
          numbering_restart_headings  Listed headings after which numbering starts again at 1.
          inline_headings             true: a listed heading is also recognised in the middle
                                      of a paragraph, but only directly before a number that
                                      starts the next recommendation.
          whole_pages                 Pages (tables) where numbers do not start a new chunk;
                                      headings still do. Numbers there still advance the sequence.
                                      A numbering restart heading on such a page ends the table:
                                      the new list after it is split normally.

    chapters
        For multi-chapter manuals. The registry lists each chapter: its first PDF
        page, its title exactly as printed, and optional "start_text" (where the
        chapter starts on that page, if not at the top), "crops" and "categories".
        Chunks are packed like the default strategy and carry the chapter title as
        their "section". "subsection_headings" (heading -> topics) switch the topic
        within a chapter when a paragraph starts with a listed heading.

In the default and chapters strategies, a short heading-like paragraph (for
example "PREFACE" or "Grey Mildew") is kept with the paragraph that follows it on
the same page, so a chunk never ends with, or consists of, only a heading.

Each chunk carries the full source metadata of its document. The text is the
extracted text, normalised for whitespace only. It is never rewritten.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass

from config import settings
from src.ingestion.document_loader import DocumentInfo, LoadedDocument

_SENTENCE_END = re.compile(r"(?<=[.?!।])\s+")

NUMBERED_RECOMMENDATIONS = "numbered_recommendations"
CHAPTERS = "chapters"
# Characters a recommendation may start with, after its number (English). „ is the
# low opening quotation mark used in MPKV 2023 (e.g. "52. „MPKV developed package ...").
_ITEM_FIRST_CHAR = "A-Z“\"'‘(„"
# Start of a numbered recommendation, by document language (default markers).
_ITEM_START = {
    "en": re.compile(rf"(?:(?<=\s)|^)(\d{{1,3}})\.\s+(?=[{_ITEM_FIRST_CHAR}])"),
    "mr": re.compile(r"(?:(?<=\s)|^)([०-९]{1,3})\)\s"),
}
# Registry "item_markers": what follows the number (English documents only).
_ITEM_MARKERS = {"dot": r"\.", "paren": r"\)", "none": ""}
# With item_markers, a number followed by one of these (days after sowing / transplanting /
# planting / emergence, e.g. "20 DAS" in a fertilizer table) is a table value, never an item.
_NOT_ITEM_WORDS = ("DAS", "DAT", "DAP", "DAE")
_MAX_NUMBER_GAP = 5  # A new item number must be in (last, last + gap]
_MIN_FRAGMENT_CHARS = settings.MIN_PAGE_CHARS  # Shorter non-item fragments join the next piece
_HEADING_MAX_CHARS = 100  # Longest paragraph treated as a heading (default and chapters strategies)
_SENTENCE_END_CHARS = (".", "?", "!", "।")


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    text: str
    page: int
    chunk_index: int  # Position within the document, from 0
    doc_id: str
    file_name: str
    title: str | None
    institution: str | None
    language: str | None
    publication_year: int | None
    source_url: str | None
    categories: tuple[str, ...] | None
    extraction_note: str | None
    section: str | None = None  # Verbatim section heading, if the strategy tracks sections
    crops: tuple[str, ...] | None = None  # Crops the whole document is about (registry), if any

    @property
    def text_hash(self) -> str:
        """Content hash, used to reuse embeddings for unchanged text."""
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()

    def to_record(self) -> dict:
        record = asdict(self)
        record["categories"] = list(self.categories) if self.categories else None
        record["crops"] = list(self.crops) if self.crops else None
        record["text_hash"] = self.text_hash
        return record


def _split_long(text: str, max_chars: int) -> list[str]:
    """Split one over-long paragraph into pieces of at most max_chars."""
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    current = ""
    for unit in _SENTENCE_END.split(text):
        words = [unit] if len(unit) <= max_chars else unit.split(" ")
        for word in words:
            candidate = f"{current} {word}".strip()
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    pieces.append(current)
                # A single "word" longer than the limit is cut hard.
                while len(word) > max_chars:
                    pieces.append(word[:max_chars])
                    word = word[max_chars:]
                current = word
    if current:
        pieces.append(current)
    return pieces


def is_heading_like(paragraph: str) -> bool:
    """A short paragraph with letters that does not end a sentence, e.g. "PREFACE"."""
    return (len(paragraph) <= _HEADING_MAX_CHARS and any(ch.isalpha() for ch in paragraph)
            and not paragraph.endswith(_SENTENCE_END_CHARS))


def units_with_headings(paragraphs: list[str], max_chars: int = settings.CHUNK_MAX_CHARS) -> list[str]:
    """Packing units in which each heading-like paragraph is attached to the paragraph
    after it ("Grey Mildew\\n<its text>"), so a chunk boundary never falls right after a heading.

    The text, including the line break, is the same as when the packer puts both in one
    chunk; only where chunks end changes. A paragraph following a heading is split (if too
    long) with a limit reduced by the heading's length, so the heading fits in front of its
    first piece. Consecutive headings join up to max_chars / 2 (so a table of short rows is
    not merged into one block). A heading at the end of a page stays where it is, since
    chunks never cross pages."""
    units: list[str] = []
    pending = ""  # Heading(s) waiting for the next paragraph
    for paragraph in paragraphs:
        if is_heading_like(paragraph) and len(pending) + 1 + len(paragraph) <= max_chars // 2:
            pending = f"{pending}\n{paragraph}" if pending else paragraph
            continue
        if pending:
            pieces = _split_long(paragraph, max_chars - len(pending) - 1)
            units.append(f"{pending}\n{pieces[0]}")
            units.extend(pieces[1:])
            pending = ""
        else:
            units.extend(_split_long(paragraph, max_chars))
    if pending:
        units.append(pending)
    return units


def pack_paragraphs(
    paragraphs: list[str],
    target: int = settings.CHUNK_TARGET_CHARS,
    max_chars: int = settings.CHUNK_MAX_CHARS,
    min_chars: int = settings.CHUNK_MIN_CHARS,
    join_short_headings: bool = False,
) -> list[str]:
    """Group a page's paragraphs into chunk texts."""
    if join_short_headings:
        units = units_with_headings(paragraphs, max_chars)
    else:
        units = [piece for p in paragraphs for piece in _split_long(p, max_chars)]
    chunks: list[str] = []
    current = ""
    for unit in units:
        candidate = f"{current}\n{unit}" if current else unit
        if len(candidate) <= target or not current:
            current = candidate
        else:
            chunks.append(current)
            current = unit
    if current:
        if chunks and len(current) < min_chars and len(chunks[-1]) + 1 + len(current) <= max_chars:
            chunks[-1] = f"{chunks[-1]}\n{current}"
        else:
            chunks.append(current)
    return chunks


def _make_chunk(info: DocumentInfo, page: int, index: int, text: str,
                section: str | None = None, categories: tuple[str, ...] | None = None,
                crops: tuple[str, ...] | None = None) -> Chunk:
    return Chunk(
        chunk_id=f"{info.doc_id}:p{page}:c{index}",
        text=text,
        page=page,
        chunk_index=index,
        doc_id=info.doc_id,
        file_name=info.file_name,
        title=info.title,
        institution=info.institution,
        language=info.language,
        publication_year=info.publication_year,
        source_url=info.source_url,
        categories=categories if section is not None else info.categories,
        extraction_note=info.extraction_note,
        section=section,
        crops=crops if crops is not None else info.crops,
    )


def chunk_document(document: LoadedDocument) -> list[Chunk]:
    """Chunk every usable page of a document with its registry-selected strategy."""
    strategy = document.info.chunking
    if strategy is None:
        return _chunk_by_paragraphs(document)
    if strategy == NUMBERED_RECOMMENDATIONS:
        return chunk_numbered_recommendations(document)
    if strategy == CHAPTERS:
        return chunk_chapters(document)
    raise ValueError(f"{document.info.doc_id}: unknown chunking strategy {strategy!r}")


def _chunk_by_paragraphs(document: LoadedDocument) -> list[Chunk]:
    """Default: pack paragraphs into page-bounded chunks, headings kept with their text."""
    chunks: list[Chunk] = []
    for page in document.pages:
        for text in pack_paragraphs(page.paragraphs, join_short_headings=True):
            chunks.append(_make_chunk(document.info, page.number, len(chunks), text))
    return chunks


def _heading_patterns(headings: list[str]) -> tuple[re.Pattern, re.Pattern]:
    """(trailing heading sequence at the end of a paragraph, single heading)."""
    alternatives = "|".join(re.escape(h) for h in sorted(headings, key=len, reverse=True))
    trailing = re.compile(rf"(?:^|\s)((?:{alternatives})(?:\s+(?:{alternatives}))*)$")
    return trailing, re.compile(alternatives)


def split_trailing_headings(paragraph: str, trailing: re.Pattern, single: re.Pattern) -> tuple[str, list[str]]:
    """Split "body text Heading A Heading B" into ("body text", ["Heading A", "Heading B"])."""
    match = trailing.search(paragraph)
    if not match:
        return paragraph, []
    return paragraph[: match.start(1)].rstrip(), single.findall(match.group(1))


def _item_pattern(info: DocumentInfo) -> re.Pattern:
    """Regex for the start of a recommendation: language default, or the registry's item_markers."""
    if not info.item_markers:
        pattern = _ITEM_START.get(info.language or "")
        if pattern is None:
            raise ValueError(f"{info.doc_id}: no recommendation-number pattern for language {info.language!r}")
        return pattern
    if info.language != "en":
        raise ValueError(f"{info.doc_id}: item_markers are supported for English documents only")
    unknown = [m for m in info.item_markers if m not in _ITEM_MARKERS]
    if unknown:
        raise ValueError(f"{info.doc_id}: unknown item_markers {unknown}; use {sorted(_ITEM_MARKERS)}")
    suffix = "|".join(_ITEM_MARKERS[m] for m in info.item_markers)
    not_items = "|".join(_NOT_ITEM_WORDS)
    return re.compile(rf"(?:(?<=\s)|^)(\d{{1,3}})(?:{suffix})\s+(?!(?:{not_items})\b)(?=[{_ITEM_FIRST_CHAR}])")


def chunk_numbered_recommendations(document: LoadedDocument) -> list[Chunk]:
    """One chunk per numbered recommendation, within one page (see module docstring)."""
    info = document.info
    item_start = _item_pattern(info)
    mapping = info.section_headings or {}
    overrides = info.recommendation_topics or {}
    patterns = _heading_patterns(list(mapping)) if mapping else None
    restarts = set(info.numbering_restart_headings or ())
    unlisted = sorted(restarts - set(mapping))
    if unlisted:
        raise ValueError(f"{info.doc_id}: numbering_restart_headings not in section_headings: {unlisted}")
    inline = patterns if info.inline_headings else None
    whole_pages = set(info.whole_pages or ())

    chunks: list[Chunk] = []
    section: str | None = None  # Carries across pages
    recommendation: int | None = None  # Number of the recommendation being read; carries across pages
    last_number = 0
    for page in document.pages:
        whole_page = page.number in whole_pages
        # Pieces of this page: (paragraph parts, section, starts_item, recommendation number)
        pieces: list[tuple[list[str], str | None, bool, int | None]] = []
        current: list[str] = []
        current_section, current_is_item, current_number = section, False, recommendation

        def flush() -> None:
            if current:
                pieces.append((list(current), current_section, current_is_item, current_number))
                current.clear()

        def start_section(heading: str) -> None:
            nonlocal section, recommendation, current_section, current_is_item, current_number
            flush()
            section = heading
            recommendation = None  # Text after a heading belongs to no recommendation yet
            current_section, current_is_item, current_number = section, False, None

        for paragraph in page.paragraphs:
            body, headings = split_trailing_headings(paragraph, *patterns) if patterns else (paragraph, [])
            if body:
                cuts: dict[int, int] = {}  # start offset -> recommendation number
                for match in item_start.finditer(body):
                    number = int(match.group(1))  # int() reads Devanagari digits too
                    if last_number < number <= last_number + _MAX_NUMBER_GAP:
                        cuts[match.start()] = number
                        last_number = number
                if whole_page:
                    cuts = {}  # The numbers above still advanced the sequence; they do not split the page
                bounds = [0, *cuts, len(body)]
                for start, end in zip(bounds, bounds[1:]):
                    segment = body[start:end].strip()
                    # A listed heading directly before the next recommendation number
                    # (e.g. "... is recommended. ii Soil Science 11 For ...").
                    inline_headings: list[str] = []
                    if inline and end in cuts:
                        segment, inline_headings = split_trailing_headings(segment, *inline)
                    if segment:
                        if start in cuts:
                            flush()
                            recommendation = cuts[start]
                            current_section, current_is_item, current_number = section, True, recommendation
                        current.append(segment)
                    for heading in inline_headings:
                        start_section(heading)
            for heading in headings:
                start_section(heading)
                if heading in restarts:
                    last_number = 0  # The next list starts again at 1
                    whole_page = False  # A new list is not part of the table: split it normally
        flush()

        # A tiny non-item fragment (e.g. a table total) joins the next piece on the
        # page if that piece is in the same section; otherwise it stays on its own.
        # The merged piece belongs to the recommendation of the piece it joins.
        merged: list[tuple[list[str], str | None, int | None]] = []
        for i, (parts, piece_section, is_item, number) in enumerate(pieces):
            if merged and merged[-1][1] == piece_section and pieces[i - 1][2] is False \
                    and len(" ".join(merged[-1][0])) < _MIN_FRAGMENT_CHARS:
                merged[-1] = (merged[-1][0] + parts, piece_section, number)
            else:
                merged.append((list(parts), piece_section, number))

        for parts, piece_section, number in merged:
            text = "\n".join(parts)
            texts = [text] if len(text) <= settings.CHUNK_MAX_CHARS else pack_paragraphs(parts)
            categories = mapping.get(piece_section) if piece_section is not None else None
            if number is not None and str(number) in overrides:
                categories = overrides[str(number)]
            for t in texts:
                chunks.append(_make_chunk(info, page.number, len(chunks), t, piece_section, categories))
    return chunks


def _chapter_starts(info: DocumentInfo, pages: list) -> list[tuple[int, int, dict]]:
    """(page, paragraph index, chapter) where each registry chapter starts, in page order.

    A chapter starts at the top of its first_page, or, with "start_text", at the first
    paragraph on that page that begins with that text (a chapter starting mid-page)."""
    paragraphs_by_page = {page.number: page.paragraphs for page in pages}
    starts = []
    for chapter in info.chapters or ():
        page, index = chapter["first_page"], 0
        if chapter.get("start_text"):
            found = [i for i, p in enumerate(paragraphs_by_page.get(page, [])) if p.startswith(chapter["start_text"])]
            if not found:
                raise ValueError(f"{info.doc_id}: start_text {chapter['start_text']!r} not found on page {page}")
            index = found[0]
        starts.append((page, index, chapter))
    return sorted(starts, key=lambda s: (s[0], s[1]))


def chunk_chapters(document: LoadedDocument) -> list[Chunk]:
    """Chunks of a multi-chapter manual, labelled with their chapter (see module docstring)."""
    info = document.info
    if not info.chapters:
        raise ValueError(f"{info.doc_id}: the chapters strategy needs a 'chapters' list in the registry")
    starts = _chapter_starts(info, document.pages)
    subsections = info.subsection_headings or {}
    subsection_start = None
    if subsections:
        alternatives = "|".join(re.escape(h) for h in sorted(subsections, key=len, reverse=True))
        # A listed heading at the start of a paragraph, alone or followed by a capitalised word
        # ("Soil Pearl millet can be ..."); not "Yield (kg/ha)" in a table header.
        subsection_start = re.compile(rf"^({alternatives})(?=$|\s+[A-Z])")

    chunks: list[Chunk] = []
    chapter: dict | None = None  # Carries across pages
    topics = info.categories  # Carries across pages; reset by each chapter
    next_start = 0  # Index into starts of the next chapter to begin
    for page in document.pages:
        # Runs of consecutive paragraphs with the same chapter and topics.
        runs: list[tuple[dict | None, tuple[str, ...] | None, list[str]]] = []
        for index, paragraph in enumerate(page.paragraphs):
            # "<=" also starts a chapter whose first page has no usable text.
            while next_start < len(starts) and starts[next_start][:2] <= (page.number, index):
                chapter = starts[next_start][2]
                topics = tuple(chapter["categories"]) if chapter.get("categories") else None
                next_start += 1
            match = subsection_start.match(paragraph) if subsection_start else None
            if match and chapter is not None:
                topics = subsections[match.group(1)]
            if runs and runs[-1][0] is chapter and runs[-1][1] == topics:
                runs[-1][2].append(paragraph)
            else:
                runs.append((chapter, topics, [paragraph]))
        for run_chapter, run_topics, paragraphs in runs:
            section = run_chapter["title"] if run_chapter else None
            crops = tuple(run_chapter["crops"]) if run_chapter and run_chapter.get("crops") else None
            for text in pack_paragraphs(paragraphs, join_short_headings=True):
                chunks.append(_make_chunk(info, page.number, len(chunks), text, section,
                                          run_topics if run_chapter else info.categories, crops))
    return chunks
