"""Visualizer agent — generates a PNG image via Gemini image generation."""

from __future__ import annotations

import base64
import logging
from pathlib import Path

from google import genai
from google.genai import types

from paper_banana import config

logger = logging.getLogger(__name__)


class VisualizerAgent:
    """Calls gemini-3-pro-image-preview to generate a proposal diagram image."""

    def __init__(self) -> None:
        self._client = genai.Client(api_key=config.GOOGLE_API_KEY)

    async def generate(
        self, styled_description: str, output_path: str, aspect_ratio: str = "16:9"
    ) -> str:
        """Generate an image from the styled description and save to output_path.

        Returns the resolved absolute path to the saved PNG.
        """
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)

        logger.info(
            "Visualizer: generating image (model=%s, output=%s, aspect_ratio=%s)",
            config.MODEL_VISUALIZER,
            output,
            aspect_ratio,
        )

        prompt = f"Render at {aspect_ratio} aspect ratio.\n\n{styled_description}"

        # gemini-3-pro-image-preview supports image generation via generate_content
        # with response_modalities including "IMAGE".
        response = await self._client.aio.models.generate_content(
            model=config.MODEL_VISUALIZER,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE", "TEXT"],
                temperature=1.0,
            ),
        )

        # Guard against empty candidates (safety filter blocks, quota errors, etc.)
        if not response.candidates:
            raise RuntimeError(
                f"Visualizer: Gemini returned no candidates (safety filter or quota). "
                f"Prompt length: {len(prompt)} chars."
            )

        # Extract image bytes from the response parts
        image_data: bytes | None = None
        for part in response.candidates[0].content.parts:
            if part.inline_data is not None:
                image_data = part.inline_data.data
                break

        if image_data is None:
            raise RuntimeError(
                "Visualizer: no image data in Gemini response. "
                f"Response text: {response.text!r}"
            )

        # inline_data.data may be bytes or base64-encoded bytes
        if isinstance(image_data, str):
            image_data = base64.b64decode(image_data)

        output.write_bytes(image_data)
        logger.info("Visualizer: image saved to %s (%d bytes)", output, len(image_data))
        return str(output.resolve())
