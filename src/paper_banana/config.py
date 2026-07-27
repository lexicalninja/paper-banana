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
# The 2.5 generation was retired for new API projects; flash tier moved to 3.6.
# Critic stays on a different model family from Planner/Stylist to limit self-review bias.
MODEL_EXTRACTOR = "gemini-3.6-flash"
MODEL_CLASSIFIER = "gemini-3.6-flash"
MODEL_RETRIEVER = "gemini-3.6-flash"
MODEL_OPTIMIZER = "gemini-3.6-flash"
MODEL_PLANNER = "gemini-3.1-pro-preview"
MODEL_STYLIST = "gemini-3.1-pro-preview"
MODEL_VISUALIZER = "gemini-3-pro-image"
MODEL_CRITIC = "gemini-3.6-flash"
MODEL_SCHEMA_EXTRACTOR = "gemini-3.6-flash"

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
    "mlst": {
        "name": "MLST (Purple)",
        "primary": "#73628A",
        "secondary": "#9C8DAF",
        "box_fill": "#EAE8EE",
        "data_connector": "#3FA7D6",
        "emphasis": "#FE5F55",
        "background": "#FAFAFA",
        "surface": "#EDEDED",
        "body_text": "#313131",
        "typography": "Clean modern sans-serif (Inter, Segoe UI, or equivalent)",
        "flow_connector": "#73628A",
        "comms_connector": "#9E9E9E",
        "color_section": (
            "- **Primary structure**: Brand Purple `#73628A` — primary boxes, borders, header elements\n"
            "- **Secondary/accents**: Muted Purple `#9C8DAF` — secondary elements, highlights\n"
            "- **Box fills**: Pale Purple `#EAE8EE` — interior fill of content boxes\n"
            "- **Data flow connectors**: Blue `#3FA7D6` — data flows, supporting links\n"
            "- **Emphasis**: Coral `#FE5F55` or Amber `#FAC05E` — critical path, key decisions (generator chooses)\n"
            "- **Supporting/success**: Green `#59CD90` — confirmation states, approved paths\n"
            "- **Background**: Off-white `#FAFAFA`\n"
            "- **Surface/cards**: Light Gray `#EDEDED` — swimlanes, grouping zones\n"
            "- **Borders**: Gray `#DBDBDB` — dividers, container outlines\n"
            "- **Body text**: Near-black `#313131`; secondary text Gray `#595959`"
        ),
        "connector_section": (
            "- Primary flow arrows: 2px solid, brand purple `#73628A`\n"
            "- Data flows: 1.5px dashed, blue `#3FA7D6`\n"
            "- Communication links: 1px dotted, gray `#9E9E9E`\n"
            "- Arrow heads: filled triangle, matching line color"
        ),
        "typography_section": (
            "- Font family: Clean modern sans-serif (Inter, Segoe UI, or equivalent)\n"
            "- Titles: 14pt bold, brand purple `#73628A` text on off-white or pale purple background\n"
            "- Element labels: 10-11pt, near-black `#313131` on white/light backgrounds\n"
            "- Annotations: 9pt italic, gray `#595959`\n"
            "- All text must be readable at 50% zoom (minimum 9pt equivalent)\n"
            "- No logo embedding"
        ),
        "background_note": "Use light backgrounds only (off-white `#FAFAFA` or light gray `#EDEDED`). Do NOT use dark anchor backgrounds.",
    },
}

VALID_BRANDS: set[str] = set(BRAND_PROFILES.keys())

# --- Directory paths ---
EXAMPLES_DIR: Path = _REPO_ROOT / "examples"
# Prompts live inside the package so they are included when installed via pip
PROMPTS_DIR: Path = Path(__file__).parent / "prompts"
