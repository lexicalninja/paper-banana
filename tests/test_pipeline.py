"""Integration tests for ProposalImagePipeline.generate() — fresh-run path.

Covers input validation, agent orchestration, the refinement loop, run-state
persistence, and artifact saving.  The resume path and brand validation are
intentionally NOT duplicated here; see tests/test_resume.py and
tests/test_branding.py for those.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, call, patch

import pytest

from paper_banana.pipeline import ProposalImagePipeline
from paper_banana.core.resume import load_run_state
from conftest import TINY_PNG_BYTES


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_png(path: Path) -> str:
    """Write a minimal-valid PNG to *path* and return its str representation."""
    path.write_bytes(TINY_PNG_BYTES)
    return str(path)


# ---------------------------------------------------------------------------
# Shared fixture
# ---------------------------------------------------------------------------


@pytest.fixture
def pipeline(tmp_path):
    """Return a ProposalImagePipeline whose agents are all mocked.

    The visualizer mock returns a real file (tiny PNG) so that shutil.copy and
    Path.read_bytes succeed in artifact-saving tests.
    """
    with patch("google.genai.Client"):
        p = ProposalImagePipeline()

    # Pre-create the PNG that the mocked visualizer will claim to have written.
    out_png = tmp_path / "output.png"
    out_png.write_bytes(TINY_PNG_BYTES)

    p._extractor = MagicMock()
    p._extractor.extract = AsyncMock(return_value="extracted context")

    p._optimizer = MagicMock()
    p._optimizer.optimize = AsyncMock(
        return_value={
            "optimized_context": "optimized context",
            "optimized_caption": "optimized caption",
        }
    )

    p._classifier = MagicMock()
    p._classifier.classify = AsyncMock(return_value="process")

    p._retriever = MagicMock()
    p._retriever.retrieve = AsyncMock(return_value=[])

    p._planner = MagicMock()
    p._planner.plan = AsyncMock(return_value=("visual description", "16:9"))

    p._stylist = MagicMock()
    p._stylist.stylize = AsyncMock(return_value="styled description")

    p._visualizer = MagicMock()
    p._visualizer.generate = AsyncMock(return_value=str(out_png))

    p._critic = MagicMock()
    p._critic._system_prompt = "original prompt"
    p._critic.critique = AsyncMock(
        return_value={
            "score": 9,
            "issues": [],
            "refined_description": "refined description",
        }
    )

    p._schema_extractor = MagicMock()
    p._schema_extractor.extract = AsyncMock(
        return_value={"elements": [], "connectors": []}
    )

    return p


# ---------------------------------------------------------------------------
# Test class
# ---------------------------------------------------------------------------


class TestPipelineFreshRun:
    """Fresh-run path of ProposalImagePipeline.generate()."""

    # ------------------------------------------------------------------
    # Input validation
    # ------------------------------------------------------------------

    async def test_missing_source_raises(self, pipeline, tmp_path):
        """Neither source_context nor source_file → ValueError."""
        with pytest.raises(ValueError, match="source_context or source_file"):
            await pipeline.generate(
                caption="Test caption",
                source_context="",
                source_file="",
                output_path=str(tmp_path / "output.png"),
            )

    async def test_empty_caption_raises(self, pipeline, tmp_path):
        """Blank caption → ValueError."""
        with pytest.raises(ValueError, match="caption"):
            await pipeline.generate(
                caption="   ",
                source_context="some context",
                output_path=str(tmp_path / "output.png"),
            )

    async def test_iterations_clamped_low(self, pipeline, tmp_path):
        """iterations=0 is clamped to 1 → visualizer called exactly once."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            iterations=0,
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        assert pipeline._visualizer.generate.call_count == 1

    async def test_iterations_clamped_high(self, pipeline, tmp_path):
        """iterations=10 is clamped to 5 → visualizer called at most 5 times."""
        # Score stays low so every clamped iteration runs.
        pipeline._critic.critique = AsyncMock(
            return_value={"score": 1, "issues": [], "refined_description": "next"}
        )
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            iterations=10,
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        assert pipeline._visualizer.generate.call_count == 5

    # ------------------------------------------------------------------
    # Agent orchestration
    # ------------------------------------------------------------------

    async def test_source_file_triggers_extractor(self, pipeline, tmp_path):
        """When source_file is provided the extractor is called with the right args."""
        src_file = str(tmp_path / "proposal.pdf")
        await pipeline.generate(
            caption="Test",
            source_file=src_file,
            section="1.1",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        pipeline._extractor.extract.assert_called_once_with(
            source_file=src_file,
            caption="Test",
            section="1.1",
        )

    async def test_source_context_skips_extractor(self, pipeline, tmp_path):
        """When only source_context is provided, extractor.extract is NOT called."""
        await pipeline.generate(
            caption="Test",
            source_context="direct context",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        pipeline._extractor.extract.assert_not_called()

    async def test_optimizer_always_called(self, pipeline, tmp_path):
        """optimizer.optimize is always invoked on a fresh run."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        pipeline._optimizer.optimize.assert_called_once()

    async def test_optimizer_empty_result_keeps_original(self, pipeline, tmp_path):
        """If optimizer returns empty strings, original context and caption are used."""
        pipeline._optimizer.optimize = AsyncMock(
            return_value={"optimized_context": "   ", "optimized_caption": ""}
        )
        await pipeline.generate(
            caption="Original caption",
            source_context="Original context",
            image_type="process",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        # The critic should have been called with the ORIGINAL (unchanged) values.
        _, kwargs = pipeline._critic.critique.call_args
        assert kwargs["caption"] == "Original caption"
        assert kwargs["original_context"] == "Original context"

    async def test_auto_image_type_triggers_classifier(self, pipeline, tmp_path):
        """image_type='auto' causes the classifier to be invoked."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            image_type="auto",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        pipeline._classifier.classify.assert_called_once()

    async def test_explicit_image_type_skips_classifier(self, pipeline, tmp_path):
        """An explicit image_type skips the classifier entirely."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            image_type="process",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        pipeline._classifier.classify.assert_not_called()

    async def test_retriever_called_with_correct_args(self, pipeline, tmp_path):
        """retriever.retrieve is called with the optimised context/caption and library."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            image_type="process",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        pipeline._retriever.retrieve.assert_called_once_with(
            source_context="optimized context",
            caption="optimized caption",
            image_type="process",
            library=pipeline.library,
        )

    async def test_planner_called_with_correct_args(self, pipeline, tmp_path):
        """planner.plan receives the optimised context, caption, type, and examples."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            image_type="process",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        pipeline._planner.plan.assert_called_once_with(
            source_context="optimized context",
            caption="optimized caption",
            image_type="process",
            examples=[],
            aspect_ratio_hint="",
        )

    async def test_stylist_called_with_correct_args(self, pipeline, tmp_path):
        """stylist.stylize receives the planner's visual_description, image_type, and brand."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            image_type="process",
            brand="adhoc",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        pipeline._stylist.stylize.assert_called_once_with(
            visual_description="visual description",
            image_type="process",
            brand="adhoc",
        )

    # ------------------------------------------------------------------
    # Refinement loop
    # ------------------------------------------------------------------

    async def test_returns_final_path(self, pipeline, tmp_path):
        """generate() returns the path string that visualizer.generate returned."""
        expected = str(tmp_path / "output.png")
        result = await pipeline.generate(
            caption="Test",
            source_context="some context",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        assert result == expected

    async def test_early_exit_on_high_score(self, pipeline, tmp_path):
        """Score >= 8 on the first iteration → visualizer called exactly once."""
        # Default fixture has score=9
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            iterations=3,
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        pipeline._visualizer.generate.assert_called_once()

    async def test_continues_on_low_score(self, pipeline, tmp_path):
        """Score < 8 on iteration 1 then >= 8 on iteration 2 → visualizer called twice."""
        pipeline._critic.critique = AsyncMock(
            side_effect=[
                {"score": 3, "issues": ["too blurry"], "refined_description": "v2 desc"},
                {"score": 9, "issues": [], "refined_description": "v2 desc"},
            ]
        )
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            iterations=3,
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        assert pipeline._visualizer.generate.call_count == 2

    async def test_runs_all_iterations_when_scores_low(self, pipeline, tmp_path):
        """When score stays < 8, all iterations run (capped at requested count)."""
        pipeline._critic.critique = AsyncMock(
            return_value={"score": 3, "issues": ["bad"], "refined_description": "next"}
        )
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            iterations=3,
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        assert pipeline._visualizer.generate.call_count == 3

    async def test_refined_description_used_next_iteration(self, pipeline, tmp_path):
        """After a low-score iteration the *refined_description* feeds into the next call."""
        pipeline._critic.critique = AsyncMock(
            side_effect=[
                {"score": 2, "issues": ["off"], "refined_description": "REFINED v2"},
                {"score": 9, "issues": [], "refined_description": "REFINED v2"},
            ]
        )
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            iterations=3,
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        # Second visualizer call must use the refined description
        second_call_kwargs = pipeline._visualizer.generate.call_args_list[1].kwargs
        assert second_call_kwargs["styled_description"] == "REFINED v2"

    # ------------------------------------------------------------------
    # Run state
    # ------------------------------------------------------------------

    async def test_run_state_saved_before_loop(self, pipeline, tmp_path):
        """run_input.json is created in {stem}_run/ on a fresh run."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        run_json = tmp_path / "output_run" / "run_input.json"
        assert run_json.exists(), "run_input.json should exist after fresh run"

    async def test_run_state_written_before_loop_with_zero_count(self, pipeline, tmp_path):
        """run_input.json is created before the first visualizer call, with iteration_count=0."""
        from paper_banana.core.resume import save_run_state as real_save
        iteration_counts_at_save: list[int] = []

        def capturing_save(state, path):
            iteration_counts_at_save.append(state.iteration_count)
            real_save(state, path)

        with patch("paper_banana.pipeline.save_run_state", side_effect=capturing_save):
            await pipeline.generate(
                caption="Test",
                source_context="some context",
                iterations=1,
                output_path=str(tmp_path / "output.png"),
                save_artifacts=False,
                export_schema=False,
            )

        assert iteration_counts_at_save[0] == 0, "Pre-loop save must write iteration_count=0"
        assert iteration_counts_at_save[1] == 1

    async def test_run_state_updated_after_iteration(self, pipeline, tmp_path):
        """After one iteration, run_input.json holds iteration_count=1 and last_image_path."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            iterations=1,
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        state = load_run_state(tmp_path / "output_run")
        assert state.iteration_count == 1
        assert state.last_image_path != ""

    # ------------------------------------------------------------------
    # Artifacts
    # ------------------------------------------------------------------

    async def test_save_artifacts_creates_directory(self, pipeline, tmp_path):
        """save_artifacts=True creates the {stem}_artifacts/ directory."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=True,
            export_schema=False,
        )
        assert (tmp_path / "output_artifacts").is_dir()

    async def test_save_artifacts_copies_png(self, pipeline, tmp_path):
        """iter_1.png is copied into the artifacts directory."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            iterations=1,
            output_path=str(tmp_path / "output.png"),
            save_artifacts=True,
            export_schema=False,
        )
        assert (tmp_path / "output_artifacts" / "iter_1.png").exists()

    async def test_save_artifacts_writes_critique_json(self, pipeline, tmp_path):
        """iter_1_critique.json is written into the artifacts directory."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            iterations=1,
            output_path=str(tmp_path / "output.png"),
            save_artifacts=True,
            export_schema=False,
        )
        critique_path = tmp_path / "output_artifacts" / "iter_1_critique.json"
        assert critique_path.exists()
        data = json.loads(critique_path.read_text())
        assert "score" in data

    async def test_save_artifacts_schema_merged_when_export_schema_true(
        self, pipeline, tmp_path
    ):
        """With export_schema=True, diagram_schema is merged into the critique JSON."""
        pipeline._schema_extractor.extract = AsyncMock(
            return_value={"elements": [{"id": "A"}], "connectors": []}
        )
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            iterations=1,
            output_path=str(tmp_path / "output.png"),
            save_artifacts=True,
            export_schema=True,
        )
        critique_path = tmp_path / "output_artifacts" / "iter_1_critique.json"
        data = json.loads(critique_path.read_text())
        assert "diagram_schema" in data
        assert data["diagram_schema"]["elements"] == [{"id": "A"}]

    async def test_no_artifacts_without_flag(self, pipeline, tmp_path):
        """save_artifacts=False (default) → artifacts directory is NOT created."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=False,
        )
        assert not (tmp_path / "output_artifacts").exists()

    async def test_schema_extractor_not_called_when_no_artifacts(
        self, pipeline, tmp_path
    ):
        """schema_extractor.extract is NOT called when save_artifacts=False."""
        await pipeline.generate(
            caption="Test",
            source_context="some context",
            output_path=str(tmp_path / "output.png"),
            save_artifacts=False,
            export_schema=True,
        )
        pipeline._schema_extractor.extract.assert_not_called()
