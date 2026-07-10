# tests/conftest.py
from __future__ import annotations

import pytest
from pathlib import Path

# Minimal valid PNG header bytes — sufficient for path/bytes tests that don't decode the image
TINY_PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


@pytest.fixture
def tiny_png(tmp_path: Path):
    """Factory fixture: call tiny_png(name) to get a path to a minimal PNG file."""
    def _factory(name: str = "image.png") -> str:
        p = tmp_path / name
        p.write_bytes(TINY_PNG_BYTES)
        return str(p)
    return _factory
