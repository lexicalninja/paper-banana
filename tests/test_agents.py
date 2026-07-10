"""Unit tests for all 8 paper-banana agents.

Each agent class is tested in isolation with mocked genai clients so that
no real Gemini API calls are made.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# TestClassifierAgent
# ---------------------------------------------------------------------------


class TestClassifierAgent:
    """Tests for ClassifierAgent.classify()."""

    @pytest.fixture(autouse=True)
    def mock_genai_client(self):
        with patch("paper_banana.agents.classifier.genai") as mock_genai:
            mock_client = MagicMock()
            mock_genai.Client.return_value = mock_client
            self._mock_client = mock_client
            yield mock_client

    async def test_classify_returns_process(self):
        """classify() returns 'process' when the model responds with 'process'."""
        mock_response = MagicMock()
        mock_response.text = "process"
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.classifier import ClassifierAgent
        agent = ClassifierAgent()
        result = await agent.classify("proposal text", "a caption")
        assert result == "process"

    async def test_classify_returns_conops(self):
        """classify() returns 'conops' when the model responds with 'conops'."""
        mock_response = MagicMock()
        mock_response.text = "conops"
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.classifier import ClassifierAgent
        agent = ClassifierAgent()
        result = await agent.classify("proposal text", "a caption")
        assert result == "conops"

    async def test_classify_defaults_to_process_on_unexpected_output(self):
        """classify() falls back to 'process' when model returns an unexpected value."""
        mock_response = MagicMock()
        mock_response.text = "flowchart"  # not a valid type
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.classifier import ClassifierAgent
        agent = ClassifierAgent()
        result = await agent.classify("proposal text", "a caption")
        assert result == "process"

    async def test_classify_strips_whitespace_and_lowercases(self):
        """classify() strips surrounding whitespace and lowercases before comparing."""
        mock_response = MagicMock()
        mock_response.text = "  CONOPS  "
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.classifier import ClassifierAgent
        agent = ClassifierAgent()
        result = await agent.classify("proposal text", "a caption")
        assert result == "conops"


# ---------------------------------------------------------------------------
# TestExtractorAgent
# ---------------------------------------------------------------------------


class TestExtractorAgent:
    """Tests for ExtractorAgent.extract()."""

    @pytest.fixture(autouse=True)
    def mock_genai_client(self):
        with patch("paper_banana.agents.extractor.genai") as mock_genai:
            mock_client = MagicMock()
            mock_genai.Client.return_value = mock_client
            self._mock_client = mock_client
            yield mock_client

    async def test_extract_returns_model_response(self, tmp_path):
        """extract() reads the file from disk and returns the model's response text."""
        doc = tmp_path / "source.txt"
        doc.write_text("Some proposal content here.", encoding="utf-8")

        mock_response = MagicMock()
        mock_response.text = "  extracted section text  "
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)

        with patch.object(Path, "home", return_value=tmp_path):
            from paper_banana.agents.extractor import ExtractorAgent
            agent = ExtractorAgent()
            result = await agent.extract(str(doc), "caption")

        # Response text is stripped
        assert result == "extracted section text"

    async def test_extract_raises_for_missing_file(self, tmp_path):
        """extract() raises FileNotFoundError when the source file does not exist."""
        missing = tmp_path / "nonexistent.txt"

        with patch.object(Path, "home", return_value=tmp_path):
            from paper_banana.agents.extractor import ExtractorAgent
            agent = ExtractorAgent()
            with pytest.raises(FileNotFoundError):
                await agent.extract(str(missing), "caption")

    async def test_extract_raises_for_path_outside_home(self, tmp_path):
        """extract() raises ValueError when source_file is outside the home directory."""
        doc = tmp_path / "doc.txt"
        doc.write_text("content")

        # Set home to a different directory so tmp_path is "outside"
        other_home = tmp_path / "home_subdir"
        other_home.mkdir()

        with patch.object(Path, "home", return_value=other_home):
            from paper_banana.agents.extractor import ExtractorAgent
            agent = ExtractorAgent()
            with pytest.raises(ValueError, match="outside the allowed root"):
                await agent.extract(str(doc), "caption")

    async def test_extract_passes_section_hint_in_message(self, tmp_path):
        """extract() includes the section hint in the user message to the model."""
        doc = tmp_path / "source.txt"
        doc.write_text("Document content.")

        mock_response = MagicMock()
        mock_response.text = "result"
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)

        with patch.object(Path, "home", return_value=tmp_path):
            from paper_banana.agents.extractor import ExtractorAgent
            agent = ExtractorAgent()
            await agent.extract(str(doc), "caption", section="1.1 Development")

        call_kwargs = self._mock_client.aio.models.generate_content.call_args
        contents_arg = call_kwargs.kwargs.get("contents", call_kwargs.args[0] if call_kwargs.args else "")
        assert "1.1 Development" in str(contents_arg)


# ---------------------------------------------------------------------------
# TestInputOptimizerAgent
# ---------------------------------------------------------------------------


class TestInputOptimizerAgent:
    """Tests for InputOptimizerAgent.optimize()."""

    @pytest.fixture(autouse=True)
    def mock_genai_client(self):
        with patch("paper_banana.agents.optimizer.genai") as mock_genai:
            mock_client = MagicMock()
            mock_genai.Client.return_value = mock_client
            self._mock_client = mock_client
            yield mock_client

    async def test_optimize_returns_dict_with_required_keys(self):
        """optimize() returns a dict with 'optimized_context' and 'optimized_caption'."""
        ctx_response = MagicMock()
        ctx_response.text = "structured context"
        cap_response = MagicMock()
        cap_response.text = "sharpened caption"
        self._mock_client.aio.models.generate_content = AsyncMock(
            side_effect=[ctx_response, cap_response]
        )
        from paper_banana.agents.optimizer import InputOptimizerAgent
        agent = InputOptimizerAgent()
        result = await agent.optimize("raw context", "vague caption", "process")

        assert "optimized_context" in result
        assert "optimized_caption" in result
        assert result["optimized_context"] == "structured context"
        assert result["optimized_caption"] == "sharpened caption"

    async def test_optimize_fires_two_concurrent_api_calls(self):
        """optimize() issues exactly two generate_content calls (via asyncio.gather)."""
        ctx_response = MagicMock()
        ctx_response.text = "ctx"
        cap_response = MagicMock()
        cap_response.text = "cap"
        self._mock_client.aio.models.generate_content = AsyncMock(
            side_effect=[ctx_response, cap_response]
        )
        from paper_banana.agents.optimizer import InputOptimizerAgent
        agent = InputOptimizerAgent()
        await agent.optimize("context", "caption", "conops")

        assert self._mock_client.aio.models.generate_content.call_count == 2

    async def test_optimize_strips_whitespace_from_responses(self):
        """optimize() strips surrounding whitespace from each model response."""
        ctx_response = MagicMock()
        ctx_response.text = "  context with spaces  "
        cap_response = MagicMock()
        cap_response.text = "\n caption with newlines \n"
        self._mock_client.aio.models.generate_content = AsyncMock(
            side_effect=[ctx_response, cap_response]
        )
        from paper_banana.agents.optimizer import InputOptimizerAgent
        agent = InputOptimizerAgent()
        result = await agent.optimize("context", "caption", "process")

        assert result["optimized_context"] == "context with spaces"
        assert result["optimized_caption"] == "caption with newlines"


# ---------------------------------------------------------------------------
# TestPlannerAgent
# ---------------------------------------------------------------------------


class TestPlannerAgent:
    """Tests for PlannerAgent.plan()."""

    @pytest.fixture(autouse=True)
    def mock_genai_client(self):
        with patch("paper_banana.agents.planner.genai") as mock_genai:
            mock_client = MagicMock()
            mock_genai.Client.return_value = mock_client
            self._mock_client = mock_client
            yield mock_client

    async def test_plan_returns_description_and_aspect_ratio(self):
        """plan() returns a (description, aspect_ratio) tuple."""
        mock_response = MagicMock()
        mock_response.text = "A detailed visual description.\nAspect-Ratio: 4:3"
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.planner import PlannerAgent
        agent = PlannerAgent()
        description, aspect_ratio = await agent.plan(
            "context", "caption", "process", []
        )

        assert isinstance(description, str)
        assert isinstance(aspect_ratio, str)
        assert aspect_ratio == "4:3"
        assert "A detailed visual description." in description

    async def test_plan_defaults_aspect_ratio_to_16_9(self):
        """plan() defaults aspect_ratio to '16:9' when no Aspect-Ratio tag present."""
        mock_response = MagicMock()
        mock_response.text = "Just a description, no ratio tag."
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.planner import PlannerAgent
        agent = PlannerAgent()
        _, aspect_ratio = await agent.plan("context", "caption", "conops", [])

        assert aspect_ratio == "16:9"

    async def test_plan_strips_aspect_ratio_line_from_description(self):
        """plan() removes the Aspect-Ratio line from the returned description."""
        mock_response = MagicMock()
        mock_response.text = "Visual description text.\nAspect-Ratio: 16:9\nMore text."
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.planner import PlannerAgent
        agent = PlannerAgent()
        description, _ = await agent.plan("context", "caption", "process", [])

        assert "Aspect-Ratio:" not in description

    async def test_plan_with_examples_builds_few_shot_block(self):
        """plan() passes example data to the model via the few-shot block."""
        mock_response = MagicMock()
        mock_response.text = "Description.\nAspect-Ratio: 1:1"
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)

        examples = [
            {"caption": "ex caption", "description": "ex description", "image_path": ""},
        ]

        from paper_banana.agents.planner import PlannerAgent
        agent = PlannerAgent()
        await agent.plan("context", "caption", "process", examples)

        # The call must have been made (examples were attached)
        self._mock_client.aio.models.generate_content.assert_called_once()


# ---------------------------------------------------------------------------
# TestRetrieverAgent
# ---------------------------------------------------------------------------


class TestRetrieverAgent:
    """Tests for RetrieverAgent.retrieve()."""

    @pytest.fixture(autouse=True)
    def mock_genai_client(self):
        with patch("paper_banana.agents.retriever.genai") as mock_genai:
            mock_client = MagicMock()
            mock_genai.Client.return_value = mock_client
            self._mock_client = mock_client
            yield mock_client

    def _make_library(self, examples: list[dict]) -> MagicMock:
        lib = MagicMock()
        lib.get_by_type.return_value = examples
        lib.get_all.return_value = examples
        return lib

    async def test_retrieve_returns_list_of_dicts_with_score(self):
        """retrieve() returns dicts that include a 'score' key."""
        examples = [
            {"id": "e1", "description": "desc 1", "caption": "cap 1"},
        ]
        mock_response = MagicMock()
        mock_response.text = '{"score": 0.8}'
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.retriever import RetrieverAgent
        agent = RetrieverAgent()
        results = await agent.retrieve(
            "context", "caption", "process", self._make_library(examples), top_n=1
        )

        assert len(results) == 1
        assert "score" in results[0]
        assert results[0]["score"] == pytest.approx(0.8)

    async def test_retrieve_respects_top_n(self):
        """retrieve() returns at most top_n results."""
        examples = [
            {"id": f"e{i}", "description": f"desc {i}", "caption": f"cap {i}"}
            for i in range(5)
        ]
        mock_response = MagicMock()
        mock_response.text = '{"score": 0.5}'
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.retriever import RetrieverAgent
        agent = RetrieverAgent()
        results = await agent.retrieve(
            "context", "caption", "process", self._make_library(examples), top_n=2
        )

        assert len(results) == 2

    async def test_retrieve_handles_json_parse_error_gracefully(self):
        """retrieve() uses score=0.0 when model returns unparseable JSON."""
        examples = [{"id": "e1", "description": "desc", "caption": "cap"}]
        mock_response = MagicMock()
        mock_response.text = "not valid json at all"
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.retriever import RetrieverAgent
        agent = RetrieverAgent()
        results = await agent.retrieve(
            "context", "caption", "process", self._make_library(examples), top_n=3
        )

        assert results[0]["score"] == pytest.approx(0.0)

    async def test_retrieve_returns_empty_list_for_empty_library(self):
        """retrieve() returns an empty list when the library has no examples."""
        lib = MagicMock()
        lib.get_by_type.return_value = []
        lib.get_all.return_value = []

        from paper_banana.agents.retriever import RetrieverAgent
        agent = RetrieverAgent()
        results = await agent.retrieve("context", "caption", "process", lib)

        assert results == []

    async def test_retrieve_sorts_by_score_descending(self):
        """retrieve() returns results sorted by score in descending order."""
        examples = [
            {"id": "e1", "description": "d1", "caption": "c1"},
            {"id": "e2", "description": "d2", "caption": "c2"},
            {"id": "e3", "description": "d3", "caption": "c3"},
        ]
        scores = [0.3, 0.9, 0.6]

        call_count = 0

        async def fake_generate(*args, **kwargs):
            nonlocal call_count
            resp = MagicMock()
            resp.text = json.dumps({"score": scores[call_count]})
            call_count += 1
            return resp

        self._mock_client.aio.models.generate_content = fake_generate
        from paper_banana.agents.retriever import RetrieverAgent
        agent = RetrieverAgent()
        results = await agent.retrieve(
            "context", "caption", "process", self._make_library(examples), top_n=3
        )

        returned_scores = [r["score"] for r in results]
        assert returned_scores == sorted(returned_scores, reverse=True)


# ---------------------------------------------------------------------------
# TestCriticAgent
# ---------------------------------------------------------------------------


class TestCriticAgent:
    """Tests for CriticAgent.critique()."""

    _valid_result = {
        "score": 8,
        "dimension_scores": {},
        "issues": ["Minor layout issue"],
        "refined_description": "Improved description here.",
    }

    @pytest.fixture(autouse=True)
    def mock_genai_client(self):
        with patch("paper_banana.agents.critic.genai") as mock_genai:
            mock_client = MagicMock()
            mock_genai.Client.return_value = mock_client
            self._mock_client = mock_client
            yield mock_client

    async def test_critique_returns_dict_with_required_keys(self):
        """critique() returns a dict with score, issues, and refined_description."""
        mock_response = MagicMock()
        mock_response.text = json.dumps(self._valid_result)
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.critic import CriticAgent
        agent = CriticAgent()
        result = await agent.critique("context", "caption", "description")

        assert "score" in result
        assert "issues" in result
        assert "refined_description" in result
        assert result["score"] == 8

    async def test_critique_strips_markdown_json_fences(self):
        """critique() correctly parses JSON wrapped in markdown code fences."""
        fenced = "```json\n" + json.dumps(self._valid_result) + "\n```"
        mock_response = MagicMock()
        mock_response.text = fenced
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.critic import CriticAgent
        agent = CriticAgent()
        result = await agent.critique("context", "caption", "description")

        assert result["score"] == 8
        assert result["refined_description"] == "Improved description here."

    async def test_critique_partial_extraction_fallback(self):
        """critique() extracts score from truncated/malformed JSON via regex fallback."""
        # Truncated JSON — score is present but response is cut off
        truncated = '{"score": 7, "issues": ["truncated'
        mock_response = MagicMock()
        mock_response.text = truncated
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.critic import CriticAgent
        agent = CriticAgent()
        result = await agent.critique("context", "caption", "current description")

        # Score extracted via regex fallback
        assert result["score"] == 7
        # refined_description falls back to the current description
        assert result["refined_description"] == "current description"

    async def test_critique_fallback_uses_score_5_when_no_score_in_response(self):
        """critique() uses score=5 as default when JSON is unparseable with no score field."""
        mock_response = MagicMock()
        mock_response.text = "completely unparseable response"
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.critic import CriticAgent
        agent = CriticAgent()
        result = await agent.critique("context", "caption", "current description")

        assert result["score"] == 5

    async def test_critique_strips_opening_fence_without_closing_fence(self):
        """critique() handles a response with opening fence but no closing fence."""
        # Closing fence is missing (simulates truncated response)
        no_close = "```json\n" + json.dumps(self._valid_result)
        mock_response = MagicMock()
        mock_response.text = no_close
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.critic import CriticAgent
        agent = CriticAgent()
        result = await agent.critique("context", "caption", "description")

        assert result["score"] == 8

    async def test_critique_with_image_path(self, tmp_path):
        """critique() attaches image bytes when image_path is provided (multimodal path)."""
        png_path = tmp_path / "image.png"
        png_path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)

        valid_response = {
            "score": 7,
            "issues": ["missing legend"],
            "refined_description": "updated",
        }
        mock_response = MagicMock()
        mock_response.text = json.dumps(valid_response)
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.critic import CriticAgent
        agent = CriticAgent()
        result = await agent.critique(
            "context", "caption", "description", image_path=str(png_path)
        )

        assert "score" in result
        assert "issues" in result
        assert "refined_description" in result
        assert result["score"] == 7
        assert result["issues"] == ["missing legend"]
        assert result["refined_description"] == "updated"


# ---------------------------------------------------------------------------
# TestVisualizerAgent
# ---------------------------------------------------------------------------


class TestVisualizerAgent:
    """Tests for VisualizerAgent.generate()."""

    _PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16

    @pytest.fixture(autouse=True)
    def mock_genai_client(self):
        with patch("paper_banana.agents.visualizer.genai") as mock_genai:
            mock_client = MagicMock()
            mock_genai.Client.return_value = mock_client
            self._mock_client = mock_client
            yield mock_client

    def _make_mock_response(self, image_data: bytes) -> MagicMock:
        """Build a mock response mimicking Gemini image generation output."""
        mock_part = MagicMock()
        mock_part.inline_data = MagicMock()
        mock_part.inline_data.data = image_data

        mock_content = MagicMock()
        mock_content.parts = [mock_part]

        mock_candidate = MagicMock()
        mock_candidate.content = mock_content

        mock_response = MagicMock()
        mock_response.candidates = [mock_candidate]
        return mock_response

    async def test_generate_returns_absolute_path_string(self, tmp_path):
        """generate() returns an absolute path string to the saved PNG."""
        output = tmp_path / "output.png"
        mock_response = self._make_mock_response(self._PNG_BYTES)
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.visualizer import VisualizerAgent
        agent = VisualizerAgent()
        result = await agent.generate("styled description", str(output))

        assert isinstance(result, str)
        assert Path(result).is_absolute()

    async def test_generate_saves_png_bytes_to_disk(self, tmp_path):
        """generate() writes the image bytes returned by the model to disk."""
        output = tmp_path / "diagram.png"
        mock_response = self._make_mock_response(self._PNG_BYTES)
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.visualizer import VisualizerAgent
        agent = VisualizerAgent()
        await agent.generate("styled description", str(output))

        assert output.exists()
        assert output.read_bytes() == self._PNG_BYTES

    async def test_generate_creates_output_directory(self, tmp_path):
        """generate() creates the output directory when it does not already exist."""
        nested_output = tmp_path / "new_dir" / "sub" / "output.png"
        mock_response = self._make_mock_response(self._PNG_BYTES)
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.visualizer import VisualizerAgent
        agent = VisualizerAgent()
        await agent.generate("styled description", str(nested_output))

        assert nested_output.exists()

    async def test_generate_raises_when_no_candidates(self, tmp_path):
        """generate() raises RuntimeError when Gemini returns no candidates."""
        output = tmp_path / "out.png"
        mock_response = MagicMock()
        mock_response.candidates = []  # safety filter or quota hit
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.visualizer import VisualizerAgent
        agent = VisualizerAgent()
        with pytest.raises(RuntimeError, match="no candidates"):
            await agent.generate("styled description", str(output))

    async def test_generate_raises_when_no_image_data_in_parts(self, tmp_path):
        """generate() raises RuntimeError when no part contains image data."""
        output = tmp_path / "out.png"

        # Part has no inline_data (text-only response)
        mock_text_part = MagicMock()
        mock_text_part.inline_data = None

        mock_content = MagicMock()
        mock_content.parts = [mock_text_part]

        mock_candidate = MagicMock()
        mock_candidate.content = mock_content

        mock_response = MagicMock()
        mock_response.candidates = [mock_candidate]
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.visualizer import VisualizerAgent
        agent = VisualizerAgent()
        with pytest.raises(RuntimeError, match="no image data"):
            await agent.generate("styled description", str(output))


# ---------------------------------------------------------------------------
# TestSchemaExtractorAgent
# ---------------------------------------------------------------------------


class TestSchemaExtractorAgent:
    """Tests for SchemaExtractorAgent.extract()."""

    _VALID_SCHEMA = {
        "elements": [
            {"id": "e1", "type": "box", "label": "Step 1", "color": "blue"},
        ],
        "connectors": [
            {"from": "e1", "to": "e2", "style": "solid", "label": ""},
        ],
        "layout": "left-to-right",
        "aspect_ratio": "16:9",
    }

    @pytest.fixture(autouse=True)
    def mock_genai_client(self):
        with patch("paper_banana.agents.schema_extractor.genai") as mock_genai:
            mock_client = MagicMock()
            mock_genai.Client.return_value = mock_client
            self._mock_client = mock_client
            yield mock_client

    async def test_extract_returns_dict_with_required_keys(self):
        """extract() returns a dict with elements, connectors, layout, aspect_ratio."""
        mock_response = MagicMock()
        mock_response.text = json.dumps(self._VALID_SCHEMA)
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.schema_extractor import SchemaExtractorAgent
        agent = SchemaExtractorAgent()
        result = await agent.extract(b"\x89PNG\r\n\x1a\n", "16:9")

        assert "elements" in result
        assert "connectors" in result
        assert "layout" in result
        assert "aspect_ratio" in result

    async def test_extract_parses_elements_and_connectors(self):
        """extract() correctly parses elements and connectors from model JSON."""
        mock_response = MagicMock()
        mock_response.text = json.dumps(self._VALID_SCHEMA)
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.schema_extractor import SchemaExtractorAgent
        agent = SchemaExtractorAgent()
        result = await agent.extract(b"\x89PNG\r\n\x1a\n", "16:9")

        assert len(result["elements"]) == 1
        assert result["elements"][0]["id"] == "e1"
        assert len(result["connectors"]) == 1

    async def test_extract_returns_fallback_on_json_parse_error(self):
        """extract() returns a safe fallback dict when JSON parsing fails."""
        mock_response = MagicMock()
        mock_response.text = "not valid json"
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.schema_extractor import SchemaExtractorAgent
        agent = SchemaExtractorAgent()
        result = await agent.extract(b"\x89PNG\r\n\x1a\n", "4:3")

        assert result["elements"] == []
        assert result["connectors"] == []
        assert result["aspect_ratio"] == "4:3"

    async def test_extract_passes_aspect_ratio_to_model(self):
        """extract() includes the aspect_ratio in the message parts to the model."""
        mock_response = MagicMock()
        mock_response.text = json.dumps(self._VALID_SCHEMA)
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.schema_extractor import SchemaExtractorAgent
        agent = SchemaExtractorAgent()
        await agent.extract(b"\x89PNG\r\n\x1a\n", "4:3")

        call_kwargs = self._mock_client.aio.models.generate_content.call_args
        # contents arg should reference the aspect ratio
        contents_arg = call_kwargs.kwargs.get("contents", "")
        assert "4:3" in str(contents_arg)


# ---------------------------------------------------------------------------
# TestStylistAgent
# ---------------------------------------------------------------------------


class TestStylistAgent:
    """Tests for StylistAgent.stylize()."""

    @pytest.fixture(autouse=True)
    def mock_genai_client(self):
        with patch("paper_banana.agents.stylist.genai") as mock_genai:
            mock_client = MagicMock()
            mock_genai.Client.return_value = mock_client
            self._mock_client = mock_client
            yield mock_client

    async def test_stylize_returns_string(self):
        """stylize() returns the model response text as a string."""
        mock_response = MagicMock()
        mock_response.text = "A polished visual description with brand styling."
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.stylist import StylistAgent
        agent = StylistAgent()
        result = await agent.stylize(
            visual_description="A plain diagram description",
            image_type="process",
            brand="default",
        )

        assert isinstance(result, str)
        assert result == "A polished visual description with brand styling."

    async def test_stylize_strips_whitespace(self):
        """stylize() strips leading and trailing whitespace from the model response."""
        mock_response = MagicMock()
        mock_response.text = "   styled description with extra spaces   "
        self._mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
        from paper_banana.agents.stylist import StylistAgent
        agent = StylistAgent()
        result = await agent.stylize(
            visual_description="some description",
            image_type="conops",
            brand="default",
        )

        assert result == "styled description with extra spaces"
        assert not result.startswith(" ")
        assert not result.endswith(" ")
