# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **User-Specified Aspect Ratio** — `aspect_ratio` parameter on `generate_proposal_image` and pipeline; soft hint injected into Planner prompt, hard override at pipeline level; validated against allowed values (`16:9`, `4:3`, `1:1`, `3:4`); caller's value takes precedence over saved `RunState` on resume

## [0.1.0] - 2026-03-09

### Added
- **Multimodal Planner** — reference images attached to planner as `Part.from_bytes()` for VLM few-shot; follows same pattern as `critic.py`; skips missing images gracefully
- **InputOptimizer Agent** — two concurrent `gemini-2.5-flash` calls (context enricher + caption sharpener) pre-process source text and caption before classification via `asyncio.gather()`
- **Aspect Ratio** — planner recommends aspect ratio (`16:9`, `4:3`, `1:1`, `3:4`) via `Aspect-Ratio:` suffix in response; threaded through pipeline to visualizer as render instruction
- **Artifact Preservation** — `save_artifacts=True` saves per-iteration PNG and critique JSON to `{stem}_artifacts/` alongside final output
- **Retriever Temperature** — raised from 0.0 to 0.3 in `agents/retriever.py` for more varied example scoring
- **Run Resume** — `resume_from` + `user_feedback` params on `generate_proposal_image` and pipeline; critique-first pre-pass bakes feedback into description before visualizer generates; run state persisted to `{stem}_run/run_input.json`
- **Branding Configuration** — named brand profiles (`default`, `adhoc`) in `config.py`; `brand` param on `generate_proposal_image`; stylist prompt populated at call time from `BRAND_PROFILES`
- **Versioning & Change Management** — `get_version` MCP tool returns installed package version; background daemon thread on startup fetches `origin/main` and warns if local repo is behind
- **`export_schema` parameter** on `generate_proposal_image` — extracts structured diagram schema (elements, connectors, layout) from each iteration's image and merges it into the critique JSON as `diagram_schema`

[Unreleased]: https://github.com/adhocteam/paper-banana/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/adhocteam/paper-banana/releases/tag/v0.1.0
