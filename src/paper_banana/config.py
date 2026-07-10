"""Configuration: model names, API keys, and directory paths."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from repo root (two levels up from this file: src/paper_banana/config.py)
_REPO_ROOT = Path(__file__).parent.parent.parent
load_dotenv(_REPO_ROOT / ".env")

# --- Gemini API key ---
# Validation is deferred to first use (_get_pipeline in server.py) so the MCP
# server can start and report errors through the protocol rather than crashing at import.
GOOGLE_API_KEY: str = os.environ.get("GOOGLE_API_KEY", "")

# --- Model names ---
MODEL_EXTRACTOR = "gemini-2.5-flash"
MODEL_CLASSIFIER = "gemini-2.5-flash"
MODEL_RETRIEVER = "gemini-2.5-flash"
MODEL_OPTIMIZER = "gemini-2.5-flash"
MODEL_PLANNER = "gemini-2.5-pro"
MODEL_STYLIST = "gemini-2.5-pro"
MODEL_VISUALIZER = "gemini-3-pro-image-preview"
MODEL_CRITIC = "gemini-3.1-pro-preview"
MODEL_SCHEMA_EXTRACTOR = "gemini-2.5-flash"

# --- Pipeline defaults ---
DEFAULT_ITERATIONS = 3
RETRIEVER_TOP_N = 3

# --- Brand profiles ---
BRAND_PROFILES: dict[str, dict[str, str]] = {
    "default": {
        "name": "Government/Defense",
        "primary": "#1B3A6B",
        "secondary": "#FFFFFF",
        "box_fill": "#F3F4F6",
        "data_connector": "#0D9488",
        "emphasis": "#C2410C",
        "background": "#FFFFFF",
        "surface": "#F3F4F6",
        "body_text": "#1F2937",
        "typography": "Sans-serif (Calibri, Arial, or equivalent)",
        "flow_connector": "#1B3A6B",
        "comms_connector": "#6B7280",
        "color_section": (
            "- **Primary**: Navy blue `#1B3A6B` — backgrounds of header bars, primary boxes, key actors\n"
            "- **Secondary**: White `#FFFFFF` — text on dark backgrounds, interior fill of content boxes\n"
            "- **Neutral**: Medium gray `#6B7280` — connectors, borders, secondary elements, annotations\n"
            "- **Light gray**: `#F3F4F6` — background fill for swimlanes, grouping boxes\n"
            "- **Accent 1**: Deep orange `#C2410C` — critical path highlights, warnings, key decisions\n"
            "- **Accent 2**: Teal `#0D9488` — data flows, supporting systems, feedback paths"
        ),
        "connector_section": (
            "- Primary flow arrows: 2px solid, dark navy `#1B3A6B`\n"
            "- Data flows: 1.5px dashed, teal `#0D9488`\n"
            "- Communication links: 1px dotted, gray `#6B7280`\n"
            "- Arrow heads: filled triangle, matching line color"
        ),
        "typography_section": (
            "- Font family: Sans-serif (Calibri, Arial, or equivalent)\n"
            "- Titles: 14pt bold, white text on navy background\n"
            "- Element labels: 10-11pt, dark gray `#1F2937` on white/light gray backgrounds\n"
            "- Annotations: 9pt italic, gray `#6B7280`\n"
            "- All text must be readable at 50% zoom (minimum 9pt equivalent)"
        ),
        "background_note": "Use navy `#1B3A6B` for header bars and primary boxes; white/light gray for content areas.",
    },
    "adhoc": {
        "name": "Ad Hoc (Modern Green)",
        "primary": "#118762",
        "secondary": "#31B67B",
        "box_fill": "#CDECDB",
        "data_connector": "#0BB4D1",
        "emphasis": "#FC8400",
        "background": "#FFFFFF",
        "surface": "#EDEDED",
        "body_text": "#5F5F5F",
        "typography": "Clean modern geometric sans-serif (Proxima Nova style)",
        "flow_connector": "#118762",
        "comms_connector": "#A4A4A4",
        "color_section": (
            "- **Primary structure**: Dark Green `#118762` — primary boxes, borders, header elements\n"
            "- **Secondary/accents**: Medium Green `#31B67B` — secondary elements, highlights\n"
            "- **Box fills**: Light Green `#CDECDB` — interior fill of content boxes\n"
            "- **Data flow connectors**: Ocean `#0BB4D1` — data flows, supporting links\n"
            "- **Emphasis**: Monarch `#FC8400` or Finch `#FFCC50` — critical path, key decisions (generator chooses)\n"
            "- **Background**: White `#FFFFFF`\n"
            "- **Surface/cards**: Light Gray `#EDEDED` — swimlanes, grouping zones\n"
            "- **Body text**: Dark Gray `#5F5F5F`"
        ),
        "connector_section": (
            "- Primary flow arrows: 2px solid, dark green `#118762`\n"
            "- Data flows: 1.5px dashed, ocean `#0BB4D1`\n"
            "- Communication links: 1px dotted, gray `#A4A4A4`\n"
            "- Arrow heads: filled triangle, matching line color"
        ),
        "typography_section": (
            "- Font family: Clean modern geometric sans-serif (Proxima Nova style)\n"
            "- Titles: 14pt bold, dark green `#118762` text on white or light green background\n"
            "- Element labels: 10-11pt, dark gray `#5F5F5F` on white/light backgrounds\n"
            "- Annotations: 9pt italic, gray `#5F5F5F`\n"
            "- All text must be readable at 50% zoom (minimum 9pt equivalent)\n"
            "- No logo embedding"
        ),
        "background_note": "Use light backgrounds only (white `#FFFFFF` or light gray `#EDEDED`). Do NOT use dark anchor backgrounds.",
    },
}

VALID_BRANDS: set[str] = set(BRAND_PROFILES.keys())

# --- Directory paths ---
EXAMPLES_DIR: Path = _REPO_ROOT / "examples"
# Prompts live inside the package so they are included when installed via pip
PROMPTS_DIR: Path = Path(__file__).parent / "prompts"
