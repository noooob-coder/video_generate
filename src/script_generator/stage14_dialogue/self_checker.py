"""
Step 14 model-only self-check for dialogue orchestration outputs.
"""

from __future__ import annotations

import json
from typing import Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...interfaces import ILLMProvider
from ...models import (
    CrossStageBindingReport,
    DialoguePlanMatrixRow,
    DialogueRewriteAction,
    LineSourceMapRow,
    SceneDialogueCard,
    Step10GateReport,
    Step14SelfCheck,
)
from .builder import REQUIRED_LINE_SOURCE_RULES
from .utils import clean_text, parse_json_object, unique_keep_order


class Step14DialogueSelfChecker:
    """Model-only quality check for Step14 outputs."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("step14_dialogue_self_checker")

    def evaluate(
        self,
        *,
        dialogue_plan_matrix: Sequence[DialoguePlanMatrixRow],
        scene_dialogue_cards: Sequence[SceneDialogueCard],
        line_source_map: Sequence[LineSourceMapRow],
        cross_stage_binding_report: CrossStageBindingReport,
        step10_gate_report: Step10GateReport,
        targeted_rewrite_actions: Sequence[DialogueRewriteAction],
        expected_scene_ids: Sequence[str],
    ) -> Step14SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step14SelfCheck,
                note="Production mode: Step14 checker skipped.",
            )

        if not scene_dialogue_cards or not expected_scene_ids:
            return Step14SelfCheck(
                has_multi_scene_coverage=False,
                has_line_level_source_refs=False,
                has_full_upstream_binding=False,
                has_scene_id_consistent_binding=False,
                has_no_unanchored_dialogue=False,
                has_no_cross_stage_conflict=False,
                has_post_climax_no_aftershock=True,
                has_high_pressure_info_overload=True,
                has_duplicate_revelations=True,
                has_preachy_dialogue=True,
                passed=False,
                notes=["Step14 critical artifacts are empty."],
                retry_suggestions=["Generate Step14 dialogue artifacts first."],
            )

        structural_flags = self._compute_structural_flags(
            scene_dialogue_cards=scene_dialogue_cards,
            line_source_map=line_source_map,
            cross_stage_binding_report=cross_stage_binding_report,
            expected_scene_ids=expected_scene_ids,
        )

        system_prompt = self._prompt_manager.get("step14_dialogue_self_checker")
        user_prompt = (
            "Please evaluate Step14 dialogue output:\n"
            f"{json.dumps(self._payload(dialogue_plan_matrix, scene_dialogue_cards, line_source_map, cross_stage_binding_report, step10_gate_report, targeted_rewrite_actions, expected_scene_ids, structural_flags), ensure_ascii=False)}\n"
        )
        try:
            response = self._llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ])
        except Exception:
            return self._fallback_from_gate(
                step10_gate_report=step10_gate_report,
                structural_flags=structural_flags,
            )

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        return self._parse(
            payload.get("self_check"),
            step10_gate_report=step10_gate_report,
            structural_flags=structural_flags,
        )

    @staticmethod
    def _payload(
        dialogue_plan_matrix: Sequence[DialoguePlanMatrixRow],
        scene_dialogue_cards: Sequence[SceneDialogueCard],
        line_source_map: Sequence[LineSourceMapRow],
        cross_stage_binding_report: CrossStageBindingReport,
        step10_gate_report: Step10GateReport,
        targeted_rewrite_actions: Sequence[DialogueRewriteAction],
        expected_scene_ids: Sequence[str],
        structural_flags: dict,
    ) -> dict:
        return {
            "expected_scene_ids": [clean_text(x) for x in expected_scene_ids if clean_text(x)],
            "required_line_source_rules": REQUIRED_LINE_SOURCE_RULES,
            "dialogue_plan_matrix": [x.model_dump(mode="json") for x in dialogue_plan_matrix],
            "scene_dialogue_cards": [x.model_dump(mode="json") for x in scene_dialogue_cards],
            "line_source_map": [x.model_dump(mode="json") for x in line_source_map],
            "cross_stage_binding_report": cross_stage_binding_report.model_dump(mode="json"),
            "structural_binding_summary": structural_flags,
            "step10_gate_report": step10_gate_report.model_dump(mode="json"),
            "targeted_rewrite_actions": [x.model_dump(mode="json") for x in targeted_rewrite_actions],
        }

    def _fallback_from_gate(
        self,
        *,
        step10_gate_report: Step10GateReport,
        structural_flags: dict,
    ) -> Step14SelfCheck:
        return Step14SelfCheck(
            has_multi_scene_coverage=bool(structural_flags.get("has_multi_scene_coverage")),
            has_line_level_source_refs=bool(structural_flags.get("has_line_level_source_refs")),
            has_full_upstream_binding=bool(structural_flags.get("has_full_upstream_binding")),
            has_scene_id_consistent_binding=bool(structural_flags.get("has_scene_id_consistent_binding")),
            has_no_unanchored_dialogue=bool(structural_flags.get("has_no_unanchored_dialogue")),
            has_no_cross_stage_conflict=False,
            has_post_climax_no_aftershock=step10_gate_report.overall.has_post_climax_no_aftershock,
            has_high_pressure_info_overload=step10_gate_report.overall.has_high_pressure_info_overload,
            has_duplicate_revelations=step10_gate_report.overall.has_duplicate_revelations,
            has_preachy_dialogue=step10_gate_report.overall.has_preachy_dialogue,
            passed=False,
            notes=["Step14 self-check model invocation failed."],
            retry_suggestions=["Retry Step14 self-check."],
        )

    @staticmethod
    def _parse(
        raw: object,
        *,
        step10_gate_report: Step10GateReport,
        structural_flags: dict,
    ) -> Step14SelfCheck:
        if not isinstance(raw, dict):
            return Step14SelfCheck(
                has_multi_scene_coverage=bool(structural_flags.get("has_multi_scene_coverage")),
                has_line_level_source_refs=bool(structural_flags.get("has_line_level_source_refs")),
                has_full_upstream_binding=bool(structural_flags.get("has_full_upstream_binding")),
                has_scene_id_consistent_binding=bool(structural_flags.get("has_scene_id_consistent_binding")),
                has_no_unanchored_dialogue=bool(structural_flags.get("has_no_unanchored_dialogue")),
                has_no_cross_stage_conflict=False,
                has_post_climax_no_aftershock=step10_gate_report.overall.has_post_climax_no_aftershock,
                has_high_pressure_info_overload=step10_gate_report.overall.has_high_pressure_info_overload,
                has_duplicate_revelations=step10_gate_report.overall.has_duplicate_revelations,
                has_preachy_dialogue=step10_gate_report.overall.has_preachy_dialogue,
                passed=False,
                notes=["Model did not return a valid self_check object."],
                retry_suggestions=["Return strict JSON with self_check."],
            )

        def to_bool(value: object) -> bool:
            if isinstance(value, bool):
                return value
            text = clean_text(str(value)).lower()
            return text in ("true", "1", "yes", "y", "on", "是", "通过")

        notes = raw.get("notes")
        if not isinstance(notes, list):
            notes = []
        notes = unique_keep_order([clean_text(str(x)) for x in notes if clean_text(str(x))])
        if not notes:
            notes = ["Model did not provide explicit notes."]

        retry_suggestions = raw.get("retry_suggestions")
        if not isinstance(retry_suggestions, list):
            retry_suggestions = []
        retry_suggestions = unique_keep_order(
            [clean_text(str(x)) for x in retry_suggestions if clean_text(str(x))]
        )
        if not retry_suggestions:
            retry_suggestions = ["Repair failed Step14 fields and regenerate dialogue artifacts."]

        # Step10 gate booleans are hard-anchored to gate report.
        gate_aftershock = step10_gate_report.overall.has_post_climax_no_aftershock
        gate_overload = step10_gate_report.overall.has_high_pressure_info_overload
        gate_duplicate = step10_gate_report.overall.has_duplicate_revelations
        gate_preachy = step10_gate_report.overall.has_preachy_dialogue

        has_multi_scene_coverage = bool(structural_flags.get("has_multi_scene_coverage"))
        has_line_level_source_refs = bool(structural_flags.get("has_line_level_source_refs"))
        has_full_upstream_binding = bool(structural_flags.get("has_full_upstream_binding"))
        has_scene_id_consistent_binding = bool(structural_flags.get("has_scene_id_consistent_binding"))
        has_no_unanchored_dialogue = bool(structural_flags.get("has_no_unanchored_dialogue"))
        has_no_cross_stage_conflict = to_bool(raw.get("has_no_cross_stage_conflict"))

        passed = (
            has_multi_scene_coverage
            and has_line_level_source_refs
            and has_full_upstream_binding
            and has_scene_id_consistent_binding
            and has_no_unanchored_dialogue
            and has_no_cross_stage_conflict
            and (not gate_aftershock)
            and (not gate_overload)
            and (not gate_duplicate)
            and (not gate_preachy)
        )

        if passed:
            notes = [
                note for note in notes
                if ("未通过" not in note and "若要通过" not in note)
            ]
            if not notes:
                notes = ["Step14 self-check passed."]
            retry_suggestions = []

        return Step14SelfCheck(
            has_multi_scene_coverage=has_multi_scene_coverage,
            has_line_level_source_refs=has_line_level_source_refs,
            has_full_upstream_binding=has_full_upstream_binding,
            has_scene_id_consistent_binding=has_scene_id_consistent_binding,
            has_no_unanchored_dialogue=has_no_unanchored_dialogue,
            has_no_cross_stage_conflict=has_no_cross_stage_conflict,
            has_post_climax_no_aftershock=gate_aftershock,
            has_high_pressure_info_overload=gate_overload,
            has_duplicate_revelations=gate_duplicate,
            has_preachy_dialogue=gate_preachy,
            passed=passed,
            notes=notes,
            retry_suggestions=retry_suggestions,
        )

    @staticmethod
    def _compute_structural_flags(
        *,
        scene_dialogue_cards: Sequence[SceneDialogueCard],
        line_source_map: Sequence[LineSourceMapRow],
        cross_stage_binding_report: CrossStageBindingReport,
        expected_scene_ids: Sequence[str],
    ) -> dict:
        expected = {clean_text(x) for x in expected_scene_ids if clean_text(x)}
        actual = {clean_text(x.scene_id) for x in scene_dialogue_cards if clean_text(x.scene_id)}
        has_multi_scene_coverage = actual == expected

        card_line_index = {
            clean_text(line.line_id): (card.scene_id, line)
            for card in scene_dialogue_cards
            for line in card.lines
            if clean_text(line.line_id)
        }
        has_no_unanchored_dialogue = True
        has_scene_id_consistent_binding = True
        upstream_steps_anchored = {
            "step6": False,
            "step7": False,
            "step9": False,
            "step10": False,
            "step11": False,
            "step12": False,
            "step13": False,
        }

        for row in line_source_map:
            line_id = clean_text(row.line_id)
            mapped = card_line_index.get(line_id)
            if mapped is None:
                has_no_unanchored_dialogue = False
                continue
            scene_id, line = mapped
            flat_refs = unique_keep_order([clean_text(x) for x in row.source_refs if clean_text(x)])
            if not flat_refs or not clean_text(line.intent) or not clean_text(line.action_bind):
                has_no_unanchored_dialogue = False
            structure_refs = list(line.source_refs.get("structure") or [])
            if not any(f"step12.step12_scene_skeleton_cards.{scene_id}" in clean_text(ref) for ref in structure_refs):
                has_scene_id_consistent_binding = False
            for ref in flat_refs:
                if ref.startswith("step6.information_release_table"):
                    upstream_steps_anchored["step6"] = True
                elif ref.startswith("step7.emotion_rows"):
                    upstream_steps_anchored["step7"] = True
                elif ref.startswith("step9.scene_expression_sheets"):
                    upstream_steps_anchored["step9"] = True
                elif ref.startswith("step10.scene_skeleton_cards"):
                    upstream_steps_anchored["step10"] = True
                elif ref.startswith("step11.character_specs"):
                    upstream_steps_anchored["step11"] = True
                elif ref.startswith("step12.step12_scene_skeleton_cards"):
                    upstream_steps_anchored["step12"] = True
                elif ref.startswith("step13.scene_environment_specs"):
                    upstream_steps_anchored["step13"] = True

        has_line_level_source_refs = (
            cross_stage_binding_report.line_level_binding_coverage >= 0.999
            and cross_stage_binding_report.scene_coverage_ok
        )
        has_full_upstream_binding = has_line_level_source_refs and all(upstream_steps_anchored.values())

        return {
            "has_multi_scene_coverage": has_multi_scene_coverage,
            "has_line_level_source_refs": has_line_level_source_refs,
            "has_full_upstream_binding": has_full_upstream_binding,
            "has_scene_id_consistent_binding": has_scene_id_consistent_binding,
            "has_no_unanchored_dialogue": has_no_unanchored_dialogue,
            "upstream_steps_anchored": upstream_steps_anchored,
        }

