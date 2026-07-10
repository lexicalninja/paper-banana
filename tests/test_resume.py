"""Tests for the run-resume feature (core/resume.py + pipeline resume logic)."""

from __future__ import annotations

import json

import pytest
from unittest.mock import AsyncMock, patch

from paper_banana.core.resume import RunState, load_run_state, save_run_state
from conftest import TINY_PNG_BYTES


# ---------------------------------------------------------------------------
# Part 1 — RunState unit tests (no mocking, no API calls)
# ---------------------------------------------------------------------------


class TestRunState:
    """RunState dataclass: creation, persistence, and backward-compat loading."""

    def test_run_state_fields(self):
        """All fields initialize correctly."""
        state = RunState(
            run_id="abc",
            source_context="ctx",
            caption="cap",
            image_type="process",
            last_description="desc",
            last_image_path="/tmp/out.png",
            iteration_count=2,
            aspect_ratio="4:3",
        )
        assert state.run_id == "abc"
        assert state.source_context == "ctx"
        assert state.caption == "cap"
        assert state.image_type == "process"
        assert state.last_description == "desc"
        assert state.last_image_path == "/tmp/out.png"
        assert state.iteration_count == 2
        assert state.aspect_ratio == "4:3"

    def test_save_creates_run_input_json(self, tmp_path):
        """run_input.json exists after save_run_state."""
        state = RunState(
            run_id="abc",
            source_context="ctx",
            caption="cap",
            image_type="process",
            last_description="desc",
            last_image_path="",
            iteration_count=0,
        )
        save_run_state(state, tmp_path)
        assert (tmp_path / "run_input.json").exists()

    def test_save_round_trip(self, tmp_path):
        """load_run_state returns an identical RunState after save_run_state."""
        state = RunState(
            run_id="xyz",
            source_context="hello",
            caption="world",
            image_type="conops",
            last_description="some desc",
            last_image_path="/tmp/img.png",
            iteration_count=3,
            aspect_ratio="1:1",
        )
        save_run_state(state, tmp_path)
        loaded = load_run_state(tmp_path)
        assert loaded == state

    def test_load_missing_raises(self, tmp_path):
        """FileNotFoundError when run_input.json is absent."""
        with pytest.raises(FileNotFoundError):
            load_run_state(tmp_path)

    def test_aspect_ratio_default(self, tmp_path):
        """Old state files without aspect_ratio load with default '16:9'."""
        # Write a JSON file that omits the aspect_ratio key (simulates old state)
        data = {
            "run_id": "old",
            "source_context": "ctx",
            "caption": "cap",
            "image_type": "process",
            "last_description": "desc",
            "last_image_path": "",
            "iteration_count": 1,
            # aspect_ratio intentionally absent
        }
        (tmp_path / "run_input.json").write_text(json.dumps(data), encoding="utf-8")
        state = load_run_state(tmp_path)
        assert state.aspect_ratio == "16:9"


# ---------------------------------------------------------------------------
# Helpers shared by Part 2 tests
# ---------------------------------------------------------------------------


def _make_run_state(tmp_path, last_image_path: str = "") -> RunState:
    """Save a RunState to tmp_path and return it."""
    state = RunState(
        run_id="test-run-id",
        source_context="source context",
        caption="stored caption",
        image_type="process",
        last_description="stored description",
        last_image_path=last_image_path,
        iteration_count=1,
        aspect_ratio="16:9",
    )
    save_run_state(state, tmp_path)
    return state


def _tiny_png(path) -> str:
    """Write a minimal-but-valid PNG header to *path* and return str(path)."""
    path = path if hasattr(path, "write_bytes") else path
    path.write_bytes(TINY_PNG_BYTES)
    return str(path)


# ---------------------------------------------------------------------------
# Part 2 — Pipeline resume integration tests
# ---------------------------------------------------------------------------


class TestPipelineResume:
    """Pipeline resume: agent skipping, caption logic, user_feedback, pre-pass."""

    @pytest.fixture
    def pipeline(self):
        with patch("paper_banana.agents.stylist.genai.Client"), \
             patch("paper_banana.agents.extractor.genai.Client"), \
             patch("paper_banana.agents.optimizer.genai.Client"), \
             patch("paper_banana.agents.classifier.genai.Client"), \
             patch("paper_banana.agents.planner.genai.Client"), \
             patch("paper_banana.agents.visualizer.genai.Client"), \
             patch("paper_banana.agents.critic.genai.Client"), \
             patch("paper_banana.agents.schema_extractor.genai.Client"):
            from paper_banana.pipeline import ProposalImagePipeline
            return ProposalImagePipeline()

    # ------------------------------------------------------------------
    # Utility: wire up the standard "happy path" mock responses
    # ------------------------------------------------------------------

    @staticmethod
    def _wire_mocks(pipeline, out_file: str) -> None:
        pipeline._optimizer.optimize = AsyncMock(
            return_value={"optimized_context": "ctx", "optimized_caption": "cap"}
        )
        pipeline._classifier.classify = AsyncMock(return_value="process")
        pipeline._retriever.retrieve = AsyncMock(return_value=[])
        pipeline._planner.plan = AsyncMock(return_value=("visual description", "16:9"))
        pipeline._stylist.stylize = AsyncMock(return_value="styled description")
        pipeline._visualizer.generate = AsyncMock(return_value=out_file)
        pipeline._critic.critique = AsyncMock(
            return_value={"score": 9, "issues": [], "refined_description": "refined"}
        )

    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_resume_skips_upstream_agents(self, pipeline, tmp_path):
        """Optimizer, classifier, planner, stylist are NOT called when resuming."""
        _make_run_state(tmp_path)
        out = tmp_path / "out.png"
        self._wire_mocks(pipeline, _tiny_png(out))

        await pipeline.generate(
            caption="test caption",
            source_context="",
            resume_from=str(tmp_path),
            save_artifacts=False,
            export_schema=False,
        )

        # Upstream agents must have been skipped
        pipeline._optimizer.optimize.assert_not_called()
        pipeline._classifier.classify.assert_not_called()
        pipeline._planner.plan.assert_not_called()
        pipeline._stylist.stylize.assert_not_called()

        # Downstream agents must have been called
        pipeline._visualizer.generate.assert_called_once()
        pipeline._critic.critique.assert_called_once()

    @pytest.mark.asyncio
    async def test_resume_uses_stored_caption_when_none_supplied(self, pipeline, tmp_path):
        """When caption='' the pipeline uses the caption saved in run state."""
        state = _make_run_state(tmp_path)
        out = tmp_path / "out.png"
        pipeline._visualizer.generate = AsyncMock(return_value=_tiny_png(out))
        pipeline._critic.critique = AsyncMock(
            return_value={"score": 9, "issues": [], "refined_description": "refined"}
        )

        await pipeline.generate(
            caption="",  # empty → should fall back to stored caption
            source_context="",
            resume_from=str(tmp_path),
            save_artifacts=False,
            export_schema=False,
        )

        _, kwargs = pipeline._critic.critique.call_args
        assert kwargs["caption"] == state.caption

    @pytest.mark.asyncio
    async def test_resume_caller_caption_overrides_stored(self, pipeline, tmp_path):
        """When a non-empty caption is supplied it overrides the one in state."""
        _make_run_state(tmp_path)
        out = tmp_path / "out.png"
        pipeline._visualizer.generate = AsyncMock(return_value=_tiny_png(out))
        pipeline._critic.critique = AsyncMock(
            return_value={"score": 9, "issues": [], "refined_description": "refined"}
        )

        await pipeline.generate(
            caption="override caption",
            source_context="",
            resume_from=str(tmp_path),
            save_artifacts=False,
            export_schema=False,
        )

        _, kwargs = pipeline._critic.critique.call_args
        assert kwargs["caption"] == "override caption"

    @pytest.mark.asyncio
    async def test_user_feedback_injected_into_critic(self, pipeline, tmp_path):
        """user_feedback text is present in critic._system_prompt during the call."""
        _make_run_state(tmp_path)
        out = tmp_path / "out.png"
        _tiny_png(out)
        pipeline._visualizer.generate = AsyncMock(return_value=str(out))

        captured_prompts: list[str] = []

        async def capturing_critique(*args, **kwargs):
            captured_prompts.append(pipeline._critic._system_prompt)
            return {"score": 9, "issues": [], "refined_description": "refined"}

        pipeline._critic.critique = AsyncMock(side_effect=capturing_critique)

        await pipeline.generate(
            caption="test",
            source_context="",
            resume_from=str(tmp_path),
            user_feedback="make it bluer",
            save_artifacts=False,
            export_schema=False,
        )

        assert len(captured_prompts) > 0
        assert "make it bluer" in captured_prompts[0]

    @pytest.mark.asyncio
    async def test_critic_prompt_restored_after_call(self, pipeline, tmp_path):
        """After generate() completes, critic._system_prompt equals the original."""
        _make_run_state(tmp_path)
        out = tmp_path / "out.png"
        _tiny_png(out)
        pipeline._visualizer.generate = AsyncMock(return_value=str(out))
        pipeline._critic.critique = AsyncMock(
            return_value={"score": 9, "issues": [], "refined_description": "refined"}
        )

        original_prompt = pipeline._critic._system_prompt

        await pipeline.generate(
            caption="test",
            source_context="",
            resume_from=str(tmp_path),
            user_feedback="make it bluer",
            save_artifacts=False,
            export_schema=False,
        )

        assert pipeline._critic._system_prompt == original_prompt

    @pytest.mark.asyncio
    async def test_critique_first_prepass_runs_when_image_exists(self, pipeline, tmp_path):
        """When resuming with a real prior image, critic is called BEFORE visualizer."""
        # Create a real file that will be referenced as last_image_path
        prior_image = tmp_path / "prior.png"
        _tiny_png(prior_image)

        _make_run_state(tmp_path, last_image_path=str(prior_image))

        out = tmp_path / "out.png"
        _tiny_png(out)

        call_order: list[str] = []

        async def critic_side_effect(*args, **kwargs):
            call_order.append("critic")
            return {"score": 9, "issues": [], "refined_description": "refined"}

        async def visualizer_side_effect(*args, **kwargs):
            call_order.append("visualizer")
            return str(out)

        pipeline._critic.critique = AsyncMock(side_effect=critic_side_effect)
        pipeline._visualizer.generate = AsyncMock(side_effect=visualizer_side_effect)

        await pipeline.generate(
            caption="test",
            source_context="",
            resume_from=str(tmp_path),
            user_feedback="change it",
            save_artifacts=False,
            export_schema=False,
        )

        # Pre-pass: critic is called first, before the visualizer
        assert len(call_order) >= 2
        assert call_order[0] == "critic"
        assert "visualizer" in call_order
        # 1 pre-pass + 1 main-loop = 2 critic calls total
        assert call_order.count("critic") == 2

    @pytest.mark.asyncio
    async def test_no_prepass_when_image_missing(self, pipeline, tmp_path):
        """When last_image_path does not exist on disk, the pre-pass is skipped."""
        _make_run_state(tmp_path, last_image_path="/nonexistent/path/image.png")

        out = tmp_path / "out.png"
        _tiny_png(out)
        pipeline._visualizer.generate = AsyncMock(return_value=str(out))
        pipeline._critic.critique = AsyncMock(
            return_value={"score": 9, "issues": [], "refined_description": "refined"}
        )

        await pipeline.generate(
            caption="test",
            source_context="",
            resume_from=str(tmp_path),
            user_feedback="change it",  # feedback set, but image is missing
            save_artifacts=False,
            export_schema=False,
        )

        # Critic called only once (in the main loop — no pre-pass)
        assert pipeline._critic.critique.call_count == 1
