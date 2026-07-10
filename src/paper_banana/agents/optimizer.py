"""InputOptimizer agent — pre-processes source context and caption before the pipeline."""

from __future__ import annotations

import asyncio
import logging

from google import genai
from google.genai import types

from paper_banana import config

logger = logging.getLogger(__name__)


def _load_prompt(name: str) -> str:
    return (config.PROMPTS_DIR / name).read_text(encoding="utf-8")


class InputOptimizerAgent:
    """Restructures raw proposal text and sharpens the caption for diagram generation.

    Runs two concurrent gemini-2.5-flash calls:
    - Context enricher: reformats proposal text into actor/flow/decision structure
    - Caption sharpener: converts vague intent into a precise visual specification
    """

    def __init__(self) -> None:
        self._client = genai.Client(api_key=config.GOOGLE_API_KEY)
        self._context_prompt = _load_prompt("optimizer_context.md")
        self._caption_prompt = _load_prompt("optimizer_caption.md")

    async def optimize(
        self,
        source_context: str,
        caption: str,
        image_type: str,
    ) -> dict:
        """Return {'optimized_context': str, 'optimized_caption': str}."""
        logger.info("Optimizer: enriching context and sharpening caption (model=%s)", config.MODEL_OPTIMIZER)

        context_msg = f"Diagram type: {image_type}\n\nProposal section text:\n{source_context}"
        caption_msg = f"Diagram type: {image_type}\n\nSource text summary (first 500 chars):\n{source_context[:500]}\n\nCaption to sharpen:\n{caption}"

        optimized_context, optimized_caption = await asyncio.gather(
            self._client.aio.models.generate_content(
                model=config.MODEL_OPTIMIZER,
                contents=context_msg,
                config=types.GenerateContentConfig(
                    system_instruction=self._context_prompt,
                    temperature=0.4,
                    max_output_tokens=4096,
                ),
            ),
            self._client.aio.models.generate_content(
                model=config.MODEL_OPTIMIZER,
                contents=caption_msg,
                config=types.GenerateContentConfig(
                    system_instruction=self._caption_prompt,
                    temperature=0.4,
                    max_output_tokens=1024,
                ),
            ),
        )

        result = {
            "optimized_context": optimized_context.text.strip(),
            "optimized_caption": optimized_caption.text.strip(),
        }
        logger.info(
            "Optimizer: done (context %d→%d chars, caption: %r)",
            len(source_context),
            len(result["optimized_context"]),
            result["optimized_caption"],
        )
        return result
