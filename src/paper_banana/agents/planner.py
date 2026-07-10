"""Planner agent — synthesizes a structured visual description."""

from __future__ import annotations

import logging
import re
from pathlib import Path

from google import genai
from google.genai import types

from paper_banana import config

logger = logging.getLogger(__name__)


def _load_prompt() -> str:
    return (config.PROMPTS_DIR / "planner.md").read_text(encoding="utf-8")


def _build_few_shot_block(examples: list[dict]) -> str:
    """Build a few-shot reference section from retrieved examples."""
    if not examples:
        return ""
    lines = ["\n## Reference Examples\n"]
    for i, ex in enumerate(examples, 1):
        lines.append(f"### Example {i}")
        lines.append(f"Caption: {ex['caption']}")
        lines.append(f"Description:\n{ex['description']}\n")
    return "\n".join(lines)


class PlannerAgent:
    """Generates a structured visual description from proposal text and examples."""

    def __init__(self) -> None:
        self._client = genai.Client(api_key=config.GOOGLE_API_KEY)
        self._system_prompt = _load_prompt()

    async def plan(
        self,
        source_context: str,
        caption: str,
        image_type: str,
        examples: list[dict],
        aspect_ratio_hint: str = "",
    ) -> tuple[str, str]:
        """Return (description, aspect_ratio) for the visual."""
        few_shot = _build_few_shot_block(examples)
        hint_prefix = f"Preferred aspect ratio: {aspect_ratio_hint}\n\n" if aspect_ratio_hint else ""
        text_message = (
            f"{hint_prefix}"
            f"Image type: {image_type}\n\n"
            f"Caption / communicative intent: {caption}\n\n"
            f"Proposal section text:\n{source_context}"
            f"{few_shot}"
        )

        parts: list[types.Part] = [types.Part(text=text_message)]

        # Attach reference images for multimodal few-shot (follow critic.py pattern)
        images_attached = 0
        for ex in examples:
            image_path = ex.get("image_path", "")
            if not image_path:
                continue
            p = Path(image_path)
            if not p.exists():
                continue
            _mime_map = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
            mime_type = _mime_map.get(p.suffix.lower(), "image/jpeg")
            parts.append(types.Part.from_bytes(data=p.read_bytes(), mime_type=mime_type))
            images_attached += 1

        logger.info(
            "Planner: generating visual description (model=%s, examples=%d, images=%d)",
            config.MODEL_PLANNER,
            len(examples),
            images_attached,
        )
        response = await self._client.aio.models.generate_content(
            model=config.MODEL_PLANNER,
            contents=types.Content(parts=parts, role="user"),
            config=types.GenerateContentConfig(
                system_instruction=self._system_prompt,
                temperature=0.7,
                max_output_tokens=2048,
            ),
        )
        raw = response.text.strip()

        # Extract aspect ratio recommendation and strip that line from the description
        m = re.search(r"Aspect-Ratio:\s*(\d+:\d+)", raw)
        aspect_ratio = m.group(1) if m else "16:9"
        description = re.sub(r"\nAspect-Ratio:\s*\d+:\d+\s*", "", raw).strip()

        logger.info(
            "Planner: description generated (%d chars, aspect_ratio=%s, images=%d)",
            len(description),
            aspect_ratio,
            images_attached,
        )
        return description, aspect_ratio
