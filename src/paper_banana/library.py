"""Example library CRUD — manages examples/metadata.json."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from paper_banana import config


class ExampleLibrary:
    """Thread-safe CRUD for the reference example library.

    Each example record:
        {
            "id": str,              # UUID
            "description": str,
            "caption": str,
            "source_context": str,  # Optional — full methodology text for richer retrieval
            "image_path": str,
            "image_type": str,      # "process" | "conops"
            "added_at": str,        # ISO 8601 UTC
        }
    """

    def __init__(self, metadata_path: Optional[Path] = None) -> None:
        self._path: Path = metadata_path or (config.EXAMPLES_DIR / "metadata.json")
        self._lock = threading.Lock()
        # Ensure the file exists
        if not self._path.exists():
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._write([])

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def add_example(
        self,
        description: str,
        image_path: str,
        caption: str,
        image_type: str,
        source_context: str = "",
    ) -> str:
        """Add a new example. Returns the generated id."""
        if image_type not in ("process", "conops"):
            raise ValueError(f"image_type must be 'process' or 'conops', got {image_type!r}")
        record = {
            "id": str(uuid.uuid4()),
            "description": description,
            "caption": caption,
            "source_context": source_context,
            "image_path": image_path,
            "image_type": image_type,
            "added_at": datetime.now(timezone.utc).isoformat(),
        }
        with self._lock:
            examples = self._read()
            examples.append(record)
            self._write(examples)
        return record["id"]

    def get_all(self) -> list[dict]:
        """Return all examples with image_path resolved to absolute paths."""
        with self._lock:
            return self._read_resolved()

    def get_by_type(self, image_type: str) -> list[dict]:
        """Return examples filtered by image_type."""
        return [e for e in self.get_all() if e["image_type"] == image_type]

    def get_by_id(self, example_id: str) -> Optional[dict]:
        """Return a single example by id, or None if not found."""
        for e in self.get_all():
            if e["id"] == example_id:
                return e
        return None

    def remove_example(self, example_id: str) -> bool:
        """Remove an example by id. Returns True if removed, False if not found."""
        with self._lock:
            examples = self._read()
            new_examples = [e for e in examples if e["id"] != example_id]
            if len(new_examples) == len(examples):
                return False
            self._write(new_examples)
        return True

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _resolve_path(self, image_path: str) -> str:
        """Return absolute path; resolve relative paths against EXAMPLES_DIR."""
        p = Path(image_path)
        if p.is_absolute():
            return image_path
        return str(config.EXAMPLES_DIR / p)

    def _read(self) -> list[dict]:
        """Read and return raw parsed metadata (paths not resolved).

        Callers that mutate (add_example, remove_example) must hold self._lock before
        calling _read(). Read-only callers (get_all) acquire the lock themselves via the
        public API. This invariant is relied upon for atomic rename safety on POSIX.
        """
        with open(self._path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _read_resolved(self) -> list[dict]:
        """Read metadata and resolve relative image_path values to absolute paths."""
        examples = self._read()
        return [{**e, "image_path": self._resolve_path(e["image_path"])} for e in examples]

    def _write(self, examples: list[dict]) -> None:
        """Write examples list to disk atomically (via temp file)."""
        tmp = self._path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(examples, f, indent=2, ensure_ascii=False)
            f.write("\n")
        tmp.replace(self._path)
