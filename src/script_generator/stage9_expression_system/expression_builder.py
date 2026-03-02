"""
Model-first builder for Step 9 expression-system outputs.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence, Tuple

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    ClimaxStructureConfirmation,
    EmotionTemperatureCurvePlan,
    ExpressionConsistencyReport,
    ExpressionLeadType,
    GlobalExpressionRules,
    InformationReleaseRow,
    PeakAlignmentReport,
    SceneEmotionTemperatureRow,
    SceneIntensityScore,
    SceneMatrixRow,
    SceneOverviewMatrixRow,
    SegmentExpressionStrategyRow,
    ThemeCouplingNote,
    SceneExpressionSheetRow,
)
from .utils import clean_text, parse_enum, parse_json_object, scene_id_key, unique_keep_order


class ExpressionSystemBuilder:
    """Build Step9 artifacts via a single model response."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("expression_system_builder")

    def build(
        self,
        *,
        scenes: Sequence[SceneMatrixRow],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        curve_plan: EmotionTemperatureCurvePlan,
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        peak_alignment_report: Optional[PeakAlignmentReport],
        theme_coupling_notes: Sequence[ThemeCouplingNote],
        climax_structure_confirmation: Optional[ClimaxStructureConfirmation],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Tuple[
        Optional[GlobalExpressionRules],
        List[SegmentExpressionStrategyRow],
        List[SceneExpressionSheetRow],
        Optional[ExpressionConsistencyReport],
    ]:
        if not scenes:
            return None, [], [], None

        system_prompt = self._prompt_manager.get("expression_system_builder")
        user_prompt = self._build_user_prompt(
            scenes=scenes,
            main_chain=main_chain,
            intensity_rows=intensity_rows,
            information_release_table=information_release_table,
            emotion_rows=emotion_rows,
            curve_plan=curve_plan,
            scene_overview_matrix=scene_overview_matrix,
            peak_alignment_report=peak_alignment_report,
            theme_coupling_notes=theme_coupling_notes,
            climax_structure_confirmation=climax_structure_confirmation,
            revision_notes=revision_notes,
        )
        response_text = self._invoke(system_prompt=system_prompt, user_prompt=user_prompt)
        if not response_text:
            response_text = self._invoke(
                system_prompt=system_prompt,
                user_prompt=self._build_fallback_user_prompt(
                    scenes=scenes,
                    main_chain=main_chain,
                    intensity_rows=intensity_rows,
                    information_release_table=information_release_table,
                    emotion_rows=emotion_rows,
                    peak_alignment_report=peak_alignment_report,
                ),
            )
        if not response_text:
            return None, [], [], None

        payload = parse_json_object(response_text)
        if not payload:
            response_text = self._invoke(
                system_prompt=system_prompt,
                user_prompt="上一轮输出无法解析为 JSON。请严格按约定结构仅输出 JSON，不要任何解释文字。\n"
                + self._build_fallback_user_prompt(
                    scenes=scenes,
                    main_chain=main_chain,
                    intensity_rows=intensity_rows,
                    information_release_table=information_release_table,
                    emotion_rows=emotion_rows,
                    peak_alignment_report=peak_alignment_report,
                ),
            )
            payload = parse_json_object(response_text or "")

        global_rules = self._parse_global_rules(
            payload.get("global_expression_rules")
            or payload.get("global_rules")
            or payload.get("global_rule")
        )
        segment_rows = self._parse_segment_rows(
            payload.get("segment_expression_strategies")
            or payload.get("segment_strategies")
            or payload.get("segments"),
            scenes,
        )
        scene_rows = self._parse_scene_rows(
            payload.get("scene_expression_sheets")
            or payload.get("scene_sheets")
            or payload.get("scene_rows"),
            scenes,
        )
        consistency_report = self._parse_consistency_report(
            payload.get("consistency_report")
            or payload.get("expression_consistency_report")
            or payload.get("consistency")
        )
        return global_rules, segment_rows, scene_rows, consistency_report

    def _invoke(self, *, system_prompt: str, user_prompt: str) -> Optional[str]:
        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return None
        if not isinstance(response, str):
            response = str(response)
        return response

    def _build_user_prompt(
        self,
        *,
        scenes: Sequence[SceneMatrixRow],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        curve_plan: EmotionTemperatureCurvePlan,
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        peak_alignment_report: Optional[PeakAlignmentReport],
        theme_coupling_notes: Sequence[ThemeCouplingNote],
        climax_structure_confirmation: Optional[ClimaxStructureConfirmation],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        payload = {
            "scenes": [
                {
                    "scene_id": x.scene_id,
                    "conflict_axis": x.conflict_axis,
                    "scene_goal": x.scene_goal,
                    "deep_choice": x.deep_choice,
                    "time_pressure": x.time_pressure,
                    "power_shift": x.power_shift,
                    "escalation_level": x.escalation_level,
                }
                for x in scenes
            ],
            "main_chain": list(main_chain),
            "intensity_rows": [
                {
                    "scene_id": x.scene_id,
                    "combined_score": x.combined_score,
                    "irreversibility": x.irreversibility,
                    "time_pressure": x.time_pressure,
                    "impact_scope": x.impact_scope,
                }
                for x in intensity_rows
            ],
            "information_release_table": [
                {
                    "kip_id": x.kip_id,
                    "audience_question": x.audience_question,
                    "release_carrier": x.release_carrier,
                    "post_release_change": x.post_release_change,
                }
                for x in information_release_table
            ],
            "emotion_rows": [
                {
                    "scene_id": x.scene_id,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                    "emotion_target": x.emotion_target,
                    "has_reversal": x.has_reversal,
                    "is_buffer": x.is_buffer,
                }
                for x in emotion_rows
            ],
            "curve_plan": curve_plan.model_dump(mode="json"),
            "scene_overview_matrix": [
                {
                    "scene_id": x.scene_id,
                    "intensity_level": x.intensity_level,
                    "retreat_change": x.retreat_change,
                    "information_function_kip": x.information_function_kip,
                    "emotion_temperature": x.emotion_temperature,
                    "theme_function": x.theme_function,
                    "is_climax_node": x.is_climax_node,
                }
                for x in scene_overview_matrix
            ],
            "peak_alignment_report": peak_alignment_report.model_dump(mode="json") if peak_alignment_report else None,
            "theme_coupling_notes": [
                {
                    "scene_id": x.scene_id,
                    "theme_conflict_point": x.theme_conflict_point,
                    "expression_mode": x.expression_mode,
                }
                for x in theme_coupling_notes
            ],
            "climax_structure_confirmation": climax_structure_confirmation.model_dump(mode="json")
            if climax_structure_confirmation
            else None,
        }
        text = "请基于以下 Step3-Step8 数据构建 Step9 表达系统定义：\n" + f"{json.dumps(payload, ensure_ascii=False)}\n"
        if revision_notes:
            text += (
                "\n上一轮修改建议（本轮优先修复）：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )
        return text

    def _build_fallback_user_prompt(
        self,
        *,
        scenes: Sequence[SceneMatrixRow],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        peak_alignment_report: Optional[PeakAlignmentReport],
    ) -> str:
        scene_ids = [clean_text(x.scene_id) for x in scenes if clean_text(x.scene_id)]
        intensity_brief = [
            {
                "scene_id": x.scene_id,
                "combined_score": x.combined_score,
            }
            for x in intensity_rows
        ]
        info_brief = [
            {
                "kip_id": x.kip_id,
                "carrier": x.release_carrier,
            }
            for x in information_release_table[:20]
        ]
        emotion_brief = [
            {
                "scene_id": x.scene_id,
                "temp": x.emotion_temperature,
                "dir": x.emotion_direction.value,
            }
            for x in emotion_rows
        ]
        payload = {
            "scene_ids": scene_ids,
            "main_chain": list(main_chain),
            "intensity_brief": intensity_brief,
            "info_brief": info_brief,
            "emotion_brief": emotion_brief,
            "peak_alignment_report": peak_alignment_report.model_dump(mode="json") if peak_alignment_report else None,
        }
        return "请基于以下精简数据输出 Step9 结果（严格 JSON）：\n" + json.dumps(payload, ensure_ascii=False)

    def _parse_global_rules(self, raw: object) -> Optional[GlobalExpressionRules]:
        if not isinstance(raw, dict):
            return None

        lead_type = parse_enum(ExpressionLeadType, raw.get("lead_type"))
        lead_statement = clean_text(str(raw.get("lead_statement", "")))
        enforcement = clean_text(str(raw.get("priority_enforcement_rule", "")))
        carrier_strategy = clean_text(str(raw.get("information_carrier_strategy", "")))
        theme_strategy = clean_text(str(raw.get("theme_presentation_strategy", "")))
        proposition_allowance = clean_text(str(raw.get("direct_proposition_allowance", "")))
        if not lead_type or not lead_statement:
            return None
        if not enforcement or not carrier_strategy or not theme_strategy or not proposition_allowance:
            return None

        stack = raw.get("expression_priority_stack")
        if not isinstance(stack, list):
            stack = []
        stack = [clean_text(str(x)) for x in stack if clean_text(str(x))]
        stack = unique_keep_order(stack)
        if len(stack) < 2:
            return None

        emotion_rules = raw.get("emotion_syntax_rules")
        if not isinstance(emotion_rules, list):
            emotion_rules = []
        emotion_rules = [clean_text(str(x)) for x in emotion_rules if clean_text(str(x))]
        emotion_rules = unique_keep_order(emotion_rules)
        if len(emotion_rules) < 2:
            return None

        return GlobalExpressionRules(
            lead_type=lead_type,
            lead_statement=lead_statement,
            expression_priority_stack=stack,
            priority_enforcement_rule=enforcement,
            information_carrier_strategy=carrier_strategy,
            emotion_syntax_rules=emotion_rules,
            theme_presentation_strategy=theme_strategy,
            direct_proposition_allowance=proposition_allowance,
        )

    def _parse_segment_rows(
        self,
        raw: object,
        scenes: Sequence[SceneMatrixRow],
    ) -> List[SegmentExpressionStrategyRow]:
        if not isinstance(raw, list):
            return []

        scene_ids = {clean_text(x.scene_id) for x in scenes if clean_text(x.scene_id)}
        out: List[SegmentExpressionStrategyRow] = []
        seen = set()
        for item in raw:
            if not isinstance(item, dict):
                continue
            seg_id = clean_text(str(item.get("segment_id", "")))
            if not seg_id or seg_id in seen:
                continue
            seen.add(seg_id)

            scene_list = item.get("scene_ids")
            if not isinstance(scene_list, list):
                scene_list = []
            parsed_scene_ids = [clean_text(str(x)) for x in scene_list if clean_text(str(x)) in scene_ids]
            parsed_scene_ids = unique_keep_order(parsed_scene_ids)

            seg_name = clean_text(str(item.get("segment_name", "")))
            audience_task = clean_text(str(item.get("audience_task", "")))
            expectation = clean_text(str(item.get("expectation_question", "")))
            expression_mix = clean_text(str(item.get("expression_mix", "")))
            emotional_mode = clean_text(str(item.get("emotional_mode", "")))
            pacing_mode = clean_text(str(item.get("pacing_mode", "")))
            if not seg_name or not audience_task or not expectation:
                continue
            if not expression_mix or not emotional_mode or not pacing_mode:
                continue

            taboo = item.get("taboo_list")
            if not isinstance(taboo, list):
                taboo = []
            taboo = [clean_text(str(x)) for x in taboo if clean_text(str(x))]
            taboo = unique_keep_order(taboo)

            motifs = item.get("signature_actions_or_motifs")
            if not isinstance(motifs, list):
                motifs = []
            motifs = [clean_text(str(x)) for x in motifs if clean_text(str(x))]
            motifs = unique_keep_order(motifs)

            out.append(
                SegmentExpressionStrategyRow(
                    segment_id=seg_id,
                    segment_name=seg_name,
                    scene_ids=parsed_scene_ids,
                    audience_task=audience_task,
                    expectation_question=expectation,
                    expression_mix=expression_mix,
                    emotional_mode=emotional_mode,
                    pacing_mode=pacing_mode,
                    taboo_list=taboo,
                    signature_actions_or_motifs=motifs,
                )
            )
        return out

    def _parse_scene_rows(
        self,
        raw: object,
        scenes: Sequence[SceneMatrixRow],
    ) -> List[SceneExpressionSheetRow]:
        if not isinstance(raw, list):
            return []

        scene_map: Dict[str, SceneMatrixRow] = {clean_text(x.scene_id): x for x in scenes if clean_text(x.scene_id)}
        out_map: Dict[str, SceneExpressionSheetRow] = {}
        for item in raw:
            if not isinstance(item, dict):
                continue
            sid = clean_text(str(item.get("scene_id", "")))
            if sid not in scene_map or sid in out_map:
                continue

            goal = clean_text(str(item.get("audience_experience_goal", "")))
            leave_feeling = clean_text(str(item.get("leave_feeling", "")))
            next_expectation = clean_text(str(item.get("next_expectation", "")))
            kip_reference = clean_text(str(item.get("kip_reference", "")))
            carrier = clean_text(str(item.get("information_carrier", "")))
            basis = clean_text(str(item.get("credibility_basis", "")))
            power = clean_text(str(item.get("power_visibility_grammar", "")))
            probe = clean_text(str(item.get("action_probe", "")))
            escalate = clean_text(str(item.get("action_escalation", "")))
            no_return = clean_text(str(item.get("action_point_of_no_return", "")))
            dialogue = clean_text(str(item.get("dialogue_rule", "")))
            silence = clean_text(str(item.get("silence_point", "")))
            hook = clean_text(str(item.get("scene_end_hook", "")))
            if not goal or not leave_feeling or not next_expectation:
                continue
            if not carrier or not basis or not power:
                continue
            if not probe or not escalate or not no_return:
                continue
            if not dialogue or not silence or not hook:
                continue

            methods = item.get("emotion_execution_methods")
            if not isinstance(methods, list):
                methods = []
            methods = [clean_text(str(x)) for x in methods if clean_text(str(x))]
            methods = unique_keep_order(methods)
            if not methods:
                continue

            out_map[sid] = SceneExpressionSheetRow(
                scene_id=sid,
                audience_experience_goal=goal,
                leave_feeling=leave_feeling,
                next_expectation=next_expectation,
                kip_reference=kip_reference or "未显式标注",
                information_carrier=carrier,
                credibility_basis=basis,
                emotion_execution_methods=methods,
                power_visibility_grammar=power,
                action_probe=probe,
                action_escalation=escalate,
                action_point_of_no_return=no_return,
                dialogue_rule=dialogue,
                silence_point=silence,
                scene_end_hook=hook,
            )

        ordered = sorted(out_map.values(), key=lambda x: scene_id_key(x.scene_id))
        return ordered

    def _parse_consistency_report(self, raw: object) -> Optional[ExpressionConsistencyReport]:
        if not isinstance(raw, dict):
            return None
        carrier_note = clean_text(str(raw.get("carrier_consistency_note", "")))
        emotion_note = clean_text(str(raw.get("emotion_rhythm_note", "")))
        theme_note = clean_text(str(raw.get("theme_subtlety_note", "")))
        if not carrier_note or not emotion_note or not theme_note:
            return None

        risks = raw.get("key_risks")
        if not isinstance(risks, list):
            risks = []
        risks = [clean_text(str(x)) for x in risks if clean_text(str(x))]
        risks = unique_keep_order(risks)

        actions = raw.get("fix_actions")
        if not isinstance(actions, list):
            actions = []
        actions = [clean_text(str(x)) for x in actions if clean_text(str(x))]
        actions = unique_keep_order(actions)

        return ExpressionConsistencyReport(
            carrier_consistency_note=carrier_note,
            emotion_rhythm_note=emotion_note,
            theme_subtlety_note=theme_note,
            key_risks=risks,
            fix_actions=actions,
        )
