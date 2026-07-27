"""Retriever agent — selects the most relevant examples from the library."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import TYPE_CHECKING

from google import genai
from google.genai import types

from paper_banana import config

if TYPE_CHECKING:
    from paper_banana.library import ExampleLibrary

logger = logging.getLogger(__name__)


def _load_prompt() -> str:
    return (config.PROMPTS_DIR / "retriever.md").read_text(encoding="utf-8")


class RetrieverAgent:
    """Scores and retrieves the top-N most relevant examples from the library."""

    def __init__(self) -> None:
        self._client = genai.Client(api_key=config.GOOGLE_API_KEY)
        self._system_prompt = _load_prompt()
        self._semaphore = asyncio.Semaphore(10)

    async def retrieve(
        self,
        source_context: str,
        caption: str,
        image_type: str,
        library: "ExampleLibrary",
        top_n: int = config.RETRIEVER_TOP_N,
    ) -> list[dict]:
        """Return the top-N most relevant examples, sorted by score descending.

        Returns an empty list (with a warning) if the library is empty.
        Each returned dict includes the original example fields plus a 'score' key.
        """
        candidates = library.get_by_type(image_type)
        if not candidates:
            all_examples = library.get_all()
            candidates = all_examples  # fall back to all types if none match
        if not candidates:
            logger.warning(
                "Retriever: library is empty — proceeding zero-shot (no examples)"
            )
            return []

        logger.info(
            "Retriever: scoring %d candidates (model=%s)",
            len(candidates),
            config.MODEL_RETRIEVER,
        )
        scored = await asyncio.gather(
            *[self._score(source_context, caption, ex) for ex in candidates]
        )
        scored.sort(key=lambda x: x["score"], reverse=True)
        top = scored[:top_n]
        logger.info(
            "Retriever: top-%d scores: %s",
            top_n,
            [round(e["score"], 2) for e in top],
        )
        return top

    async def _score(self, source_context: str, caption: str, example: dict) -> dict:
        """Score a single example for relevance. Returns example dict with 'score' added.

        Uses _semaphore to cap concurrent Gemini API calls across the gather.
        """
        async with self._semaphore:
            example_context = example.get("source_context", "")
            user_message = (
                f"Source text:\n{source_context}\n\n"
                f"Caption: {caption}\n\n"
                f"Example description:\n{example['description']}\n\n"
                f"Example caption: {example['caption']}"
            )
            if example_context:
                user_message += f"\n\nExample source context:\n{example_context}"
            try:
                response = await self._client.aio.models.generate_content(
                    model=config.MODEL_RETRIEVER,
                    contents=user_message,
                    config=types.GenerateContentConfig(
                        system_instruction=self._system_prompt,
                        temperature=0.3,
                        # Thinking tokens draw from max_output_tokens; without a low
                        # level the JSON body gets truncated mid-object.
                        thinking_config=types.ThinkingConfig(thinking_level="low"),
                        max_output_tokens=512,
                    ),
                )
                raw = response.text.strip()
                # Extract JSON from markdown fences if present — handles preamble before the fence
                match = re.search(r'```(?:json)?\s*\n?(.*?)\n?\s*```', raw, re.DOTALL)
                if match:
                    raw = match.group(1).strip()
                parsed = json.loads(raw)
                score = float(parsed.get("score", 0.0))
            except Exception as exc:
                logger.warning("Retriever: scoring failed for example %s: %s", example["id"], exc)
                score = 0.0
            return {**example, "score": score}
