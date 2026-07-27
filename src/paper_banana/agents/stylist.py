"""Stylist agent — applies government/defense proposal aesthetics."""

from __future__ import annotations

import logging

from google import genai
from google.genai import types

from paper_banana import config

logger = logging.getLogger(__name__)


def _load_prompt() -> str:
    return (config.PROMPTS_DIR / "stylist.md").read_text(encoding="utf-8")


class StylistAgent:
    """Enhances a visual description with proposal-standard aesthetic specifications."""

    def __init__(self) -> None:
        self._client = genai.Client(api_key=config.GOOGLE_API_KEY)
        self._system_prompt_template = _load_prompt()

    async def stylize(self, visual_description: str, image_type: str, brand: str = "default") -> str:
        """Return an aesthetically enhanced visual description."""
        profile = config.BRAND_PROFILES[brand]
        brand_section = (
            f"### Colors\n{profile['color_section']}\n\n"
            f"### Connectors\n{profile['connector_section']}\n\n"
            f"### Typography\n{profile['typography_section']}\n\n"
            f"### Background\n{profile['background_note']}"
        )
        system_prompt = self._system_prompt_template.format(brand_section=brand_section)
        user_message = (
            f"Image type: {image_type}\n\n"
            f"Visual description to enhance:\n\n{visual_description}"
        )
        logger.info("Stylist: applying aesthetics (model=%s, brand=%s)", config.MODEL_STYLIST, brand)
        response = await self._client.aio.models.generate_content(
            model=config.MODEL_STYLIST,
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.5,
                max_output_tokens=8192,
            ),
        )
        result = response.text.strip()
        logger.info("Stylist: styled description generated (%d chars)", len(result))
        return result
