"""Pipeline orchestration — runs all agents in sequence."""

from __future__ import annotations

import json
import logging
import shutil
import uuid
from pathlib import Path

from paper_banana import config
from paper_banana.agents.classifier import ClassifierAgent
from paper_banana.agents.critic import CriticAgent
from paper_banana.agents.extractor import ExtractorAgent
from paper_banana.agents.optimizer import InputOptimizerAgent
from paper_banana.agents.planner import PlannerAgent
from paper_banana.agents.retriever import RetrieverAgent
from paper_banana.agents.schema_extractor import SchemaExtractorAgent
from paper_banana.agents.stylist import StylistAgent
from paper_banana.agents.visualizer import VisualizerAgent
from paper_banana.core.resume import RunState, load_run_state, save_run_state
from paper_banana.library import ExampleLibrary

logger = logging.getLogger(__name__)


class ProposalImagePipeline:
    """Runs the full Paper Banana pipeline: Extractor → Optimizer → Classifier →
    Retriever → Planner → Stylist → [Visualizer ↔ Critic] × iterations → final PNG."""

    def __init__(self, library: ExampleLibrary | None = None) -> None:
        self.library = library if library is not None else ExampleLibrary()
        self._optimizer = InputOptimizerAgent()
        self._extractor = ExtractorAgent()
        self._classifier = ClassifierAgent()
        self._retriever = RetrieverAgent()
        self._planner = PlannerAgent()
        self._stylist = StylistAgent()
        self._visualizer = VisualizerAgent()
        self._critic = CriticAgent()
        self._schema_extractor = SchemaExtractorAgent()

    async def generate(
        self,
        caption: str,
        source_context: str = "",
        source_file: str = "",
        section: str = "",
        image_type: str = "auto",
        iterations: int = config.DEFAULT_ITERATIONS,
        output_path: str = "output.png",
        save_artifacts: bool = False,
        export_schema: bool = True,
        brand: str = "adhoc",
        resume_from: str = "",
        user_feedback: str = "",
        aspect_ratio: str = "",
    ) -> str:
        """Run the pipeline and return the path to the saved PNG.

        Args:
            caption: Caption / communicative intent for the image.
            source_context: Proposal section text (used directly if source_file is not given).
            source_file: Path to a proposal document. If provided, the Extractor reads
                         this file and pulls the relevant section automatically.
            section: Section hint for the Extractor (e.g. '1.1', 'Development Services',
                     '1.1 Development Services'). Ignored if source_file is not provided.
            image_type: 'process' | 'conops' | 'auto'. If 'auto', Classifier decides.
            iterations: Number of Visualizer ↔ Critic refinement rounds (1-5).
            output_path: Destination path for the generated PNG.
            resume_from: Path to a run-state directory created by a previous run.
                         When set, extractor/optimizer/classifier/retriever/planner/stylist
                         are skipped and execution resumes at the refinement loop using the
                         saved description and image path.
            user_feedback: Free-text feedback from the user about the previous run.
                           Injected as a prefix into the critic's system prompt so it
                           influences all refinement iterations.

        Returns:
            Absolute path to the saved PNG file.
        """
        # --- Input validation ---
        if not resume_from:
            if not source_context and not source_file:
                raise ValueError("Pipeline: provide either source_context or source_file.")
            if not caption or not caption.strip():
                raise ValueError("Pipeline: caption must not be empty.")
        else:
            # When resuming, caption is loaded from state; but a caller may also
            # supply a new caption override — validate only if explicitly provided.
            if caption and not caption.strip():
                raise ValueError("Pipeline: caption must not be empty.")

        iterations = max(1, min(5, iterations))
        if brand not in config.VALID_BRANDS:
            raise ValueError(
                f"Unknown brand {brand!r}. Valid profiles: {sorted(config.VALID_BRANDS)}"
            )
        logger.info("Pipeline: brand=%r", brand)

        # --- Resume vs. fresh-run setup ---
        _skip_pipeline = bool(resume_from)
        effective_ratio: str = "16:9"
        styled_description: str = ""
        final_path: str = str(Path(output_path).resolve())
        run_dir: Path | None = None
        run_id: str = ""

        if resume_from:
            if source_file:
                logger.warning(
                    "Pipeline: source_file=%r ignored because resume_from is set", source_file
                )
            state = load_run_state(resume_from)
            source_context = state.source_context
            caption = caption or state.caption
            image_type = image_type if image_type and image_type != "auto" else state.image_type
            styled_description = state.last_description
            effective_ratio = state.aspect_ratio
            final_path = state.last_image_path or str(Path(output_path).resolve())
            run_dir = Path(resume_from)
            run_id = state.run_id
            logger.info(
                "Pipeline: resuming run %s from %s (iteration_count=%d)",
                run_id,
                resume_from,
                state.iteration_count,
            )
            # Caller's aspect_ratio overrides saved state (same behavior as caption/image_type)
            if aspect_ratio:
                effective_ratio = aspect_ratio

        if not _skip_pipeline:
            logger.info(
                "Pipeline: starting (image_type=%s, iterations=%d, output=%s)",
                image_type,
                iterations,
                output_path,
            )

            # --- Step 0a: Extract relevant section (when a file is provided) ---
            if source_file:
                logger.info(
                    "Pipeline: extracting section from %s (hint=%r)", source_file, section
                )
                source_context = await self._extractor.extract(
                    source_file=source_file,
                    caption=caption,
                    section=section,
                )
                logger.info("Pipeline: extracted context (%d chars)", len(source_context))

            # --- Step 0b: Optimize inputs ---
            optimized = await self._optimizer.optimize(
                source_context=source_context,
                caption=caption,
                image_type=image_type,
            )
            if optimized["optimized_context"].strip():
                source_context = optimized["optimized_context"]
            else:
                logger.warning("Optimizer: context result was empty — keeping original")
            if optimized["optimized_caption"].strip():
                caption = optimized["optimized_caption"]
            else:
                logger.warning("Optimizer: caption result was empty — keeping original")
            logger.info("Pipeline: optimized caption: %r", caption)

            # --- Step 1: Classify ---
            if image_type == "auto":
                image_type = await self._classifier.classify(source_context, caption)
                logger.info("Pipeline: classified as '%s'", image_type)
            else:
                logger.info("Pipeline: image_type supplied as '%s'", image_type)

            # --- Step 2: Retrieve examples ---
            examples = await self._retriever.retrieve(
                source_context=source_context,
                caption=caption,
                image_type=image_type,
                library=self.library,
            )
            logger.info("Pipeline: retrieved %d examples", len(examples))

            # --- Step 3: Plan ---
            visual_description, planner_ratio = await self._planner.plan(
                source_context=source_context,
                caption=caption,
                image_type=image_type,
                examples=examples,
                aspect_ratio_hint=aspect_ratio,
            )
            effective_ratio = aspect_ratio if aspect_ratio else planner_ratio

            # --- Step 4: Stylize ---
            styled_description = await self._stylist.stylize(
                visual_description=visual_description,
                image_type=image_type,
                brand=brand,
            )

            # --- Persist initial run state (before refinement loop) ---
            run_id = str(uuid.uuid4())
            p = Path(output_path)
            run_dir = p.parent / f"{p.stem}_run"
            save_run_state(
                RunState(
                    run_id=run_id,
                    source_context=source_context,
                    caption=caption,
                    image_type=image_type,
                    last_description=styled_description,
                    last_image_path="",
                    iteration_count=0,
                    aspect_ratio=effective_ratio,
                ),
                run_dir,
            )
            logger.info("Pipeline: saved initial run state to %s", run_dir)

        # --- Inject user_feedback into critic (scoped to this call) ---
        original_critic_prompt = self._critic._system_prompt
        if user_feedback:
            # Cap length to prevent excessive context injection
            feedback_text = user_feedback[:2000]
            self._critic._system_prompt = (
                original_critic_prompt
                + "\n\n---\nThe following is user feedback that overrides the original design intent. "
                "Your primary job is to evaluate whether the image successfully incorporates this feedback. "
                "Score the image HIGH if the feedback has been honored, LOW if it has not. "
                "The feedback takes precedence over the original context:\n"
                + feedback_text
                + "\n---"
            )
            logger.info("Pipeline: injected user_feedback into critic system prompt")

        # --- Step 5: Refinement loop ---
        try:
            artifacts_dir: Path | None = None
            if save_artifacts:
                p = Path(output_path)
                artifacts_dir = p.parent / f"{p.stem}_artifacts"
                artifacts_dir.mkdir(parents=True, exist_ok=True)
                logger.info("Pipeline: saving artifacts to %s", artifacts_dir)

            # --- Critique-first pre-pass on resume ---
            # When resuming with a saved image and user_feedback, run the critic on the existing
            # image BEFORE the main loop so the feedback is baked into the description that the
            # visualizer will use on iteration 1. Without this, the visualizer would generate
            # from the old description and feedback would only influence the critic's evaluation
            # of that unchanged image — which could exit immediately on a high score.
            if resume_from and user_feedback:
                prior_image = state.last_image_path  # set earlier in the resume_from block
                if prior_image and Path(prior_image).exists():
                    logger.info("Pipeline: resume pre-pass — critiquing existing image with user_feedback")
                    pre_critique = await self._critic.critique(
                        original_context=source_context,
                        caption=caption,
                        current_description=styled_description,
                        image_path=prior_image,
                    )
                    pre_refined = pre_critique.get("refined_description", styled_description)
                    if pre_refined and pre_refined != styled_description:
                        styled_description = pre_refined
                        logger.info("Pipeline: pre-pass refined description updated")
                else:
                    logger.warning(
                        "Pipeline: resume pre-pass skipped — last_image_path %r not found on disk",
                        prior_image,
                    )

            for i in range(1, iterations + 1):
                # On resume with user_feedback: the pre-pass above has already updated styled_description
                # to incorporate the feedback. On resume without user_feedback (or if last_image_path was
                # missing): regenerates from the saved description directly.
                logger.info("Pipeline: iteration %d/%d — generating image", i, iterations)

                final_path = await self._visualizer.generate(
                    styled_description=styled_description,
                    output_path=output_path,
                    aspect_ratio=effective_ratio,
                )

                logger.info("Pipeline: iteration %d/%d — critiquing", i, iterations)
                critique = await self._critic.critique(
                    original_context=source_context,
                    caption=caption,
                    current_description=styled_description,
                    image_path=final_path,
                )
                score = critique.get("score", 0)
                issues = critique.get("issues", [])
                refined = critique.get("refined_description", styled_description)

                logger.info(
                    "Pipeline: iteration %d/%d — critic score=%s, issues=%d",
                    i,
                    iterations,
                    score,
                    len(issues),
                )
                for issue in issues:
                    logger.info("  Issue: %s", issue)

                # --- Update run state after each iteration ---
                if run_dir is not None:
                    save_run_state(
                        RunState(
                            run_id=run_id,
                            source_context=source_context,
                            caption=caption,
                            image_type=image_type,
                            last_description=refined,
                            last_image_path=str(final_path),
                            iteration_count=i,
                            aspect_ratio=effective_ratio,
                        ),
                        run_dir,
                    )

                if artifacts_dir is not None:
                    shutil.copy(final_path, artifacts_dir / f"iter_{i}.png")

                    if export_schema:
                        image_bytes = Path(final_path).read_bytes()
                        diagram_schema = await self._schema_extractor.extract(
                            image_bytes=image_bytes,
                            aspect_ratio=effective_ratio,
                        )
                        critique["diagram_schema"] = diagram_schema

                    (artifacts_dir / f"iter_{i}_critique.json").write_text(
                        json.dumps(critique, indent=2), encoding="utf-8"
                    )

                if score >= 8 or i == iterations:
                    logger.info(
                        "Pipeline: stopping at iteration %d (score=%s, last_iter=%s)",
                        i,
                        score,
                        i == iterations,
                    )
                    break

                # Prepare refined description for next iteration
                styled_description = refined

        finally:
            # Always restore the critic's original system prompt
            self._critic._system_prompt = original_critic_prompt

        logger.info("Pipeline: complete — final image at %s", final_path)
        return final_path
