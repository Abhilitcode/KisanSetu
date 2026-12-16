"""Copy the staging corpus for the retrieval evaluation. No API calls, no indexing.

Reads data/metadata/staging_corpus.json and fills two folders under
data/processed/staging/ (git-ignored), each laid out like data/raw so the
registries apply unchanged:
    raw/     every PDF in data/raw + the approved candidates
    raw_hi/  the same + the experimental Hindi document(s)
Both folders are recreated from scratch on every run. data/raw, the production
index and the registries are only read.

Usage (from the project root):
    .kisansetu\\Scripts\\python.exe scripts\\prepare_staging.py
Then dry-run each staging index (see scripts/build_index.py) before any embedding.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import settings  # noqa: E402
from src.ingestion.document_loader import discover_pdfs, file_sha256  # noqa: E402

MANIFEST = settings.METADATA_DIR / "staging_corpus.json"
CANDIDATES_DIR = settings.DATA_DIR / "corpus_staging"
STAGING_DIR = settings.PROCESSED_DATA_DIR / "staging"


def plan(manifest: dict, raw_dir: Path = settings.RAW_DATA_DIR,
         candidates_dir: Path = CANDIDATES_DIR) -> dict[str, dict[str, Path]]:
    """{folder name: {relative destination path: source file}} for both staging folders."""
    production = {p.relative_to(raw_dir).as_posix(): p for p in discover_pdfs(raw_dir)}
    approved = {dest: candidates_dir / src for dest, src in manifest["approved"].items()}
    experimental = {dest: candidates_dir / src for dest, src in manifest["experimental"].items()}
    clashes = sorted((production.keys() & approved.keys()) | (experimental.keys() & (production.keys() | approved.keys())))
    if clashes:
        raise ValueError(f"Paths listed twice: {clashes}")
    missing = sorted(str(p) for p in {**approved, **experimental}.values() if not p.is_file())
    if missing:
        raise FileNotFoundError(f"Source files not found: {missing}")
    return {"raw": {**production, **approved}, "raw_hi": {**production, **approved, **experimental}}


def copy_folder(files: dict[str, Path], target: Path) -> None:
    if target.exists():
        shutil.rmtree(target)
    for dest, source in sorted(files.items()):
        out = target / dest
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, out)
        if file_sha256(out) != file_sha256(source):
            raise OSError(f"Copy of {source} differs from the source.")


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    folders = plan(manifest)
    for name, files in folders.items():
        copy_folder(files, STAGING_DIR / name)
        size = sum(p.stat().st_size for p in files.values()) / 1e6
        print(f"{STAGING_DIR / name}: {len(files)} PDFs, {size:.1f} MB")
        for dest in sorted(files):
            print(f"  {dest}")
    print("\nNext: dry-run each staging index with scripts/build_index.py --dry-run (no API calls).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
