"""Unit tests for config.py and server.py."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import paper_banana.server as server_module
from paper_banana import config
from paper_banana.server import add_example, generate_proposal_image


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _reset_server_singletons():
    """Reset lazy singleton state on server_module."""
    server_module._pipeline = None
    server_module._library = None


# ---------------------------------------------------------------------------
# TestConfig
# ---------------------------------------------------------------------------


class TestConfig:
    """Tests for constants and data structures in config.py."""

    # Keys that StylistAgent accesses from each BRAND_PROFILES entry
    # (derived from agents/stylist.py — profile['color_section'] etc.)
    STYLIST_REQUIRED_KEYS = {
        "color_section",
        "connector_section",
        "typography_section",
        "background_note",
    }

    def test_brand_profiles_have_required_keys(self):
        """Every BRAND_PROFILES entry has all keys that StylistAgent expects."""
        for brand, profile in config.BRAND_PROFILES.items():
            missing = self.STYLIST_REQUIRED_KEYS - profile.keys()
            assert not missing, (
                f"Brand '{brand}' is missing required keys: {missing}"
            )

    def test_valid_brands_matches_profiles(self):
        """VALID_BRANDS is exactly the set of keys in BRAND_PROFILES."""
        assert config.VALID_BRANDS == set(config.BRAND_PROFILES.keys())

    def test_model_constants_are_nonempty_strings(self):
        """All MODEL_* constants are non-empty strings."""
        model_constants = {
            name: value
            for name, value in vars(config).items()
            if name.startswith("MODEL_")
        }
        assert model_constants, "Expected at least one MODEL_* constant in config"
        for name, value in model_constants.items():
            assert isinstance(value, str), f"{name} should be a str, got {type(value)}"
            assert value, f"{name} must not be an empty string"

    def test_default_iterations_is_valid(self):
        """DEFAULT_ITERATIONS is an int in the range [1, 5]."""
        assert isinstance(config.DEFAULT_ITERATIONS, int), (
            f"DEFAULT_ITERATIONS should be int, got {type(config.DEFAULT_ITERATIONS)}"
        )
        assert 1 <= config.DEFAULT_ITERATIONS <= 5, (
            f"DEFAULT_ITERATIONS={config.DEFAULT_ITERATIONS} must be between 1 and 5"
        )


# ---------------------------------------------------------------------------
# TestServer
# ---------------------------------------------------------------------------


class TestServer:
    """Tests for lazy singletons and tool functions in server.py."""

    def setup_method(self):
        """Reset singleton state before every test."""
        _reset_server_singletons()

    def teardown_method(self):
        """Reset singleton state after every test."""
        _reset_server_singletons()

    # ------------------------------------------------------------------
    # _get_library singleton
    # ------------------------------------------------------------------

    def test_get_library_singleton(self):
        """_get_library() returns the same ExampleLibrary instance on repeated calls."""
        from paper_banana.server import _get_library
        from paper_banana.library import ExampleLibrary

        lib1 = _get_library()
        lib2 = _get_library()

        assert isinstance(lib1, ExampleLibrary)
        assert lib1 is lib2, "_get_library() must return the same instance (singleton)"

    # ------------------------------------------------------------------
    # _get_pipeline error handling
    # ------------------------------------------------------------------

    def test_get_pipeline_raises_without_api_key(self, monkeypatch):
        """_get_pipeline() raises EnvironmentError when GOOGLE_API_KEY is empty."""
        from paper_banana.server import _get_pipeline

        monkeypatch.setattr(config, "GOOGLE_API_KEY", "")

        with pytest.raises(EnvironmentError, match="GOOGLE_API_KEY"):
            _get_pipeline()

    def test_get_pipeline_error_message_names_env_var(self, monkeypatch):
        """EnvironmentError message must name GOOGLE_API_KEY so users know what to set."""
        from paper_banana.server import _get_pipeline
        monkeypatch.setattr(config, "GOOGLE_API_KEY", "")
        with pytest.raises(EnvironmentError, match="GOOGLE_API_KEY"):
            _get_pipeline()

    # ------------------------------------------------------------------
    # generate_proposal_image delegation
    # ------------------------------------------------------------------

    async def test_generate_proposal_image_delegates(self):
        """generate_proposal_image forwards all 12 parameters to pipeline.generate()."""
        mock_pipeline = MagicMock()
        mock_pipeline.generate = AsyncMock(return_value="/output/result.png")

        with patch("paper_banana.server._get_pipeline", return_value=mock_pipeline):
            result = await generate_proposal_image(
                caption="Test caption",
                source_file="proposal.md",
                section="1.1",
                source_context="Some context",
                image_type="process",
                iterations=2,
                output_path="/tmp/out.png",
                save_artifacts=False,
                export_schema=False,
                brand="adhoc",
                resume_from="/tmp/run/",
                user_feedback="Looks good",
            )

        assert result == "/output/result.png"
        mock_pipeline.generate.assert_called_once_with(
            caption="Test caption",
            source_file="proposal.md",
            section="1.1",
            source_context="Some context",
            image_type="process",
            iterations=2,
            output_path="/tmp/out.png",
            save_artifacts=False,
            export_schema=False,
            brand="adhoc",
            resume_from="/tmp/run/",
            user_feedback="Looks good",
            aspect_ratio="",
        )

    # ------------------------------------------------------------------
    # add_example delegation
    # ------------------------------------------------------------------

    async def test_add_example_delegates(self):
        """add_example forwards all 5 parameters to library.add_example()."""
        mock_library = MagicMock()
        mock_library.add_example = MagicMock(return_value="abc-123")

        with patch("paper_banana.server._get_library", return_value=mock_library):
            result = await add_example(
                description="A diagram of the system",
                image_path="/images/diagram.png",
                caption="System overview",
                image_type="conops",
                source_context="Full methodology text here",
            )

        assert result == "abc-123"
        mock_library.add_example.assert_called_once_with(
            description="A diagram of the system",
            image_path="/images/diagram.png",
            caption="System overview",
            image_type="conops",
            source_context="Full methodology text here",
        )

    # ------------------------------------------------------------------
    # Singleton reset / no state leakage
    # ------------------------------------------------------------------

    def test_server_resets_between_tests(self):
        """After setup_method resets globals, _pipeline and _library are None."""
        # Simulate state that a previous test might have left behind
        server_module._pipeline = MagicMock()
        server_module._library = MagicMock()

        # Manually invoke reset (mimics what setup_method does)
        _reset_server_singletons()

        assert server_module._pipeline is None, "_pipeline should be None after reset"
        assert server_module._library is None, "_library should be None after reset"


# ---------------------------------------------------------------------------
# TestVersioning
# ---------------------------------------------------------------------------


class TestVersioning:
    """Tests for get_version tool and _check_for_updates background check."""

    async def test_get_version_returns_string(self):
        """get_version() returns a non-empty string."""
        from paper_banana.server import get_version
        result = await get_version()
        assert isinstance(result, str)
        assert result, "version string must be non-empty"

    async def test_get_version_looks_like_semver(self):
        """get_version() result matches major.minor.patch pattern."""
        import re
        from paper_banana.server import get_version
        result = await get_version()
        assert re.match(r'^\d+\.\d+\.\d+', result), (
            f"Expected semver-like version, got: {result!r}"
        )

    def test_check_for_updates_survives_no_git(self, monkeypatch):
        """_check_for_updates does not raise when git is not available."""
        import subprocess
        from paper_banana.server import _check_for_updates

        def fake_run(*args, **kwargs):
            raise FileNotFoundError("git not found")

        monkeypatch.setattr(subprocess, "run", fake_run)
        _check_for_updates()  # must not raise

    def test_check_for_updates_survives_non_git_directory(self, monkeypatch):
        """_check_for_updates does not raise when not inside a git repo."""
        import subprocess
        from paper_banana.server import _check_for_updates

        def fake_run(*args, **kwargs):
            raise subprocess.CalledProcessError(128, "git")

        monkeypatch.setattr(subprocess, "run", fake_run)
        _check_for_updates()  # must not raise

    def test_check_for_updates_survives_timeout(self, monkeypatch):
        """_check_for_updates does not raise when git fetch times out."""
        import subprocess
        from paper_banana.server import _check_for_updates

        def fake_run(*args, **kwargs):
            raise subprocess.TimeoutExpired("git fetch", 10)

        monkeypatch.setattr(subprocess, "run", fake_run)
        _check_for_updates()  # must not raise

    def test_check_for_updates_logs_warning_when_behind(self, monkeypatch, caplog):
        """_check_for_updates logs a warning when commits behind > 0."""
        import subprocess
        import logging
        from paper_banana.server import _check_for_updates
        from unittest.mock import MagicMock

        call_count = [0]
        def fake_run(*args, **kwargs):
            mock = MagicMock()
            call_count[0] += 1
            if call_count[0] == 2:  # second call is rev-list
                mock.stdout = "3\n"
            else:
                mock.stdout = ""
            return mock

        monkeypatch.setattr(subprocess, "run", fake_run)
        with caplog.at_level(logging.WARNING, logger="paper_banana.server"):
            _check_for_updates()
        assert any("3 commit(s) behind" in r.message for r in caplog.records)

    def test_check_for_updates_silent_when_up_to_date(self, monkeypatch, caplog):
        """_check_for_updates logs nothing when already up to date."""
        import subprocess
        import logging
        from paper_banana.server import _check_for_updates
        from unittest.mock import MagicMock

        def fake_run(*args, **kwargs):
            mock = MagicMock()
            mock.stdout = "0\n"
            return mock

        monkeypatch.setattr(subprocess, "run", fake_run)
        with caplog.at_level(logging.WARNING, logger="paper_banana.server"):
            _check_for_updates()
        assert not caplog.records, "No warning expected when up to date"

