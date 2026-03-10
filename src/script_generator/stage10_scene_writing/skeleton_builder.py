"""
Model-first builder for Step 10 scene-writing skeleton cards.
"""

from __future__ import annotations

import json
import time
from typing import Dict, List, Optional, Sequence, Tuple

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    AudienceEmotionDirection,
    BlankFunctionType,
    GlobalExpressionRules,
    InformationReleaseRow,
    RetreatContractionEntry,
    SceneConsequenceHook,
    SceneEmotionTemperatureRow,
    SceneExpressionSheetRow,
    SceneIntensityScore,
    SceneMatrixRow,
    SceneOverviewMatrixRow,
    SceneSkeletonCard,
    SceneSkeletonChainReport,
    SegmentExpressionStrategyRow,
)
from ..prompt_trace_projection import compact_global_expression_rules
from .utils import clean_text, parse_enum, parse_json_object, scene_id_key, unique_keep_order


class SceneSkeletonBuilder:
    """Build Step10 artifacts via model generation with retry and fallback."""

    _MAX_INVOKE_RETRIES = 3

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("scene_skeleton_builder")

    def build(
        self,
        *,
        scenes: Sequence[SceneMatrixRow],
        hooks: Sequence[SceneConsequenceHook],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        segment_expression_strategies: Sequence[SegmentExpressionStrategyRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Tuple[List[SceneSkeletonCard], Optional[SceneSkeletonChainReport]]:
        if not scenes:
            return [], None

        system_prompt = self._prompt_manager.get("scene_skeleton_builder")
        # Step10 统一采用多场景策略：逐场生成 -> 自动补齐 -> 再做全片串联校验。
        payload: dict = {}

        cards = self._parse_cards(
            payload.get("scene_skeleton_cards") or payload.get("cards") or payload.get("scene_cards"),
            scenes,
        )
        if len(cards) < len(scenes):
            recovered = self._build_missing_cards(
                system_prompt=system_prompt,
                scenes=scenes,
                hooks=hooks,
                main_chain=main_chain,
                intensity_rows=intensity_rows,
                retreat_map=retreat_map,
                information_release_table=information_release_table,
                emotion_rows=emotion_rows,
                scene_overview_matrix=scene_overview_matrix,
                global_expression_rules=global_expression_rules,
                scene_expression_sheets=scene_expression_sheets,
                existing_cards=cards,
                revision_notes=revision_notes,
            )
            cards = self._merge_cards(cards, recovered)

        report = self._parse_chain_report(
            payload.get("chain_check_report")
            or payload.get("chain_report")
            or payload.get("full_chain_report")
        )
        if report is None and cards:
            report = self._build_chain_report(
                system_prompt=system_prompt,
                cards=cards,
                hooks=hooks,
                main_chain=main_chain,
                intensity_rows=intensity_rows,
                retreat_map=retreat_map,
                emotion_rows=emotion_rows,
            )

        return cards, report

    def _invoke(self, *, system_prompt: str, user_prompt: str) -> Optional[str]:
        for attempt in range(self._MAX_INVOKE_RETRIES):
            try:
                response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
            except Exception:
                response = None

            if isinstance(response, str):
                if clean_text(response):
                    return response
            elif response is not None:
                text = clean_text(str(response))
                if text:
                    return text

            if attempt + 1 < self._MAX_INVOKE_RETRIES:
                time.sleep(2 + attempt)
        return None

    def _build_user_prompt(
        self,
        *,
        scenes: Sequence[SceneMatrixRow],
        hooks: Sequence[SceneConsequenceHook],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        segment_expression_strategies: Sequence[SegmentExpressionStrategyRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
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
                    "space": x.space,
                    "participants": list(x.participants),
                    "forced_chooser": x.forced_chooser,
                    "escalation_level": x.escalation_level,
                }
                for x in scenes
            ],
            "hooks": [
                {
                    "scene_id": x.scene_id,
                    "world_state_hook": x.world_state_hook,
                    "debt_hook": x.debt_hook,
                    "trigger_hook": x.trigger_hook,
                    "unresolved_need": x.unresolved_need,
                }
                for x in hooks
            ],
            "main_chain": list(main_chain),
            "intensity_rows": [
                {
                    "scene_id": x.scene_id,
                    "combined_score": x.combined_score,
                    "delta_from_previous": x.delta_from_previous,
                }
                for x in intensity_rows
            ],
            "retreat_map": [
                {
                    "scene_id": x.scene_id,
                    "closed_routes": list(x.closed_routes),
                    "lost_resources": list(x.lost_resources),
                    "new_constraints": list(x.new_constraints),
                    "remaining_route_count": x.remaining_route_count,
                }
                for x in retreat_map
            ],
            "information_release_table": [
                {
                    "kip_id": x.kip_id,
                    "audience_question": x.audience_question,
                    "knowledge_mode": x.knowledge_mode.value,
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
                }
                for x in emotion_rows
            ],
            "scene_overview_matrix": [
                {
                    "scene_id": x.scene_id,
                    "intensity_level": x.intensity_level,
                    "retreat_change": x.retreat_change,
                    "information_function_kip": x.information_function_kip,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                    "theme_function": x.theme_function,
                }
                for x in scene_overview_matrix
            ],
            "global_expression_rules": compact_global_expression_rules(global_expression_rules),
            "segment_expression_strategies": [
                {
                    "segment_id": x.segment_id,
                    "segment_name": x.segment_name,
                    "scene_ids": list(x.scene_ids),
                    "expression_mix": x.expression_mix,
                    "emotional_mode": x.emotional_mode,
                }
                for x in segment_expression_strategies
            ],
            "scene_expression_sheets": [
                {
                    "scene_id": x.scene_id,
                    "audience_experience_goal": x.audience_experience_goal,
                    "kip_reference": x.kip_reference,
                    "information_carrier": x.information_carrier,
                    "power_visibility_grammar": x.power_visibility_grammar,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_point_of_no_return": x.action_point_of_no_return,
                    "silence_point": x.silence_point,
                    "scene_end_hook": x.scene_end_hook,
                }
                for x in scene_expression_sheets
            ],
        }
        text = "请基于以下 Step1-Step9 数据构建 Step10 场景骨架写作产物：\n" + f"{json.dumps(payload, ensure_ascii=False)}\n"
        if revision_notes:
            text += "\n上一轮修改建议（本轮优先修复）：\n" + f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
        return text

    def _build_fallback_user_prompt(
        self,
        *,
        scenes: Sequence[SceneMatrixRow],
        hooks: Sequence[SceneConsequenceHook],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        payload = {
            "scene_briefs": [
                {
                    "scene_id": x.scene_id,
                    "goal": x.scene_goal,
                    "choice": x.deep_choice,
                    "time_pressure": x.time_pressure,
                    "space": x.space,
                    "participants": list(x.participants),
                    "escalation_level": x.escalation_level,
                }
                for x in scenes
            ],
            "hook_briefs": [
                {
                    "scene_id": x.scene_id,
                    "world_state_hook": x.world_state_hook,
                    "debt_hook": x.debt_hook,
                    "trigger_hook": x.trigger_hook,
                    "unresolved_need": x.unresolved_need,
                }
                for x in hooks
            ],
            "main_chain": list(main_chain),
            "intensity_briefs": [
                {
                    "scene_id": x.scene_id,
                    "combined_score": x.combined_score,
                    "delta_from_previous": x.delta_from_previous,
                }
                for x in intensity_rows
            ],
            "kip_briefs": [
                {
                    "kip_id": x.kip_id,
                    "audience_question": x.audience_question,
                    "knowledge_mode": x.knowledge_mode.value,
                    "release_carrier": x.release_carrier,
                }
                for x in information_release_table[:20]
            ],
            "emotion_briefs": [
                {
                    "scene_id": x.scene_id,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                    "emotion_target": x.emotion_target,
                }
                for x in emotion_rows
            ],
            "overview_briefs": [
                {
                    "scene_id": x.scene_id,
                    "intensity_level": x.intensity_level,
                    "retreat_change": x.retreat_change,
                    "information_function_kip": x.information_function_kip,
                    "theme_function": x.theme_function,
                }
                for x in scene_overview_matrix
            ],
            "global_expression_rules": compact_global_expression_rules(global_expression_rules),
        }
        text = (
            "请基于以下精简数据输出 Step10 场景骨架：\n"
            "必须返回 scene_skeleton_cards（覆盖全部 scene_id）和 chain_check_report；只输出 JSON。\n"
            f"{json.dumps(payload, ensure_ascii=False)}\n"
        )
        if revision_notes:
            text += "\n上一轮修改建议（本轮优先修复）：\n" + f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
        return text

    def _build_missing_cards(
        self,
        *,
        system_prompt: str,
        scenes: Sequence[SceneMatrixRow],
        hooks: Sequence[SceneConsequenceHook],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        existing_cards: Sequence[SceneSkeletonCard],
        revision_notes: Optional[Sequence[str]],
    ) -> List[SceneSkeletonCard]:
        existing_ids = {clean_text(x.scene_id) for x in existing_cards if clean_text(x.scene_id)}
        hook_map = {clean_text(x.scene_id): x for x in hooks if clean_text(x.scene_id)}
        intensity_map = {clean_text(x.scene_id): x for x in intensity_rows if clean_text(x.scene_id)}
        retreat_map_by_scene = {clean_text(x.scene_id): x for x in retreat_map if clean_text(x.scene_id)}
        emotion_map = {clean_text(x.scene_id): x for x in emotion_rows if clean_text(x.scene_id)}
        overview_map = {clean_text(x.scene_id): x for x in scene_overview_matrix if clean_text(x.scene_id)}
        expression_map = {clean_text(x.scene_id): x for x in scene_expression_sheets if clean_text(x.scene_id)}
        all_scene_ids = [clean_text(x.scene_id) for x in scenes if clean_text(x.scene_id)]

        recovered: List[SceneSkeletonCard] = []
        for scene in sorted(scenes, key=lambda x: scene_id_key(x.scene_id)):
            sid = clean_text(scene.scene_id)
            if not sid or sid in existing_ids:
                continue

            user_prompt = self._build_single_scene_prompt(
                scene=scene,
                hook=hook_map.get(sid),
                intensity=intensity_map.get(sid),
                retreat=retreat_map_by_scene.get(sid),
                emotion=emotion_map.get(sid),
                overview=overview_map.get(sid),
                expression_sheet=expression_map.get(sid),
                info_rows=information_release_table,
                global_expression_rules=global_expression_rules,
                main_chain=main_chain,
                all_scene_ids=all_scene_ids,
                revision_notes=revision_notes,
            )

            response_text = self._invoke(system_prompt=system_prompt, user_prompt=user_prompt)
            payload = parse_json_object(response_text or "")
            if response_text and not payload:
                strict_prompt = (
                    "上一轮输出无法解析为 JSON。只输出 1 条 scene_skeleton_cards，且 scene_id 必须匹配输入。\n"
                    + user_prompt
                )
                response_text = self._invoke(system_prompt=system_prompt, user_prompt=strict_prompt)
                payload = parse_json_object(response_text or "")

            parsed = self._parse_cards(
                payload.get("scene_skeleton_cards") or payload.get("cards") or payload.get("scene_cards"),
                [scene],
            )
            if parsed:
                recovered.extend(parsed)
                existing_ids.add(sid)

        return recovered

    def _build_single_scene_prompt(
        self,
        *,
        scene: SceneMatrixRow,
        hook: Optional[SceneConsequenceHook],
        intensity: Optional[SceneIntensityScore],
        retreat: Optional[RetreatContractionEntry],
        emotion: Optional[SceneEmotionTemperatureRow],
        overview: Optional[SceneOverviewMatrixRow],
        expression_sheet: Optional[SceneExpressionSheetRow],
        info_rows: Sequence[InformationReleaseRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        main_chain: Sequence[str],
        all_scene_ids: Sequence[str],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        sid = clean_text(scene.scene_id)
        main_chain_clean = [clean_text(x) for x in main_chain if clean_text(x)]
        idx = main_chain_clean.index(sid) if sid in main_chain_clean else -1
        prev_sid = main_chain_clean[idx - 1] if idx > 0 else ""
        next_sid = main_chain_clean[idx + 1] if idx != -1 and idx + 1 < len(main_chain_clean) else ""

        info_brief = [
            {
                "kip_id": x.kip_id,
                "audience_question": x.audience_question,
                "release_carrier": x.release_carrier,
            }
            for x in info_rows[:20]
        ]

        payload = {
            "target_scene_id": sid,
            "scene": {
                "scene_id": scene.scene_id,
                "conflict_axis": scene.conflict_axis,
                "participants": list(scene.participants),
                "forced_chooser": scene.forced_chooser,
                "time_pressure": scene.time_pressure,
                "space": scene.space,
                "scene_goal": scene.scene_goal,
                "surface_action": scene.surface_action,
                "deep_choice": scene.deep_choice,
                "cost_a": scene.cost_a,
                "cost_b": scene.cost_b,
                "reversal_point": scene.reversal_point,
                "info_rearrangement": scene.info_rearrangement,
                "power_shift": scene.power_shift,
                "escalation_level": scene.escalation_level,
            },
            "upstream": {
                "hook": {
                    "world_state_hook": hook.world_state_hook,
                    "debt_hook": hook.debt_hook,
                    "trigger_hook": hook.trigger_hook,
                    "unresolved_need": hook.unresolved_need,
                }
                if hook
                else None,
                "intensity": {
                    "risk_level": intensity.risk_level,
                    "irreversibility": intensity.irreversibility,
                    "time_pressure": intensity.time_pressure,
                    "impact_scope": intensity.impact_scope,
                    "combined_score": intensity.combined_score,
                    "delta_from_previous": intensity.delta_from_previous,
                }
                if intensity
                else None,
                "retreat": {
                    "closed_routes": list(retreat.closed_routes),
                    "lost_resources": list(retreat.lost_resources),
                    "new_constraints": list(retreat.new_constraints),
                    "remaining_route_count": retreat.remaining_route_count,
                }
                if retreat
                else None,
                "emotion": {
                    "emotion_temperature": emotion.emotion_temperature,
                    "emotion_direction": emotion.emotion_direction.value,
                    "emotion_target": emotion.emotion_target,
                    "has_reversal": emotion.has_reversal,
                    "is_buffer": emotion.is_buffer,
                }
                if emotion
                else None,
                "overview": {
                    "intensity_level": overview.intensity_level,
                    "retreat_change": overview.retreat_change,
                    "is_irreversible": overview.is_irreversible,
                    "information_function_kip": overview.information_function_kip,
                    "emotion_temperature": overview.emotion_temperature,
                    "emotion_direction": overview.emotion_direction.value,
                    "theme_function": overview.theme_function,
                    "is_climax_node": overview.is_climax_node,
                }
                if overview
                else None,
                "expression_sheet": {
                    "audience_experience_goal": expression_sheet.audience_experience_goal,
                    "kip_reference": expression_sheet.kip_reference,
                    "information_carrier": expression_sheet.information_carrier,
                    "power_visibility_grammar": expression_sheet.power_visibility_grammar,
                    "action_probe": expression_sheet.action_probe,
                    "action_escalation": expression_sheet.action_escalation,
                    "action_point_of_no_return": expression_sheet.action_point_of_no_return,
                    "dialogue_rule": expression_sheet.dialogue_rule,
                    "silence_point": expression_sheet.silence_point,
                    "scene_end_hook": expression_sheet.scene_end_hook,
                }
                if expression_sheet
                else None,
                "info_brief": info_brief,
                "global_expression_rules": compact_global_expression_rules(global_expression_rules),
            },
            "chain_context": {
                "all_scene_ids": list(all_scene_ids),
                "main_chain": main_chain_clean,
                "previous_scene_id": prev_sid,
                "next_scene_id": next_sid,
            },
        }
        text = (
            "只生成 1 条 Step10 骨架卡，不要输出 chain_check_report。\n"
            "必须输出 JSON：{\"scene_skeleton_cards\":[{...完整字段...}]}\n"
            f"{json.dumps(payload, ensure_ascii=False)}\n"
        )
        if revision_notes:
            text += "\n优先修复建议：\n" + f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
        return text

    def _build_chain_report(
        self,
        *,
        system_prompt: str,
        cards: Sequence[SceneSkeletonCard],
        hooks: Sequence[SceneConsequenceHook],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
    ) -> Optional[SceneSkeletonChainReport]:
        payload = {
            "main_chain": [clean_text(x) for x in main_chain if clean_text(x)],
            "cards": [
                {
                    "scene_id": x.scene_id,
                    "result": x.result,
                    "cost": x.cost,
                    "ending_hook": x.ending_hook,
                    "next_scene_mandatory_need": x.next_scene_mandatory_need,
                    "intensity_up": x.intensity_up,
                    "retreat_down": x.retreat_down,
                }
                for x in cards
            ],
            "hooks": [
                {
                    "scene_id": x.scene_id,
                    "world_state_hook": x.world_state_hook,
                    "debt_hook": x.debt_hook,
                    "trigger_hook": x.trigger_hook,
                    "unresolved_need": x.unresolved_need,
                }
                for x in hooks
            ],
            "intensity_rows": [
                {
                    "scene_id": x.scene_id,
                    "combined_score": x.combined_score,
                    "delta_from_previous": x.delta_from_previous,
                }
                for x in intensity_rows
            ],
            "retreat_map": [
                {
                    "scene_id": x.scene_id,
                    "closed_routes": list(x.closed_routes),
                    "lost_resources": list(x.lost_resources),
                    "new_constraints": list(x.new_constraints),
                }
                for x in retreat_map
            ],
            "emotion_rows": [
                {
                    "scene_id": x.scene_id,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                    "is_buffer": x.is_buffer,
                    "has_reversal": x.has_reversal,
                }
                for x in emotion_rows
            ],
        }
        user_prompt = (
            "请只输出 chain_check_report（四项检查 + key_risks + fix_actions），不要输出 scene_skeleton_cards。\n"
            "输出 JSON：{\"chain_check_report\":{...}}\n"
            f"{json.dumps(payload, ensure_ascii=False)}\n"
        )
        response_text = self._invoke(system_prompt=system_prompt, user_prompt=user_prompt)
        parsed = parse_json_object(response_text or "")
        if response_text and not parsed:
            strict_prompt = "上一轮输出无法解析为 JSON。请只输出 {\"chain_check_report\":{...}}。\n" + user_prompt
            response_text = self._invoke(system_prompt=system_prompt, user_prompt=strict_prompt)
            parsed = parse_json_object(response_text or "")
        if not parsed:
            return None
        return self._parse_chain_report(
            parsed.get("chain_check_report")
            or parsed.get("chain_report")
            or parsed.get("full_chain_report")
        )

    @staticmethod
    def _pick_text(item: dict, *keys: str) -> str:
        for key in keys:
            if key in item:
                value = clean_text(str(item.get(key, "")))
                if value:
                    return value
        return ""

    @staticmethod
    def _merge_cards(base_cards: Sequence[SceneSkeletonCard], extra_cards: Sequence[SceneSkeletonCard]) -> List[SceneSkeletonCard]:
        out_map: Dict[str, SceneSkeletonCard] = {}
        for card in list(base_cards) + list(extra_cards):
            sid = clean_text(card.scene_id)
            if sid and sid not in out_map:
                out_map[sid] = card
        return sorted(out_map.values(), key=lambda x: scene_id_key(x.scene_id))

    def _parse_cards(self, raw: object, scenes: Sequence[SceneMatrixRow]) -> List[SceneSkeletonCard]:
        if not isinstance(raw, list):
            return []

        scene_map: Dict[str, SceneMatrixRow] = {clean_text(x.scene_id): x for x in scenes if clean_text(x.scene_id)}
        out_map: Dict[str, SceneSkeletonCard] = {}
        for item in raw:
            if not isinstance(item, dict):
                continue
            sid = clean_text(str(item.get("scene_id", "")))
            if sid not in scene_map or sid in out_map:
                continue

            title = self._pick_text(item, "scene_title", "title")
            if not title:
                title = f"{sid} 骨架"

            direction = parse_enum(
                AudienceEmotionDirection,
                item.get("emotion_direction") or item.get("marker_emotion_direction") or item.get("emotion_dir"),
            )
            if not direction:
                continue

            blank_function = parse_enum(
                BlankFunctionType,
                item.get("blank_function") or item.get("blank_function_type"),
            )
            if not blank_function:
                continue

            kip_reference = self._pick_text(item, "kip_reference", "kip")
            information_carrier = self._pick_text(item, "information_carrier", "info_carrier")
            theme_function = self._pick_text(item, "theme_function", "theme_role")
            emotion_target = self._pick_text(item, "emotion_target", "emotion_object")
            marker_info = self._pick_text(item, "marker_info")
            marker_emotion = self._pick_text(item, "marker_emotion")
            marker_theme = self._pick_text(item, "marker_theme")
            if not marker_info and kip_reference:
                marker_info = kip_reference
            if not marker_emotion and emotion_target:
                marker_emotion = f"{self._parse_int(item.get('emotion_temperature'), minimum=1, maximum=5)}-{direction.value}->{emotion_target}"
            if not marker_theme and theme_function:
                marker_theme = theme_function

            card = SceneSkeletonCard(
                scene_id=sid,
                scene_title=title,
                chain_position=self._pick_text(item, "chain_position", "position"),
                previous_consequence=self._pick_text(item, "previous_consequence", "incoming_pressure"),
                required_need=self._pick_text(item, "required_need", "need_to_handle"),
                intensity_level=self._parse_int(item.get("intensity_level"), minimum=1, maximum=5),
                emotion_temperature=self._parse_int(item.get("emotion_temperature"), minimum=1, maximum=5),
                emotion_direction=direction,
                emotion_target=emotion_target,
                kip_reference=kip_reference,
                information_carrier=information_carrier,
                theme_function=theme_function,
                expression_priority=self._pick_text(item, "expression_priority", "expression_mode"),
                audience_task=self._pick_text(item, "audience_task"),
                structure_task=self._pick_text(item, "structure_task"),
                entry_state=self._pick_text(item, "entry_state"),
                space_power=self._pick_text(item, "space_power"),
                a_goal_irreplaceability=self._pick_text(item, "a_goal_irreplaceability", "a_goal"),
                b_goal=self._pick_text(item, "b_goal"),
                trigger=self._pick_text(item, "trigger", "conflict_trigger"),
                action_probe=self._pick_text(item, "action_probe"),
                action_escalation=self._pick_text(item, "action_escalation"),
                action_no_return_or_retreat=self._pick_text(
                    item,
                    "action_no_return_or_retreat",
                    "action_point_of_no_return",
                ),
                key_choice=self._pick_text(item, "key_choice"),
                option_a=self._pick_text(item, "option_a"),
                option_b=self._pick_text(item, "option_b"),
                cost_a=self._pick_text(item, "cost_a"),
                cost_b=self._pick_text(item, "cost_b"),
                information_presentation=self._pick_text(item, "information_presentation", "info_presentation"),
                result=self._pick_text(item, "result"),
                cost=self._pick_text(item, "cost"),
                ending_hook=self._pick_text(item, "ending_hook", "scene_end_hook"),
                next_scene_mandatory_need=self._pick_text(item, "next_scene_mandatory_need", "next_need"),
                intensity_up=self._parse_bool(item.get("intensity_up") if "intensity_up" in item else item.get("is_intensity_up")),
                retreat_down=self._parse_bool(item.get("retreat_down") if "retreat_down" in item else item.get("is_retreat_down")),
                blank_point=self._pick_text(item, "blank_point", "silence_point"),
                blank_function=blank_function,
                marker_info=marker_info,
                marker_emotion=marker_emotion,
                marker_theme=marker_theme,
            )

            if self._is_card_complete(card):
                out_map[sid] = card

        return sorted(out_map.values(), key=lambda x: scene_id_key(x.scene_id))

    @staticmethod
    def _is_card_complete(card: SceneSkeletonCard) -> bool:
        required = [
            card.chain_position,
            card.previous_consequence,
            card.required_need,
            card.audience_task,
            card.structure_task,
            card.entry_state,
            card.space_power,
            card.a_goal_irreplaceability,
            card.b_goal,
            card.trigger,
            card.action_probe,
            card.action_escalation,
            card.action_no_return_or_retreat,
            card.key_choice,
            card.option_a,
            card.option_b,
            card.cost_a,
            card.cost_b,
            card.information_presentation,
            card.result,
            card.cost,
            card.ending_hook,
            card.next_scene_mandatory_need,
            card.blank_point,
            card.marker_info,
            card.marker_emotion,
            card.marker_theme,
        ]
        return all(bool(x) for x in required)

    def _parse_chain_report(self, raw: object) -> Optional[SceneSkeletonChainReport]:
        if not isinstance(raw, dict):
            return None

        causal_hook_check = clean_text(str(raw.get("causal_hook_check", "")))
        intensity_retreat_check = clean_text(str(raw.get("intensity_retreat_check", "")))
        information_load_check = clean_text(str(raw.get("information_load_check", "")))
        emotion_rhythm_check = clean_text(str(raw.get("emotion_rhythm_check", "")))
        if not causal_hook_check or not intensity_retreat_check or not information_load_check or not emotion_rhythm_check:
            return None

        key_risks = raw.get("key_risks")
        if not isinstance(key_risks, list):
            key_risks = []
        key_risks = [clean_text(str(x)) for x in key_risks if clean_text(str(x))]

        fix_actions = raw.get("fix_actions")
        if not isinstance(fix_actions, list):
            fix_actions = []
        fix_actions = [clean_text(str(x)) for x in fix_actions if clean_text(str(x))]

        return SceneSkeletonChainReport(
            causal_hook_check=causal_hook_check,
            intensity_retreat_check=intensity_retreat_check,
            information_load_check=information_load_check,
            emotion_rhythm_check=emotion_rhythm_check,
            key_risks=unique_keep_order(key_risks),
            fix_actions=unique_keep_order(fix_actions),
        )

    @staticmethod
    def _parse_bool(value: object) -> bool:
        if isinstance(value, bool):
            return value
        text = clean_text(str(value)).lower()
        return text in ("true", "1", "yes", "y", "是", "通过")

    @staticmethod
    def _parse_int(value: object, *, minimum: int, maximum: int) -> int:
        try:
            parsed = int(value)
        except Exception:
            return minimum
        return max(minimum, min(maximum, parsed))
