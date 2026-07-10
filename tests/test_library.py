"""Unit tests for ExampleLibrary (paper_banana/library.py)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from paper_banana.library import ExampleLibrary
from conftest import TINY_PNG_BYTES


class TestExampleLibrary:
    """Comprehensive unit tests for ExampleLibrary CRUD operations."""

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _make_lib(tmp_path: Path) -> ExampleLibrary:
        """Return a fresh ExampleLibrary backed by a tmp metadata file."""
        return ExampleLibrary(metadata_path=tmp_path / "metadata.json")

    @staticmethod
    def _dummy_image(tmp_path: Path, name: str = "image.png") -> str:
        """Create a tiny placeholder image file and return its absolute str path."""
        p = tmp_path / name
        p.write_bytes(TINY_PNG_BYTES)
        return str(p)

    # ------------------------------------------------------------------
    # add_example
    # ------------------------------------------------------------------

    def test_add_example_returns_uuid(self, tmp_path):
        """add_example returns a non-empty string (UUID)."""
        lib = self._make_lib(tmp_path)
        result = lib.add_example(
            description="A process diagram",
            image_path=self._dummy_image(tmp_path),
            caption="Caption text",
            image_type="process",
        )
        assert isinstance(result, str)
        assert len(result) > 0

    def test_add_example_persists(self, tmp_path):
        """get_all() includes the added example after add_example."""
        lib = self._make_lib(tmp_path)
        image = self._dummy_image(tmp_path)
        ex_id = lib.add_example(
            description="Conops diagram",
            image_path=image,
            caption="My caption",
            image_type="conops",
        )
        all_examples = lib.get_all()
        assert len(all_examples) == 1
        assert all_examples[0]["id"] == ex_id
        assert all_examples[0]["description"] == "Conops diagram"
        assert all_examples[0]["caption"] == "My caption"
        assert all_examples[0]["image_type"] == "conops"

    def test_add_example_invalid_type_raises(self, tmp_path):
        """add_example raises ValueError for unknown image_type."""
        lib = self._make_lib(tmp_path)
        with pytest.raises(ValueError, match="image_type must be"):
            lib.add_example(
                description="Bad type",
                image_path=self._dummy_image(tmp_path),
                caption="Caption",
                image_type="invalid_type",
            )

    def test_add_multiple_unique_ids(self, tmp_path):
        """Two add_example calls return different UUIDs."""
        lib = self._make_lib(tmp_path)
        image = self._dummy_image(tmp_path)
        id1 = lib.add_example("First", image, "Cap 1", "process")
        id2 = lib.add_example("Second", image, "Cap 2", "conops")
        assert id1 != id2

    # ------------------------------------------------------------------
    # get_all
    # ------------------------------------------------------------------

    def test_get_all_empty(self, tmp_path):
        """Fresh library with empty metadata returns empty list."""
        lib = self._make_lib(tmp_path)
        result = lib.get_all()
        assert result == []

    def test_get_all_returns_list(self, tmp_path):
        """get_all() returns a list of dicts."""
        lib = self._make_lib(tmp_path)
        lib.add_example("Desc", self._dummy_image(tmp_path), "Cap", "process")
        result = lib.get_all()
        assert isinstance(result, list)
        assert all(isinstance(e, dict) for e in result)

    def test_get_all_resolves_paths(self, tmp_path):
        """image_path in returned dicts is an absolute path string."""
        lib = self._make_lib(tmp_path)
        abs_image = self._dummy_image(tmp_path)  # already absolute
        lib.add_example("Desc", abs_image, "Cap", "process")
        result = lib.get_all()
        assert len(result) == 1
        returned_path = result[0]["image_path"]
        assert Path(returned_path).is_absolute(), (
            f"Expected absolute path, got: {returned_path!r}"
        )

    # ------------------------------------------------------------------
    # get_by_type
    # ------------------------------------------------------------------

    def test_get_by_type_filters(self, tmp_path):
        """get_by_type('process') returns only process examples."""
        lib = self._make_lib(tmp_path)
        image = self._dummy_image(tmp_path)
        lib.add_example("Process 1", image, "Cap", "process")
        lib.add_example("Conops 1", image, "Cap", "conops")
        lib.add_example("Process 2", image, "Cap", "process")

        process_results = lib.get_by_type("process")
        conops_results = lib.get_by_type("conops")

        assert len(process_results) == 2
        assert all(e["image_type"] == "process" for e in process_results)

        assert len(conops_results) == 1
        assert conops_results[0]["image_type"] == "conops"

    def test_get_by_type_empty_when_none_match(self, tmp_path):
        """get_by_type returns [] when no examples match the type."""
        lib = self._make_lib(tmp_path)
        lib.add_example("Process only", self._dummy_image(tmp_path), "Cap", "process")
        assert lib.get_by_type("conops") == []

    # ------------------------------------------------------------------
    # get_by_id
    # ------------------------------------------------------------------

    def test_get_by_id_found(self, tmp_path):
        """get_by_id returns a dict for an existing id."""
        lib = self._make_lib(tmp_path)
        ex_id = lib.add_example("Desc", self._dummy_image(tmp_path), "Cap", "process")
        result = lib.get_by_id(ex_id)
        assert isinstance(result, dict)
        assert result["id"] == ex_id

    def test_get_by_id_not_found(self, tmp_path):
        """get_by_id returns None for a missing id."""
        lib = self._make_lib(tmp_path)
        assert lib.get_by_id("nonexistent-id-12345") is None

    # ------------------------------------------------------------------
    # remove_example
    # ------------------------------------------------------------------

    def test_remove_example_true(self, tmp_path):
        """remove_example returns True and the example is gone from get_all()."""
        lib = self._make_lib(tmp_path)
        ex_id = lib.add_example("Desc", self._dummy_image(tmp_path), "Cap", "process")
        assert lib.remove_example(ex_id) is True
        assert lib.get_by_id(ex_id) is None
        assert lib.get_all() == []

    def test_remove_example_false(self, tmp_path):
        """remove_example returns False for a nonexistent id."""
        lib = self._make_lib(tmp_path)
        assert lib.remove_example("does-not-exist") is False

    # ------------------------------------------------------------------
    # Persistence across instances
    # ------------------------------------------------------------------

    def test_metadata_persists_across_instances(self, tmp_path):
        """Data added in one instance is visible in a new instance pointing at the same path."""
        metadata_file = tmp_path / "metadata.json"

        lib1 = ExampleLibrary(metadata_path=metadata_file)
        ex_id = lib1.add_example(
            description="Persistent example",
            image_path=self._dummy_image(tmp_path),
            caption="Persisted caption",
            image_type="conops",
        )

        # Create a brand-new instance backed by the same file
        lib2 = ExampleLibrary(metadata_path=metadata_file)
        result = lib2.get_by_id(ex_id)

        assert result is not None
        assert result["id"] == ex_id
        assert result["description"] == "Persistent example"
        assert result["caption"] == "Persisted caption"
