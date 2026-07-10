"""MCP server entry point — exposes Paper Banana tools via FastMCP."""

from __future__ import annotations

import logging
import subprocess
import threading
from importlib.metadata import version as _pkg_version

from mcp.server.fastmcp import FastMCP

from paper_banana import config
from paper_banana.library import ExampleLibrary
from paper_banana.pipeline import ProposalImagePipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

_logger = logging.getLogger(__name__)


def _check_for_updates() -> None:
    """Background check: warn if local repo is behind origin/main."""
    try:
        subprocess.run(
            ["git", "fetch", "origin", "--quiet"],
            capture_output=True,
            timeout=10,
        )
        result = subprocess.run(
            ["git", "rev-list", "HEAD..origin/main", "--count"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        count = int(result.stdout.strip())
        if count > 0:
            _logger.warning(
                "Paper Banana is %d commit(s) behind origin/main — run 'git pull' to update.",
                count,
            )
    except Exception:
        pass  # Never crash the server due to git issues


mcp = FastMCP(
    name="paper-banana",
    instructions=(
        "Generates process diagrams and CONOPS visuals for government/defense proposals "
        "using a multiagent AI pipeline. Use generate_proposal_image to create images "
        "and add_example to grow the reference library."
    ),
)

threading.Thread(target=_check_for_updates, daemon=True, name="paper-banana-update-check").start()

# Lazy singletons — instantiated on first use so the server starts without
# requiring GOOGLE_API_KEY to be present at import time.
_pipeline: ProposalImagePipeline | None = None
_library: ExampleLibrary | None = None
_pipeline_lock = threading.Lock()
_library_lock = threading.Lock()


def _get_pipeline() -> ProposalImagePipeline:
    global _pipeline
    if _pipeline is None:
        with _pipeline_lock:
            if _pipeline is None:
                if not config.GOOGLE_API_KEY:
                    raise EnvironmentError(
                        "GOOGLE_API_KEY is not set. "
                        "Export it in your shell or add it to a .env file at the repo root."
                    )
                _pipeline = ProposalImagePipeline(library=_get_library())
    return _pipeline


def _get_library() -> ExampleLibrary:
    global _library
    if _library is None:
        with _library_lock:
            if _library is None:
                _library = ExampleLibrary()
    return _library


@mcp.tool()
async def generate_proposal_image(
    caption: str,
    source_file: str = "",
    section: str = "",
    source_context: str = "",
    image_type: str = "auto",
    iterations: int = 3,
    output_path: str = "output.png",
    save_artifacts: bool = True,
    export_schema: bool = True,
    brand: str = "adhoc",
    resume_from: str = "",
    user_feedback: str = "",
    aspect_ratio: str = "",
) -> str:
    """Generate a proposal diagram image using the Paper Banana pipeline.

    Provide either source_file (recommended) or source_context — not both.
    To resume a previous run, set resume_from to the path of the run-state
    directory (e.g. ``output_run/``) created during the original run.

    Args:
        caption: The caption or communicative intent for the image (required).
        source_file: Path to the proposal document (markdown or text). The Extractor
                     agent will read this file and pull the relevant section automatically.
                     Recommended over source_context for full documents.
        section: Section hint for the Extractor — number, name, or both
                 (e.g. '1.1', 'Development Services', '1.1 Development Services').
                 Only used when source_file is provided.
        source_context: Raw proposal section text. Use this only when passing a
                        pre-extracted section directly (not a full document).
        image_type: Diagram type — 'process', 'conops', or 'auto' (auto-detected).
        iterations: Number of Visualizer ↔ Critic refinement rounds (1-5). Default 3.
        output_path: File path where the generated PNG will be saved. Default 'output.png'.
        save_artifacts: If True, save per-iteration PNG and critique JSON to
                        {output_stem}_artifacts/ alongside the final image. Default True.
        export_schema: If True (and save_artifacts is also True), extract a structured
                       diagram schema (elements, connectors, layout) from each iteration's
                       image and merge it into the critique JSON as 'diagram_schema'. Default True.
        brand: Named brand profile to apply — 'adhoc' (Ad Hoc green/ocean) or
               'default' (government/defense palette). Default 'adhoc'.
        resume_from: Path to a run-state directory (``{output_stem}_run/``) created by
                     a previous run. When set, the extractor/optimizer/classifier/
                     retriever/planner/stylist stages are skipped and the pipeline jumps
                     directly to the Visualizer ↔ Critic refinement loop using the saved
                     description, caption, and image type. Leave empty for a fresh run.
        user_feedback: Free-text feedback about the previous run's output. Injected as a
                       prefix into the critic's system prompt so all refinement iterations
                       take the feedback into account. Only meaningful when resume_from is
                       also set (but can be used on fresh runs too).
        aspect_ratio: Desired output aspect ratio — '16:9', '4:3', '1:1', or '3:4'.
                      Leave empty (default) to let the Planner recommend a ratio based on
                      the diagram content. When provided, this hard-overrides the Planner's
                      recommendation.

    Returns:
        Absolute path to the saved PNG image.
    """
    pipeline = _get_pipeline()
    ALLOWED_RATIOS = {"", "16:9", "4:3", "1:1", "3:4"}
    if aspect_ratio not in ALLOWED_RATIOS:
        return f"Invalid aspect_ratio '{aspect_ratio}'. Allowed values: 16:9, 4:3, 1:1, 3:4 (or empty for auto)"
    return await pipeline.generate(
        caption=caption,
        source_file=source_file,
        section=section,
        source_context=source_context,
        image_type=image_type,
        iterations=iterations,
        output_path=output_path,
        save_artifacts=save_artifacts,
        export_schema=export_schema,
        brand=brand,
        resume_from=resume_from,
        user_feedback=user_feedback,
        aspect_ratio=aspect_ratio,
    )


@mcp.tool()
async def add_example(
    description: str,
    image_path: str,
    caption: str,
    image_type: str,
    source_context: str = "",
) -> str:
    """Add a reference image to the example library.

    Args:
        description: Written description of what the image shows.
        image_path: Absolute or relative path to the image file.
        caption: The caption associated with this image.
        image_type: Diagram type — 'process' or 'conops'.
        source_context: Optional full methodology text to enrich retrieval scoring.

    Returns:
        The unique ID assigned to the new example.
    """
    library = _get_library()
    example_id = library.add_example(
        description=description,
        image_path=image_path,
        caption=caption,
        image_type=image_type,
        source_context=source_context,
    )
    return example_id


@mcp.tool()
async def get_version() -> str:
    """Return the current installed version of Paper Banana, with an update notice if behind.

    Returns:
        Version string, e.g. '0.1.0' or '0.1.0 (3 commit(s) behind origin/main — run git pull)'.
    """
    ver = _pkg_version("paper-banana-proposals")
    try:
        subprocess.run(["git", "fetch", "origin", "--quiet"], capture_output=True, timeout=10)
        result = subprocess.run(
            ["git", "rev-list", "HEAD..origin/main", "--count"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        count = int(result.stdout.strip())
        if count > 0:
            return f"{ver} ({count} commit(s) behind origin/main — run 'git pull')"
    except Exception:
        pass
    return ver


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
