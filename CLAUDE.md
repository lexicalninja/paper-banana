# Paper Banana — Project Context

Multiagent MCP server that generates process diagrams and CONOPS visuals for government/defense proposals using the Paper Banana framework (arXiv:2601.23265).

## Key Constraints
- **Gemini API only** — company billing is on Google. No Anthropic or OpenAI.
- **SDK**: `google-genai>=1.0` (the `google-generativeai` package was deprecated August 2025 — do not use it)
- **Distribution**: FastMCP Python server, installed in VS Code via `.mcp.json`

## Architecture

8-agent pipeline exposed as two MCP tools (`generate_proposal_image`, `add_example`):

```
source_file/context + caption
    → Extractor (if source_file provided)
    → Optimizer        gemini-3.6-flash       restructures context + sharpens caption (2 parallel calls)
    → Classifier       gemini-3.6-flash       process | conops
    → Retriever        gemini-3.6-flash       scores library examples, returns top-3
    → Planner          gemini-3.1-pro-preview structured visual description + aspect ratio (multimodal few-shot)
    → Stylist          gemini-3.1-pro-preview applies gov/defense aesthetic
    → [Visualizer ↔ Critic] × N iterations
         Visualizer    gemini-3-pro-image     generates PNG at recommended aspect ratio
         Critic        gemini-3.6-flash       scores (0-10), refines description
    → PNG saved to output_path
```

**Critic intentionally uses a different model family** (3.6 vs 3.1) to reduce self-review bias.
**Gemini 3.x thinking tokens draw from `max_output_tokens`** — short structured-output agents
(classifier, retriever) pin `thinking_level` and need token headroom or responses come back empty.
**Early exit** if Critic score ≥ 8.
**Planner returns aspect ratio** (`16:9`, `4:3`, `1:1`, `3:4`) threaded through to Visualizer.
**Optimizer runs first** — both context enricher and caption sharpener execute concurrently.
**`resume_from`** skips Extractor→Stylist; **`user_feedback`** is injected into the Critic as an override.

## File Structure

```
src/paper_banana/
├── server.py           MCP entry point (FastMCP)
├── pipeline.py         Agent orchestration
├── library.py          Thread-safe CRUD for examples/metadata.json
├── config.py           Model names, API key, directory paths
└── agents/
    ├── extractor.py    Pulls relevant section from a full document
    ├── optimizer.py    Enriches context + sharpens caption (2 concurrent flash calls)
    ├── classifier.py   process | conops binary classification
    ├── retriever.py    VLM-based example scoring (async parallel)
    ├── planner.py      Multimodal visual description synthesis + aspect ratio recommendation
    ├── stylist.py      Gov/defense aesthetic enhancement
    ├── visualizer.py   PNG generation at recommended aspect ratio
    └── critic.py       Multimodal evaluation + refined description

src/paper_banana/prompts/   System prompts for each agent (markdown)
    optimizer_context.md    Restructures proposal text into actor/flow/decision format
    optimizer_caption.md    Converts vague intent into precise visual specification
examples/
├── metadata.json           Example library (13 seeded examples)
└── images/                 Reference JPEGs (13 downloaded from paperbanana repo)
docs/
├── research/               Comparison reports, analysis
├── plans/                  Implementation roadmaps
└── sessions/               Lore session exports (auto-generated on PR)
scripts/
├── seed_library.py         Seeds example library from paperbanana reference set
└── export_pr_sessions.sh   Exports lore sessions for all PR commits → docs/sessions/
```

## Style Guide (gov/defense aesthetic)
- **Colors**: Navy `#1B3A6B`, White `#FFFFFF`, Gray `#6B7280`, Light Gray `#F3F4F6`, Orange `#C2410C`, Teal `#0D9488`
- **Shapes**: Rounded rects (process steps), diamonds (decisions), hexagons (systems), circles (actors)
- **Connectors**: 2px solid navy (flow), 1.5px dashed teal (data), 1px dotted gray (comms)
- **Process**: left-to-right. **CONOPS**: top-to-bottom hierarchical.

## Example Library
- 13 seeded examples downloaded from `llmsresearch/paperbanana` reference set
- Each record includes `source_context` for richer retrieval scoring
- Grows via `add_example` MCP tool
- Re-seed anytime: `python scripts/seed_library.py`

## Known Improvements
See `docs/plans/improvements-roadmap.md` for full detail.

**Completed (2026-03-06)**:
1. ~~**Retriever temperature**~~ — raised from 0.0 → 0.3 (`retriever.py`)
2. ~~**Multimodal Planner**~~ — reference images now attached as `Part.from_bytes()` alongside text few-shot (`planner.py`)
3. ~~**Aspect Ratio**~~ — planner recommends ratio, threaded through to visualizer; fallback `16:9` (`planner.py`, `pipeline.py`, `visualizer.py`, `prompts/planner.md`)
4. ~~**InputOptimizer Agent**~~ — new `optimizer.py` runs two concurrent flash calls before classifier; context enricher + caption sharpener (`optimizer.py`, `prompts/optimizer_context.md`, `prompts/optimizer_caption.md`, `pipeline.py`)
5. ~~**Artifact Preservation**~~ — `save_artifacts=True` on `generate_proposal_image` saves per-iteration PNG + critique JSON to `{stem}_artifacts/` (`pipeline.py`, `server.py`)

**Completed (2026-03-09)**:
6. ~~**Run Resume**~~ — `resume_from` + `user_feedback` params on pipeline and MCP tool. Critique-first pre-pass ensures feedback is baked into description before visualizer generates. State persisted to `{stem}_run/run_input.json`.
7. ~~**Branding Configuration**~~ — named brand profiles (`default`, `mlst`) in `config.py`; `brand` param on `generate_proposal_image`.

**Completed (2026-03-10)**:
8. ~~**Versioning & Change Management**~~ — `CHANGELOG.md` (keepachangelog format, backfilled sprints 1–3); `get_version` MCP tool via `importlib.metadata`; background daemon thread on startup checks `git fetch origin` + `rev-list HEAD..origin/main` and warns if behind.

## Workflow
- **Lore** is installed and running (`lore daemon status`). Sessions auto-capture.
- `lore hooks` are installed — sessions auto-link to commits on `git commit`.
- `auto_link: true` — sessions link automatically at ≥0.7 confidence.
- **Before creating a PR**: `scripts/export_pr_sessions.sh` runs automatically via `.claude/settings.json` PreToolUse hook on `gh pr create`.

## User Preferences
- Short, concise responses
- No emojis
- Don't over-engineer — minimum complexity for the current task
