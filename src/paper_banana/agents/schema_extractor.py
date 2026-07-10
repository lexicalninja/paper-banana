"""SchemaExtractorAgent — extracts structured diagram schema from a generated image."""

from __future__ import annotations

import logging
from typing import Any

from google import genai
from google.genai import types
from paper_banana import config

logger = logging.getLogger(__name__)


def _load_prompt() -> str:
    return (config.PROMPTS_DIR / "schema_extractor.md").read_text(encoding="utf-8")


# Plain dict schema for response_schema — avoids Pydantic aliasing issues with
# the "from" field name (reserved keyword in Python).
_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "elements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "type": {"type": "string"},
                    "label": {"type": "string"},
                    "color": {"type": "string"},
                },
                "required": ["id", "type", "label", "color"],
            },
        },
        "connectors": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "from": {"type": "string"},
                    "to": {"type": "string"},
                    "style": {"type": "string"},
                    "label": {"type": "string"},
                },
                "required": ["from", "to", "style"],
            },
        },
        "layout": {"type": "string"},
        "aspect_ratio": {"type": "string"},
    },
    "required": ["elements", "connectors", "layout", "aspect_ratio"],
}


class SchemaExtractorAgent:
    """Extracts a structured diagram schema (elements, connectors, layout) from a PNG.

    Uses Gemini structured JSON output (response_schema) for reliable extraction.
    Intended to run after each Critic call when export_schema=True.
    """

    def __init__(self) -> None:
        self._client = genai.Client(api_key=config.GOOGLE_API_KEY)
        self._system_prompt = _load_prompt()

    async def extract(self, image_bytes: bytes, aspect_ratio: str) -> dict[str, Any]:
        """Return a structured diagram schema dict for the given image.

        Args:
            image_bytes: Raw PNG bytes of the generated diagram.
            aspect_ratio: The aspect ratio used when generating the image (e.g. '16:9').

        Returns:
            Dict with keys: elements, connectors, layout, aspect_ratio.
        """
        text_part = types.Part(text=f"Aspect ratio used for this diagram: {aspect_ratio}")
        image_part = types.Part.from_bytes(data=image_bytes, mime_type="image/png")

        logger.info("SchemaExtractor: extracting diagram schema (model=%s)", config.MODEL_SCHEMA_EXTRACTOR)
        response = await self._client.aio.models.generate_content(
            model=config.MODEL_SCHEMA_EXTRACTOR,
            contents=types.Content(parts=[text_part, image_part], role="user"),
            config=types.GenerateContentConfig(
                system_instruction=self._system_prompt,
                temperature=0.1,
                response_mime_type="application/json",
                response_schema=_RESPONSE_SCHEMA,
            ),
        )

        import json  # noqa: PLC0415 — local import to mirror critic.py defensive pattern

        try:
            result = json.loads(response.text)
        except (json.JSONDecodeError, TypeError) as exc:
            logger.warning("SchemaExtractor: failed to parse response: %s", exc)
            result = {"elements": [], "connectors": [], "layout": "left-to-right", "aspect_ratio": aspect_ratio}

        logger.info(
            "SchemaExtractor: done — %d elements, %d connectors",
            len(result.get("elements", [])),
            len(result.get("connectors", [])),
        )
        return result
