"""
Step 5 (5-7): design pressure rhythm, climax, amplifier log and emotion map.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from ...models import (
    AmplifierUsageEntry,
    EmotionTemperatureEntry,
    PressureRhythmPlan,
    SceneIntensityScore,
    SceneMatrixRow,
)
from .rhythm_planner import PressureRhythmPlanner
from .utils import clean_text


class PressureRhythmDesigner:
    def __init__(self, planner: Optional[PressureRhythmPlanner] = None):
        self._planner = planner or PressureRhythmPlanner()

    def build(
        self,
        *,
        intensity_rows: Sequence[SceneIntensityScore],
        scenes: Sequence[SceneMatrixRow],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Tuple[PressureRhythmPlan, List[AmplifierUsageEntry], List[EmotionTemperatureEntry]]:
        if not intensity_rows:
            empty = PressureRhythmPlan(
                phase_one_scenes=[],
                phase_two_scenes=[],
                phase_three_scenes=[],
                fake_climax_scene="",
                true_climax_scene="",
                buffer_scenes=[],
                explanation="强度数据为空，无法生成节奏设计。",
            )
            return empty, [], []

        scene_map: Dict[str, SceneMatrixRow] = {
            clean_text(s.scene_id): s for s in scenes if clean_text(s.scene_id)
        }
        model_plan, model_amp, model_emo = self._planner.plan(
            scene_payloads=self._scene_payloads(intensity_rows=intensity_rows, scene_map=scene_map),
            intensity_payloads=self._intensity_payloads(intensity_rows=intensity_rows),
            revision_notes=revision_notes,
        )
        if model_plan:
            return model_plan, model_amp, model_emo

        return (
            PressureRhythmPlan(
                phase_one_scenes=[],
                phase_two_scenes=[],
                phase_three_scenes=[],
                fake_climax_scene="",
                true_climax_scene="",
                buffer_scenes=[],
                explanation="模型未返回有效节奏规划。",
            ),
            [],
            [],
        )

    @staticmethod
    def _scene_payloads(
        *,
        intensity_rows: Sequence[SceneIntensityScore],
        scene_map: Dict[str, SceneMatrixRow],
    ) -> List[dict]:
        out: List[dict] = []
        for row in intensity_rows:
            sid = clean_text(row.scene_id)
            scene = scene_map.get(sid)
            out.append(
                {
                    "scene_id": sid,
                    "conflict_axis": clean_text(scene.conflict_axis if scene else ""),
                    "scene_goal": clean_text(scene.scene_goal if scene else ""),
                    "time_pressure": clean_text(scene.time_pressure if scene else ""),
                    "power_shift": clean_text(scene.power_shift if scene else ""),
                    "info_rearrangement": clean_text(scene.info_rearrangement if scene else ""),
                }
            )
        return out

    @staticmethod
    def _intensity_payloads(
        *,
        intensity_rows: Sequence[SceneIntensityScore],
    ) -> List[dict]:
        out: List[dict] = []
        for row in intensity_rows:
            out.append(
                {
                    "scene_id": clean_text(row.scene_id),
                    "risk_level": row.risk_level,
                    "irreversibility": row.irreversibility,
                    "time_pressure": row.time_pressure,
                    "impact_scope": row.impact_scope,
                    "combined_score": row.combined_score,
                    "delta_from_previous": row.delta_from_previous,
                }
            )
        return out
