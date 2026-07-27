"""Tests for branding configuration — Tasks 3-5."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ---------------------------------------------------------------------------
# StylistAgent — brand injection
# ---------------------------------------------------------------------------

class TestStylistBrandInjection:
    """StylistAgent injects the correct brand palette into the system prompt."""

    def _make_agent(self):
        with patch("paper_banana.agents.stylist.genai.Client"):
            from paper_banana.agents.stylist import StylistAgent
            return StylistAgent()

    async def _captured_system_instruction(self, agent, brand):
        """Run stylize() and return the system_instruction that was passed to Gemini."""
        captured = {}

        async def fake_generate(model, contents, config):
            captured["system_instruction"] = config.system_instruction
            mock_response = MagicMock()
            mock_response.text = "styled description"
            return mock_response

        agent._client.aio.models.generate_content = fake_generate
        await agent.stylize("a visual description", "process", brand=brand)
        return captured["system_instruction"]

    async def test_default_brand_contains_navy(self):
        agent = self._make_agent()
        instruction = await self._captured_system_instruction(agent, "default")
        assert "#1B3A6B" in instruction

    async def test_mlst_brand_contains_brand_purple(self):
        agent = self._make_agent()
        instruction = await self._captured_system_instruction(agent, "mlst")
        assert "#73628A" in instruction

    async def test_mlst_brand_contains_blue(self):
        agent = self._make_agent()
        instruction = await self._captured_system_instruction(agent, "mlst")
        assert "#3FA7D6" in instruction

    async def test_mlst_brand_does_not_contain_navy(self):
        agent = self._make_agent()
        instruction = await self._captured_system_instruction(agent, "mlst")
        assert "#1B3A6B" not in instruction

    async def test_default_brand_does_not_contain_brand_purple(self):
        agent = self._make_agent()
        instruction = await self._captured_system_instruction(agent, "default")
        assert "#73628A" not in instruction

    async def test_brand_section_headers_present(self):
        agent = self._make_agent()
        for brand in ("default", "mlst"):
            instruction = await self._captured_system_instruction(agent, brand)
            assert "### Colors" in instruction
            assert "### Connectors" in instruction
            assert "### Typography" in instruction
            assert "### Background" in instruction


# ---------------------------------------------------------------------------
# Pipeline — brand validation
# ---------------------------------------------------------------------------

class TestPipelineBrandValidation:
    """pipeline.generate() validates brand before any agent calls."""

    @pytest.fixture
    def pipeline(self):
        with patch("paper_banana.agents.stylist.genai.Client"), \
             patch("paper_banana.agents.extractor.genai.Client"), \
             patch("paper_banana.agents.optimizer.genai.Client"), \
             patch("paper_banana.agents.classifier.genai.Client"), \
             patch("paper_banana.agents.retriever.genai.Client"), \
             patch("paper_banana.agents.planner.genai.Client"), \
             patch("paper_banana.agents.visualizer.genai.Client"), \
             patch("paper_banana.agents.critic.genai.Client"):
            from paper_banana.pipeline import ProposalImagePipeline
            return ProposalImagePipeline()

    async def test_unknown_brand_raises_value_error(self, pipeline):
        with pytest.raises(ValueError, match="Unknown brand"):
            await pipeline.generate(
                caption="test caption",
                source_context="test context",
                brand="nonexistent",
            )

    async def test_error_message_lists_valid_brands(self, pipeline):
        with pytest.raises(ValueError, match="mlst") as exc_info:
            await pipeline.generate(
                caption="test caption",
                source_context="test context",
                brand="nonexistent",
            )
        assert "default" in str(exc_info.value)
        assert "mlst" in str(exc_info.value)

    async def test_valid_brand_passes_validation(self, pipeline):
        """Valid brands should not raise at validation — patch agents to avoid real calls."""
        pipeline._optimizer.optimize = AsyncMock(
            return_value={"optimized_context": "ctx", "optimized_caption": "cap"}
        )
        pipeline._classifier.classify = AsyncMock(return_value="process")
        pipeline._retriever.retrieve = AsyncMock(return_value=[])
        pipeline._planner.plan = AsyncMock(return_value=("description", "16:9"))
        pipeline._stylist.stylize = AsyncMock(return_value="styled")
        pipeline._visualizer.generate = AsyncMock(return_value="/tmp/out.png")
        pipeline._critic.critique = AsyncMock(
            return_value={"score": 9, "issues": [], "refined_description": "styled"}
        )

        # Should not raise
        result = await pipeline.generate(
            caption="test caption",
            source_context="test context",
            brand="mlst",
        )
        assert result == "/tmp/out.png"

    async def test_default_brand_omitted_passes(self, pipeline):
        """Omitting brand uses the pipeline default and does not raise."""
        pipeline._optimizer.optimize = AsyncMock(
            return_value={"optimized_context": "ctx", "optimized_caption": "cap"}
        )
        pipeline._classifier.classify = AsyncMock(return_value="process")
        pipeline._retriever.retrieve = AsyncMock(return_value=[])
        pipeline._planner.plan = AsyncMock(return_value=("description", "16:9"))
        pipeline._stylist.stylize = AsyncMock(return_value="styled")
        pipeline._visualizer.generate = AsyncMock(return_value="/tmp/out.png")
        pipeline._critic.critique = AsyncMock(
            return_value={"score": 9, "issues": [], "refined_description": "styled"}
        )

        result = await pipeline.generate(
            caption="test caption",
            source_context="test context",
            # brand not passed — defaults to "mlst"
        )
        assert result == "/tmp/out.png"
        # Confirm stylist was called with default brand
        pipeline._stylist.stylize.assert_called_once()
        _, kwargs = pipeline._stylist.stylize.call_args
        assert kwargs.get("brand", "mlst") == "mlst"
