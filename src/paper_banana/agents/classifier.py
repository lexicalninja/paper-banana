"""Classifier agent — determines diagram type from proposal text."""

from __future__ import annotations

import logging

from google import genai
from google.genai import types

from paper_banana import config

logger = logging.getLogger(__name__)


def _load_prompt() -> str:
    return (config.PROMPTS_DIR / "classifier.md").read_text(encoding="utf-8")


class ClassifierAgent:
    """Classifies proposal text as 'process' or 'conops'."""

    def __init__(self) -> None:
        self._client = genai.Client(api_key=config.GOOGLE_API_KEY)
        self._system_prompt = _load_prompt()

    async def classify(self, source_context: str, caption: str) -> str:
        """Return 'process' or 'conops'."""
        user_message = (
            f"Source text:\n{source_context}\n\n"
            f"Caption: {caption}"
        )
        logger.info("Classifier: classifying proposal text (model=%s)", config.MODEL_CLASSIFIER)
        response = await self._client.aio.models.generate_content(
            model=config.MODEL_CLASSIFIER,
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=self._system_prompt,
                temperature=0.0,
                # Thinking tokens draw from max_output_tokens, so a one-word answer
                # still needs headroom or the response comes back empty.
                thinking_config=types.ThinkingConfig(thinking_level="minimal"),
                max_output_tokens=64,
            ),
        )
        result = response.text.strip().lower()
        if result not in ("process", "conops"):
            logger.warning(
                "Classifier returned unexpected value %r; defaulting to 'process'", result
            )
            result = "process"
        logger.info("Classifier: result=%s", result)
        return result
