"""Extractor agent — reads a source file and extracts the relevant section."""

from __future__ import annotations

import logging
from pathlib import Path

from google import genai
from google.genai import types

from paper_banana import config

logger = logging.getLogger(__name__)


def _load_prompt() -> str:
    return (config.PROMPTS_DIR / "extractor.md").read_text(encoding="utf-8")


class ExtractorAgent:
    """Reads a document file and extracts the section most relevant to the caption.

    Accepts flexible section hints: numbered ('1.1'), named ('Development Services'),
    or combined ('1.1 Development Services'). Falls back to semantic search on caption
    if no section hint is provided.
    """

    def __init__(self) -> None:
        self._client = genai.Client(api_key=config.GOOGLE_API_KEY)
        self._system_prompt = _load_prompt()

    async def extract(
        self,
        source_file: str,
        caption: str,
        section: str = "",
    ) -> str:
        """Read source_file and return the extracted section text.

        Args:
            source_file: Path to the document (markdown, text, or PDF-converted text).
            caption: Caption / communicative intent — used as a semantic fallback.
            section: Optional section hint (e.g. '1.1', 'Development Services',
                     '1.1 Development Services').

        Returns:
            Extracted section text, trimmed to the content relevant to the diagram.
        """
        file_path = Path(source_file).resolve()
        home = Path.home()
        if not str(file_path).startswith(str(home)):
            raise ValueError(
                f"Extractor: source_file is outside the allowed root ({home}): {file_path}"
            )
        if not file_path.exists():
            raise FileNotFoundError(f"Extractor: source file not found: {source_file}")

        document_text = file_path.read_text(encoding="utf-8", errors="replace")
        logger.info(
            "Extractor: loaded %s (%d chars)", file_path.name, len(document_text)
        )

        section_hint = f"Section hint: {section}\n\n" if section else ""
        user_message = (
            f"{section_hint}"
            f"Caption / communicative intent: {caption}\n\n"
            f"Document:\n{document_text}"
        )

        logger.info(
            "Extractor: extracting section (model=%s, section=%r)",
            config.MODEL_EXTRACTOR,
            section or "(none — using caption)",
        )
        response = await self._client.aio.models.generate_content(
            model=config.MODEL_EXTRACTOR,
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=self._system_prompt,
                temperature=0.1,
                max_output_tokens=4096,
            ),
        )
        result = response.text.strip()
        logger.info("Extractor: extracted %d chars", len(result))
        return result
