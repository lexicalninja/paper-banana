"""Tests for Item 9 — User-Specified Aspect Ratio."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch


# ---------------------------------------------------------------------------
# PlannerAgent — aspect_ratio_hint injection
# ---------------------------------------------------------------------------


class TestPlannerAspectRatioHint:
    """PlannerAgent injects the caller hint into the user message when provided."""

    def _make_agent(self):
        with patch("paper_banana.agents.planner.genai.Client"):
            from paper_banana.agents.planner import PlannerAgent

            return PlannerAgent()

    async def _captured_user_message(self, agent, aspect_ratio_hint: str) -> str:
        """Run plan() and return the text of the user message sent to Gemini."""
        captured = {}

        async def fake_generate(model, contents, config):
            # contents is a types.Content; parts[0] is the text Part
            captured["text"] = contents.parts[0].text
            mock_response = __import__("unittest.mock", fromlist=["MagicMock"]).MagicMock()
            mock_response.text = "A visual description\nAspect-Ratio: 16:9"
            return mock_response

        agent._client.aio.models.generate_content = fake_generate
        await agent.plan(
            source_context="some context",
            caption="test caption",
            image_type="process",
            examples=[],
            aspect_ratio_hint=aspect_ratio_hint,
        )
        return captured["text"]

    @pytest.mark.asyncio
    async def test_planner_injects_hint_into_prompt(self):
        """When aspect_ratio_hint is non-empty, the user message contains the hint line."""
        agent = self._make_agent()
        text = await self._captured_user_message(agent, "4:3")
        assert "Preferred aspect ratio: 4:3" in text

    @pytest.mark.asyncio
    async def test_planner_no_hint_when_empty(self):
        """When aspect_ratio_hint is '', no 'Preferred aspect ratio:' line appears."""
        agent = self._make_agent()
        text = await self._captured_user_message(agent, "")
        assert "Preferred aspect ratio:" not in text


# ---------------------------------------------------------------------------
# Pipeline — aspect_ratio override logic
# ---------------------------------------------------------------------------


class TestPipelineAspectRatioOverride:
    """Pipeline hard-overrides the planner's ratio when caller specifies one."""

    @pytest.fixture
    def pipeline(self):
        with patch("paper_banana.agents.stylist.genai.Client"), \
             patch("paper_banana.agents.extractor.genai.Client"), \
             patch("paper_banana.agents.optimizer.genai.Client"), \
             patch("paper_banana.agents.classifier.genai.Client"), \
             patch("paper_banana.agents.retriever.genai.Client"), \
             patch("paper_banana.agents.planner.genai.Client"), \
             patch("paper_banana.agents.visualizer.genai.Client"), \
             patch("paper_banana.agents.critic.genai.Client"), \
             patch("paper_banana.agents.schema_extractor.genai.Client"):
            from paper_banana.pipeline import ProposalImagePipeline

            return ProposalImagePipeline()

    @staticmethod
    def _wire_mocks(pipeline, out_file: str, planner_ratio: str = "16:9") -> None:
        pipeline._optimizer.optimize = AsyncMock(
            return_value={"optimized_context": "ctx", "optimized_caption": "cap"}
        )
        pipeline._classifier.classify = AsyncMock(return_value="process")
        pipeline._retriever.retrieve = AsyncMock(return_value=[])
        pipeline._planner.plan = AsyncMock(return_value=("visual description", planner_ratio))
        pipeline._stylist.stylize = AsyncMock(return_value="styled description")
        pipeline._visualizer.generate = AsyncMock(return_value=out_file)
        pipeline._critic.critique = AsyncMock(
            return_value={"score": 9, "issues": [], "refined_description": "refined"}
        )

    @pytest.mark.asyncio
    async def test_pipeline_overrides_planner_ratio_when_caller_specifies(
        self, pipeline, tmp_path
    ):
        """When aspect_ratio='4:3' is passed, visualizer is called with '4:3'
        regardless of what the planner returns."""
        out = tmp_path / "out.png"
        out.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
        # Planner returns a different ratio ("16:9") — caller should win
        self._wire_mocks(pipeline, str(out), planner_ratio="16:9")

        await pipeline.generate(
            caption="test caption",
            source_context="test context",
            aspect_ratio="4:3",
            save_artifacts=False,
            export_schema=False,
        )

        _, kwargs = pipeline._visualizer.generate.call_args
        assert kwargs["aspect_ratio"] == "4:3"

    @pytest.mark.asyncio
    async def test_pipeline_uses_planner_ratio_when_caller_omits(self, pipeline, tmp_path):
        """When aspect_ratio='' (default), the planner's returned ratio is used."""
        out = tmp_path / "out.png"
        out.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
        self._wire_mocks(pipeline, str(out), planner_ratio="3:4")

        await pipeline.generate(
            caption="test caption",
            source_context="test context",
            aspect_ratio="",
            save_artifacts=False,
            export_schema=False,
        )

        _, kwargs = pipeline._visualizer.generate.call_args
        assert kwargs["aspect_ratio"] == "3:4"


# ---------------------------------------------------------------------------
# Server — aspect_ratio validation
# ---------------------------------------------------------------------------


class TestServerAspectRatioValidation:
    """Server validates the aspect_ratio parameter before calling the pipeline."""

    @pytest.fixture
    def mock_pipeline(self):
        """Return a mock pipeline that records calls to generate()."""
        with patch("paper_banana.agents.stylist.genai.Client"), \
             patch("paper_banana.agents.extractor.genai.Client"), \
             patch("paper_banana.agents.optimizer.genai.Client"), \
             patch("paper_banana.agents.classifier.genai.Client"), \
             patch("paper_banana.agents.retriever.genai.Client"), \
             patch("paper_banana.agents.planner.genai.Client"), \
             patch("paper_banana.agents.visualizer.genai.Client"), \
             patch("paper_banana.agents.critic.genai.Client"), \
             patch("paper_banana.agents.schema_extractor.genai.Client"):
            from paper_banana.pipeline import ProposalImagePipeline

            p = ProposalImagePipeline()
            p.generate = AsyncMock(return_value="/tmp/out.png")
            return p

    @pytest.mark.asyncio
    async def test_server_rejects_invalid_ratio(self, mock_pipeline):
        """generate_proposal_image returns an error string for an unknown ratio."""
        import importlib
        import sys

        # Reload server module with a patched pipeline singleton
        with patch("paper_banana.server._get_pipeline", return_value=mock_pipeline), \
             patch("paper_banana.server.config.GOOGLE_API_KEY", "fake-key"):
            # Import fresh to pick up patches
            if "paper_banana.server" in sys.modules:
                server_mod = sys.modules["paper_banana.server"]
            else:
                server_mod = importlib.import_module("paper_banana.server")

            # Call the underlying function directly (bypass FastMCP decorator)
            result = await server_mod.generate_proposal_image(
                caption="test",
                source_context="ctx",
                aspect_ratio="5:3",
            )

        assert "Invalid aspect_ratio" in result
        assert "5:3" in result
        mock_pipeline.generate.assert_not_called()

    @pytest.mark.asyncio
    async def test_server_accepts_valid_ratios(self, mock_pipeline):
        """All allowed ratio values pass validation without returning an error."""
        import sys

        with patch("paper_banana.server._get_pipeline", return_value=mock_pipeline), \
             patch("paper_banana.server.config.GOOGLE_API_KEY", "fake-key"):
            server_mod = sys.modules.get("paper_banana.server")
            if server_mod is None:
                import importlib
                server_mod = importlib.import_module("paper_banana.server")

            for ratio in ("16:9", "4:3", "1:1", "3:4", ""):
                mock_pipeline.generate.reset_mock()
                result = await server_mod.generate_proposal_image(
                    caption="test",
                    source_context="ctx",
                    aspect_ratio=ratio,
                )
                # Should NOT return an error string — pipeline.generate was called
                assert "Invalid aspect_ratio" not in str(result)
                mock_pipeline.generate.assert_called_once()
