"""Build the KisanSetu search index from the PDFs in data/raw.

Steps: discover PDFs -> extract text -> chunk -> embed with Param 2 ->
save the index to data/processed/index/ -> print a report.

Safe to rerun: the index is rebuilt from the source PDFs every time and then
swapped in as a whole, so chunks are never duplicated. Embeddings of chunks
whose text has not changed are reused from the previous index (same model),
so a rerun only calls the API for new or changed text.

Usage (from the project root):
    .kisansetu\\Scripts\\python.exe scripts\\build_index.py            # build / update
    .kisansetu\\Scripts\\python.exe scripts\\build_index.py --dry-run  # extract + chunk only, no API calls
    .kisansetu\\Scripts\\python.exe scripts\\build_index.py --full     # re-embed everything

Staging (retrieval evaluation; production data/raw and index untouched), after
scripts\\prepare_staging.py has copied the staging corpus:
    .kisansetu\\Scripts\\python.exe scripts\\build_index.py --raw-dir data\\processed\\staging\\raw ^
        --index-dir data\\processed\\staging\\index --reuse-from data\\processed\\index --dry-run
The dry run reports how many chunks would be embedded and the expected API requests.
"""

from __future__ import annotations

import argparse
import logging
import math
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np  # noqa: E402

from config import settings  # noqa: E402
from src.embeddings.param2_client import Param2Client, Param2Error  # noqa: E402
from src.ingestion.chunking import Chunk, chunk_document  # noqa: E402
from src.ingestion.document_loader import LoadedDocument, load_all  # noqa: E402
from src.retrieval.catalog import build_catalog, format_catalog  # noqa: E402
from src.retrieval.vector_store import VectorStore, VectorStoreError  # noqa: E402


def previous_embeddings(model: str, index_dirs: list[Path]) -> dict[str, np.ndarray]:
    """Embeddings (by chunk-text hash) from existing indexes built with the same model. Read only."""
    reuse: dict[str, np.ndarray] = {}
    for index_dir in index_dirs:
        try:
            store = VectorStore.load(index_dir)
        except VectorStoreError:
            continue
        if store.info.get("model") == model:
            reuse.update(store.embeddings_by_hash())
    return reuse


def embed_chunks(chunks: list[Chunk], client: Param2Client, reuse: dict[str, np.ndarray]) -> tuple[np.ndarray, int]:
    """Embed all chunks, reusing stored vectors for unchanged text. Returns (vectors, n_api_embedded)."""
    vectors: list[np.ndarray | None] = [reuse.get(c.text_hash) for c in chunks]
    todo = [i for i, v in enumerate(vectors) if v is None]
    if todo:
        step = client.batch_size
        for start in range(0, len(todo), step):
            batch = todo[start : start + step]
            embedded = client.embed_documents([chunks[i].text for i in batch])
            for i, vec in zip(batch, embedded):
                vectors[i] = vec
            print(f"  embedded {min(start + step, len(todo))}/{len(todo)} chunks", end="\r", flush=True)
        print()
    return np.vstack(vectors), len(todo)


def report(documents: list[LoadedDocument], chunks_by_doc: dict[str, list[Chunk]]) -> None:
    print("\nDocuments")
    print(f"  {'document':<34}{'lang':<6}{'pages':>6}{'empty':>7}{'chunks':>8}{'avg chars':>11}")
    for doc in documents:
        chunks = chunks_by_doc[doc.info.doc_id]
        avg = sum(len(c.text) for c in chunks) / len(chunks) if chunks else 0
        print(
            f"  {doc.info.doc_id:<34}{doc.info.language or '?':<6}{doc.page_count:>6}"
            f"{len(doc.empty_pages):>7}{len(chunks):>8}{avg:>11.0f}"
            + (f"   strategy: {doc.info.chunking}" if doc.info.chunking else "")
        )
    all_chunks = [c for cs in chunks_by_doc.values() for c in cs]
    sizes = sorted(len(c.text) for c in all_chunks)
    print(
        f"  {'TOTAL':<34}{'':<6}{sum(d.page_count for d in documents):>6}"
        f"{sum(len(d.empty_pages) for d in documents):>7}{len(all_chunks):>8}"
    )
    if sizes:
        print(f"  chunk size (chars): min {sizes[0]}, median {sizes[len(sizes) // 2]}, max {sizes[-1]}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="extract and chunk only; no API calls, nothing saved")
    parser.add_argument("--full", action="store_true", help="ignore embeddings from the previous index")
    parser.add_argument("--raw-dir", type=Path, default=settings.RAW_DATA_DIR, help="PDFs to index")
    parser.add_argument("--registry", type=Path, nargs="+", default=[settings.DOCUMENT_REGISTRY],
                        help="document registry file(s)")
    parser.add_argument("--index-dir", type=Path, default=settings.INDEX_DIR, help="where to save the index")
    parser.add_argument("--reuse-from", type=Path, nargs="*",
                        help="indexes whose embeddings may be reused (default: --index-dir)")
    args = parser.parse_args()
    production = args.index_dir.resolve() == settings.INDEX_DIR.resolve()
    if production and (args.raw_dir.resolve() != settings.RAW_DATA_DIR.resolve()
                       or [r.resolve() for r in args.registry] != [settings.DOCUMENT_REGISTRY.resolve()]):
        print("Refusing: a staging corpus or registry cannot be written to the production index. "
              "Give --index-dir.")
        return 1
    reuse_dirs = args.reuse_from if args.reuse_from is not None else [args.index_dir]
    logging.basicConfig(level=logging.WARNING, format="  %(levelname)s: %(message)s")
    started = time.perf_counter()

    print(f"Loading PDFs from {args.raw_dir}")
    documents = load_all(args.raw_dir, args.registry)
    if not documents:
        print("No PDFs found. Nothing to index.")
        return 1

    excluded = [d for d in documents if d.excluded]
    if excluded:
        for doc in excluded:
            print(f"  ERROR: {doc.excluded}")
        print(f"\nRefusing to build: {len(excluded)} withdrawn or restricted document(s) in {args.raw_dir}. "
              "Index not changed.")
        return 1

    chunks_by_doc = {doc.info.doc_id: chunk_document(doc) for doc in documents}
    chunks = [c for cs in chunks_by_doc.values() for c in cs]
    report(documents, chunks_by_doc)
    catalog = build_catalog([c.to_record() for c in chunks])
    print()
    print("\n".join(format_catalog(catalog)))

    problems = [m for d in documents for m in d.errors]
    warnings = [m for d in documents for m in d.warnings]
    for message in warnings:
        print(f"  WARNING: {message}")
    for message in problems:
        print(f"  ERROR: {message}")

    reuse = {} if args.full else previous_embeddings(settings.PARAM2_MODEL, reuse_dirs)
    todo = [c for c in chunks if c.text_hash not in reuse]
    print(f"\nEmbedding plan: {len(chunks)} chunks, {len(chunks) - len(todo)} reusable "
          f"(from {', '.join(str(d) for d in reuse_dirs) if reuse and not args.full else 'none'}), "
          f"{len(todo)} to embed ({sum(len(c.text) for c in todo):,} characters), "
          f"about {math.ceil(len(todo) / settings.PARAM2_BATCH_SIZE)} batch requests of up to "
          f"{settings.PARAM2_BATCH_SIZE} (more only if a request is retried)")

    if args.dry_run:
        print("\nDry run: no embeddings generated, index not changed.")
        return 1 if problems else 0
    if not chunks:
        print("\nNo text chunks extracted. Index not changed.")
        return 1

    client = None
    try:
        client = Param2Client.from_env()
        print(f"\nEmbedding {len(todo)} chunks with {client.model}")
        vectors, n_api = embed_chunks(chunks, client, reuse)
    except Param2Error as exc:
        print(f"\nERROR: embedding failed: {exc}\nIndex not changed.")
        if client is not None:
            print(f"  API requests sent before the failure: {client.requests_sent}; usage {client.usage or 'not reported'}")
        return 1

    store = VectorStore.build(
        vectors,
        [c.to_record() for c in chunks],
        model=client.model,
        extra_info={
            "documents": [
                {
                    "doc_id": d.info.doc_id,
                    "file": d.info.relative_path,
                    "sha256": d.info.sha256,
                    "language": d.info.language,
                    "pages": d.page_count,
                    "chunks": len(chunks_by_doc[d.info.doc_id]),
                }
                for d in documents
            ],
            "extraction_errors": problems,
            "catalog": catalog,
        },
    )
    store.save(args.index_dir)

    batch_mode = {True: "yes", False: "no (one text per request)", None: "not tested"}[client.batch_supported]
    print("\nIndex")
    print(f"  chunks indexed:      {len(store)}")
    print(f"  embedding dimension: {store.dimension}")
    print(f"  embedded via API:    {n_api} (reused {len(chunks) - n_api})")
    print(f"  batch requests:      {batch_mode}")
    print(f"  API requests sent:   {client.requests_sent} (including retries)")
    print(f"  API usage reported:  {client.usage or 'not reported'}")
    print(f"  errors:              {len(problems)}")
    print(f"  saved to:            {args.index_dir}")
    print(f"  elapsed:             {time.perf_counter() - started:.1f}s")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
