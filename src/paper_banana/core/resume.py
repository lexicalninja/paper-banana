"""Run-resume state: persist and restore pipeline progress across MCP calls."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class RunState:
    run_id: str
    source_context: str
    caption: str
    image_type: str
    last_description: str
    last_image_path: str
    iteration_count: int
    # aspect_ratio is not in the original spec fields but is required so the
    # Visualizer produces correctly-sized images when resuming a run.
    aspect_ratio: str = "16:9"


def save_run_state(state: RunState, output_dir: Path) -> None:
    """Save run state to run_input.json in output_dir."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    state_path = output_dir / "run_input.json"
    with open(state_path, "w") as f:
        json.dump(asdict(state), f, indent=2)


def load_run_state(output_dir: str | Path) -> RunState:
    """Load run state from run_input.json.

    Raises:
        FileNotFoundError: if run_input.json is absent from *output_dir*.
    """
    state_path = Path(output_dir) / "run_input.json"
    if not state_path.exists():
        raise FileNotFoundError(f"No run state found at {state_path}")
    with open(state_path) as f:
        data = json.load(f)
    return RunState(**data)
