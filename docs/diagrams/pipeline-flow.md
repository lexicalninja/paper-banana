# Pipeline Flow Diagrams

Mermaid diagrams of the Paper Banana agent pipeline.

---

## 1. Top-Level Pipeline — Fresh Run

End-to-end flow for a new image generation request.

```mermaid
flowchart TD
    IN(["`**MCP Tool Call**
    generate_proposal_image`"])

    subgraph VALIDATE["Input Validation"]
        V1{source_file\nor source_context?}
        V2{caption\nnon-empty?}
        V3{brand\nvalid?}
    end

    subgraph UPSTREAM["Upstream Pipeline"]
        direction TB
        EXT["**Extractor**
        gemini-2.5-flash
        — — —
        source_file + caption + section
        → source_context"]

        OPT["**Optimizer** ×2 concurrent
        gemini-2.5-flash
        — — —
        source_context + caption + image_type
        → optimized_context, optimized_caption"]

        CLS{"`image_type
        == 'auto'?`"}

        CLF["**Classifier**
        gemini-2.5-flash
        — — —
        source_context + caption
        → 'process' | 'conops'"]

        RET["**Retriever**
        gemini-2.5-flash (parallel per example)
        — — —
        source_context + caption + image_type + library
        → top-3 examples"]

        PLN["**Planner**
        gemini-2.5-pro (multimodal few-shot)
        — — —
        source_context + caption + image_type + examples
        → visual_description, aspect_ratio"]

        STY["**Stylist**
        gemini-2.5-pro
        — — —
        visual_description + image_type + brand
        → styled_description"]

        SAVE1[("save_run_state
        {stem}_run/run_input.json
        iteration_count = 0")]
    end

    subgraph LOOP["Refinement Loop  ×N iterations (1–5)"]
        direction TB
        VIZ["**Visualizer**
        gemini-3-pro-image-preview
        — — —
        styled_description + aspect_ratio
        → PNG file"]

        CRT["**Critic**
        gemini-3.1-pro-preview (multimodal)
        — — —
        source_context + caption + styled_description + PNG
        → score (0–10), issues[], refined_description"]

        SCORE{score ≥ 8\nor last iter?}
        UPDATE[update styled_description\n← refined_description]
        SAVE2[("update run_input.json
        iteration_count = i
        last_image_path")]
        ARTS["save iter_N.png
        iter_N_critique.json
        (if save_artifacts)"]
    end

    OUT(["`**Returns**
    absolute path to PNG`"])

    IN --> V1
    V1 -->|missing both| ERR1([ValueError])
    V1 --> V2
    V2 -->|empty| ERR2([ValueError])
    V2 --> V3
    V3 -->|unknown| ERR3([ValueError])
    V3 -->|source_file provided| EXT
    V3 -->|source_context only| OPT
    EXT --> OPT
    OPT --> CLS
    CLS -->|yes| CLF
    CLF --> RET
    CLS -->|no| RET
    RET --> PLN
    PLN --> STY
    STY --> SAVE1
    SAVE1 --> VIZ
    VIZ --> CRT
    CRT --> SAVE2
    SAVE2 --> ARTS
    ARTS --> SCORE
    SCORE -->|yes| OUT
    SCORE -->|no — continue| UPDATE
    UPDATE --> VIZ
```

---

## 2. Resume Path

Flow when `resume_from` is set (upstream agents are skipped).

```mermaid
flowchart TD
    IN(["`**MCP Tool Call**
    resume_from = '{stem}_run/'
    user_feedback = '...'`"])

    LOAD["load_run_state(resume_from)
    — — —
    run_id, source_context, caption,
    image_type, last_description,
    last_image_path, aspect_ratio"]

    APPLY["`Restore pipeline state:
    source_context ← state.source_context
    caption ← caller caption OR state.caption
    image_type ← caller type OR state.image_type
    styled_description ← state.last_description
    aspect_ratio ← state.aspect_ratio`"]

    FB{user_feedback\nprovided?}

    INJECT["Prepend feedback to critic system prompt:
    'score HIGH if honored, LOW if not'"]

    PREPASS{last_image_path\nexists on disk?}

    PRE["**Critic pre-pass** (existing image)
    gemini-3.1-pro-preview
    — — —
    existing PNG + user_feedback injected
    → refined_description
    (bakes feedback into description
    before Visualizer runs)"]

    UPDATE["styled_description ← refined_description"]

    subgraph LOOP["Refinement Loop  ×N iterations"]
        direction TB
        VIZ["**Visualizer**
        generates new PNG
        from updated styled_description"]
        CRT["**Critic**
        scores new PNG with feedback in prompt"]
        SCORE{score ≥ 8\nor last iter?}
        NEXT[update styled_description]
    end

    RESTORE["Restore critic system prompt"]
    OUT(["`**Returns**
    absolute path to new PNG`"])

    IN --> LOAD
    LOAD --> APPLY
    APPLY --> FB
    FB -->|yes| INJECT
    FB -->|no| VIZ
    INJECT --> PREPASS
    PREPASS -->|yes| PRE
    PREPASS -->|no, skip| VIZ
    PRE --> UPDATE
    UPDATE --> VIZ
    VIZ --> CRT
    CRT --> SCORE
    SCORE -->|yes| RESTORE
    SCORE -->|no| NEXT
    NEXT --> VIZ
    RESTORE --> OUT
```

---

## 3. Agent Input/Output Reference

```mermaid
flowchart LR
    subgraph INPUTS["Inputs"]
        SF["source_file\n+ section"]
        SC["source_context"]
        CAP["caption"]
        IT["image_type\n'auto'|'process'|'conops'"]
        BR["brand"]
        AR["aspect_ratio"]
        LIB["example library\n(metadata.json)"]
        PNG["PNG bytes"]
    end

    subgraph AGENTS["Agents"]
        direction TB
        EXT(["Extractor\ngemini-2.5-flash"])
        OPT(["Optimizer ×2\ngemini-2.5-flash"])
        CLF(["Classifier\ngemini-2.5-flash"])
        RET(["Retriever\ngemini-2.5-flash"])
        PLN(["Planner\ngemini-2.5-pro"])
        STY(["Stylist\ngemini-2.5-pro"])
        VIZ(["Visualizer\ngemini-3-pro-image-preview"])
        CRT(["Critic\ngemini-3.1-pro-preview"])
        SCH(["SchemaExtractor\ngemini-2.5-flash"])
    end

    subgraph OUTPUTS["Outputs"]
        SC2["source_context"]
        CAP2["optimized caption"]
        IT2["image_type\n'process'|'conops'"]
        EX["examples[]\ntop-3 scored"]
        VD["visual_description\n+ aspect_ratio"]
        SD["styled_description"]
        PNGOUT["PNG file path"]
        SCORE["score (0-10)\nissues[]\nrefined_description"]
        SCHEMA["diagram_schema JSON"]
    end

    SF --> EXT --> SC2
    SC --> OPT
    CAP --> OPT
    IT --> OPT
    OPT --> SC2
    OPT --> CAP2
    SC2 --> CLF
    CAP2 --> CLF
    CLF --> IT2
    SC2 --> RET
    CAP2 --> RET
    IT2 --> RET
    LIB --> RET
    RET --> EX
    SC2 --> PLN
    CAP2 --> PLN
    IT2 --> PLN
    EX --> PLN
    PLN --> VD
    VD --> STY
    IT2 --> STY
    BR --> STY
    STY --> SD
    SD --> VIZ
    AR --> VIZ
    VIZ --> PNGOUT
    PNGOUT --> CRT
    SD --> CRT
    SC2 --> CRT
    CAP2 --> CRT
    CRT --> SCORE
    PNGOUT --> SCH
    AR --> SCH
    SCH --> SCHEMA
```

---

## 4. Optimizer — Concurrent Sub-calls

The Optimizer runs two Gemini calls in parallel using `asyncio.gather`.

```mermaid
flowchart TD
    IN["optimize(source_context, caption, image_type)"]

    subgraph PARALLEL["asyncio.gather (concurrent)"]
        direction LR
        CTX["Context Enricher
        prompt: optimizer_context.md
        — — —
        Restructures proposal text into
        actor / flow / decision format
        → optimized_context: str"]

        CAP["Caption Sharpener
        prompt: optimizer_caption.md
        — — —
        Converts vague intent into
        precise visual specification
        → optimized_caption: str"]
    end

    MERGE["merge results
    if non-empty → overwrite original"]
    OUT["return {optimized_context, optimized_caption}"]

    IN --> CTX
    IN --> CAP
    CTX --> MERGE
    CAP --> MERGE
    MERGE --> OUT
```

---

## 5. Run State Persistence

What is saved to disk and when.

```mermaid
flowchart TD
    subgraph DIRS["Directories created per run"]
        RUN["{stem}_run/
        run_input.json"]
        ART["{stem}_artifacts/
        iter_1.png
        iter_1_critique.json
        iter_2.png
        iter_2_critique.json
        ...
        (if save_artifacts=True)"]
    end

    subgraph FIELDS["run_input.json fields (RunState)"]
        F1["run_id: str (UUID)"]
        F2["source_context: str"]
        F3["caption: str"]
        F4["image_type: str"]
        F5["last_description: str"]
        F6["last_image_path: str"]
        F7["iteration_count: int"]
        F8["aspect_ratio: str"]
    end

    T1["After Stylist completes
    iteration_count = 0
    last_image_path = ''"]

    T2["After each Critic evaluation
    iteration_count = i
    last_image_path = current PNG"]

    T3["Resume: load_run_state(resume_from)
    restores all fields into pipeline"]

    T1 --> RUN
    T2 --> RUN
    RUN --> T3
    T1 -.->|fields saved| F1
    T2 -.->|fields updated| F6
    T2 -.->|fields updated| F7
```
