"""Seed the example library from the Paper Banana reference set on GitHub.

Usage:
    python scripts/seed_library.py

Idempotent — safe to re-run; existing entries (matched by image_path) are skipped.
"""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

# Ensure the package is importable when run from the repo root
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from paper_banana.library import ExampleLibrary  # noqa: E402

BASE_RAW = "https://raw.githubusercontent.com/llmsresearch/paperbanana/main/data/reference_sets"
INDEX_URL = f"{BASE_RAW}/index.json"

IMAGES_DIR = Path(__file__).parent.parent / "examples" / "images"


def _fetch_json(url: str) -> object:
    with urllib.request.urlopen(url, timeout=30) as resp:
        import json
        return json.loads(resp.read().decode())


def _download_image(src_path: str, dest: Path) -> None:
    url = f"{BASE_RAW}/{src_path}"
    with urllib.request.urlopen(url, timeout=60) as resp:
        dest.write_bytes(resp.read())


def main() -> None:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    library = ExampleLibrary()
    existing = {e["image_path"] for e in library.get_all()}

    print(f"Fetching index from {INDEX_URL} ...")
    index = _fetch_json(INDEX_URL)
    examples = index.get("examples", [])
    print(f"Found {len(examples)} examples in reference set.")

    seeded = 0
    skipped = 0

    for i, ex in enumerate(examples):
        caption: str = ex.get("caption", "")
        src_image: str = ex.get("image_path", "")
        source_context: str = ex.get("source_context", "")

        # Derive a stable local filename: use the basename of the remote path
        basename = Path(src_image).stem
        local_filename = f"{basename}.jpg"
        local_path = f"images/{local_filename}"

        if local_path in existing:
            print(f"  [{i+1}/{len(examples)}] SKIP (already in library): {local_filename}")
            skipped += 1
            continue

        print(f"  [{i+1}/{len(examples)}] Downloading {src_image} -> {local_filename} ...")
        try:
            _download_image(src_image, IMAGES_DIR / local_filename)
        except Exception as exc:
            print(f"    ERROR downloading image: {exc} — skipping.")
            continue

        library.add_example(
            description=caption,
            image_path=local_path,
            caption=caption,
            image_type="process",
            source_context=source_context,
        )
        seeded += 1

    print(f"\nDone. Seeded {seeded} new examples, skipped {skipped} duplicates.")


if __name__ == "__main__":
    main()
