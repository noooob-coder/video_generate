"""
Model-first pressure tester for Step 10 scene skeletons.
"""

from __future__ import annotations

import json
import time
from typing import Dict, List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    AudienceEmotionDirection,
    InformationReleaseRow,
    PressureTestEmotionRow,
    PressureTestInformationRow,
    PressureTestIntensityRow,
    PressureTestThemeRow,
    RetreatContractionEntry,
    SceneEmotionTemperatureRow,
    SceneIntensityScore,
    SceneSkeletonCard,
    SceneSkeletonChainReport,
    Step10PressureTestReport,
    ThemeCouplingNote,
)
from .utils import clean_text, parse_enum, parse_json_object, scene_id_key, unique_keep_order


class ScenePressureTester:
    """Build Step10 pressure-test report via model generation."""

    _MAX_INVOKE_RETRIES = 3

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("scene_pressure_tester")

    def build(
        self,
        *,
        scene_cards: Sequence[SceneSkeletonCard],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        information_release_table: Sequence[InformationReleaseRow],
        theme_coupling_notes: Sequence[ThemeCouplingNote],
        main_chain: Sequence[str],
        chain_check_report: Optional[SceneSkeletonChainReport],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Optional[Step10PressureTestReport]:
        if not scene_cards:
            return None

        system_prompt = self._prompt_manager.get("scene_pressure_tester")
        user_prompt = self._build_user_prompt(
            scene_cards=scene_cards,
            intensity_rows=intensity_rows,
            retreat_map=retreat_map,
            emotion_rows=emotion_rows,
            information_release_table=information_release_table,
            theme_coupling_notes=theme_coupling_notes,
            main_chain=main_chain,
            chain_check_report=chain_check_report,
            revision_notes=revision_notes,
        )
        response_text = self._invoke(system_prompt=system_prompt, user_prompt=user_prompt)
        payload = parse_json_object(response_text or "")
        if response_text and not payload:
            strict_prompt = (
                "上一轮输出无法解析为 JSON。请严格按约定结构只输出 JSON。\n" + user_prompt
            )
            response_text = self._invoke(system_prompt=system_prompt, user_prompt=strict_prompt)
            payload = parse_json_object(response_text or "")

        raw = payload.get("pressure_test_report") if isinstance(payload, dict) else None
        if not isinstance(raw, dict):
            raw = payload if isinstance(payload, dict) else None
        if not isinstance(raw, dict):
            return None

        return self._parse_report(
            raw=raw,
            scene_cards=scene_cards,
        )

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
        scene_cards: Sequence[SceneSkeletonCard],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        information_release_table: Sequence[InformationReleaseRow],
        theme_coupling_notes: Sequence[ThemeCouplingNote],
        main_chain: Sequence[str],
        chain_check_report: Optional[SceneSkeletonChainReport],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        payload = {
            "main_chain": [clean_text(x) for x in main_chain if clean_text(x)],
            "scene_cards": [
                {
                    "scene_id": x.scene_id,
                    "scene_title": x.scene_title,
                    "intensity_level": x.intensity_level,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                    "theme_function": x.theme_function,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_no_return_or_retreat": x.action_no_return_or_retreat,
                    "key_choice": x.key_choice,
                    "information_presentation": x.information_presentation,
                    "result": x.result,
                    "cost": x.cost,
                    "ending_hook": x.ending_hook,
                }
                for x in scene_cards
            ],
            "intensity_rows": [
                {
                    "scene_id": x.scene_id,
                    "risk_level": x.risk_level,
                    "irreversibility": x.irreversibility,
                    "time_pressure": x.time_pressure,
                    "impact_scope": x.impact_scope,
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
                    "emotion_target": x.emotion_target,
                    "has_reversal": x.has_reversal,
                    "is_buffer": x.is_buffer,
                }
                for x in emotion_rows
            ],
            "information_release_table": [
                {
                    "kip_id": x.kip_id,
                    "release_carrier": x.release_carrier,
                    "intensity_position": x.intensity_position,
                    "post_release_change": x.post_release_change,
                }
                for x in information_release_table[:40]
            ],
            "theme_coupling_notes": [
                {
                    "scene_id": x.scene_id,
                    "theme_conflict_point": x.theme_conflict_point,
                    "expression_mode": x.expression_mode,
                    "coupling_note": x.coupling_note,
                }
                for x in theme_coupling_notes
            ],
            "chain_check_report": chain_check_report.model_dump(mode="json") if chain_check_report else None,
        }
        text = (
            "请基于以下 Step10 骨架产物，执行“结构压力测试（重跑全部曲线）”：\n"
            f"{json.dumps(payload, ensure_ascii=False)}\n"
        )
        if revision_notes:
            text += (
                "\n上一轮修改建议（本轮优先修复）：\n"
                + f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )
        return text

    def _parse_report(
        self,
        *,
        raw: dict,
        scene_cards: Sequence[SceneSkeletonCard],
    ) -> Optional[Step10PressureTestReport]:
        scene_map: Dict[str, SceneSkeletonCard] = {clean_text(x.scene_id): x for x in scene_cards if clean_text(x.scene_id)}
        if not scene_map:
            return None

        intensity_rows = self._parse_intensity_rows(raw.get("intensity_rows"), scene_map)
        emotion_rows = self._parse_emotion_rows(raw.get("emotion_rows"), scene_map)
        information_rows = self._parse_information_rows(raw.get("information_rows"), scene_map)
        theme_rows = self._parse_theme_rows(raw.get("theme_rows"), scene_map)
        if not intensity_rows or not emotion_rows or not information_rows or not theme_rows:
            return None

        if (
            len(intensity_rows) != len(scene_map)
            or len(emotion_rows) != len(scene_map)
            or len(information_rows) != len(scene_map)
            or len(theme_rows) != len(scene_map)
        ):
            return None

        empathy_peak_scene = clean_text(str(raw.get("empathy_peak_scene", "")))
        if empathy_peak_scene and empathy_peak_scene not in scene_map:
            empathy_peak_scene = ""
        if not empathy_peak_scene:
            empathy_peak_scene = sorted(scene_map.keys(), key=scene_id_key)[-1]

        mandatory_fix_actions_raw = raw.get("mandatory_fix_actions")
        if not isinstance(mandatory_fix_actions_raw, list):
            mandatory_fix_actions_raw = []
        mandatory_fix_actions = [clean_text(str(x)) for x in mandatory_fix_actions_raw if clean_text(str(x))]
        mandatory_fix_actions = unique_keep_order(mandatory_fix_actions)

        overall_deformation_risk = clean_text(str(raw.get("overall_deformation_risk", "")))
        if not overall_deformation_risk:
            overall_deformation_risk = "未提供整体结论，需人工复核。"

        return Step10PressureTestReport(
            intensity_rows=intensity_rows,
            emotion_rows=emotion_rows,
            information_rows=information_rows,
            theme_rows=theme_rows,
            has_mid_section_collapse=self._parse_bool(raw.get("has_mid_section_collapse")),
            has_early_climax=self._parse_bool(raw.get("has_early_climax")),
            has_post_climax_no_aftershock=self._parse_bool(raw.get("has_post_climax_no_aftershock")),
            has_dialogue_dilution=self._parse_bool(raw.get("has_dialogue_dilution")),
            has_continuous_high_temp_numbness=self._parse_bool(raw.get("has_continuous_high_temp_numbness")),
            empathy_peak_scene=empathy_peak_scene,
            empathy_peak_holdable=self._parse_bool(raw.get("empathy_peak_holdable")),
            has_expository_segments=self._parse_bool(raw.get("has_expository_segments")),
            has_high_pressure_info_overload=self._parse_bool(raw.get("has_high_pressure_info_overload")),
            has_duplicate_revelations=self._parse_bool(raw.get("has_duplicate_revelations")),
            theme_action_expression_ok=self._parse_bool(raw.get("theme_action_expression_ok")),
            has_preachy_dialogue=self._parse_bool(raw.get("has_preachy_dialogue")),
            ending_rewrites_opening=self._parse_bool(raw.get("ending_rewrites_opening")),
            overall_deformation_risk=overall_deformation_risk,
            mandatory_fix_actions=mandatory_fix_actions,
        )

    def _parse_intensity_rows(
        self,
        raw: object,
        scene_map: Dict[str, SceneSkeletonCard],
    ) -> List[PressureTestIntensityRow]:
        if not isinstance(raw, list):
            return []
        out_map: Dict[str, PressureTestIntensityRow] = {}
        for item in raw:
            if not isinstance(item, dict):
                continue
            sid = clean_text(str(item.get("scene_id", "")))
            if sid not in scene_map or sid in out_map:
                continue
            note = clean_text(str(item.get("curve_risk_note", "")))
            if not note:
                continue
            out_map[sid] = PressureTestIntensityRow(
                scene_id=sid,
                intensity_level=self._parse_int(item.get("intensity_level"), minimum=1, maximum=5),
                irreversibility_level=self._parse_int(item.get("irreversibility_level"), minimum=1, maximum=5),
                retreat_reduced=self._parse_bool(item.get("retreat_reduced")),
                curve_risk_note=note,
            )
        return sorted(out_map.values(), key=lambda x: scene_id_key(x.scene_id))

    def _parse_emotion_rows(
        self,
        raw: object,
        scene_map: Dict[str, SceneSkeletonCard],
    ) -> List[PressureTestEmotionRow]:
        if not isinstance(raw, list):
            return []
        out_map: Dict[str, PressureTestEmotionRow] = {}
        for item in raw:
            if not isinstance(item, dict):
                continue
            sid = clean_text(str(item.get("scene_id", "")))
            if sid not in scene_map or sid in out_map:
                continue
            direction = parse_enum(AudienceEmotionDirection, item.get("emotion_direction"))
            if not direction:
                direction = scene_map[sid].emotion_direction
            note = clean_text(str(item.get("note", "")))
            if not note:
                continue
            out_map[sid] = PressureTestEmotionRow(
                scene_id=sid,
                emotion_temperature=self._parse_int(item.get("emotion_temperature"), minimum=1, maximum=5),
                emotion_direction=direction,
                dialogue_dilution_risk=self._parse_bool(item.get("dialogue_dilution_risk")),
                numbness_risk=self._parse_bool(item.get("numbness_risk")),
                empathy_hold_strength=self._parse_int(item.get("empathy_hold_strength"), minimum=1, maximum=5),
                note=note,
            )
        return sorted(out_map.values(), key=lambda x: scene_id_key(x.scene_id))

    def _parse_information_rows(
        self,
        raw: object,
        scene_map: Dict[str, SceneSkeletonCard],
    ) -> List[PressureTestInformationRow]:
        if not isinstance(raw, list):
            return []
        out_map: Dict[str, PressureTestInformationRow] = {}
        for item in raw:
            if not isinstance(item, dict):
                continue
            sid = clean_text(str(item.get("scene_id", "")))
            if sid not in scene_map or sid in out_map:
                continue
            note = clean_text(str(item.get("note", "")))
            if not note:
                continue
            out_map[sid] = PressureTestInformationRow(
                scene_id=sid,
                has_expository_block=self._parse_bool(item.get("has_expository_block")),
                high_pressure_overload=self._parse_bool(item.get("high_pressure_overload")),
                duplicate_reveal=self._parse_bool(item.get("duplicate_reveal")),
                note=note,
            )
        return sorted(out_map.values(), key=lambda x: scene_id_key(x.scene_id))

    def _parse_theme_rows(
        self,
        raw: object,
        scene_map: Dict[str, SceneSkeletonCard],
    ) -> List[PressureTestThemeRow]:
        if not isinstance(raw, list):
            return []
        out_map: Dict[str, PressureTestThemeRow] = {}
        for item in raw:
            if not isinstance(item, dict):
                continue
            sid = clean_text(str(item.get("scene_id", "")))
            if sid not in scene_map or sid in out_map:
                continue
            note = clean_text(str(item.get("note", "")))
            if not note:
                continue
            out_map[sid] = PressureTestThemeRow(
                scene_id=sid,
                action_expressed_theme=self._parse_bool(item.get("action_expressed_theme")),
                preachy_dialogue_risk=self._parse_bool(item.get("preachy_dialogue_risk")),
                note=note,
            )
        return sorted(out_map.values(), key=lambda x: scene_id_key(x.scene_id))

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
