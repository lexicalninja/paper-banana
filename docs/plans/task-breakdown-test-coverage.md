# Task Breakdown: Comprehensive Test Coverage
**Branch:** `feature/test-coverage`
**Spec Source:** Inline specification — add tests covering ~85% of untested public API

---

## Overview

22 tests currently pass across two files (`test_branding.py`, `test_resume.py`). This breakdown adds **13 tasks** producing **6 new test files** that cover `ExampleLibrary`, all 8 agents (individually), `config.py`, `server.py`, and the pipeline fresh-run path. All tasks target the same `feature/test-coverage` branch with one logical commit per task.

All tests follow established patterns from the existing suite:
- `AsyncMock` / `MagicMock` — no real Gemini API calls
- `asyncio_mode = "auto"` already configured in `pyproject.toml`
- Patch at import level (e.g., `patch("paper_banana.pipeline.ClassifierAgent")`)
- `tmp_path` for file I/O
- Class-based test structure with descriptive method names

---

## Task Summary

| Category | Count |
|---|---|
| Infrastructure | 1 |
| Implementation (Test) | 12 |
| **Total** | **13** |

| Complexity | Count |
|---|---|
| Low | 5 |
| Medium | 6 |
| High | 2 |

---

## Task List

---

### TASK-001: Create `feature/test-coverage` branch

- **Type:** Infrastructure
- **Complexity:** Low
- **Dependencies:** None
- **Can Run In Parallel With:** Nothing — all other tasks depend on this
- **Description:** Create the working branch from `main`. Verify the existing 22 tests pass on the new branch before any new work begins.
- **Acceptance Criteria:**
  - Branch `feature/test-coverage` exists and is checked out
  - `pytest` runs cleanly: 22 passed, 0 failures, 0 errors
  - No existing test files modified
- **Testing Requirements:** Run `pytest` to confirm baseline green
- **Documentation Requirements:** None
- **Branch Strategy:** `git checkout -b feature/test-coverage main`
- **Files Affected:** None (branch creation only)

---

### TASK-002: ExampleLibrary unit tests (`tests/test_library.py`)

- **Type:** Implementation (Test)
- **Complexity:** Medium
- **Dependencies:** TASK-001
- **Can Run In Parallel With:** TASK-003, TASK-004, TASK-005, TASK-006, TASK-007, TASK-008, TASK-009, TASK-010, TASK-011
- **Description:** Create `tests/test_library.py` with a single test class `TestExampleLibrary` covering all public methods of `ExampleLibrary` in `library.py`. Use `tmp_path` to construct an isolated `ExampleLibrary(metadata_path=tmp_path / "metadata.json")` for every test — never write to the real `examples/` directory.

  **Methods to cover:**

  `add_example()`:
  - Returns a non-empty UUID string
  - Record is persisted to `metadata.json` with all expected fields (`id`, `description`, `caption`, `image_path`, `image_type`, `source_context`, `added_at`)
  - `image_type="process"` accepted; `image_type="conops"` accepted
  - Invalid `image_type` (e.g., `"diagram"`) raises `ValueError`
  - `added_at` is a valid ISO 8601 UTC string

  `get_all()`:
  - Returns empty list when library is empty
  - Returns all records after adds
  - `image_path` values in returned records are resolved to absolute paths (not raw stored values)

  `get_by_type()`:
  - Returns only `"process"` records when called with `"process"`
  - Returns only `"conops"` records when called with `"conops"`
  - Returns empty list when no records of that type exist

  `get_by_id()`:
  - Returns the matching record dict for a known ID
  - Returns `None` for an unknown ID

  `remove_example()`:
  - Returns `True` and record is absent from `get_all()` after removal
  - Returns `False` for an unknown ID
  - `get_all()` still returns remaining records after partial removal

  **Thread safety:**
  - 10 concurrent threads each calling `add_example()` results in exactly 10 records (no lost writes, no duplicates)
  - Use `threading.Thread` + `threading.Barrier` to maximise contention

  **Corrupt / missing metadata:**
  - Constructing `ExampleLibrary` when `metadata_path` points to a file containing invalid JSON does not raise at import time but raises (or returns `[]`) on first read — verify the behaviour and test it
  - Missing metadata file is treated as empty library (no exception)

- **Acceptance Criteria:**
  - All methods covered by at least one happy-path test and one edge-case test
  - Thread-safety test passes reliably (run via `pytest -x` at least once locally)
  - No writes to the real `examples/` directory
  - All new tests pass (`pytest tests/test_library.py`)
- **Testing Requirements:** All tests within the new file; no external fixtures needed
- **Documentation Requirements:** Module-level docstring in the test file describing scope
- **Branch Strategy:** Single commit on `feature/test-coverage` — `git commit -m "test: ExampleLibrary unit tests"`
- **Files Affected:** `tests/test_library.py` (new)

---

### TASK-003: ClassifierAgent unit tests (`tests/test_agents.py` — Classifier section)

- **Type:** Implementation (Test)
- **Complexity:** Low
- **Dependencies:** TASK-001
- **Can Run In Parallel With:** TASK-002, TASK-004, TASK-005, TASK-006, TASK-007, TASK-008, TASK-009, TASK-010, TASK-011
- **Description:** Create `tests/test_agents.py` and add class `TestClassifierAgent`. All Gemini calls mocked via `AsyncMock` on the `genai.Client` instance stored at `agent._client` (mirror the pattern in `test_branding.py` — patch `google.generativeai` or mock the client directly depending on what `ClassifierAgent.__init__` instantiates).

  **Tests:**
  - `test_returns_process_for_process_context()` — mock returns `"process"` text; assert `classify()` returns `"process"`
  - `test_returns_conops_for_conops_context()` — mock returns `"conops"` text; assert `classify()` returns `"conops"`
  - `test_response_trimmed_and_lowercased()` — mock returns `" PROCESS \n"`; result is `"process"`
  - `test_uses_correct_model()` — after `classify()`, inspect the model name passed to Gemini and assert it equals `config.MODEL_CLASSIFIER`
  - `test_loads_prompt_file()` — assert that the classifier reads from a `.md` file under `config.PROMPTS_DIR` (check that a `Path` object referencing a `*.md` file is opened at some point, or assert `agent._system_prompt` is non-empty)

- **Acceptance Criteria:**
  - 5 tests, all passing
  - No real Gemini calls made
- **Testing Requirements:** All tests within `TestClassifierAgent` class in `tests/test_agents.py`
- **Documentation Requirements:** Class-level docstring
- **Branch Strategy:** Commit on `feature/test-coverage` — `git commit -m "test: ClassifierAgent unit tests"`
- **Files Affected:** `tests/test_agents.py` (new)

---

### TASK-004: ExtractorAgent unit tests (add to `tests/test_agents.py`)

- **Type:** Implementation (Test)
- **Complexity:** Low
- **Dependencies:** TASK-001 (TASK-003 logically first since it creates the file, but TASK-004 can be done in the same sitting)
- **Can Run In Parallel With:** TASK-002, TASK-003, TASK-005, TASK-006, TASK-007, TASK-008, TASK-009, TASK-010, TASK-011
- **Description:** Add class `TestExtractorAgent` to `tests/test_agents.py`.

  **Tests:**
  - `test_returns_non_empty_string()` — mock Gemini returns some text; assert `extract()` returns a non-empty string
  - `test_return_value_is_stripped()` — mock returns `"  extracted text  \n"`; assert result is `"extracted text"`
  - `test_uses_correct_model()` — assert model name equals `config.MODEL_EXTRACTOR`
  - `test_loads_prompt_file()` — assert `agent._system_prompt` (or equivalent) is non-empty after init
  - `test_source_file_content_passed_to_gemini()` — pass a small string as `source_context`; verify it appears in the Gemini call args (check `call_args`)

- **Acceptance Criteria:**
  - 5 tests, all passing
- **Testing Requirements:** All tests within `TestExtractorAgent`
- **Documentation Requirements:** Class-level docstring
- **Branch Strategy:** Commit on `feature/test-coverage` — `git commit -m "test: ExtractorAgent unit tests"`
- **Files Affected:** `tests/test_agents.py` (extend)

---

### TASK-005: InputOptimizerAgent unit tests (add to `tests/test_agents.py`)

- **Type:** Implementation (Test)
- **Complexity:** Medium
- **Dependencies:** TASK-001
- **Can Run In Parallel With:** TASK-002, TASK-003, TASK-004, TASK-006, TASK-007, TASK-008, TASK-009, TASK-010, TASK-011
- **Description:** Add class `TestInputOptimizerAgent` to `tests/test_agents.py`. `InputOptimizerAgent.optimize()` runs two Gemini calls concurrently via `asyncio.gather()` and returns a dict with `optimized_context` and `optimized_caption`.

  **Tests:**
  - `test_returns_dict_with_required_keys()` — mock two calls; assert return value is a dict with keys `"optimized_context"` and `"optimized_caption"`
  - `test_context_and_caption_values_are_strings()` — assert both values are non-empty strings
  - `test_uses_correct_model()` — assert model name equals `config.MODEL_OPTIMIZER`
  - `test_concurrent_calls_made()` — assert that `generate_content` (or equivalent) was called exactly twice (once for context, once for caption)
  - `test_optimized_context_derived_from_source_context()` — pass a known `source_context`; assert it appears somewhere in the call args of the context optimization call
  - `test_optimized_caption_derived_from_caption()` — pass a known `caption`; assert it appears somewhere in the call args of the caption optimization call

- **Acceptance Criteria:**
  - 6 tests, all passing
  - Concurrency test verifies two Gemini calls were made (not one)
- **Testing Requirements:** All tests within `TestInputOptimizerAgent`
- **Documentation Requirements:** Class-level docstring
- **Branch Strategy:** Commit — `git commit -m "test: InputOptimizerAgent unit tests"`
- **Files Affected:** `tests/test_agents.py` (extend)

---

### TASK-006: PlannerAgent unit tests (add to `tests/test_agents.py`)

- **Type:** Implementation (Test)
- **Complexity:** Medium
- **Dependencies:** TASK-001
- **Can Run In Parallel With:** TASK-002, TASK-003, TASK-004, TASK-005, TASK-007, TASK-008, TASK-009, TASK-010, TASK-011
- **Description:** Add class `TestPlannerAgent` to `tests/test_agents.py`. `PlannerAgent.plan()` returns a `(description_str, aspect_ratio_str)` tuple. It reads image bytes for few-shot examples and parses `Aspect-Ratio: \d+:\d+` from the response via regex.

  **Tests:**
  - `test_returns_tuple_of_two_strings()` — assert return value is a tuple of exactly 2 strings
  - `test_description_is_non_empty()` — assert first element is a non-empty string
  - `test_aspect_ratio_parsed_from_response()` — mock response contains `"Aspect-Ratio: 4:3"`; assert second element is `"4:3"`
  - `test_aspect_ratio_defaults_to_16_9_when_absent()` — mock response contains no `Aspect-Ratio:` line; assert second element is `"16:9"`
  - `test_uses_correct_model()` — assert model name equals `config.MODEL_PLANNER`
  - `test_few_shot_examples_attached()` — provide a `library` mock whose `get_by_type()` returns 1-2 fake example dicts; assert Gemini call args contain multimodal content (i.e., more than just a text string)

- **Acceptance Criteria:**
  - 6 tests, all passing
  - Aspect-ratio regex parsing covered for both match and no-match cases
- **Testing Requirements:** All tests within `TestPlannerAgent`
- **Documentation Requirements:** Class-level docstring
- **Branch Strategy:** Commit — `git commit -m "test: PlannerAgent unit tests"`
- **Files Affected:** `tests/test_agents.py` (extend)

---

### TASK-007: RetrieverAgent unit tests (add to `tests/test_agents.py`)

- **Type:** Implementation (Test)
- **Complexity:** Medium
- **Dependencies:** TASK-001
- **Can Run In Parallel With:** TASK-002, TASK-003, TASK-004, TASK-005, TASK-006, TASK-008, TASK-009, TASK-010, TASK-011
- **Description:** Add class `TestRetrieverAgent` to `tests/test_agents.py`. `RetrieverAgent.retrieve()` scores each example concurrently, sorts by score descending, and respects `top_n`. It falls back to all example types if none match `image_type`.

  **Tests:**
  - `test_returns_list_of_dicts()` — mock library with 2 examples; assert return is a non-empty list of dicts
  - `test_each_result_has_score_key()` — assert every returned dict has a `"score"` key
  - `test_top_n_respected()` — library has 5 examples; `top_n=2`; assert len(result) <= 2
  - `test_sorted_by_score_descending()` — mock `_score()` to return varying scores; assert results are descending
  - `test_filters_by_image_type()` — library has 3 `"process"` and 2 `"conops"` examples; call with `image_type="process"`; assert only `"process"` examples are candidates (check `library.get_by_type` was called)
  - `test_fallback_to_all_when_type_empty()` — `library.get_by_type()` returns `[]`; assert `library.get_all()` is called as fallback
  - `test_empty_library_returns_empty_list()` — `library.get_all()` returns `[]`; assert result is `[]` without raising
  - `test_uses_correct_model()` — assert model name equals `config.MODEL_RETRIEVER`

- **Acceptance Criteria:**
  - 8 tests, all passing
  - Fallback path covered
  - Empty-library edge case covered
- **Testing Requirements:** All tests within `TestRetrieverAgent`
- **Documentation Requirements:** Class-level docstring
- **Branch Strategy:** Commit — `git commit -m "test: RetrieverAgent unit tests"`
- **Files Affected:** `tests/test_agents.py` (extend)

---

### TASK-008: CriticAgent unit tests (add to `tests/test_agents.py`)

- **Type:** Implementation (Test)
- **Complexity:** Medium
- **Dependencies:** TASK-001
- **Can Run In Parallel With:** TASK-002, TASK-003, TASK-004, TASK-005, TASK-006, TASK-007, TASK-009, TASK-010, TASK-011
- **Description:** Add class `TestCriticAgent` to `tests/test_agents.py`. `CriticAgent.critique()` returns a dict with `score`, `issues`, and `refined_description`. It has defensive JSON parsing with regex fallback when full JSON parse fails.

  **Tests:**
  - `test_returns_dict_with_required_keys()` — mock clean JSON response; assert keys `"score"`, `"issues"`, `"refined_description"` all present
  - `test_score_is_numeric()` — assert `result["score"]` is an `int` or `float`
  - `test_issues_is_list()` — assert `result["issues"]` is a `list`
  - `test_refined_description_is_string()` — assert `result["refined_description"]` is a non-empty string
  - `test_json_in_markdown_fence_parsed()` — mock response wraps JSON in ` ```json ... ``` ` fence; assert parsing succeeds
  - `test_partial_extraction_fallback()` — mock response is malformed JSON but contains `"score": 6` as plain text; assert `result["score"]` is `6` (or a sensible default) and no exception raised
  - `test_uses_correct_model()` — assert model name equals `config.MODEL_CRITIC`
  - `test_image_bytes_passed_to_gemini()` — provide a small bytes object as image; assert Gemini call args include image data

- **Acceptance Criteria:**
  - 8 tests, all passing
  - Both JSON-fence path and regex-fallback path covered
- **Testing Requirements:** All tests within `TestCriticAgent`
- **Documentation Requirements:** Class-level docstring
- **Branch Strategy:** Commit — `git commit -m "test: CriticAgent unit tests"`
- **Files Affected:** `tests/test_agents.py` (extend)

---

### TASK-009: VisualizerAgent unit tests (add to `tests/test_agents.py`)

- **Type:** Implementation (Test)
- **Complexity:** Medium
- **Dependencies:** TASK-001
- **Can Run In Parallel With:** TASK-002, TASK-003, TASK-004, TASK-005, TASK-006, TASK-007, TASK-008, TASK-010, TASK-011
- **Description:** Add class `TestVisualizerAgent` to `tests/test_agents.py`. `VisualizerAgent.generate()` calls Gemini with `response_modalities=["IMAGE", "TEXT"]`, extracts image bytes from the first candidate's parts, creates parent dirs, and writes a PNG. Use `tmp_path` for output path.

  **Tests:**
  - `test_returns_absolute_path_string()` — mock a valid image response; assert return value is an absolute path string (use `os.path.isabs()`)
  - `test_output_file_created()` — assert the file at the returned path actually exists on disk
  - `test_output_dir_created_if_missing()` — pass `output_path=str(tmp_path / "subdir" / "output.png")`; assert `subdir/` is created
  - `test_base64_image_data_decoded()` — mock response returns a base64-encoded string instead of raw bytes; assert file is written correctly (non-zero size)
  - `test_no_candidates_raises_runtime_error()` — mock response has empty `candidates`; assert `RuntimeError` raised
  - `test_no_image_part_raises_runtime_error()` — mock response candidate has only text parts; assert `RuntimeError` raised
  - `test_uses_correct_model()` — assert model name equals `config.MODEL_VISUALIZER`
  - `test_aspect_ratio_prepended_to_prompt()` — pass `aspect_ratio="4:3"`; assert `"4:3"` appears in the text passed to Gemini

- **Acceptance Criteria:**
  - 8 tests, all passing
  - Both bytes and base64 image data paths covered
  - Both `RuntimeError` paths covered
- **Testing Requirements:** All tests within `TestVisualizerAgent`; use `tmp_path` for file output
- **Documentation Requirements:** Class-level docstring
- **Branch Strategy:** Commit — `git commit -m "test: VisualizerAgent unit tests"`
- **Files Affected:** `tests/test_agents.py` (extend)

---

### TASK-010: SchemaExtractorAgent unit tests (add to `tests/test_agents.py`)

- **Type:** Implementation (Test)
- **Complexity:** Low
- **Dependencies:** TASK-001
- **Can Run In Parallel With:** TASK-002, TASK-003, TASK-004, TASK-005, TASK-006, TASK-007, TASK-008, TASK-009, TASK-011
- **Description:** Add class `TestSchemaExtractorAgent` to `tests/test_agents.py`. `SchemaExtractorAgent.extract()` uses Gemini structured output (`response_schema`) and returns a dict with `elements`, `connectors`, `layout`, and `aspect_ratio`. Returns a default empty schema on parse failure.

  **Tests:**
  - `test_returns_dict_with_required_keys()` — mock structured JSON response; assert keys `"elements"`, `"connectors"`, `"layout"`, `"aspect_ratio"` all present
  - `test_elements_is_list()` — assert `result["elements"]` is a list
  - `test_connectors_is_list()` — assert `result["connectors"]` is a list
  - `test_returns_default_schema_on_parse_failure()` — mock response raises `json.JSONDecodeError`; assert returned dict has `"elements": []` and `"connectors": []` (no exception raised)
  - `test_uses_correct_model()` — assert model name equals `config.MODEL_SCHEMA_EXTRACTOR`
  - `test_image_bytes_passed_to_gemini()` — provide `b"fake_image_bytes"`; assert Gemini call args contain the image bytes

- **Acceptance Criteria:**
  - 6 tests, all passing
  - Parse-failure fallback path covered
- **Testing Requirements:** All tests within `TestSchemaExtractorAgent`
- **Documentation Requirements:** Class-level docstring
- **Branch Strategy:** Commit — `git commit -m "test: SchemaExtractorAgent unit tests"`
- **Files Affected:** `tests/test_agents.py` (extend)

---

### TASK-011: Config and constants tests (`tests/test_config.py`)

- **Type:** Implementation (Test)
- **Complexity:** Low
- **Dependencies:** TASK-001
- **Can Run In Parallel With:** TASK-002, TASK-003, TASK-004, TASK-005, TASK-006, TASK-007, TASK-008, TASK-009, TASK-010
- **Description:** Create `tests/test_config.py` with two classes: `TestBrandProfiles` and `TestDerivedConstants`. No mocking needed — these are pure data-shape assertions.

  **`TestBrandProfiles`:**
  - `test_both_brands_present()` — assert `"default"` and `"adhoc"` in `BRAND_PROFILES`
  - `test_required_keys_in_default_brand()` — assert all of `["name", "primary", "secondary", "box_fill", "data_connector", "emphasis", "background", "surface", "body_text", "typography", "flow_connector", "comms_connector", "color_section", "connector_section", "typography_section", "background_note"]` present in `BRAND_PROFILES["default"]`
  - `test_required_keys_in_adhoc_brand()` — same key set for `"adhoc"`
  - `test_color_values_are_hex_strings()` — assert `primary`, `secondary`, `box_fill`, `data_connector`, `emphasis`, `background`, `surface` all start with `"#"` for both brands
  - `test_section_values_are_non_empty_strings()` — assert `color_section`, `connector_section`, `typography_section`, `background_note` are all non-empty strings
  - `test_brand_names_are_human_readable()` — assert `BRAND_PROFILES["adhoc"]["name"]` and `BRAND_PROFILES["default"]["name"]` are non-empty strings

  **`TestDerivedConstants`:**
  - `test_valid_brands_is_set()` — assert `isinstance(config.VALID_BRANDS, set)`
  - `test_valid_brands_derived_from_brand_profiles()` — assert `config.VALID_BRANDS == set(config.BRAND_PROFILES.keys())`
  - `test_default_iterations_positive_int()` — assert `config.DEFAULT_ITERATIONS > 0`
  - `test_retriever_top_n_positive_int()` — assert `config.RETRIEVER_TOP_N > 0`
  - `test_model_names_are_non_empty_strings()` — iterate all `MODEL_*` constants; assert each is a non-empty string
  - `test_prompts_dir_exists()` — assert `config.PROMPTS_DIR.is_dir()`
  - `test_examples_dir_exists()` — assert `config.EXAMPLES_DIR.is_dir()`

- **Acceptance Criteria:**
  - 13 tests, all passing
  - No mocking required
  - Covers both brand profiles exhaustively
- **Testing Requirements:** All tests within the new file
- **Documentation Requirements:** Module-level docstring
- **Branch Strategy:** Commit — `git commit -m "test: config constants and brand profiles tests"`
- **Files Affected:** `tests/test_config.py` (new)

---

### TASK-012: Server tool delegation tests (`tests/test_server.py`)

- **Type:** Implementation (Test)
- **Complexity:** Low
- **Dependencies:** TASK-001
- **Can Run In Parallel With:** TASK-002, TASK-003, TASK-004, TASK-005, TASK-006, TASK-007, TASK-008, TASK-009, TASK-010, TASK-011
- **Description:** Create `tests/test_server.py` with class `TestServer`. The server uses lazy singleton init (`_get_pipeline()`, `_get_library()`) and delegates to `ProposalImagePipeline.generate()` and `ExampleLibrary` methods. Mock both singletons to avoid file I/O and Gemini calls.

  **Tests:**

  `_get_pipeline()` / `_get_library()` lazy init:
  - `test_pipeline_initialized_on_first_call()` — patch `_pipeline` as `None`; call `_get_pipeline()`; assert result is a `ProposalImagePipeline` instance
  - `test_library_initialized_on_first_call()` — same pattern for `_library` / `ExampleLibrary`
  - `test_pipeline_singleton_not_recreated()` — call `_get_pipeline()` twice; assert same object returned both times (identity check)

  `generate_proposal_image` tool:
  - `test_generate_delegates_to_pipeline()` — patch `_get_pipeline()` to return a `MagicMock`; call `generate_proposal_image(caption="test")`; assert `pipeline.generate` was awaited with `caption="test"`
  - `test_generate_passes_all_kwargs()` — pass several optional kwargs (e.g., `brand="default"`, `iterations=2`); assert they are forwarded correctly
  - `test_generate_missing_api_key_raises()` — patch `config.GOOGLE_API_KEY` to `""`; assert calling `generate_proposal_image()` raises a `ValueError` or `RuntimeError` with a message referencing `GOOGLE_API_KEY` (test the guard the pipeline has before first use)

  `add_example` / `remove_example` / `list_examples` tools:
  - `test_add_example_delegates_to_library()` — mock `_get_library()`; call `add_example(...)`; assert `library.add_example` called
  - `test_remove_example_delegates_to_library()` — assert `library.remove_example` called with the supplied ID
  - `test_list_examples_delegates_to_library()` — assert `library.get_all()` called and result forwarded

- **Acceptance Criteria:**
  - 9 tests, all passing
  - No real file I/O or Gemini calls
  - Singleton and delegation patterns both covered
- **Testing Requirements:** All tests within `TestServer`
- **Documentation Requirements:** Module-level docstring
- **Branch Strategy:** Commit — `git commit -m "test: server tool delegation tests"`
- **Files Affected:** `tests/test_server.py` (new)

---

### TASK-013: Pipeline fresh-run integration tests (`tests/test_pipeline_fresh.py`)

- **Type:** Implementation (Test)
- **Complexity:** High
- **Dependencies:** TASK-001 (TASK-003 through TASK-010 should be done first to build familiarity with agent mock patterns — not a hard code dependency, just recommended ordering)
- **Can Run In Parallel With:** Nothing — do last; benefits from agent test familiarity
- **Description:** Create `tests/test_pipeline_fresh.py` with class `TestPipelineFreshRun`. Mirror the fixture/helper approach from `test_resume.py`:
  - A `pipeline()` fixture that patches all 9 agent constructors (`ExtractorAgent`, `InputOptimizerAgent`, `ClassifierAgent`, `RetrieverAgent`, `PlannerAgent`, `StylistAgent`, `VisualizerAgent`, `CriticAgent`, `SchemaExtractorAgent`) at the `paper_banana.pipeline.*` import path
  - A `_wire_mocks(pipeline)` static helper that sets standard happy-path return values on all agent mocks

  **Standard mock return values for `_wire_mocks()`:**
  ```
  extractor.extract         → "extracted section text"
  optimizer.optimize        → {"optimized_context": "ctx", "optimized_caption": "cap"}
  classifier.classify       → "process"
  retriever.retrieve        → []
  planner.plan              → ("Visual description.", "16:9")
  stylist.stylize           → "Styled description."
  visualizer.generate       → str(tmp_path / "output.png")  (file must exist — write a tiny PNG)
  critic.critique           → {"score": 9, "issues": [], "refined_description": "Styled description."}
  schema_extractor.extract  → {"elements": [], "connectors": [], "layout": "", "aspect_ratio": "16:9"}
  ```

  **Orchestration / call-order tests:**
  - `test_fresh_run_calls_all_agents()` — call `pipeline.generate(caption="test", source_context="ctx")`; assert all 8 main agents called exactly once (schema_extractor may be skipped if `save_artifacts=False`)
  - `test_correct_agent_call_order()` — use `AsyncMock` side effects to record call timestamps; assert extractor called before optimizer, optimizer before planner, planner before stylist, stylist before visualizer, visualizer before critic
  - `test_generate_returns_string_path()` — assert return value is a string

  **Source routing:**
  - `test_source_file_triggers_extractor()` — call with `source_file="/some/path.docx"`, `source_context=""`; assert `extractor.extract` called
  - `test_source_context_skips_extractor()` — call with `source_context="ctx"`, `source_file=""`; assert `extractor.extract` NOT called

  **Image-type routing:**
  - `test_auto_image_type_triggers_classifier()` — call with `image_type="auto"`; assert `classifier.classify` called
  - `test_explicit_image_type_skips_classifier()` — call with `image_type="process"`; assert `classifier.classify` NOT called

  **Refinement loop:**
  - `test_score_gte_8_exits_loop_early()` — critic returns `{"score": 9, ...}`; call with `iterations=5`; assert visualizer called exactly once (loop exits after first iteration)
  - `test_score_lt_8_continues_loop()` — critic always returns `{"score": 5, ...}`; call with `iterations=3`; assert visualizer called exactly 3 times
  - `test_loop_uses_refined_description_on_next_iteration()` — critic returns `"refined_description": "New desc."`; on second visualizer call, assert the styled description passed is `"New desc."`

  **Artifact saving:**
  - `test_save_artifacts_creates_directory()` — call with `save_artifacts=True`, `output_path=str(tmp_path / "out.png")`; assert a directory named `out_run` (or `out_artifacts`) is created under `tmp_path`
  - `test_save_artifacts_writes_per_iteration_files()` — assert at least one PNG artifact and one JSON critique file written under the artifacts dir when `save_artifacts=True` and `iterations=2`

  **Run state persistence:**
  - `test_run_state_saved_after_upstream_agents()` — assert `run_input.json` exists on disk after `generate()` completes (check `tmp_path / "out_run" / "run_input.json"`)
  - `test_run_state_updated_after_each_iteration()` — call with `iterations=2`; load `run_input.json` after completion; assert `iteration_count == 2`

  **Input validation:**
  - `test_missing_source_raises_value_error()` — call with `caption=""`, `source_context=""`, `source_file=""`; assert `ValueError` raised
  - `test_unknown_brand_raises_value_error()` — already covered in `test_branding.py` but confirm fresh-run path also raises before any agent calls

- **Acceptance Criteria:**
  - 17 tests, all passing
  - All 5 routing branches covered (source_file/source_context, auto/explicit image_type)
  - Both loop-exit conditions covered (score ≥ 8 and exhausted iterations)
  - Artifact and run-state persistence tested with real `tmp_path` file-system assertions
  - No real Gemini calls
- **Testing Requirements:** All tests within `TestPipelineFreshRun`; uses `tmp_path` fixture for `output_path` and artifact directories
- **Documentation Requirements:** Module-level docstring; inline comments explaining mock wiring strategy
- **Branch Strategy:** Commit — `git commit -m "test: pipeline fresh-run integration tests"`
- **Files Affected:** `tests/test_pipeline_fresh.py` (new)

---

## Parallel Execution Groups

```
TASK-001  (branch setup — must complete first)
    │
    ├── Group 1 (all independent, run in parallel):
    │   ├── TASK-002  ExampleLibrary
    │   ├── TASK-003  ClassifierAgent    ┐
    │   ├── TASK-004  ExtractorAgent     │
    │   ├── TASK-005  InputOptimizerAgent│ all add to tests/test_agents.py
    │   ├── TASK-006  PlannerAgent       │ (serialize commits; content independent)
    │   ├── TASK-007  RetrieverAgent     │
    │   ├── TASK-008  CriticAgent        │
    │   ├── TASK-009  VisualizerAgent    │
    │   ├── TASK-010  SchemaExtractorAgent┘
    │   ├── TASK-011  Config tests
    │   └── TASK-012  Server tests
    │
    └── TASK-013  Pipeline fresh run (do last — benefits from Group 1 familiarity)
```

> **Note on `tests/test_agents.py`:** TASK-003 creates the file; TASK-004 through TASK-010 extend it. If multiple engineers work in parallel they should each create a named file (e.g., `test_agents_classifier.py`) and merge/consolidate into `test_agents.py` in a final integration commit, or work sequentially on the same branch.

---

## Critical Path

```
TASK-001 → (any one agent task, e.g. TASK-003) → TASK-013
```

Minimum sequential work: **3 tasks** (branch → one agent file → pipeline fresh run)

All other tasks are off the critical path and can be done in parallel or any order.

---

## Estimated Test Count After Completion

| File | New Tests | Cumulative Total |
|---|---|---|
| Baseline (existing) | — | 22 |
| `tests/test_library.py` | ~18 | 40 |
| `tests/test_agents.py` | ~46 | 86 |
| `tests/test_config.py` | ~13 | 99 |
| `tests/test_server.py` | ~9 | 108 |
| `tests/test_pipeline_fresh.py` | ~17 | 125 |

Estimated **~103 new tests** bringing the total to approximately **125 passing tests**.

---

## Risks & Mitigations

| Risk | Mitigation |
|---|---|
| `tests/test_agents.py` becomes a merge conflict if multiple engineers write to it simultaneously | Have TASK-003 create the skeleton with only the `TestClassifierAgent` class; each subsequent agent task appends a new class. Use sequential commits or short-lived per-agent branches merged into `feature/test-coverage` with `--no-ff`. |
| Visualizer mock requires constructing a fake Gemini response with `candidates[0].content.parts` | Use a `MagicMock` with a nested attribute chain: `mock_part.inline_data.data = b"\x89PNG..."` — copy the exact pattern from how `test_resume.py` wires `critic` mock responses. |
| `ExampleLibrary` thread-safety test is timing-sensitive | Use a `threading.Barrier(10)` to synchronise thread launch; if it flakes on CI, mark with `@pytest.mark.slow` and run separately. |
| Pipeline artifact tests depend on knowing the exact artifacts directory naming convention | Read `pipeline.py` carefully before writing TASK-013 — the dir name is derived from `output_path` stem (e.g., `output.png` → `output_run/`). Confirm with a quick `grep "run"` on the file. |
| `server.py` lazy singleton state leaks between tests | Reset `paper_banana.server._pipeline` and `paper_banana.server._library` to `None` in a `teardown_method` or `autouse` fixture in `test_server.py`. |
