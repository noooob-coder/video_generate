"""
Model-first builder for Step 14 scene dialogue orchestration.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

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

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("step14_dialogue_builder")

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

        system_prompt = self._prompt_manager.get("step14_dialogue_builder")
        user_prompt = self._build_user_prompt(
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
            step12_scene_skeleton_cards=step12_scene_skeleton_cards,
            step13_scene_environment_specs=step13_scene_environment_specs,
            revision_notes=revision_notes,
        )
        response_text = self._invoke(system_prompt=system_prompt, user_prompt=user_prompt)
        payload = parse_json_object(response_text or "")
        if response_text and not payload:
            strict_prompt = (
                "Previous output was not valid JSON. Return strict JSON only.\n"
                + user_prompt
            )
            response_text = self._invoke(system_prompt=system_prompt, user_prompt=strict_prompt)
            payload = parse_json_object(response_text or "")

        expected_scene_ids = [
            clean_text(x.scene_id)
            for x in sorted(step12_scene_skeleton_cards, key=lambda item: scene_id_key(item.scene_id))
            if clean_text(x.scene_id)
        ]

        parsed_rows = self._parse_plan_rows(payload.get("dialogue_plan_matrix"), expected_scene_ids=expected_scene_ids)
        parsed_cards = self._parse_scene_dialogue_cards(
            payload.get("scene_dialogue_cards"),
            expected_scene_ids=expected_scene_ids,
        )
        parsed_gate = self._parse_gate_report(payload.get("step10_gate_report"), expected_scene_ids=expected_scene_ids)
        parsed_rewrites = self._parse_rewrite_actions(payload.get("targeted_rewrite_actions"))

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
        gate_report = self._merge_gate_reports(
            parsed=parsed_gate,
            fallback=fallback.step10_gate_report,
            expected_scene_ids=expected_scene_ids,
        )
        rewrite_actions = parsed_rewrites or self._build_fallback_rewrite_actions(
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

    def _invoke(self, *, system_prompt: str, user_prompt: str) -> Optional[str]:
        for attempt in range(self._MAX_INVOKE_RETRIES):
            try:
                response = self._llm.invoke([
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
            "step1": {
                "analysis": analysis.model_dump(mode="json"),
                "card": card.model_dump(mode="json"),
                "conflict_matrix": conflict_matrix.model_dump(mode="json"),
            },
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
            "step9_global_expression_rules": global_expression_rules.model_dump(mode="json")
            if global_expression_rules
            else None,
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
                {
                    "character_id": x.character_id,
                    "entity_name": x.entity_name,
                    "identity_summary": x.identity_summary,
                    "anchor_from_steps": list(x.anchor_from_steps),
                }
                for x in character_specs
            ],
            "step12_scene_skeleton_cards": [x.model_dump(mode="json") for x in step12_scene_skeleton_cards],
            "step13_scene_environment_specs": [
                {
                    "scene_id": x.scene_id,
                    "scene_identity": x.scene_identity,
                    "observable_inventory_top": [item.model_dump(mode="json") for item in x.observable_inventory[:8]],
                }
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
            role_ref = primary_role_ref or "MISSING_SOURCE: step11.character_specs"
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

            merged_lines = parsed.lines or fallback.lines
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
            refs = self._to_list(raw.get(field))
            if not refs:
                refs = [f"MISSING_SOURCE: {rules[0]}.{scene_id}"]
            out[field] = refs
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
            merged = unique_keep_order(self._to_list(parsed_refs.get(field)) + self._to_list(fallback_refs.get(field)))
            if not merged:
                merged = [f"MISSING_SOURCE: {rules[0]}.{scene_id}"]
            out[field] = merged
        return out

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
        return "MISSING_SOURCE: step11.character_specs"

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
