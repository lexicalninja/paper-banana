# Paper Banana — Improvements Roadmap

*Derived from reference implementation comparison (see `docs/research/reference-implementation-comparison.md`)*
*Created: 2026-03-06 | Last updated: 2026-03-06*

---

## Status

| Priority | Improvement | Output Impact | Lift | Status |
|---|---|---|---|---|
| 1 | Multimodal Planner — send reference images to VLM | **High** | Medium | Done |
| 2 | InputOptimizer Agent — pre-process context + caption | **High** | Medium | Done |
| 3 | Aspect Ratio — planner recommends, visualizer uses | Medium | Low | Done |
| 4 | Artifact Preservation — save per-iteration outputs | Low | Low | Done |
| 5 | Retriever Temperature — raise 0.0 → 0.3 | Low | Trivial | Done |
| 6 | Run Resume — continue from prior run with user feedback | Medium | High | Done |
| 7 | Branding Configuration — configurable visual identity patterns | High | Medium | Done |
| 8 | Versioning & Change Management — updates, changelogs, notifications | Low | Low | Done |
| 9 | User-Specified Aspect Ratio — caller controls output dimensions | TBD | TBD | Done |
| 10 | Export Script — name session files with PR branch name | Low | Trivial | Pending |
| 11 | Image-to-YAML/JSON — structured diagram export appended to critique file | Medium | Medium | Needs discussion |
| 12 | Generate Diagram — Optimizer concurrent sub-calls | Low | Trivial | Done |
| 13 | Generate Diagram — Run state persistence | Low | Trivial | Done |

**Sprint 1 completed 2026-03-06**: Items 1–5 implemented. Item 6 deferred — higher lift, distinct scope.
**Sprint 2 completed 2026-03-06**: Item 7 implemented — named brand profiles (`default`, `adhoc`); `save_artifacts` defaulted to True.
**Sprint 3 completed 2026-03-09**: Item 6 implemented — run resume with critique-first pre-pass, user_feedback injection, and run state persistence to `{stem}_run/`.
**Sprint 4 completed 2026-03-10**: Item 8 implemented — `CHANGELOG.md` (keepachangelog format, backfilled sprints 1–3), `get_version` MCP tool, background startup git-behind check with warning log.
**Sprint 5 completed 2026-03-10**: Item 9 implemented — caller-specified aspect ratio via aspect_ratio parameter; soft hint to Planner, hard override at pipeline level.
**Items 8–9**: Added 2026-03-06 — need design conversations before any planning.
**Items 10–11**: Added 2026-03-06 — Item 10 is trivial; Item 11 needs design discussion.
**Items 12–13**: Added 2026-03-09 — pipeline self-documentation diagrams (backlog).

---

## Implementation Notes (Sprint 1)

### Item 5 — Retriever Temperature (Done)
`agents/retriever.py`: `temperature=0.0` → `temperature=0.3` in `_score()`.
One line. Done first as zero-risk.

### Item 1 — Multimodal Planner (Done)
`agents/planner.py`: After building the text few-shot block, iterates over retrieved examples and attaches each local image file as `Part.from_bytes()` in the contents list. `contents` changed from a bare string to `types.Content(parts=[...], role="user")`. Follows the same pattern as `critic.py`. Skips examples where `image_path` doesn't exist on disk. Logs image count.

### Item 3 — Aspect Ratio (Done)
`prompts/planner.md`: Added instruction to append `Aspect-Ratio: <ratio>` on a final line, with guidelines (`16:9` for process flows, `4:3` for hierarchical CONOPS, `1:1` for dense reference diagrams, `3:4` for tall hierarchies).

`agents/planner.py`: Parses ratio with `re.search(r'Aspect-Ratio:\s*(\d+:\d+)', raw)`, strips the line from the description text. Returns `(description, aspect_ratio)` tuple instead of `str`. Fallback default: `"16:9"`.

`pipeline.py`: Unpacks `(visual_description, aspect_ratio)` from `planner.plan()`. Passes `aspect_ratio` to `visualizer.generate()`.

`agents/visualizer.py`: Added `aspect_ratio: str = "16:9"` param. Prepends `f"Render at {aspect_ratio} aspect ratio.\n\n"` to the prompt before sending to Gemini.

### Item 2 — InputOptimizer Agent (Done)
New files:
- `agents/optimizer.py`: `InputOptimizerAgent` class with `async def optimize(source_context, caption, image_type) -> dict`. Runs two concurrent `gemini-2.5-flash` calls via `asyncio.gather()` — context enricher (temp 0.4, max 4096 tokens) and caption sharpener (temp 0.4, max 1024 tokens). Returns `{"optimized_context": ..., "optimized_caption": ...}`.
- `prompts/optimizer_context.md`: Instructs the model to restructure raw proposal text into actors/flows/decisions/environments format for diagram generation.
- `prompts/optimizer_caption.md`: Instructs the model to convert a vague caption into a precise visual spec (layout direction, sub-type, element count, key relationships, primary message).

`config.py`: Added `MODEL_OPTIMIZER = "gemini-2.5-flash"`.

`pipeline.py`: Instantiates `InputOptimizerAgent` at pipeline init. Step 0b (after optional extract, before classify) calls `optimizer.optimize()` and replaces `source_context` and `caption` locals with optimized versions. Logs the optimized caption.

### Item 4 — Artifact Preservation (Done)
`pipeline.py`: Added `save_artifacts: bool = False` to `generate()`. When enabled, derives `artifacts_dir = Path(output_path).parent / f"{output_path.stem}_artifacts"` and creates it. After each Critic call in the refinement loop, copies the iteration PNG to `iter_{i}.png` and writes the critique dict to `iter_{i}_critique.json` in that directory.

`server.py`: Exposed `save_artifacts: bool = False` as a parameter on `generate_proposal_image` MCP tool. Default False to avoid disk clutter on normal runs.

---

## Item 1 — Multimodal Planner

**Files to modify**: `src/paper_banana/agents/planner.py`

**What to do**:
1. After building the `few_shot_block` text, iterate over each retrieved example
2. For each example, check if `example["image_path"]` exists as a local file
3. If it does, read it as bytes and create an `inline_data` part: `Part.from_bytes(data=bytes, mime_type="image/jpeg")`
4. Append the inline image part to the message contents list alongside the text few-shot block
5. Log how many images were attached

**Reuse pattern**: `critic.py` already reads a PNG and attaches it via `Part.from_bytes()`. Follow the same pattern.

**Notes**:
- Skip examples where `image_path` doesn't exist on disk (don't crash)
- All 13 seeded examples have local images in `examples/images/`
- JPEG mime type for the seeded examples; handle PNG too if needed

---

## Item 2 — InputOptimizer Agent

**Files to create**:
- `src/paper_banana/agents/optimizer.py`
- `src/paper_banana/prompts/optimizer_context.md`
- `src/paper_banana/prompts/optimizer_caption.md`

**Files to modify**: `src/paper_banana/pipeline.py`

**What to do in `optimizer.py`**:
1. Class `InputOptimizerAgent` with `__init__` that loads both prompts and creates a Gemini client
2. `async def optimize(source_context, caption, image_type) -> dict` returning `{"optimized_context": ..., "optimized_caption": ...}`
3. Two async calls via `asyncio.gather()`:
   - Context enricher: `gemini-2.5-flash`, temp 0.4, max 4096 tokens, system=`optimizer_context.md`
   - Caption sharpener: `gemini-2.5-flash`, temp 0.4, max 1024 tokens, system=`optimizer_caption.md`

**What the context enricher prompt should do**:
- Input: raw proposal section text + diagram type
- Output: restructured text with explicit actors/systems, numbered flows, phase groupings, decision points, and data stores — formatted for diagram generation, not reading

**What the caption sharpener prompt should do**:
- Input: vague communicative intent caption + diagram type + (briefly) what the source text is about
- Output: precise visual specification — layout direction (left-to-right, top-to-bottom), diagram sub-type (swim-lane, flowchart, layered CONOPS), approximate element count, key visual relationships to show

**What to change in `pipeline.py`**:
- Instantiate `InputOptimizerAgent` at pipeline startup (or lazy init like other agents)
- First step in `generate()`: call `optimizer.optimize(source_context, caption, image_type)` and replace both variables with optimized versions before passing to classifier/retriever
- Log the optimized caption so it's visible in MCP server logs

---

## Item 3 — Aspect Ratio

**Files to modify**:
- `src/paper_banana/agents/planner.py`
- `src/paper_banana/pipeline.py`
- `src/paper_banana/prompts/planner.md`

**What to do**:
1. Add to `prompts/planner.md`: instruct the VLM to append `Aspect-Ratio: <ratio>` on its own line at the end of the output (choices: `16:9`, `4:3`, `1:1`, `3:4`). Guidelines: process flows → `16:9`; hierarchical CONOPS → `4:3`; dense reference diagrams → `1:1`.
2. In `planner.py`, after getting the response, extract the aspect ratio with a regex (`r'Aspect-Ratio:\s*(\d+:\d+)'`) and strip that line from the description text.
3. Return both `description` and `aspect_ratio` from `planner.run()` (change return type).
4. In `pipeline.py`, receive both; pass `aspect_ratio` to `stylist.run()` → `visualizer.run()`.
5. In `visualizer.py`, prepend the aspect ratio as an instruction: `f"Render at {aspect_ratio} aspect ratio.\n\n{styled_description}"`.

---

## Item 4 — Artifact Preservation

**Files to modify**: `src/paper_banana/pipeline.py`

**What to do**:
1. Add `save_artifacts: bool = False` parameter to `ProposalImagePipeline.generate()`.
2. When `save_artifacts=True`, derive an artifact directory from the output path: `{output_path.parent}/{output_path.stem}_artifacts/`. Create it with `mkdir(exist_ok=True)`.
3. Inside the refinement loop, after each Critic call:
   - Copy the current image to `{artifacts_dir}/iter_{i}.png`
   - Write the critic result dict to `{artifacts_dir}/iter_{i}_critique.json`
4. Also expose `save_artifacts` as an MCP tool parameter in `server.py` (default False).

---

## Item 5 — Retriever Temperature

**Files to modify**: `src/paper_banana/agents/retriever.py`

**What to do**:
- Line in `_score()`: change `temperature=0.0` to `temperature=0.3`

One line. Do this first.

---

## Item 6 — Run Resume (Done)

**Sprint**: Completed 2026-03-09
**Files created**: `src/paper_banana/core/__init__.py`, `src/paper_banana/core/resume.py`
**Files modified**: `src/paper_banana/pipeline.py`, `src/paper_banana/server.py`, `src/paper_banana/agents/critic.py`, `.gitignore`

`core/resume.py`: `RunState` dataclass (run_id, source_context, caption, image_type, last_description, last_image_path, iteration_count, aspect_ratio). `save_run_state(state, output_dir)` writes `run_input.json`. `load_run_state(output_dir)` reconstructs `RunState`; raises `FileNotFoundError` if missing.

`pipeline.py`: `resume_from: str = ""` and `user_feedback: str = ""` params added to `generate()`. `_skip_pipeline` flag bypasses extractor→stylist when `resume_from` is set. State saved to `{stem}_run/run_input.json` after stylist (fresh runs) and after each critic iteration. **Critique-first pre-pass**: when `resume_from` + `user_feedback` are both set and `last_image_path` exists on disk, the critic runs once on the existing image before the main loop — this ensures `user_feedback` is baked into the description before the visualizer generates a new image. `user_feedback` is injected into the critic's system prompt (as an override, not guidance) with a 2000-char cap; restored via `finally` block after each call. Caller-supplied `caption`/`image_type` take precedence over stored state on resume.

`server.py`: `resume_from` and `user_feedback` exposed on `generate_proposal_image` MCP tool.

`critic.py`: Fixed markdown fence stripping when closing fence is absent (truncated response); raised `max_output_tokens` 3000→8192; added partial JSON extraction fallback to recover score even when `refined_description` is truncated.

`.gitignore`: Added `output_run/` and `*_run/` to prevent run state directories from being committed.

---

## Item 7 — Branding Configuration (Done)

*Completed 2026-03-06. PR #3 merged to main.*

Named brand profiles in `config.py` (`BRAND_PROFILES` dict). Stylist prompt uses a `{brand_section}` placeholder populated at call time. `brand` param threaded through server → pipeline → stylist. `save_artifacts` defaulted to `True`.

**Files changed**: `config.py`, `prompts/stylist.md`, `agents/stylist.py`, `pipeline.py`, `server.py`, `pyproject.toml`
**Tests**: `tests/test_branding.py` — 10 tests covering brand injection and validation
**Profiles**: `"default"` (navy/teal/orange gov-defense), `"adhoc"` (green/ocean, sourced from brand.adhoc.team)
**Adding new profiles**: Add a new entry to `BRAND_PROFILES` in `config.py` — no other changes required.

---

## Item 10 — Export Script: Session Files Named with PR Branch (Pending)

*Added 2026-03-06. Trivial — no design discussion needed.*

`scripts/export_pr_sessions.sh` currently names exported session files by session UUID alone. Update it to prefix the filename with the sanitized PR branch name (e.g. `feature-branding-configuration_64986e95.md`) so exports are identifiable at a glance.

**File to modify**: `scripts/export_pr_sessions.sh`

---

## Item 11 — Image-to-YAML/JSON Structured Diagram Export (Needs Discussion)

*Added 2026-03-06. No plan yet — needs a design conversation first.*

After each Critic iteration, translate the generated PNG into a structured representation of the diagram (elements, connectors, layout, colors) and append it to `iter_N_critique.json`. Goal: structured output that can be imported into other tools (diagramming apps, design systems, etc.).

**Open questions to discuss before planning**:
- Which agent does the translation — Critic (already sees the image) or a new dedicated agent?
- What schema to use — mirror the Stylist output format, or define a new element/connector model?
- YAML or JSON? (JSON is already used for critique files; YAML is more human-readable)
- Should this be opt-in (flag) or always-on when `save_artifacts=True`?

---

## Item 8 — Versioning & Change Management (Needs Discussion)

*Added 2026-03-06. No plan yet — needs a design conversation first.*

The project has no versioning scheme, no changelog, and no mechanism to notify users of updates. This item is about establishing that infrastructure — how versions are assigned, how changes are documented, and how people who have installed the MCP server find out when something new is available.

**Open questions to discuss before planning**:
- What versioning scheme fits — semver, calver, something else?
- Where does the changelog live and who maintains it — auto-generated from commits, manually curated, or both?
- What does "notifying users of updates" mean in the context of an MCP server — is this a VS Code notification, a README badge, something in the tool's output, or an out-of-band channel?
- Is this purely documentation/process, or does it require tooling changes (e.g. a `--version` flag, a version endpoint)?

---

## Item 9 — User-Specified Aspect Ratio (Needs Discussion)

*Added 2026-03-06. No plan yet — needs a design conversation first.*

Item 3 (done) gave the Planner the ability to recommend an aspect ratio, which is then used by the Visualizer. This item is about whether callers should also be able to override that recommendation — telling the tool exactly what aspect ratio to produce rather than letting the model decide.

**Open questions to discuss before planning**:
- When would a caller know better than the model? (e.g. a specific slide template or document layout)
- Should user-specified ratio hard-override the planner's recommendation, or should the planner still see it as a hint?
- Is this a tool parameter on `generate_proposal_image`, a config option, or something the caption/context should express naturally?
- Are there aspect ratios the visualizer model can't reliably produce that we should warn about?

---

## Item 12 — Generate Diagram: Optimizer Concurrent Sub-calls (Done)

*Added 2026-03-09. Completed 2026-03-10.*

Use the Paper Banana pipeline to generate a process diagram illustrating the Optimizer agent's two concurrent `asyncio.gather` flash calls — the Context Enricher and Caption Sharpener running in parallel and merging results before passing downstream.

**Source material**: Diagram 4 in `docs/diagrams/pipeline-flow.md`.

**Suggested caption**: *"Process flow diagram showing the Paper Banana Optimizer agent: two concurrent gemini-2.5-flash calls — Context Enricher restructuring proposal text into actor/flow/decision format, and Caption Sharpener converting vague intent into a precise visual specification — running in parallel via asyncio.gather and merging results."*

**Suggested output**: `output/pipeline_optimizer_concurrent.png`

---

## Item 13 — Generate Diagram: Run State Persistence (Done)

*Added 2026-03-09. Completed 2026-03-10.*

Use the Paper Banana pipeline to generate a process diagram illustrating run state persistence — what fields are saved to `run_input.json`, at what points in the pipeline they are written (after Stylist at iteration_count=0, after each Critic evaluation), and how `load_run_state` restores them when a resume is requested.

**Source material**: Diagram 5 in `docs/diagrams/pipeline-flow.md`.

**Suggested caption**: *"Process flow diagram showing Paper Banana run state persistence: RunState fields written to {stem}_run/run_input.json after Stylist completes and updated after each Critic iteration, with load_run_state restoring all fields — source_context, caption, image_type, last_description, last_image_path, aspect_ratio, run_id, iteration_count — on resume."*

**Suggested output**: `output/pipeline_run_state.png`

---

## Item 9 — User-Specified Aspect Ratio (Done)

*Added 2026-03-06. Completed 2026-03-10.*

Adds a caller-specified `aspect_ratio` parameter that threads through the full stack. The Planner treats it as a soft hint; the pipeline hard-overrides the Planner's recommendation when a non-empty value is provided.

**Files modified**:

- `src/paper_banana/prompts/planner.md`: Added a "Preferred Aspect Ratio" section instructing the model to honor a `Preferred aspect ratio:` line in the input as a strong preference, while still emitting its chosen ratio on the final `Aspect-Ratio:` line.

- `src/paper_banana/agents/planner.py`: Added `aspect_ratio_hint: str = ""` parameter to `plan()`. When non-empty, prepends `f"Preferred aspect ratio: {aspect_ratio_hint}\n\n"` to the user message text.

- `src/paper_banana/pipeline.py`: Added `aspect_ratio: str = ""` to `generate()`. Passes `aspect_ratio_hint=aspect_ratio` to `planner.plan()`. Computes `effective_ratio = aspect_ratio if aspect_ratio else planner_ratio` on the fresh-run path. On the resume path, caller's `aspect_ratio` overrides the saved state's `aspect_ratio` (consistent with `caption`/`image_type` override behavior). `effective_ratio` is used in all `RunState` saves and `visualizer.generate()` / `schema_extractor.extract()` calls.

- `src/paper_banana/server.py`: Added `aspect_ratio: str = ""` to `generate_proposal_image()`. Validates against `ALLOWED_RATIOS = {"", "16:9", "4:3", "1:1", "3:4"}` and returns an error string for invalid values. Passes `aspect_ratio` through to `pipeline.generate()`.

**Allowed values**: `""` (empty = auto, Planner decides), `"16:9"`, `"4:3"`, `"1:1"`, `"3:4"`.
