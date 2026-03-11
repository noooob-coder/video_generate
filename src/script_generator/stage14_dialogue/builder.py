"""
Model-first builder for Step 14 scene dialogue orchestration.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    CharacterGenerationSpec,
    CharacterMatrixRole,
    ConflictRealitySliceMatrix,
    CrossStageBindingReport,
    DialogueLineSpec,
    DialoguePlanMatrixRow,
    DialogueRewriteAction,
    DialogueRiskFlags,
    GlobalExpressionRules,
    InformationReleaseRow,
    InspirationAnalysis,
    LineSourceMapRow,
    PhilosophicalPropositionCard,
    SceneDialogueCard,
    SceneEmotionTemperatureRow,
    SceneExpressionSheetRow,
    SceneOverviewMatrixRow,
    SceneSkeletonCard,
    Step10GateOverall,
    Step10GateReport,
    Step10GateSceneRow,
    Step12SceneSkeletonCard,
    Step13SceneEnvironmentSpec,
)
from ..prompt_trace_projection import (
    compact_character_spec_for_dialogue,
    compact_global_expression_rules,
    compact_step1_core,
    compact_step12_card_for_dialogue,
    compact_step13_environment_for_dialogue,
)
from ..parallel_utils import DEFAULT_MAX_WORKERS, parallel_map_ordered, resolve_max_workers
from .utils import clean_text, parse_json_object, scene_id_key, unique_keep_order


REQUIRED_LINE_SOURCE_RULES: Dict[str, List[str]] = {
    "structure": ["step12.step12_scene_skeleton_cards"],
    "role": ["step11.character_specs"],
    "info": ["step6.information_release_table"],
    "emotion": ["step7.emotion_rows"],
    "environment": ["step13.scene_environment_specs"],
    "expression": ["step9.scene_expression_sheets"],
    "step10_gate": ["step10.scene_skeleton_cards"],
}

REQUIRED_CARD_SOURCE_RULES: Dict[str, List[str]] = {
    "scene_goal": ["step12.step12_scene_skeleton_cards"],
    "forced_choice": ["step3.scenes", "step5.intensity_rows"],
    "ending_hook": ["step4.hooks", "step10.scene_skeleton_cards"],
}

REQUIRED_PLAN_SOURCE_RULES: Dict[str, List[str]] = {
    "structure_task": ["step12.step12_scene_skeleton_cards"],
    "audience_task": ["step10.scene_skeleton_cards"],
    "kip_targets": ["step6.information_release_table"],
    "emotion_temperature": ["step7.emotion_rows"],
}

INFO_FUNCTIONS = ("推进", "误导", "确认", "反转")
BEAT_SEQUENCE = ("probe", "probe", "escalation", "escalation", "commit", "commit")
INTENTS = ("试探", "防御", "施压", "交换", "施压", "防御")
TACTICS = ("递问", "回避", "逼问", "置换条件", "封口", "保留答案")


@dataclass(frozen=True)
class Step14BuilderOutput:
    dialogue_plan_matrix: List[DialoguePlanMatrixRow]
    scene_dialogue_cards: List[SceneDialogueCard]
    line_source_map: List[LineSourceMapRow]
    cross_stage_binding_report: CrossStageBindingReport
    step10_gate_report: Step10GateReport
    targeted_rewrite_actions: List[DialogueRewriteAction]


class Step14DialogueBuilder:
    """Build Step14 scene-level dialogue cards anchored to Step1-Step13 artifacts."""

    _MAX_INVOKE_RETRIES = 3

    def __init__(
        self,
        llm: Optional[ILLMProvider] = None,
        *,
        llm_factory: Optional[Callable[[], ILLMProvider]] = None,
        worker_max_concurrency: int = DEFAULT_MAX_WORKERS,
    ):
        self._prompt_manager = PromptManager()
        self._llm_factory = llm_factory
        self._worker_max_concurrency = max(1, int(worker_max_concurrency))
        self._llm = llm or (llm_factory() if llm_factory is not None else self._create_default_llm())

    def build(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        character_specs: Sequence[CharacterGenerationSpec],
        step12_scene_skeleton_cards: Sequence[Step12SceneSkeletonCard],
        step13_scene_environment_specs: Sequence[Step13SceneEnvironmentSpec],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Step14BuilderOutput:
        if not step12_scene_skeleton_cards:
            empty_binding = CrossStageBindingReport(
                scene_coverage_ok=False,
                line_level_binding_coverage=0.0,
                missing_binding_items=["Missing Step12 scene skeleton cards."],
            )
            empty_gate = Step10GateReport(
                overall=Step10GateOverall(
                    has_post_climax_no_aftershock=True,
                    has_high_pressure_info_overload=True,
                    has_duplicate_revelations=True,
                    has_preachy_dialogue=True,
                ),
                scene_level=[],
            )
            return Step14BuilderOutput(
                dialogue_plan_matrix=[],
                scene_dialogue_cards=[],
                line_source_map=[],
                cross_stage_binding_report=empty_binding,
                step10_gate_report=empty_gate,
                targeted_rewrite_actions=[],
            )

        expected_scene_ids = [
            clean_text(x.scene_id)
            for x in sorted(step12_scene_skeleton_cards, key=lambda item: scene_id_key(item.scene_id))
            if clean_text(x.scene_id)
        ]
        fallback = self._build_fallback_output(
            expected_scene_ids=expected_scene_ids,
            information_release_table=information_release_table,
            emotion_rows=emotion_rows,
            scene_overview_matrix=scene_overview_matrix,
            scene_expression_sheets=scene_expression_sheets,
            scene_skeleton_cards=scene_skeleton_cards,
            character_specs=character_specs,
            step12_scene_skeleton_cards=step12_scene_skeleton_cards,
            step13_scene_environment_specs=step13_scene_environment_specs,
        )

        shared_payload = self._build_scene_worker_shared_payload(
            user_input=user_input,
            analysis=analysis,
            card=card,
            conflict_matrix=conflict_matrix,
            character_matrix=character_matrix,
            information_release_table=information_release_table,
            emotion_rows=emotion_rows,
            scene_overview_matrix=scene_overview_matrix,
            global_expression_rules=global_expression_rules,
            scene_expression_sheets=scene_expression_sheets,
            scene_skeleton_cards=scene_skeleton_cards,
            character_specs=character_specs,
        )
        scene_system_prompt = self._prompt_manager.get("step14_dialogue_scene_worker")
        scene_tasks = [
            {
                "scene_card": card12,
                "system_prompt": scene_system_prompt,
                "worker_prompt": self._build_scene_worker_prompt(
                    shared_payload=shared_payload,
                    scene_card=card12,
                    information_release_table=information_release_table,
                    emotion_rows=emotion_rows,
                    scene_overview_matrix=scene_overview_matrix,
                    scene_expression_sheets=scene_expression_sheets,
                    scene_skeleton_cards=scene_skeleton_cards,
                    character_specs=character_specs,
                    step13_scene_environment_specs=step13_scene_environment_specs,
                    revision_notes=revision_notes,
                ),
            }
            for card12 in step12_scene_skeleton_cards
        ]
        max_workers = resolve_max_workers(
            task_count=len(scene_tasks),
            requested_max_workers=self._worker_max_concurrency,
            allow_parallel=self._supports_parallel_workers(),
        )
        scene_outputs = parallel_map_ordered(
            scene_tasks,
            self._run_scene_worker_task,
            max_workers=max_workers,
        )

        parsed_rows = {
            row.scene_id: row
            for row in (x["plan_row"] for x in scene_outputs if x.get("plan_row") is not None)
        }
        parsed_cards = {
            card.scene_id: card
            for card in (x["scene_card"] for x in scene_outputs if x.get("scene_card") is not None)
        }
        parsed_scene_gate_rows = [
            row for row in (x.get("scene_gate_row") for x in scene_outputs) if row is not None
        ]
        parsed_rewrites = [
            rewrite
            for output in scene_outputs
            for rewrite in list(output.get("rewrite_actions") or [])
        ]

        merged_rows = self._merge_plan_rows(
            parsed_rows=parsed_rows,
            fallback_rows={x.scene_id: x for x in fallback.dialogue_plan_matrix},
            expected_scene_ids=expected_scene_ids,
        )
        merged_cards = self._merge_scene_cards(
            parsed_cards=parsed_cards,
            fallback_cards={x.scene_id: x for x in fallback.scene_dialogue_cards},
            expected_scene_ids=expected_scene_ids,
        )
        merged_line_map = self._build_line_source_map(merged_cards)
        binding_report = self._compute_binding_report(expected_scene_ids=expected_scene_ids, scene_cards=merged_cards)

        scene_gate_report = Step10GateReport(
            overall=Step10GateOverall(
                has_post_climax_no_aftershock=any(x.has_post_climax_no_aftershock for x in parsed_scene_gate_rows),
                has_high_pressure_info_overload=any(x.has_high_pressure_info_overload for x in parsed_scene_gate_rows),
                has_duplicate_revelations=any(x.has_duplicate_revelations for x in parsed_scene_gate_rows),
                has_preachy_dialogue=any(x.has_preachy_dialogue for x in parsed_scene_gate_rows),
            ),
            scene_level=parsed_scene_gate_rows or list(fallback.step10_gate_report.scene_level),
        )
        reviewed_gate, reviewed_rewrites = self._run_gate_reviewer(
            expected_scene_ids=expected_scene_ids,
            merged_rows=merged_rows,
            merged_cards=merged_cards,
            scene_overview_matrix=scene_overview_matrix,
            scene_skeleton_cards=scene_skeleton_cards,
        )
        raw_gate_report = self._merge_gate_reports(
            parsed=reviewed_gate or scene_gate_report,
            fallback=scene_gate_report if parsed_scene_gate_rows else fallback.step10_gate_report,
            expected_scene_ids=expected_scene_ids,
        )
        gate_report = self._stabilize_gate_report(
            raw_gate_report=raw_gate_report,
            expected_scene_ids=expected_scene_ids,
            merged_rows=merged_rows,
            merged_cards=merged_cards,
            scene_overview_matrix=scene_overview_matrix,
            scene_skeleton_cards=scene_skeleton_cards,
        )
        rewrite_actions = parsed_rewrites or reviewed_rewrites or self._build_fallback_rewrite_actions(
            gate_report=gate_report,
            scene_cards=merged_cards,
        )

        return Step14BuilderOutput(
            dialogue_plan_matrix=merged_rows,
            scene_dialogue_cards=merged_cards,
            line_source_map=merged_line_map,
            cross_stage_binding_report=binding_report,
            step10_gate_report=gate_report,
            targeted_rewrite_actions=rewrite_actions,
        )

    def _create_default_llm(self) -> ILLMProvider:
        return LangChainLLMProvider("step14_dialogue_builder")

    def _create_worker_llm(self) -> ILLMProvider:
        if self._llm_factory is not None:
            return self._llm_factory()
        if isinstance(self._llm, LangChainLLMProvider):
            return LangChainLLMProvider("step14_dialogue_builder")
        return self._llm

    def _supports_parallel_workers(self) -> bool:
        return self._llm_factory is not None or isinstance(self._llm, LangChainLLMProvider)

    def _invoke_with_llm(
        self,
        *,
        llm: ILLMProvider,
        system_prompt: str,
        user_prompt: str,
    ) -> Optional[str]:
        for attempt in range(self._MAX_INVOKE_RETRIES):
            try:
                response = llm.invoke([
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt),
                ])
            except Exception:
                response = None

            if isinstance(response, str) and clean_text(response):
                return response
            if response is not None:
                text = clean_text(str(response))
                if text:
                    return text

            if attempt + 1 < self._MAX_INVOKE_RETRIES:
                time.sleep(2 + attempt)
        return None

    def _invoke(self, *, system_prompt: str, user_prompt: str) -> Optional[str]:
        return self._invoke_with_llm(
            llm=self._llm,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )

    def _run_scene_worker_task(self, task: dict) -> dict:
        scene_card = task["scene_card"]
        response_text = self._invoke_with_llm(
            llm=self._create_worker_llm(),
            system_prompt=task["system_prompt"],
            user_prompt=task["worker_prompt"],
        )
        payload = parse_json_object(response_text or "")
        if response_text and not payload:
            strict_prompt = "Previous output was not valid JSON. Return one scene_dialogue_bundle JSON object only.\n" + task["worker_prompt"]
            response_text = self._invoke_with_llm(
                llm=self._create_worker_llm(),
                system_prompt=task["system_prompt"],
                user_prompt=strict_prompt,
            )
            payload = parse_json_object(response_text or "")

        bundle = payload.get("scene_dialogue_bundle") or payload
        scene_id = clean_text(scene_card.scene_id)
        parsed_rows = self._parse_plan_rows(
            [bundle.get("dialogue_plan_row")] if isinstance(bundle, dict) and bundle.get("dialogue_plan_row") else [],
            expected_scene_ids=[scene_id],
        )
        parsed_cards = self._parse_scene_dialogue_cards(
            [bundle.get("scene_dialogue_card")] if isinstance(bundle, dict) and bundle.get("scene_dialogue_card") else [],
            expected_scene_ids=[scene_id],
        )
        scene_gate_row = None
        if isinstance(bundle, dict) and isinstance(bundle.get("scene_gate_row"), dict):
            scene_gate_row = self._parse_scene_gate_row(bundle.get("scene_gate_row"), scene_id=scene_id)
        rewrite_actions = []
        if isinstance(bundle, dict):
            rewrite_actions = self._parse_rewrite_actions(bundle.get("rewrite_actions"))
        return {
            "plan_row": parsed_rows.get(scene_id),
            "scene_card": parsed_cards.get(scene_id),
            "scene_gate_row": scene_gate_row,
            "rewrite_actions": rewrite_actions,
        }

    def _build_scene_worker_shared_payload(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        character_specs: Sequence[CharacterGenerationSpec],
    ) -> dict:
        return {
            "user_input": user_input,
            "step1": compact_step1_core(
                analysis=analysis,
                card=card,
                conflict_matrix=conflict_matrix,
            ),
            "step2_character_matrix": [
                {
                    "role_code": x.role_code,
                    "slot": x.slot,
                    "goal": x.actionable_goal,
                    "fear": x.fear,
                    "trigger": x.trigger,
                }
                for x in character_matrix
            ],
            "step6_information_release_overview": [
                {
                    "kip_id": x.kip_id,
                    "audience_question": x.audience_question,
                    "release_carrier": x.release_carrier,
                    "post_release_change": x.post_release_change,
                }
                for x in information_release_table[:6]
            ],
            "step7_emotion_overview": [
                {
                    "scene_id": x.scene_id,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                    "emotion_target": x.emotion_target,
                }
                for x in emotion_rows[:6]
            ],
            "step8_scene_overview": [
                {
                    "scene_id": x.scene_id,
                    "intensity_level": x.intensity_level,
                    "information_function_kip": x.information_function_kip,
                    "theme_function": x.theme_function,
                    "is_climax_node": x.is_climax_node,
                }
                for x in scene_overview_matrix
            ],
            "step9_global_expression_rules": compact_global_expression_rules(global_expression_rules),
            "step9_scene_expression_overview": [
                {
                    "scene_id": x.scene_id,
                    "audience_experience_goal": x.audience_experience_goal,
                    "dialogue_rule": x.dialogue_rule,
                }
                for x in scene_expression_sheets
            ],
            "step10_scene_skeleton_overview": [
                {
                    "scene_id": x.scene_id,
                    "intensity_level": x.intensity_level,
                    "emotion_temperature": x.emotion_temperature,
                    "kip_reference": x.kip_reference,
                    "audience_task": x.audience_task,
                    "structure_task": x.structure_task,
                    "key_choice": x.key_choice,
                    "ending_hook": x.ending_hook,
                }
                for x in scene_skeleton_cards
            ],
            "step11_character_spec_overview": [
                compact_character_spec_for_dialogue(x)
                for x in character_specs
            ],
            "step14_required_line_source_rules": REQUIRED_LINE_SOURCE_RULES,
        }

    def _build_scene_worker_prompt(
        self,
        *,
        shared_payload: dict,
        scene_card: Step12SceneSkeletonCard,
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        character_specs: Sequence[CharacterGenerationSpec],
        step13_scene_environment_specs: Sequence[Step13SceneEnvironmentSpec],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        scene_id = clean_text(scene_card.scene_id)
        participants = {clean_text(x) for x in scene_card.participants}
        payload = {
            "shared_context": shared_payload,
            "step12_scene_skeleton_card": compact_step12_card_for_dialogue(scene_card),
            "step13_scene_environment": [
                compact_step13_environment_for_dialogue(x)
                for x in step13_scene_environment_specs
                if clean_text(x.scene_id) == scene_id
            ],
            "step10_scene_skeleton": [
                {
                    "scene_id": x.scene_id,
                    "intensity_level": x.intensity_level,
                    "emotion_temperature": x.emotion_temperature,
                    "kip_reference": x.kip_reference,
                    "audience_task": x.audience_task,
                    "structure_task": x.structure_task,
                    "key_choice": x.key_choice,
                    "result": x.result,
                    "ending_hook": x.ending_hook,
                    "information_presentation": x.information_presentation,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_no_return_or_retreat": x.action_no_return_or_retreat,
                }
                for x in scene_skeleton_cards
                if clean_text(x.scene_id) == scene_id
            ],
            "step11_character_specs": [
                compact_character_spec_for_dialogue(x)
                for x in character_specs
                if clean_text(x.character_id) in participants
                or clean_text(x.entity_name) in participants
                or any(clean_text(anchor) in participants for anchor in x.anchor_from_steps)
            ][:3],
            "step6_information": [
                {
                    "kip_id": x.kip_id,
                    "audience_question": x.audience_question,
                    "release_carrier": x.release_carrier,
                    "post_release_change": x.post_release_change,
                }
                for x in information_release_table[:2]
            ],
            "step7_emotion": [
                {
                    "scene_id": x.scene_id,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                    "emotion_target": x.emotion_target,
                }
                for x in emotion_rows
                if clean_text(x.scene_id) == scene_id
            ],
            "step8_overview": [
                x.model_dump(mode="json") for x in scene_overview_matrix if clean_text(x.scene_id) == scene_id
            ],
            "step9_expression": [
                {
                    "scene_id": x.scene_id,
                    "audience_experience_goal": x.audience_experience_goal,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_point_of_no_return": x.action_point_of_no_return,
                    "dialogue_rule": x.dialogue_rule,
                    "scene_end_hook": x.scene_end_hook,
                }
                for x in scene_expression_sheets
                if clean_text(x.scene_id) == scene_id
            ],
        }
        text = (
            "Build a single scene_dialogue_bundle JSON object for the current scene only. "
            "It must contain dialogue_plan_row, scene_dialogue_card, scene_gate_row, and optional rewrite_actions.\n"
        )
        text += f"{json.dumps(payload, ensure_ascii=False)}\n"
        if revision_notes:
            text += "Previous revision notes (must address first):\n"
            text += f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
        return text

    def _run_gate_reviewer(
        self,
        *,
        expected_scene_ids: Sequence[str],
        merged_rows: Sequence[DialoguePlanMatrixRow],
        merged_cards: Sequence[SceneDialogueCard],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
    ) -> tuple[Optional[Step10GateReport], List[DialogueRewriteAction]]:
        system_prompt = self._prompt_manager.get("step14_dialogue_gate_reviewer")
        user_prompt = self._build_gate_review_prompt(
            expected_scene_ids=expected_scene_ids,
            merged_rows=merged_rows,
            merged_cards=merged_cards,
            scene_overview_matrix=scene_overview_matrix,
            scene_skeleton_cards=scene_skeleton_cards,
        )
        response_text = self._invoke(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
        payload = parse_json_object(response_text or "")
        if response_text and not payload:
            strict_prompt = "Previous output was not valid JSON. Return strict JSON only.\n" + user_prompt
            response_text = self._invoke(
                system_prompt=system_prompt,
                user_prompt=strict_prompt,
            )
            payload = parse_json_object(response_text or "")
        gate_report = self._parse_gate_report(payload.get("step10_gate_report"), expected_scene_ids=expected_scene_ids)
        rewrite_actions = self._parse_rewrite_actions(payload.get("targeted_rewrite_actions"))
        return gate_report, rewrite_actions

    def _build_gate_review_prompt(
        self,
        *,
        expected_scene_ids: Sequence[str],
        merged_rows: Sequence[DialoguePlanMatrixRow],
        merged_cards: Sequence[SceneDialogueCard],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
    ) -> str:
        overview_map = {clean_text(x.scene_id): x for x in scene_overview_matrix if clean_text(x.scene_id)}
        step10_map = {clean_text(x.scene_id): x for x in scene_skeleton_cards if clean_text(x.scene_id)}
        payload = {
            "expected_scene_ids": list(expected_scene_ids),
            "rows": [x.model_dump(mode="json") for x in merged_rows],
            "scene_cards": [
                {
                    "scene_id": card.scene_id,
                    "scene_goal": card.scene_goal,
                    "forced_choice": card.forced_choice,
                    "silence_point": card.silence_point,
                    "ending_hook": card.ending_hook,
                    "lines": [
                        {
                            "line_id": line.line_id,
                            "speaker": line.speaker,
                            "utterance": line.utterance,
                            "info_function": line.info_function,
                            "action_bind": line.action_bind,
                            "risk_flags": line.risk_flags.model_dump(mode="json"),
                        }
                        for line in card.lines
                    ],
                    "is_climax_node": bool(getattr(overview_map.get(card.scene_id), "is_climax_node", False)),
                    "step10_hook": getattr(step10_map.get(card.scene_id), "ending_hook", ""),
                }
                for card in merged_cards
            ],
        }
        return (
            "Review the generated Step14 dialogue scene set and output only step10_gate_report plus targeted_rewrite_actions in JSON.\n"
            f"{json.dumps(payload, ensure_ascii=False)}\n"
        )

    def _build_user_prompt(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        character_specs: Sequence[CharacterGenerationSpec],
        step12_scene_skeleton_cards: Sequence[Step12SceneSkeletonCard],
        step13_scene_environment_specs: Sequence[Step13SceneEnvironmentSpec],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        payload = {
            "user_input": user_input,
            "step1": compact_step1_core(
                analysis=analysis,
                card=card,
                conflict_matrix=conflict_matrix,
            ),
            "step2_character_matrix": [
                {
                    "role_code": x.role_code,
                    "slot": x.slot,
                    "goal": x.actionable_goal,
                    "fear": x.fear,
                    "trigger": x.trigger,
                }
                for x in character_matrix
            ],
            "step6_information_release_table": [
                {
                    "kip_id": x.kip_id,
                    "audience_question": x.audience_question,
                    "release_carrier": x.release_carrier,
                    "post_release_change": x.post_release_change,
                }
                for x in information_release_table
            ],
            "step7_emotion_rows": [
                {
                    "scene_id": x.scene_id,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                    "emotion_target": x.emotion_target,
                }
                for x in emotion_rows
            ],
            "step8_scene_overview_matrix": [
                {
                    "scene_id": x.scene_id,
                    "intensity_level": x.intensity_level,
                    "information_function_kip": x.information_function_kip,
                    "theme_function": x.theme_function,
                    "is_climax_node": x.is_climax_node,
                }
                for x in scene_overview_matrix
            ],
            "step9_global_expression_rules": compact_global_expression_rules(global_expression_rules),
            "step9_scene_expression_sheets": [
                {
                    "scene_id": x.scene_id,
                    "audience_experience_goal": x.audience_experience_goal,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_point_of_no_return": x.action_point_of_no_return,
                    "dialogue_rule": x.dialogue_rule,
                    "scene_end_hook": x.scene_end_hook,
                }
                for x in scene_expression_sheets
            ],
            "step10_scene_skeleton_cards": [
                {
                    "scene_id": x.scene_id,
                    "intensity_level": x.intensity_level,
                    "emotion_temperature": x.emotion_temperature,
                    "kip_reference": x.kip_reference,
                    "audience_task": x.audience_task,
                    "structure_task": x.structure_task,
                    "key_choice": x.key_choice,
                    "result": x.result,
                    "ending_hook": x.ending_hook,
                    "information_presentation": x.information_presentation,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_no_return_or_retreat": x.action_no_return_or_retreat,
                }
                for x in scene_skeleton_cards
            ],
            "step11_character_specs": [
                compact_character_spec_for_dialogue(x)
                for x in character_specs
            ],
            "step12_scene_skeleton_cards": [
                compact_step12_card_for_dialogue(x)
                for x in step12_scene_skeleton_cards
            ],
            "step13_scene_environment_specs": [
                compact_step13_environment_for_dialogue(x)
                for x in step13_scene_environment_specs
            ],
            "step14_required_line_source_rules": REQUIRED_LINE_SOURCE_RULES,
        }
        text = (
            "Build Step14 dialogue outputs with strict cross-step anchoring and Step10 gate pre-check. "
            "Return JSON only.\n"
        )
        text += f"{json.dumps(payload, ensure_ascii=False)}\n"
        if revision_notes:
            text += "Previous revision notes (must address first):\n"
            text += f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
        return text

    def _parse_plan_rows(
        self,
        raw: object,
        *,
        expected_scene_ids: Sequence[str],
    ) -> Dict[str, DialoguePlanMatrixRow]:
        if not isinstance(raw, list):
            return {}
        allowed = set(expected_scene_ids)
        out: Dict[str, DialoguePlanMatrixRow] = {}
        for item in raw:
            if not isinstance(item, dict):
                continue
            scene_id = clean_text(str(item.get("scene_id") or ""))
            if not scene_id or scene_id not in allowed:
                continue
            source_refs = self._normalize_field_source_refs(
                raw_refs=item.get("source_refs"),
                required_rules=REQUIRED_PLAN_SOURCE_RULES,
                scene_id=scene_id,
            )
            out[scene_id] = DialoguePlanMatrixRow(
                scene_id=scene_id,
                structure_task=self._first_non_empty(
                    clean_text(str(item.get("structure_task") or "")),
                    f"{scene_id} structure task pending",
                ),
                audience_task=self._first_non_empty(
                    clean_text(str(item.get("audience_task") or "")),
                    f"{scene_id} audience task pending",
                ),
                intensity_level=self._clamp_int(item.get("intensity_level"), default=3),
                emotion_temperature=self._clamp_int(item.get("emotion_temperature"), default=3),
                kip_targets=self._extract_kips(item.get("kip_targets")),
                speaker_turn_budget=self._parse_turn_budget(item.get("speaker_turn_budget")),
                high_pressure_single_payload_rule=self._to_bool(item.get("high_pressure_single_payload_rule")),
                source_refs=source_refs,
            )
        return out

    def _parse_scene_dialogue_cards(
        self,
        raw: object,
        *,
        expected_scene_ids: Sequence[str],
    ) -> Dict[str, SceneDialogueCard]:
        if not isinstance(raw, list):
            return {}
        allowed = set(expected_scene_ids)
        out: Dict[str, SceneDialogueCard] = {}
        for item in raw:
            if not isinstance(item, dict):
                continue
            scene_id = clean_text(str(item.get("scene_id") or ""))
            if not scene_id or scene_id not in allowed:
                continue
            source_refs = self._normalize_field_source_refs(
                raw_refs=item.get("source_refs"),
                required_rules=REQUIRED_CARD_SOURCE_RULES,
                scene_id=scene_id,
            )
            lines = self._parse_dialogue_lines(item.get("lines"), scene_id=scene_id)
            out[scene_id] = SceneDialogueCard(
                scene_id=scene_id,
                scene_goal=self._first_non_empty(
                    clean_text(str(item.get("scene_goal") or "")),
                    f"{scene_id} scene goal pending",
                ),
                forced_choice=self._first_non_empty(
                    clean_text(str(item.get("forced_choice") or "")),
                    f"{scene_id} forced choice pending",
                ),
                lines=lines,
                silence_point=self._first_non_empty(
                    clean_text(str(item.get("silence_point") or "")),
                    f"{scene_id} silence point pending",
                ),
                ending_hook=self._first_non_empty(
                    clean_text(str(item.get("ending_hook") or "")),
                    f"{scene_id} ending hook pending",
                ),
                source_refs=source_refs,
            )
        return out

    def _parse_dialogue_lines(self, raw: object, *, scene_id: str) -> List[DialogueLineSpec]:
        if not isinstance(raw, list):
            return []
        out: List[DialogueLineSpec] = []
        for idx, item in enumerate(raw, start=1):
            if not isinstance(item, dict):
                continue
            source_refs = self._normalize_field_source_refs(
                raw_refs=item.get("source_refs"),
                required_rules=REQUIRED_LINE_SOURCE_RULES,
                scene_id=scene_id,
            )
            risk_flags_raw = item.get("risk_flags") if isinstance(item.get("risk_flags"), dict) else {}
            risk_flags = DialogueRiskFlags(
                high_pressure_info_overload_risk=self._to_bool(risk_flags_raw.get("high_pressure_info_overload_risk")),
                duplicate_revelation_risk=self._to_bool(risk_flags_raw.get("duplicate_revelation_risk")),
                preachy_dialogue_risk=self._to_bool(risk_flags_raw.get("preachy_dialogue_risk")),
            )
            out.append(
                DialogueLineSpec(
                    line_id=self._first_non_empty(clean_text(str(item.get("line_id") or "")), f"{scene_id}-L{idx:02d}"),
                    beat_id=self._first_non_empty(clean_text(str(item.get("beat_id") or "")), "probe"),
                    speaker=self._first_non_empty(clean_text(str(item.get("speaker") or "")), "A"),
                    utterance=self._first_non_empty(clean_text(str(item.get("utterance") or "")), "Line pending"),
                    intent=self._first_non_empty(clean_text(str(item.get("intent") or "")), "试探"),
                    tactic=self._first_non_empty(clean_text(str(item.get("tactic") or "")), "递问"),
                    target=self._first_non_empty(clean_text(str(item.get("target") or "")), "B"),
                    subtext=self._first_non_empty(clean_text(str(item.get("subtext") or "")), "Subtext pending"),
                    action_bind=self._first_non_empty(
                        clean_text(str(item.get("action_bind") or "")),
                        f"{scene_id} action bind pending",
                    ),
                    info_function=self._normalize_info_function(item.get("info_function")),
                    emotion_delta=self._first_non_empty(clean_text(str(item.get("emotion_delta") or "")), "0"),
                    risk_flags=risk_flags,
                    source_refs=source_refs,
                )
            )
        return out

    def _parse_scene_gate_row(self, raw: object, *, scene_id: str) -> Optional[Step10GateSceneRow]:
        if not isinstance(raw, dict):
            return None
        return Step10GateSceneRow(
            scene_id=scene_id,
            has_post_climax_no_aftershock=self._to_bool(raw.get("has_post_climax_no_aftershock")),
            has_high_pressure_info_overload=self._to_bool(raw.get("has_high_pressure_info_overload")),
            has_duplicate_revelations=self._to_bool(raw.get("has_duplicate_revelations")),
            has_preachy_dialogue=self._to_bool(raw.get("has_preachy_dialogue")),
            evidence=self._to_list(raw.get("evidence")) or [f"{scene_id} gate evidence pending."],
        )

    def _parse_gate_report(self, raw: object, *, expected_scene_ids: Sequence[str]) -> Optional[Step10GateReport]:
        if not isinstance(raw, dict):
            return None
        overall_raw = raw.get("overall") if isinstance(raw.get("overall"), dict) else {}
        scene_raw = raw.get("scene_level") if isinstance(raw.get("scene_level"), list) else []

        scene_rows: List[Step10GateSceneRow] = []
        seen = set()
        for item in scene_raw:
            if not isinstance(item, dict):
                continue
            scene_id = clean_text(str(item.get("scene_id") or ""))
            if not scene_id:
                continue
            seen.add(scene_id)
            evidence = self._to_list(item.get("evidence"))
            scene_rows.append(
                Step10GateSceneRow(
                    scene_id=scene_id,
                    has_post_climax_no_aftershock=self._to_bool(item.get("has_post_climax_no_aftershock")),
                    has_high_pressure_info_overload=self._to_bool(item.get("has_high_pressure_info_overload")),
                    has_duplicate_revelations=self._to_bool(item.get("has_duplicate_revelations")),
                    has_preachy_dialogue=self._to_bool(item.get("has_preachy_dialogue")),
                    evidence=evidence or [f"{scene_id} gate evidence pending."],
                )
            )
        for scene_id in expected_scene_ids:
            if scene_id in seen:
                continue
            scene_rows.append(
                Step10GateSceneRow(
                    scene_id=scene_id,
                    has_post_climax_no_aftershock=False,
                    has_high_pressure_info_overload=False,
                    has_duplicate_revelations=False,
                    has_preachy_dialogue=False,
                    evidence=[f"{scene_id} default gate row injected due to missing model row."],
                )
            )

        overall = Step10GateOverall(
            has_post_climax_no_aftershock=self._to_bool(overall_raw.get("has_post_climax_no_aftershock")),
            has_high_pressure_info_overload=self._to_bool(overall_raw.get("has_high_pressure_info_overload")),
            has_duplicate_revelations=self._to_bool(overall_raw.get("has_duplicate_revelations")),
            has_preachy_dialogue=self._to_bool(overall_raw.get("has_preachy_dialogue")),
        )
        return Step10GateReport(overall=overall, scene_level=scene_rows)

    def _parse_rewrite_actions(self, raw: object) -> List[DialogueRewriteAction]:
        if not isinstance(raw, list):
            return []
        out: List[DialogueRewriteAction] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            line_id = clean_text(str(item.get("line_id") or ""))
            if not line_id:
                continue
            out.append(
                DialogueRewriteAction(
                    line_id=line_id,
                    failed_gate=self._first_non_empty(clean_text(str(item.get("failed_gate") or "")), "unknown_gate"),
                    rewrite_instruction=self._first_non_empty(
                        clean_text(str(item.get("rewrite_instruction") or "")),
                        "Rewrite this line to satisfy Step10 gate constraints.",
                    ),
                    before=self._first_non_empty(clean_text(str(item.get("before") or "")), "..."),
                    after=self._first_non_empty(clean_text(str(item.get("after") or "")), "..."),
                )
            )
        return out

    def _build_fallback_output(
        self,
        *,
        expected_scene_ids: Sequence[str],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        character_specs: Sequence[CharacterGenerationSpec],
        step12_scene_skeleton_cards: Sequence[Step12SceneSkeletonCard],
        step13_scene_environment_specs: Sequence[Step13SceneEnvironmentSpec],
    ) -> Step14BuilderOutput:
        step12_map = {clean_text(x.scene_id): x for x in step12_scene_skeleton_cards if clean_text(x.scene_id)}
        step13_map = {clean_text(x.scene_id): x for x in step13_scene_environment_specs if clean_text(x.scene_id)}
        step10_map = {clean_text(x.scene_id): x for x in scene_skeleton_cards if clean_text(x.scene_id)}
        emotion_map = {clean_text(x.scene_id): x for x in emotion_rows if clean_text(x.scene_id)}
        overview_map = {clean_text(x.scene_id): x for x in scene_overview_matrix if clean_text(x.scene_id)}
        sheet_map = {clean_text(x.scene_id): x for x in scene_expression_sheets if clean_text(x.scene_id)}
        character_ids = [clean_text(x.character_id) for x in character_specs if clean_text(x.character_id)]

        plan_rows: List[DialoguePlanMatrixRow] = []
        scene_cards: List[SceneDialogueCard] = []
        gate_rows: List[Step10GateSceneRow] = []

        for scene_id in expected_scene_ids:
            card12 = step12_map.get(scene_id)
            spec13 = step13_map.get(scene_id)
            card10 = step10_map.get(scene_id)
            emo = emotion_map.get(scene_id)
            overview = overview_map.get(scene_id)
            sheet = sheet_map.get(scene_id)

            participants = self._fallback_participants(card12=card12, character_ids=character_ids)
            intensity = self._first_valid_int(
                card10.intensity_level if card10 else None,
                overview.intensity_level if overview else None,
                default=3,
            )
            emotion_temp = self._first_valid_int(
                emo.emotion_temperature if emo else None,
                card10.emotion_temperature if card10 else None,
                default=3,
            )
            kip_targets = self._extract_kips(
                [
                    card12.kip_marker if card12 else "",
                    card10.kip_reference if card10 else "",
                    self._pick_default_kip(information_release_table, scene_id),
                ]
            )
            primary_role_ref = self._pick_role_ref(participants=participants, character_specs=character_specs)
            plan_rows.append(
                DialoguePlanMatrixRow(
                    scene_id=scene_id,
                    structure_task=self._first_non_empty(
                        card12.target_and_resistance if card12 else "",
                        card10.structure_task if card10 else "",
                        f"{scene_id} structure task pending",
                    ),
                    audience_task=self._first_non_empty(
                        card10.audience_task if card10 else "",
                        sheet.audience_experience_goal if sheet else "",
                        f"{scene_id} audience task pending",
                    ),
                    intensity_level=intensity,
                    emotion_temperature=emotion_temp,
                    kip_targets=kip_targets,
                    speaker_turn_budget={p: 3 for p in participants[:3]},
                    high_pressure_single_payload_rule=bool(intensity >= 4),
                    source_refs={
                        "structure_task": [f"step12.step12_scene_skeleton_cards.{scene_id}"],
                        "audience_task": [f"step10.scene_skeleton_cards.{scene_id}"],
                        "kip_targets": [f"step6.information_release_table.{kip_targets[0]}" if kip_targets else "step6.information_release_table"],
                        "emotion_temperature": [f"step7.emotion_rows.{scene_id}"],
                    },
                )
            )

            lines = self._build_fallback_lines(
                scene_id=scene_id,
                participants=participants,
                card12=card12,
                card10=card10,
                spec13=spec13,
                intensity=intensity,
                kip_targets=kip_targets,
                primary_role_ref=primary_role_ref,
            )
            silence_point = self._first_non_empty(
                card10.blank_point if card10 else "",
                f"{participants[0]} holds a 1.5s silence before the final answer.",
            )
            ending_hook = self._first_non_empty(
                card12.hook if card12 else "",
                card10.ending_hook if card10 else "",
                f"{scene_id} creates a mandatory unresolved need for next scene.",
            )

            scene_cards.append(
                SceneDialogueCard(
                    scene_id=scene_id,
                    scene_goal=self._first_non_empty(
                        card12.target_and_resistance if card12 else "",
                        card10.structure_task if card10 else "",
                        f"{scene_id} scene goal pending",
                    ),
                    forced_choice=self._first_non_empty(
                        card12.key_choice if card12 else "",
                        card10.key_choice if card10 else "",
                        f"{scene_id} hard choice pending",
                    ),
                    lines=lines,
                    silence_point=silence_point,
                    ending_hook=ending_hook,
                    source_refs={
                        "scene_goal": [f"step12.step12_scene_skeleton_cards.{scene_id}"],
                        "forced_choice": [f"step3.scenes.{scene_id}", f"step5.intensity_rows.{scene_id}"],
                        "ending_hook": [f"step4.hooks.{scene_id}", f"step10.scene_skeleton_cards.{scene_id}"],
                    },
                )
            )

            gate_rows.append(
                Step10GateSceneRow(
                    scene_id=scene_id,
                    has_post_climax_no_aftershock=False,
                    has_high_pressure_info_overload=False,
                    has_duplicate_revelations=False,
                    has_preachy_dialogue=False,
                    evidence=[
                        f"{scene_id} lines use action_bind and single info_function per line.",
                        f"{scene_id} ending_hook remains consequence-oriented.",
                    ],
                )
            )

        line_source_map = self._build_line_source_map(scene_cards)
        binding = self._compute_binding_report(expected_scene_ids=expected_scene_ids, scene_cards=scene_cards)
        gate = Step10GateReport(
            overall=Step10GateOverall(
                has_post_climax_no_aftershock=False,
                has_high_pressure_info_overload=False,
                has_duplicate_revelations=False,
                has_preachy_dialogue=False,
            ),
            scene_level=gate_rows,
        )
        return Step14BuilderOutput(
            dialogue_plan_matrix=plan_rows,
            scene_dialogue_cards=scene_cards,
            line_source_map=line_source_map,
            cross_stage_binding_report=binding,
            step10_gate_report=gate,
            targeted_rewrite_actions=[],
        )

    def _build_fallback_lines(
        self,
        *,
        scene_id: str,
        participants: Sequence[str],
        card12: Optional[Step12SceneSkeletonCard],
        card10: Optional[SceneSkeletonCard],
        spec13: Optional[Step13SceneEnvironmentSpec],
        intensity: int,
        kip_targets: Sequence[str],
        primary_role_ref: str,
    ) -> List[DialogueLineSpec]:
        people = list(participants) or ["A", "B"]
        if len(people) == 1:
            people.append("B")

        kips = list(kip_targets) or ["K1"]
        observables = list(spec13.observable_inventory) if spec13 else []

        def observable_bind(idx: int) -> str:
            if idx < len(observables):
                obs = observables[idx]
                return f"{obs.obs_id} {obs.object_name} @ {obs.location_zone}/{obs.time_slice}"
            return f"{scene_id}-OBS-{idx + 1:02d} observable placeholder"

        entry_text = self._first_non_empty(
            card12.entry_point if card12 else "",
            card10.entry_state if card10 else "",
            f"{scene_id} entry pressure",
        )
        escalation_text = self._first_non_empty(
            card12.action_escalation if card12 else "",
            card10.action_escalation if card10 else "",
            f"{scene_id} escalation action",
        )
        choice_text = self._first_non_empty(
            card12.key_choice if card12 else "",
            card10.key_choice if card10 else "",
            "A/B decision required now",
        )
        result_text = self._first_non_empty(
            card12.result if card12 else "",
            card10.result if card10 else "",
            f"{scene_id} consequence lands",
        )
        hook_text = self._first_non_empty(
            card12.hook if card12 else "",
            card10.ending_hook if card10 else "",
            f"{scene_id} unresolved need remains",
        )

        utterances = [
            f"First confirm the pressure state: {entry_text}",
            f"Answer directly, do you accept this boundary: {choice_text}",
            f"Escalation starts now: {escalation_text}",
            "Only two exchanges remain, delay is no longer valid.",
            f"Final answer now, consequence executes immediately: {result_text}",
            f"Recorded and moved to consequence handling: {hook_text}",
        ]

        out: List[DialogueLineSpec] = []
        for idx in range(len(BEAT_SEQUENCE)):
            info_function = INFO_FUNCTIONS[idx % len(INFO_FUNCTIONS)]
            if intensity >= 4 and info_function == "误导":
                info_function = "推进"

            speaker = people[idx % len(people)]
            target = people[(idx + 1) % len(people)]
            line_id = f"{scene_id}-L{idx + 1:02d}"
            role_ref = primary_role_ref or "step11.character_specs.C01"
            info_ref = f"step6.information_release_table.{kips[0]}" if kips else "step6.information_release_table"

            out.append(
                DialogueLineSpec(
                    line_id=line_id,
                    beat_id=BEAT_SEQUENCE[idx],
                    speaker=speaker,
                    utterance=utterances[idx],
                    intent=INTENTS[idx],
                    tactic=TACTICS[idx],
                    target=target,
                    subtext=f"{speaker} forces {target} to pay visible cost instead of postponing.",
                    action_bind=observable_bind(idx),
                    info_function=info_function,
                    emotion_delta="+1" if idx in (2, 4) else "0",
                    risk_flags=DialogueRiskFlags(
                        high_pressure_info_overload_risk=False,
                        duplicate_revelation_risk=False,
                        preachy_dialogue_risk=False,
                    ),
                    source_refs={
                        "structure": [f"step12.step12_scene_skeleton_cards.{scene_id}"],
                        "role": [role_ref],
                        "info": [info_ref],
                        "emotion": [f"step7.emotion_rows.{scene_id}"],
                        "environment": [f"step13.scene_environment_specs.{scene_id}"],
                        "expression": [f"step9.scene_expression_sheets.{scene_id}"],
                        "step10_gate": [f"step10.scene_skeleton_cards.{scene_id}"],
                    },
                )
            )
        return out

    def _merge_plan_rows(
        self,
        *,
        parsed_rows: Dict[str, DialoguePlanMatrixRow],
        fallback_rows: Dict[str, DialoguePlanMatrixRow],
        expected_scene_ids: Sequence[str],
    ) -> List[DialoguePlanMatrixRow]:
        out: List[DialoguePlanMatrixRow] = []
        for scene_id in expected_scene_ids:
            parsed = parsed_rows.get(scene_id)
            fallback = fallback_rows.get(scene_id)
            if parsed is None and fallback is not None:
                out.append(fallback)
                continue
            if parsed is None or fallback is None:
                continue
            if not self._plan_row_is_usable(parsed):
                out.append(fallback)
                continue

            source_refs = self._merge_field_source_refs(
                parsed_refs=parsed.source_refs,
                fallback_refs=fallback.source_refs,
                required_rules=REQUIRED_PLAN_SOURCE_RULES,
                scene_id=scene_id,
            )
            intensity = self._first_valid_int(parsed.intensity_level, fallback.intensity_level, default=3)
            high_pressure_rule = parsed.high_pressure_single_payload_rule
            if intensity >= 4:
                high_pressure_rule = True
            out.append(
                DialoguePlanMatrixRow(
                    scene_id=scene_id,
                    structure_task=self._first_non_empty(parsed.structure_task, fallback.structure_task),
                    audience_task=self._first_non_empty(parsed.audience_task, fallback.audience_task),
                    intensity_level=intensity,
                    emotion_temperature=self._first_valid_int(
                        parsed.emotion_temperature,
                        fallback.emotion_temperature,
                        default=3,
                    ),
                    kip_targets=parsed.kip_targets or fallback.kip_targets,
                    speaker_turn_budget=parsed.speaker_turn_budget or fallback.speaker_turn_budget,
                    high_pressure_single_payload_rule=high_pressure_rule,
                    source_refs=source_refs,
                )
            )
        return out

    def _merge_scene_cards(
        self,
        *,
        parsed_cards: Dict[str, SceneDialogueCard],
        fallback_cards: Dict[str, SceneDialogueCard],
        expected_scene_ids: Sequence[str],
    ) -> List[SceneDialogueCard]:
        out: List[SceneDialogueCard] = []
        for scene_id in expected_scene_ids:
            parsed = parsed_cards.get(scene_id)
            fallback = fallback_cards.get(scene_id)
            if parsed is None and fallback is not None:
                out.append(fallback)
                continue
            if parsed is None or fallback is None:
                continue
            if not self._scene_card_is_usable(parsed):
                out.append(fallback)
                continue

            merged_lines = self._merge_dialogue_lines(
                parsed_lines=parsed.lines,
                fallback_lines=fallback.lines,
                scene_id=scene_id,
            )
            source_refs = self._merge_field_source_refs(
                parsed_refs=parsed.source_refs,
                fallback_refs=fallback.source_refs,
                required_rules=REQUIRED_CARD_SOURCE_RULES,
                scene_id=scene_id,
            )
            out.append(
                SceneDialogueCard(
                    scene_id=scene_id,
                    scene_goal=self._first_non_empty(parsed.scene_goal, fallback.scene_goal),
                    forced_choice=self._first_non_empty(parsed.forced_choice, fallback.forced_choice),
                    lines=merged_lines,
                    silence_point=self._first_non_empty(parsed.silence_point, fallback.silence_point),
                    ending_hook=self._first_non_empty(parsed.ending_hook, fallback.ending_hook),
                    source_refs=source_refs,
                )
            )
        return out

    def _merge_dialogue_lines(
        self,
        *,
        parsed_lines: Sequence[DialogueLineSpec],
        fallback_lines: Sequence[DialogueLineSpec],
        scene_id: str,
    ) -> List[DialogueLineSpec]:
        if not parsed_lines:
            return list(fallback_lines)
        out: List[DialogueLineSpec] = []
        max_len = max(len(parsed_lines), len(fallback_lines))
        for idx in range(max_len):
            parsed = parsed_lines[idx] if idx < len(parsed_lines) else None
            fallback = fallback_lines[idx] if idx < len(fallback_lines) else None
            if parsed is None and fallback is not None:
                out.append(fallback)
                continue
            if parsed is None:
                continue
            if fallback is None:
                if self._dialogue_line_is_usable(parsed):
                    out.append(parsed)
                continue
            if not self._dialogue_line_is_usable(parsed):
                out.append(fallback)
                continue

            source_refs = self._merge_field_source_refs(
                parsed_refs=parsed.source_refs,
                fallback_refs=fallback.source_refs,
                required_rules=REQUIRED_LINE_SOURCE_RULES,
                scene_id=scene_id,
            )
            out.append(
                DialogueLineSpec(
                    line_id=self._first_non_empty(parsed.line_id, fallback.line_id),
                    beat_id=self._first_non_empty(parsed.beat_id, fallback.beat_id),
                    speaker=self._first_non_empty(parsed.speaker, fallback.speaker),
                    utterance=self._first_non_empty(parsed.utterance, fallback.utterance),
                    intent=self._first_non_empty(parsed.intent, fallback.intent),
                    tactic=self._first_non_empty(parsed.tactic, fallback.tactic),
                    target=self._first_non_empty(parsed.target, fallback.target),
                    subtext=self._first_non_empty(parsed.subtext, fallback.subtext),
                    action_bind=self._first_non_empty(parsed.action_bind, fallback.action_bind),
                    info_function=self._normalize_info_function(parsed.info_function or fallback.info_function),
                    emotion_delta=self._first_non_empty(parsed.emotion_delta, fallback.emotion_delta),
                    risk_flags=DialogueRiskFlags(
                        high_pressure_info_overload_risk=False,
                        duplicate_revelation_risk=False,
                        preachy_dialogue_risk=self._scene_has_preachy_dialogue(
                            SceneDialogueCard(
                                scene_id=scene_id,
                                scene_goal="",
                                forced_choice="",
                                lines=[parsed],
                                silence_point="",
                                ending_hook="",
                                source_refs={},
                            )
                        ),
                    ),
                    source_refs=source_refs,
                )
            )
        return out or list(fallback_lines)

    def _merge_gate_reports(
        self,
        *,
        parsed: Optional[Step10GateReport],
        fallback: Step10GateReport,
        expected_scene_ids: Sequence[str],
    ) -> Step10GateReport:
        if parsed is None:
            return fallback

        fallback_rows = {x.scene_id: x for x in fallback.scene_level}
        parsed_rows = {x.scene_id: x for x in parsed.scene_level}
        merged_rows: List[Step10GateSceneRow] = []
        for scene_id in expected_scene_ids:
            p = parsed_rows.get(scene_id)
            f = fallback_rows.get(scene_id)
            if p is None and f is not None:
                merged_rows.append(f)
                continue
            if p is None:
                merged_rows.append(
                    Step10GateSceneRow(
                        scene_id=scene_id,
                        has_post_climax_no_aftershock=False,
                        has_high_pressure_info_overload=False,
                        has_duplicate_revelations=False,
                        has_preachy_dialogue=False,
                        evidence=[f"{scene_id} gate row injected."],
                    )
                )
                continue
            if f is None:
                merged_rows.append(p)
                continue
            merged_rows.append(
                Step10GateSceneRow(
                    scene_id=scene_id,
                    has_post_climax_no_aftershock=p.has_post_climax_no_aftershock,
                    has_high_pressure_info_overload=p.has_high_pressure_info_overload,
                    has_duplicate_revelations=p.has_duplicate_revelations,
                    has_preachy_dialogue=p.has_preachy_dialogue,
                    evidence=unique_keep_order(list(p.evidence) + list(f.evidence)),
                )
            )

        overall = Step10GateOverall(
            has_post_climax_no_aftershock=any(x.has_post_climax_no_aftershock for x in merged_rows)
            or parsed.overall.has_post_climax_no_aftershock,
            has_high_pressure_info_overload=any(x.has_high_pressure_info_overload for x in merged_rows)
            or parsed.overall.has_high_pressure_info_overload,
            has_duplicate_revelations=any(x.has_duplicate_revelations for x in merged_rows)
            or parsed.overall.has_duplicate_revelations,
            has_preachy_dialogue=any(x.has_preachy_dialogue for x in merged_rows)
            or parsed.overall.has_preachy_dialogue,
        )
        return Step10GateReport(overall=overall, scene_level=merged_rows)

    def _stabilize_gate_report(
        self,
        *,
        raw_gate_report: Step10GateReport,
        expected_scene_ids: Sequence[str],
        merged_rows: Sequence[DialoguePlanMatrixRow],
        merged_cards: Sequence[SceneDialogueCard],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
    ) -> Step10GateReport:
        raw_row_map = {row.scene_id: row for row in raw_gate_report.scene_level}
        row_map = {row.scene_id: row for row in merged_rows}
        card_map = {card.scene_id: card for card in merged_cards}
        overview_map = {
            clean_text(row.scene_id): row
            for row in scene_overview_matrix
            if clean_text(row.scene_id)
        }
        step10_map = {
            clean_text(row.scene_id): row
            for row in scene_skeleton_cards
            if clean_text(row.scene_id)
        }
        duplicate_signatures = self._build_duplicate_signature_index(merged_cards)

        stabilized_rows: List[Step10GateSceneRow] = []
        for scene_id in expected_scene_ids:
            plan_row = row_map.get(scene_id)
            card = card_map.get(scene_id)
            raw_row = raw_row_map.get(scene_id)
            if card is None:
                stabilized_rows.append(
                    Step10GateSceneRow(
                        scene_id=scene_id,
                        has_post_climax_no_aftershock=False,
                        has_high_pressure_info_overload=False,
                        has_duplicate_revelations=False,
                        has_preachy_dialogue=False,
                        evidence=[f"{scene_id} missing merged card; gate neutralized by fallback."],
                    )
                )
                continue

            aftershock = self._scene_has_post_climax_no_aftershock(
                scene_id=scene_id,
                card=card,
                overview_map=overview_map,
                step10_map=step10_map,
                expected_scene_ids=expected_scene_ids,
            )
            overload = self._scene_has_high_pressure_info_overload(
                row=plan_row,
                card=card,
            )
            duplicate = self._scene_has_duplicate_revelations(
                scene_id=scene_id,
                card=card,
                duplicate_signatures=duplicate_signatures,
            )
            preachy = self._scene_has_preachy_dialogue(card)

            evidence = [
                f"{scene_id} gate stabilized from merged dialogue card.",
                f"aftershock={aftershock}, overload={overload}, duplicate={duplicate}, preachy={preachy}",
            ]
            if raw_row is not None:
                evidence.extend(self._to_list(raw_row.evidence))
            stabilized_rows.append(
                Step10GateSceneRow(
                    scene_id=scene_id,
                    has_post_climax_no_aftershock=aftershock,
                    has_high_pressure_info_overload=overload,
                    has_duplicate_revelations=duplicate,
                    has_preachy_dialogue=preachy,
                    evidence=unique_keep_order(evidence),
                )
            )

        overall = Step10GateOverall(
            has_post_climax_no_aftershock=any(row.has_post_climax_no_aftershock for row in stabilized_rows),
            has_high_pressure_info_overload=any(row.has_high_pressure_info_overload for row in stabilized_rows),
            has_duplicate_revelations=any(row.has_duplicate_revelations for row in stabilized_rows),
            has_preachy_dialogue=any(row.has_preachy_dialogue for row in stabilized_rows),
        )
        return Step10GateReport(overall=overall, scene_level=stabilized_rows)

    def _scene_has_post_climax_no_aftershock(
        self,
        *,
        scene_id: str,
        card: SceneDialogueCard,
        overview_map: Dict[str, SceneOverviewMatrixRow],
        step10_map: Dict[str, SceneSkeletonCard],
        expected_scene_ids: Sequence[str],
    ) -> bool:
        overview = overview_map.get(scene_id)
        is_climax = bool(getattr(overview, "is_climax_node", False))
        if not is_climax:
            return False
        current_idx = scene_id_key(scene_id)
        if any(scene_id_key(other_id) > current_idx for other_id in expected_scene_ids):
            return False
        evidence_blob = " ".join(
            [
                clean_text(card.ending_hook),
                clean_text(card.lines[-1].utterance if card.lines else ""),
                clean_text(getattr(step10_map.get(scene_id), "ending_hook", "")),
            ]
        ).lower()
        aftershock_markers = (
            "后果",
            "余震",
            "记录",
            "回执",
            "期限",
            "必须处理",
            "consequence",
            "record",
            "deadline",
            "next scene",
        )
        return not any(marker in evidence_blob for marker in aftershock_markers)

    def _scene_has_high_pressure_info_overload(
        self,
        *,
        row: Optional[DialoguePlanMatrixRow],
        card: SceneDialogueCard,
    ) -> bool:
        intensity = self._first_valid_int(getattr(row, "intensity_level", None), default=3)
        if intensity < 4:
            return False
        risky_lines = sum(
            1
            for line in card.lines
            if line.risk_flags.high_pressure_info_overload_risk
        )
        expository_lines = sum(
            1
            for line in card.lines
            if self._line_looks_expository(line.utterance)
        )
        return risky_lines >= 2 and expository_lines >= 2

    def _scene_has_duplicate_revelations(
        self,
        *,
        scene_id: str,
        card: SceneDialogueCard,
        duplicate_signatures: Dict[str, List[str]],
    ) -> bool:
        texts = [clean_text(card.ending_hook)]
        texts.extend(clean_text(line.utterance) for line in card.lines[-2:])
        for text in texts:
            signature = self._duplicate_signature(text)
            if not signature:
                continue
            owners = duplicate_signatures.get(signature) or []
            if any(owner != scene_id for owner in owners):
                return True
        return False

    @staticmethod
    def _scene_has_preachy_dialogue(card: SceneDialogueCard) -> bool:
        preachy_markers = (
            "真正的问题是",
            "这说明",
            "这证明",
            "你要明白",
            "我们都知道",
            "归根结底",
            "本质上",
            "所谓",
        )
        for line in card.lines:
            text = clean_text(line.utterance).lower()
            if not text:
                continue
            if any(marker in text for marker in preachy_markers):
                return True
        return False

    @staticmethod
    def _line_looks_expository(text: object) -> bool:
        value = clean_text(str(text)).lower()
        if not value:
            return False
        markers = (
            "because",
            "therefore",
            "也就是说",
            "意思是",
            "换句话说",
            "真相是",
            "你要明白",
        )
        return any(marker in value for marker in markers)

    def _build_duplicate_signature_index(
        self,
        scene_cards: Sequence[SceneDialogueCard],
    ) -> Dict[str, List[str]]:
        index: Dict[str, List[str]] = {}
        for card in scene_cards:
            candidates = [clean_text(card.ending_hook)]
            candidates.extend(clean_text(line.utterance) for line in card.lines[-2:])
            for text in candidates:
                signature = self._duplicate_signature(text)
                if not signature:
                    continue
                index.setdefault(signature, []).append(card.scene_id)
        return index

    @staticmethod
    def _duplicate_signature(text: object) -> str:
        value = clean_text(str(text)).lower()
        if not value:
            return ""
        value = re.sub(r"s\d+", "", value)
        value = re.sub(r"k\d+", "", value)
        value = re.sub(r"\d{1,2}:\d{2}", "", value)
        value = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", value)
        value = re.sub(r"\s+", " ", value).strip()
        if len(value) < 20:
            return ""
        return value

    def _build_fallback_rewrite_actions(
        self,
        *,
        gate_report: Step10GateReport,
        scene_cards: Sequence[SceneDialogueCard],
    ) -> List[DialogueRewriteAction]:
        if not (
            gate_report.overall.has_post_climax_no_aftershock
            or gate_report.overall.has_high_pressure_info_overload
            or gate_report.overall.has_duplicate_revelations
            or gate_report.overall.has_preachy_dialogue
        ):
            return []

        card_map = {x.scene_id: x for x in scene_cards}
        actions: List[DialogueRewriteAction] = []
        for row in gate_report.scene_level:
            failed: List[str] = []
            if row.has_post_climax_no_aftershock:
                failed.append("has_post_climax_no_aftershock")
            if row.has_high_pressure_info_overload:
                failed.append("has_high_pressure_info_overload")
            if row.has_duplicate_revelations:
                failed.append("has_duplicate_revelations")
            if row.has_preachy_dialogue:
                failed.append("has_preachy_dialogue")
            if not failed:
                continue

            card = card_map.get(row.scene_id)
            if not card or not card.lines:
                continue
            line = card.lines[-1]
            actions.append(
                DialogueRewriteAction(
                    line_id=line.line_id,
                    failed_gate=",".join(failed),
                    rewrite_instruction="Convert this line to action-evidence and remove repeated/thematic lecture content.",
                    before=line.utterance,
                    after=f"[rewritten] {line.utterance}",
                )
            )
        return actions

    def _build_line_source_map(self, scene_cards: Sequence[SceneDialogueCard]) -> List[LineSourceMapRow]:
        out: List[LineSourceMapRow] = []
        for card in scene_cards:
            for line in card.lines:
                refs: List[str] = []
                for values in line.source_refs.values():
                    refs.extend(self._to_list(values))
                out.append(
                    LineSourceMapRow(
                        line_id=line.line_id,
                        scene_id=card.scene_id,
                        source_refs=unique_keep_order(refs),
                    )
                )
        return out

    def _compute_binding_report(
        self,
        *,
        expected_scene_ids: Sequence[str],
        scene_cards: Sequence[SceneDialogueCard],
    ) -> CrossStageBindingReport:
        expected = set(expected_scene_ids)
        got = {clean_text(x.scene_id) for x in scene_cards if clean_text(x.scene_id)}
        scene_coverage_ok = got == expected

        total = 0
        covered = 0
        missing: List[str] = []
        for card in scene_cards:
            for line in card.lines:
                total += 1
                missing_keys = [
                    key for key in REQUIRED_LINE_SOURCE_RULES.keys()
                    if not self._to_list(line.source_refs.get(key))
                ]
                if missing_keys:
                    missing.append(f"{line.line_id}: missing source categories {', '.join(missing_keys)}")
                else:
                    covered += 1

        ratio = float(covered) / float(total) if total > 0 else 0.0
        if not scene_coverage_ok:
            missing.append("scene_coverage_mismatch: expected scenes are not fully covered.")

        return CrossStageBindingReport(
            scene_coverage_ok=scene_coverage_ok,
            line_level_binding_coverage=max(0.0, min(1.0, ratio)),
            missing_binding_items=unique_keep_order(missing),
        )

    def _plan_row_is_usable(self, row: DialoguePlanMatrixRow) -> bool:
        if self._has_placeholder_text(row.structure_task) or self._has_placeholder_text(row.audience_task):
            return False
        if not row.kip_targets:
            return False
        return self._source_refs_cover_rules(row.source_refs, REQUIRED_PLAN_SOURCE_RULES)

    def _scene_card_is_usable(self, card: SceneDialogueCard) -> bool:
        if (
            self._has_placeholder_text(card.scene_goal)
            or self._has_placeholder_text(card.forced_choice)
            or self._has_placeholder_text(card.silence_point)
            or self._has_placeholder_text(card.ending_hook)
        ):
            return False
        if not card.lines:
            return False
        if not self._source_refs_cover_rules(card.source_refs, REQUIRED_CARD_SOURCE_RULES):
            return False
        return all(self._dialogue_line_is_usable(line) for line in card.lines)

    def _dialogue_line_is_usable(self, line: DialogueLineSpec) -> bool:
        if (
            self._has_placeholder_text(line.utterance)
            or self._has_placeholder_text(line.subtext)
            or self._has_placeholder_text(line.action_bind)
        ):
            return False
        return self._source_refs_cover_rules(line.source_refs, REQUIRED_LINE_SOURCE_RULES)

    def _source_refs_cover_rules(
        self,
        source_refs: Dict[str, List[str]],
        required_rules: Dict[str, List[str]],
    ) -> bool:
        for field, rules in required_rules.items():
            values = self._sanitize_source_ref_list(
                refs=self._to_list(source_refs.get(field)),
                allowed_prefixes=rules,
            )
            if not values:
                return False
        return True

    @staticmethod
    def _has_placeholder_text(value: object) -> bool:
        text = clean_text(str(value)).lower()
        if not text:
            return True
        placeholders = (
            "pending",
            "placeholder",
            "todo",
            "tbd",
            "待补",
            "待定",
            "未定",
        )
        return any(token in text for token in placeholders)

    def _normalize_field_source_refs(
        self,
        *,
        raw_refs: object,
        required_rules: Dict[str, List[str]],
        scene_id: str,
    ) -> Dict[str, List[str]]:
        raw = raw_refs if isinstance(raw_refs, dict) else {}
        out: Dict[str, List[str]] = {}
        for field, rules in required_rules.items():
            out[field] = self._sanitize_source_ref_list(
                refs=self._to_list(raw.get(field)),
                allowed_prefixes=rules,
            )
        return out

    def _merge_field_source_refs(
        self,
        *,
        parsed_refs: Dict[str, List[str]],
        fallback_refs: Dict[str, List[str]],
        required_rules: Dict[str, List[str]],
        scene_id: str,
    ) -> Dict[str, List[str]]:
        out: Dict[str, List[str]] = {}
        for field, rules in required_rules.items():
            merged = unique_keep_order(
                self._sanitize_source_ref_list(
                    refs=self._to_list(parsed_refs.get(field)),
                    allowed_prefixes=rules,
                )
                + self._sanitize_source_ref_list(
                    refs=self._to_list(fallback_refs.get(field)),
                    allowed_prefixes=rules,
                )
            )
            if not merged:
                merged = [self._default_source_ref(rules[0], scene_id=scene_id)]
            out[field] = merged
        return out

    @staticmethod
    def _sanitize_source_ref_list(
        *,
        refs: Sequence[str],
        allowed_prefixes: Sequence[str],
    ) -> List[str]:
        out: List[str] = []
        for ref in refs:
            text = clean_text(str(ref))
            if not text:
                continue
            if "MISSING_SOURCE" in text or "shared_context" in text:
                continue
            if any(text.startswith(prefix) for prefix in allowed_prefixes):
                out.append(text)
        return unique_keep_order(out)

    @staticmethod
    def _default_source_ref(prefix: str, *, scene_id: str) -> str:
        if prefix == "step11.character_specs":
            return "step11.character_specs.C01"
        if prefix == "step6.information_release_table":
            return "step6.information_release_table"
        if prefix in {
            "step12.step12_scene_skeleton_cards",
            "step7.emotion_rows",
            "step13.scene_environment_specs",
            "step9.scene_expression_sheets",
            "step10.scene_skeleton_cards",
            "step3.scenes",
            "step5.intensity_rows",
            "step4.hooks",
        }:
            return f"{prefix}.{scene_id}"
        return prefix

    def _parse_turn_budget(self, raw: object) -> Dict[str, int]:
        if not isinstance(raw, dict):
            return {}
        out: Dict[str, int] = {}
        for key, value in raw.items():
            speaker = clean_text(str(key))
            if not speaker:
                continue
            out[speaker] = max(0, self._first_valid_int(value, default=0))
        return out

    def _extract_kips(self, values: object) -> List[str]:
        if isinstance(values, list):
            probes = [clean_text(str(x)) for x in values if clean_text(str(x))]
        else:
            probes = [clean_text(str(values))]
        out: List[str] = []
        for text in probes:
            for match in re.findall(r"(K\d+)", text, flags=re.IGNORECASE):
                out.append(match.upper())
        return unique_keep_order(out)

    def _pick_default_kip(self, rows: Sequence[InformationReleaseRow], scene_id: str) -> str:
        if not rows:
            return "K1"
        idx = max(0, scene_id_key(scene_id) - 1)
        if idx < len(rows):
            return clean_text(rows[idx].kip_id) or "K1"
        return clean_text(rows[0].kip_id) or "K1"

    def _fallback_participants(
        self,
        *,
        card12: Optional[Step12SceneSkeletonCard],
        character_ids: Sequence[str],
    ) -> List[str]:
        participants = unique_keep_order(self._to_list(card12.participants if card12 else []))
        if participants:
            return participants[:3]
        if character_ids:
            if len(character_ids) == 1:
                return [character_ids[0], "B"]
            return list(character_ids[:3])
        return ["A", "B"]

    def _pick_role_ref(
        self,
        *,
        participants: Sequence[str],
        character_specs: Sequence[CharacterGenerationSpec],
    ) -> str:
        participant_text = " ".join(participants)
        for spec in character_specs:
            cid = clean_text(spec.character_id)
            name = clean_text(spec.entity_name)
            if cid and cid in participant_text:
                return f"step11.character_specs.{cid}"
            if name and name in participant_text:
                return f"step11.character_specs.{cid or name}"
        if character_specs:
            return f"step11.character_specs.{clean_text(character_specs[0].character_id) or 'C01'}"
        return "step11.character_specs.C01"

    def _normalize_info_function(self, value: object) -> str:
        text = clean_text(str(value))
        if text in INFO_FUNCTIONS:
            return text
        return "推进"

    @staticmethod
    def _clamp_int(value: object, *, default: int) -> int:
        try:
            n = int(value)
        except Exception:
            n = int(default)
        return max(1, min(5, n))

    @staticmethod
    def _first_valid_int(*values: object, default: int) -> int:
        for value in values:
            try:
                return int(value)
            except Exception:
                continue
        return int(default)

    @staticmethod
    def _to_list(raw: object) -> List[str]:
        if isinstance(raw, list):
            return unique_keep_order([str(x) for x in raw if clean_text(str(x))])
        if isinstance(raw, str):
            text = clean_text(raw)
            if not text:
                return []
            parts = re.split(r"[;,/|]+", text)
            return unique_keep_order([x for x in parts if clean_text(x)])
        return []

    @staticmethod
    def _to_bool(value: object) -> bool:
        if isinstance(value, bool):
            return value
        text = clean_text(str(value)).lower()
        return text in ("true", "1", "yes", "y", "on", "是")

    @staticmethod
    def _first_non_empty(*values: str) -> str:
        for value in values:
            text = clean_text(str(value))
            if text:
                return text
        return ""
