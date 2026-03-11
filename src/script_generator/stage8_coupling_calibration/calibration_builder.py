"""
Model-first builder for Step 8 coupling calibration outputs.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence, Tuple

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    AudienceEmotionDirection,
    ClimaxStructureConfirmation,
    EmotionTemperatureCurvePlan,
    HighPressureLoadFixEntry,
    InfoMisalignmentDesignEntry,
    InformationReleaseRow,
    PeakAlignmentReport,
    RetreatContractionEntry,
    RetreatEmotionSyncEntry,
    SceneEmotionTemperatureRow,
    SceneIntensityScore,
    SceneMatrixRow,
    SceneOverviewMatrixRow,
    ThemeCouplingNote,
)
from .utils import clean_text, parse_enum, parse_json_object, scene_id_key, unique_keep_order


class CouplingCalibrationBuilder:
    """Build Step8 artifacts via a single model response."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("coupling_calibration_builder")

    def build(
        self,
        *,
        scenes: Sequence[SceneMatrixRow],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        curve_plan: EmotionTemperatureCurvePlan,
        main_chain: Sequence[str],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Tuple[
        List[SceneOverviewMatrixRow],
        Optional[PeakAlignmentReport],
        List[HighPressureLoadFixEntry],
        List[RetreatEmotionSyncEntry],
        List[InfoMisalignmentDesignEntry],
        List[ThemeCouplingNote],
        Optional[ClimaxStructureConfirmation],
    ]:
        if not scenes:
            return [], None, [], [], [], [], None

        system_prompt = self._prompt_manager.get("coupling_calibration_builder")
        user_prompt = self._build_user_prompt(
            scenes=scenes,
            intensity_rows=intensity_rows,
            retreat_map=retreat_map,
            information_release_table=information_release_table,
            emotion_rows=emotion_rows,
            curve_plan=curve_plan,
            main_chain=main_chain,
            revision_notes=revision_notes,
        )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return [], None, [], [], [], [], None

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)

        scene_overview = self._parse_scene_overview(
            payload.get("scene_overview_matrix"),
            scenes=scenes,
            intensity_rows=intensity_rows,
            retreat_map=retreat_map,
            information_release_table=information_release_table,
            emotion_rows=emotion_rows,
        )
        peak_report = self._parse_peak_alignment(payload.get("peak_alignment_report"), scene_overview)
        load_fixes = self._parse_high_pressure_fixes(payload.get("high_pressure_load_fixes"), scene_overview)
        sync_rows = self._parse_retreat_sync(payload.get("retreat_emotion_sync_records"), scene_overview)
        misalignment = self._parse_misalignment(payload.get("info_misalignment_design"), scene_overview)
        theme_notes = self._parse_theme_coupling(payload.get("theme_coupling_notes"), scene_overview)
        climax = self._parse_climax_confirmation(payload.get("climax_structure_confirmation"), scene_overview)

        return scene_overview, peak_report, load_fixes, sync_rows, misalignment, theme_notes, climax

    def _build_user_prompt(
        self,
        *,
        scenes: Sequence[SceneMatrixRow],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        curve_plan: EmotionTemperatureCurvePlan,
        main_chain: Sequence[str],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        payload = {
            "scenes": [
                {
                    "scene_id": x.scene_id,
                    "conflict_axis": x.conflict_axis,
                    "participants": list(x.participants),
                    "forced_chooser": x.forced_chooser,
                    "time_pressure": x.time_pressure,
                    "scene_goal": x.scene_goal,
                    "deep_choice": x.deep_choice,
                    "power_shift": x.power_shift,
                    "escalation_level": x.escalation_level,
                }
                for x in scenes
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
                    "amplifiers_applied": list(x.amplifiers_applied),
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
                    "function_tag": x.function_tag.value,
                    "audience_question": x.audience_question,
                    "knowledge_mode": x.knowledge_mode.value,
                    "release_carrier": x.release_carrier,
                    "intensity_position": x.intensity_position,
                    "post_release_change": x.post_release_change,
                    "emotional_tension": x.emotional_tension,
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
                    "audience_expectation_question": x.audience_expectation_question,
                }
                for x in emotion_rows
            ],
            "curve_plan": curve_plan.model_dump(mode="json"),
            "main_chain": list(main_chain),
        }
        text = "请基于以下 Step3-Step7 数据构建 Step8 耦合校准结果：\n" + f"{json.dumps(payload, ensure_ascii=False)}\n"
        if revision_notes:
            text += (
                "\n上一轮修改建议（本轮优先修复）：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )
        return text

    def _parse_scene_overview(
        self,
        raw: object,
        *,
        scenes: Sequence[SceneMatrixRow],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
    ) -> List[SceneOverviewMatrixRow]:
        if not isinstance(raw, list):
            return []

        scene_map: Dict[str, SceneMatrixRow] = {clean_text(x.scene_id): x for x in scenes if clean_text(x.scene_id)}
        intensity_map: Dict[str, SceneIntensityScore] = {clean_text(x.scene_id): x for x in intensity_rows if clean_text(x.scene_id)}
        retreat_map_by_scene: Dict[str, RetreatContractionEntry] = {clean_text(x.scene_id): x for x in retreat_map if clean_text(x.scene_id)}
        emotion_map: Dict[str, SceneEmotionTemperatureRow] = {clean_text(x.scene_id): x for x in emotion_rows if clean_text(x.scene_id)}

        kip_ids = unique_keep_order([clean_text(x.kip_id) for x in information_release_table if clean_text(x.kip_id)])
        kip_text = " / ".join(kip_ids) if kip_ids else "-"

        out_map: Dict[str, SceneOverviewMatrixRow] = {}
        for item in raw:
            if not isinstance(item, dict):
                continue
            sid = clean_text(str(item.get("scene_id", "")))
            if sid not in scene_map or sid in out_map:
                continue

            scene = scene_map[sid]
            intensity = intensity_map.get(sid)
            retreat = retreat_map_by_scene.get(sid)
            emotion = emotion_map.get(sid)

            try:
                level = int(item.get("intensity_level", scene.escalation_level))
            except Exception:
                level = int(scene.escalation_level)
            level = max(1, min(5, level))

            try:
                e_temp = int(item.get("emotion_temperature", emotion.emotion_temperature if emotion else 3))
            except Exception:
                e_temp = int(emotion.emotion_temperature if emotion else 3)
            e_temp = max(1, min(5, e_temp))

            direction = parse_enum(AudienceEmotionDirection, item.get("emotion_direction"))
            if not direction and emotion:
                direction = emotion.emotion_direction
            if not direction:
                continue

            retreat_change = clean_text(str(item.get("retreat_change", "")))
            if not retreat_change and retreat:
                changes = []
                if retreat.closed_routes:
                    changes.append("关闭:" + ",".join(retreat.closed_routes))
                if retreat.new_constraints:
                    changes.append("约束:" + ",".join(retreat.new_constraints))
                retreat_change = "；".join(changes) if changes else "无明显变化"

            info_kip = clean_text(str(item.get("information_function_kip", ""))) or kip_text
            theme_function = clean_text(str(item.get("theme_function", "")))
            if not theme_function:
                theme_function = clean_text(scene.conflict_axis)

            is_irreversible = self._parse_bool(item.get("is_irreversible"))
            if not is_irreversible and intensity and intensity.irreversibility >= 4:
                is_irreversible = True

            is_climax = self._parse_bool(item.get("is_climax_node"))
            if not is_climax and intensity and intensity.combined_score >= max([x.combined_score for x in intensity_rows] or [0]):
                is_climax = True

            out_map[sid] = SceneOverviewMatrixRow(
                scene_id=sid,
                intensity_level=level,
                retreat_change=retreat_change or "无明显变化",
                is_irreversible=is_irreversible,
                information_function_kip=info_kip,
                emotion_temperature=e_temp,
                emotion_direction=direction,
                theme_function=theme_function,
                is_climax_node=is_climax,
            )

        if len(out_map) != len(scene_map):
            return []

        ordered = sorted(out_map.values(), key=lambda x: scene_id_key(x.scene_id))
        return ordered

    def _parse_peak_alignment(self, raw: object, scene_overview: Sequence[SceneOverviewMatrixRow]) -> Optional[PeakAlignmentReport]:
        if not isinstance(raw, dict):
            return None
        scene_ids = {x.scene_id for x in scene_overview}

        intensity_peak_scene = clean_text(str(raw.get("intensity_peak_scene", "")))
        emotion_peak_scene = clean_text(str(raw.get("emotion_peak_scene", "")))
        info_peak_scene = clean_text(str(raw.get("information_reveal_peak_scene", "")))
        theme_scene = clean_text(str(raw.get("theme_awakening_scene", "")))

        if intensity_peak_scene not in scene_ids:
            return None
        if emotion_peak_scene not in scene_ids:
            return None
        if info_peak_scene not in scene_ids:
            return None
        if theme_scene not in scene_ids:
            return None

        actions = raw.get("calibration_actions")
        if not isinstance(actions, list):
            actions = []
        actions = [clean_text(str(x)) for x in actions if clean_text(str(x))]

        summary = clean_text(str(raw.get("alignment_summary", "")))
        if not summary:
            return None

        return PeakAlignmentReport(
            intensity_peak_scene=intensity_peak_scene,
            emotion_peak_scene=emotion_peak_scene,
            information_reveal_peak_scene=info_peak_scene,
            theme_awakening_scene=theme_scene,
            has_fake_peak=self._parse_bool(raw.get("has_fake_peak")),
            is_peak_too_early=self._parse_bool(raw.get("is_peak_too_early")),
            alignment_summary=summary,
            calibration_actions=unique_keep_order(actions),
        )

    def _parse_high_pressure_fixes(
        self,
        raw: object,
        scene_overview: Sequence[SceneOverviewMatrixRow],
    ) -> List[HighPressureLoadFixEntry]:
        if not isinstance(raw, list):
            return []
        scene_ids = {x.scene_id for x in scene_overview}
        out: List[HighPressureLoadFixEntry] = []
        seen = set()
        for item in raw:
            if not isinstance(item, dict):
                continue
            sid = clean_text(str(item.get("scene_id", "")))
            if sid not in scene_ids or sid in seen:
                continue
            seen.add(sid)
            overload = item.get("overload_signals")
            if not isinstance(overload, list):
                overload = []
            overload = [clean_text(str(x)) for x in overload if clean_text(str(x))]
            issue = clean_text(str(item.get("load_issue", "")))
            fix = clean_text(str(item.get("fix_action", "")))
            if not issue or not fix:
                continue
            out.append(
                HighPressureLoadFixEntry(
                    scene_id=sid,
                    overload_signals=unique_keep_order(overload),
                    load_issue=issue,
                    fix_action=fix,
                )
            )
        out.sort(key=lambda x: scene_id_key(x.scene_id))
        return out

    def _parse_retreat_sync(
        self,
        raw: object,
        scene_overview: Sequence[SceneOverviewMatrixRow],
    ) -> List[RetreatEmotionSyncEntry]:
        if not isinstance(raw, list):
            return []
        scene_ids = {x.scene_id for x in scene_overview}
        out: List[RetreatEmotionSyncEntry] = []
        seen = set()
        for item in raw:
            if not isinstance(item, dict):
                continue
            sid = clean_text(str(item.get("scene_id", "")))
            if sid not in scene_ids or sid in seen:
                continue
            seen.add(sid)
            retreat_change = clean_text(str(item.get("retreat_change", "")))
            emotion_response = clean_text(str(item.get("emotion_response", "")))
            fix = clean_text(str(item.get("sync_fix_action", "")))
            if not retreat_change or not emotion_response:
                continue
            out.append(
                RetreatEmotionSyncEntry(
                    scene_id=sid,
                    retreat_change=retreat_change,
                    emotion_response=emotion_response,
                    is_synced=self._parse_bool(item.get("is_synced")),
                    sync_fix_action=fix,
                )
            )
        out.sort(key=lambda x: scene_id_key(x.scene_id))
        return out

    def _parse_misalignment(
        self,
        raw: object,
        scene_overview: Sequence[SceneOverviewMatrixRow],
    ) -> List[InfoMisalignmentDesignEntry]:
        if not isinstance(raw, list):
            return []
        scene_ids = {x.scene_id for x in scene_overview}
        out: List[InfoMisalignmentDesignEntry] = []
        seen = set()
        for item in raw:
            if not isinstance(item, dict):
                continue
            sid = clean_text(str(item.get("scene_id", "")))
            key = (sid, clean_text(str(item.get("misalignment_type", ""))))
            if sid not in scene_ids or key in seen:
                continue
            seen.add(key)
            mis_type = clean_text(str(item.get("misalignment_type", "")))
            statement = clean_text(str(item.get("design_statement", "")))
            effect = clean_text(str(item.get("expected_effect", "")))
            if not mis_type or not statement or not effect:
                continue
            out.append(
                InfoMisalignmentDesignEntry(
                    scene_id=sid,
                    misalignment_type=mis_type,
                    design_statement=statement,
                    expected_effect=effect,
                )
            )
        out.sort(key=lambda x: scene_id_key(x.scene_id))
        return out

    def _parse_theme_coupling(
        self,
        raw: object,
        scene_overview: Sequence[SceneOverviewMatrixRow],
    ) -> List[ThemeCouplingNote]:
        if not isinstance(raw, list):
            return []
        scene_ids = {x.scene_id for x in scene_overview}
        out: List[ThemeCouplingNote] = []
        seen = set()
        for item in raw:
            if not isinstance(item, dict):
                continue
            sid = clean_text(str(item.get("scene_id", "")))
            if sid not in scene_ids or sid in seen:
                continue
            seen.add(sid)
            point = clean_text(str(item.get("theme_conflict_point", "")))
            mode = clean_text(str(item.get("expression_mode", "")))
            note = clean_text(str(item.get("coupling_note", "")))
            if not point or not mode or not note:
                continue
            out.append(
                ThemeCouplingNote(
                    scene_id=sid,
                    theme_conflict_point=point,
                    expression_mode=mode,
                    coupling_note=note,
                )
            )
        out.sort(key=lambda x: scene_id_key(x.scene_id))
        return out

    def _parse_climax_confirmation(
        self,
        raw: object,
        scene_overview: Sequence[SceneOverviewMatrixRow],
    ) -> Optional[ClimaxStructureConfirmation]:
        if not isinstance(raw, dict):
            return None
        scene_ids = {x.scene_id for x in scene_overview}
        false_scene = clean_text(str(raw.get("false_climax_scene", "")))
        true_scene = clean_text(str(raw.get("true_climax_scene", "")))
        closure = clean_text(str(raw.get("closure_rewrite_opening", "")))
        note = clean_text(str(raw.get("confirmation_note", "")))
        if false_scene not in scene_ids:
            return None
        if true_scene not in scene_ids:
            return None
        if not closure or not note:
            return None
        return ClimaxStructureConfirmation(
            false_climax_scene=false_scene,
            true_climax_scene=true_scene,
            has_false_solution=self._parse_bool(raw.get("has_false_solution")),
            closure_rewrite_opening=closure,
            confirmed=self._parse_bool(raw.get("confirmed")),
            confirmation_note=note,
        )

    @staticmethod
    def _parse_bool(value: object) -> bool:
        if isinstance(value, bool):
            return value
        text = clean_text(str(value)).lower()
        if text in ("true", "1", "yes", "y", "是"):
            return True
        if text in ("false", "0", "no", "n", "否"):
            return False
        return False
