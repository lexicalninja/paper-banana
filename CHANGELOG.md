# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **User-Specified Aspect Ratio** — `aspect_ratio` parameter on `generate_proposal_image` and pipeline; soft hint injected into Planner prompt, hard override at pipeline level; validated against allowed values (`16:9`, `4:3`, `1:1`, `3:4`); caller's value takes precedence over saved `RunState` on resume
- **`mlst` brand profile** — purple/blue palette (`#73628A` primary, `#3FA7D6` data connectors, `#FE5F55` emphasis); now the default value of the `brand` parameter
- **`.gitignore`** — was absent; covers virtualenvs, bytecode, `.env`, `.DS_Store`, and pipeline run/artifact output

### Changed
- **Model refresh** — the Gemini 2.5 generation was retired for new API projects. Flash-tier agents (Extractor, Optimizer, Classifier, Retriever, SchemaExtractor) moved to `gemini-3.6-flash`; Planner and Stylist to `gemini-3.1-pro-preview`; Visualizer to GA `gemini-3-pro-image`; Critic to `gemini-3.6-flash`, preserving the different-model-family anti-bias property
- **Token budgets** — Gemini 3.x thinking tokens draw from `max_output_tokens`, which silently truncated short structured responses. Classifier pins `thinking_level="minimal"` (10 → 64 tokens), Retriever pins `"low"` (200 → 512), Optimizer caption call 1024 → 4096, Planner 2048 → 8192, Stylist 3000 → 8192
- **README diagrams** — all five pipeline diagrams regenerated under the `mlst` brand
- **Repository URLs** — corrected to `lexicalninja/paper-banana` across README, installers, `pyproject.toml`, and `manifest.json`

### Removed
- **Prior second brand profile** — replaced by `mlst`
- **`proposal.md`** — client proposal document removed from the repository and purged from git history
- **`docs/sessions/*.md`** — committed lore session exports removed

## [0.1.0] - 2026-03-09

### Added
- **Multimodal Planner** — reference images attached to planner as `Part.from_bytes()` for VLM few-shot; follows same pattern as `critic.py`; skips missing images gracefully
- **InputOptimizer Agent** — two concurrent `gemini-2.5-flash` calls (context enricher + caption sharpener) pre-process source text and caption before classification via `asyncio.gather()`
- **Aspect Ratio** — planner recommends aspect ratio (`16:9`, `4:3`, `1:1`, `3:4`) via `Aspect-Ratio:` suffix in response; threaded through pipeline to visualizer as render instruction
- **Artifact Preservation** — `save_artifacts=True` saves per-iteration PNG and critique JSON to `{stem}_artifacts/` alongside final output
- **Retriever Temperature** — raised from 0.0 to 0.3 in `agents/retriever.py` for more varied example scoring
- **Run Resume** — `resume_from` + `user_feedback` params on `generate_proposal_image` and pipeline; critique-first pre-pass bakes feedback into description before visualizer generates; run state persisted to `{stem}_run/run_input.json`
- **Branding Configuration** — named brand profiles in `config.py`; `brand` param on `generate_proposal_image`; stylist prompt populated at call time from `BRAND_PROFILES`
- **Versioning & Change Management** — `get_version` MCP tool returns installed package version; background daemon thread on startup fetches `origin/main` and warns if local repo is behind
- **`export_schema` parameter** on `generate_proposal_image` — extracts structured diagram schema (elements, connectors, layout) from each iteration's image and merges it into the critique JSON as `diagram_schema`

[Unreleased]: https://github.com/lexicalninja/paper-banana/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/lexicalninja/paper-banana/releases/tag/v0.1.0
