# Paper Banana — Reference Implementation Comparison

*Compared: our MCP implementation (`paper-banana`) vs. `llmsresearch/paperbanana`*
*Date: 2026-03-06*

## Sources Reviewed

- Our codebase: all agents, prompts, pipeline, config, library
- Reference: README, agents/optimizer, agents/retriever, agents/planner, agents/stylist, agents/critic, core/pipeline, core/resume, evaluation module

---

## What Each Side Does Better

### Reference Does Better

| Area | Their Approach | Our Gap |
|---|---|---|
| **Planner inputs** | Sends actual reference images (multimodal) to VLM | We send only text descriptions of examples |
| **Input pre-processing** | `InputOptimizer` agent runs before pipeline | No pre-processing — raw user input goes directly to retriever |
| **Aspect ratio** | Planner extracts recommended ratio; visualizer uses it | Fixed size, no layout guidance to visualizer |
| **Artifact preservation** | Saves intermediate outputs per iteration | Nothing saved mid-run |
| **Run resume** | Can continue from any prior run + inject user feedback | No resume; failures require full restart |
| **Evaluation module** | VLM-as-judge, ablation studies, quantitative metrics | No evaluation tooling |
| **Retriever temperature** | 0.3 (slightly creative, context-sensitive) | 0.0 (fully deterministic, may miss nuanced matches) |

### We Do Better

| Area | Our Approach | Their Gap |
|---|---|---|
| **Domain specialization** | Government/defense palette (navy `#1B3A6B`, orange `#C2410C`, teal `#0D9488`) with shape conventions for proposals | Academic pastel defaults — wrong aesthetic for defense proposals |
| **Document extraction** | `ExtractorAgent` reads full documents and extracts sections | Assumes pre-extracted context — no document handling |
| **Model diversity** | Critic uses `gemini-3.1-pro` (different family from Planner/Stylist `2.5-pro`) to reduce self-review bias | Model family not mentioned as a design constraint |
| **Critic is multimodal** | Critic receives actual rendered PNG for visual grounding | Their critic may only see description text |
| **Explicit early stopping** | Break if Critic score ≥ 8, clear threshold | "No revisions needed" — implicit/vague stopping |
| **Source context in library** | `source_context` field in examples enriches retrieval scoring | Not present in reference set schema |
| **Thread-safe library** | Atomic temp-file writes, `threading.Lock()` | Not assessed |

---

## Detailed Gap Analysis

### Gap 1: Planner Receives Only Text Descriptions of Examples

**Their implementation**: `PlannerAgent` sends the actual JPEG files from `examples/images/` to the VLM alongside the text description and caption. The VLM visually inspects structural patterns — box layouts, connector styles, layering conventions, element density.

**Our implementation**: `PlannerAgent` builds a few-shot block from `caption` and `description` text strings only. The VLM is told what the examples look like; it doesn't see them.

**Why it limits output**: The planner's output description is the primary driver of all downstream visual structure. Text descriptions of visual patterns are inherently lossy — layout rhythm, proportional relationships, and composition conventions don't fully translate to prose. Visual in-context learning produces structurally more coherent planning outputs.

**The fix**: In `agents/planner.py`, read each retrieved example's image file and attach it as an `inline_data` part (same API pattern already used in `critic.py`). The `google-genai` SDK supports `Part.from_bytes(data, mime_type="image/jpeg")`.

---

### Gap 2: No Input Optimization Before the Pipeline

**Their implementation**: `InputOptimizerAgent` runs as the first pipeline step with two parallel VLM calls at temperature 0.4:
- **Context Enricher** (up to 4096 tokens): transforms raw methodology/proposal text into diagram-ready structured components — explicit actors, flows, phases, groupings, and relationships
- **Caption Sharpener** (up to 1024 tokens): converts a vague communicative intent into a precise visual specification (layout direction, element count, diagram sub-type, interaction style)

**Our implementation**: Raw user inputs flow directly from the MCP tool call into the classifier and retriever, unmodified.

**Why it limits output**: Every agent after input is constrained by the quality of what it received. An underspecified caption like "show our UCD process" produces weaker retrieval scores, a less structured planner description, and vaguer styling specs. The optimizer pays a small VLM cost up front and improves every subsequent agent.

**The fix**: Add `agents/optimizer.py` with two parallel `asyncio.gather()` calls; add two prompts; run it as the first step in `pipeline.py`, replacing `source_context` and `caption` with optimized versions.

---

### Gap 3: No Aspect Ratio Guidance to the Visualizer

**Their implementation**: The planner outputs a recommended aspect ratio (e.g., `Aspect-Ratio: 16:9`) based on diagram type, element count, and flow direction. This gets parsed, stored, and passed through to the visualizer as part of the rendering instruction.

**Our implementation**: Visualizer receives a styled description with no canvas shape guidance. All outputs are generated at whatever default the model chooses.

**Why it limits output**: A horizontal process flow with 5 sequential stages looks cramped on a square canvas; a hierarchical CONOPS with 4 levels looks distorted at 16:9. Gemini image models respond to aspect ratio instructions in the prompt. Matching canvas shape to diagram type is a free quality improvement.

**The fix**: Add an `Aspect-Ratio:` line to the planner prompt; parse it out with a simple regex; thread it through `pipeline.py` → `visualizer.run()` as an additional instruction in the styled description.

---

### Gap 4: No Intermediate Artifact Preservation

**Their implementation**: Each iteration saves its image and critique JSON to a per-run directory (`run_{id}/iter_{n}/`). A `run_input.json` file captures all inputs and configuration.

**Our implementation**: Nothing is saved between iterations. The final image is written, but intermediate outputs, critic scores, and refined descriptions are lost.

**Why it limits output (indirectly)**: When output quality is poor, there is no way to diagnose which iteration produced the best result, what the critic said, or whether the refinement loop converged or diverged. Artifact preservation is primarily a debugging and iteration tool.

**The fix**: Small addition to the refinement loop in `pipeline.py` — write `iter_{n}.png` and `iter_{n}_critique.json` on each pass, guarded by a `save_artifacts=False` default.

---

### Gap 5: No Run Resume With User Feedback

**Their implementation**: On each run, saves complete state to `run_input.json`. On resume, loads last iteration's description and image, skips planning/styling, and optionally injects user feedback into the critic's system prompt for the next cycle.

**Our implementation**: Every generation requires a full pipeline run from the first agent. Any dissatisfying output requires restarting from scratch with a rephrased caption.

**Why it limits output**: Resume with feedback is the most efficient refinement loop — you see an output, note what's wrong ("the swim lanes are missing", "the Critic phase label is too small"), inject that feedback, and the pipeline continues from where it left off rather than re-running planning and styling.

**The fix**: New `core/resume.py`; `run_input.json` save on each run; `resume_from` + `user_feedback` parameters added to `generate_proposal_image` MCP tool; `pipeline.py` modified to skip early stages when resuming.

---

### Gap 6: Retriever Temperature 0.0 vs. 0.3

**Their implementation**: Retriever VLM calls use temperature 0.3, allowing slight variance in relevance scoring across candidates.

**Our implementation**: Temperature 0.0 — fully deterministic. The same example always gets the same score for the same input.

**Why it limits output**: At 0.0, the model cannot weigh subtle contextual signals — it produces the same score every time regardless of nuance. 0.3 is a minor adjustment but allows the model to reason more flexibly about borderline relevance cases.

**The fix**: One-line change in `agents/retriever.py`.

---

## What the Reference Does NOT Have That We Should Keep

- **Government/defense aesthetic**: Their stylist uses academic pastels ("soft muted tones, never fully saturated primaries"). Our stylist uses the right palette for proposal context: navy, white, orange, teal with defined hex values and shape conventions. Do not adopt their style guide.
- **ExtractorAgent**: They assume pre-extracted context. Our ability to take a full proposal document and extract a section is a meaningful practical advantage.
- **Model diversity for bias reduction**: Their model selection rationale isn't documented. Keep our practice of using a different model family for the critic.
- **Source context in library examples**: Their index schema doesn't include it. Our addition enriches retrieval and should stay.
