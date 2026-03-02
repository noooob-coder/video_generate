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
from .utils import clean_text, contains_any, unique_keep_order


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

        scene_map: Dict[str, SceneMatrixRow] = {clean_text(s.scene_id): s for s in scenes if clean_text(s.scene_id)}
        model_plan, model_amp, model_emo = self._build_with_model(
            intensity_rows=intensity_rows,
            scene_map=scene_map,
            revision_notes=revision_notes,
        )
        if model_plan and model_amp and model_emo:
            return model_plan, model_amp, model_emo

        return self._build_with_rules(intensity_rows=intensity_rows, scene_map=scene_map)

    def _build_with_model(
        self,
        *,
        intensity_rows: Sequence[SceneIntensityScore],
        scene_map: Dict[str, SceneMatrixRow],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Tuple[Optional[PressureRhythmPlan], List[AmplifierUsageEntry], List[EmotionTemperatureEntry]]:
        scene_payloads = []
        intensity_payloads = []
        for row in intensity_rows:
            sid = clean_text(row.scene_id)
            scene = scene_map.get(sid)
            scene_payloads.append(
                {
                    "scene_id": sid,
                    "conflict_axis": clean_text(scene.conflict_axis if scene else ""),
                    "scene_goal": clean_text(scene.scene_goal if scene else ""),
                    "time_pressure": clean_text(scene.time_pressure if scene else ""),
                    "power_shift": clean_text(scene.power_shift if scene else ""),
                    "info_rearrangement": clean_text(scene.info_rearrangement if scene else ""),
                }
            )
            intensity_payloads.append(
                {
                    "scene_id": sid,
                    "risk_level": row.risk_level,
                    "irreversibility": row.irreversibility,
                    "time_pressure": row.time_pressure,
                    "impact_scope": row.impact_scope,
                    "combined_score": row.combined_score,
                    "delta_from_previous": row.delta_from_previous,
                }
            )

        return self._planner.plan(
            scene_payloads=scene_payloads,
            intensity_payloads=intensity_payloads,
            revision_notes=revision_notes,
        )

    def _build_with_rules(
        self,
        *,
        intensity_rows: Sequence[SceneIntensityScore],
        scene_map: Dict[str, SceneMatrixRow],
    ) -> Tuple[PressureRhythmPlan, List[AmplifierUsageEntry], List[EmotionTemperatureEntry]]:
        chain = [clean_text(r.scene_id) for r in intensity_rows]
        n = len(chain)

        p1_end = max(1, n // 3)
        p2_end = max(p1_end + 1, (2 * n) // 3)
        phase_one = chain[:p1_end]
        phase_two = chain[p1_end:p2_end]
        phase_three = chain[p2_end:] if p2_end < n else chain[-1:]

        true_climax = self._detect_true_climax(intensity_rows)
        fake_climax = self._detect_fake_climax(intensity_rows, true_climax)
        buffers = self._detect_buffers(intensity_rows, fake_climax, true_climax)

        explanation = (
            f"第一阶段（{', '.join(phase_one)}）让风险显性化；"
            f"第二阶段（{', '.join(phase_two)}）通过退路收缩与代价累积加速；"
            f"第三阶段（{', '.join(phase_three)}）进入不可逆并落到终极选择。"
            f"假高潮设置在 {fake_climax}，用于制造“似乎解决”的错觉；"
            f"真高潮设置在 {true_climax}，承接最高强度与最小退路。"
            f"缓冲场景为 {', '.join(buffers) if buffers else '无'}，用于蓄压后再升级。"
        )

        plan = PressureRhythmPlan(
            phase_one_scenes=phase_one,
            phase_two_scenes=phase_two,
            phase_three_scenes=phase_three,
            fake_climax_scene=fake_climax,
            true_climax_scene=true_climax,
            buffer_scenes=buffers,
            explanation=explanation,
        )
        amplifier_log = self._build_amplifier_log(intensity_rows, scene_map, fake_climax, true_climax)
        emotion_map = self._build_emotion_map(intensity_rows, buffers, fake_climax, true_climax)
        return plan, amplifier_log, emotion_map

    @staticmethod
    def _detect_true_climax(rows: Sequence[SceneIntensityScore]) -> str:
        sorted_rows = sorted(
            rows,
            key=lambda r: (r.combined_score, r.irreversibility, r.time_pressure, r.scene_id),
            reverse=True,
        )
        return sorted_rows[0].scene_id if sorted_rows else ""

    @staticmethod
    def _detect_fake_climax(rows: Sequence[SceneIntensityScore], true_climax: str) -> str:
        if len(rows) < 3:
            return rows[0].scene_id if rows else ""
        true_idx = next((i for i, row in enumerate(rows) if row.scene_id == true_climax), len(rows) - 1)
        candidates: List[SceneIntensityScore] = []
        for idx in range(1, max(1, true_idx - 1)):
            cur = rows[idx]
            prev = rows[idx - 1]
            nxt = rows[idx + 1]
            if cur.combined_score >= prev.combined_score and cur.combined_score >= nxt.combined_score:
                candidates.append(cur)
        if candidates:
            candidates.sort(key=lambda r: (r.combined_score, r.scene_id), reverse=True)
            return candidates[0].scene_id
        mid_idx = min(len(rows) - 2, max(0, len(rows) // 2))
        return rows[mid_idx].scene_id

    @staticmethod
    def _detect_buffers(rows: Sequence[SceneIntensityScore], fake_climax: str, true_climax: str) -> List[str]:
        buffers: List[str] = []
        for row in rows:
            if row.scene_id in (fake_climax, true_climax):
                continue
            if row.delta_from_previous <= 0:
                buffers.append(row.scene_id)
        if not buffers and len(rows) >= 4:
            maybe = rows[min(len(rows) - 2, max(1, len(rows) // 2))].scene_id
            if maybe not in (fake_climax, true_climax):
                buffers.append(maybe)
        return buffers[:2]

    @staticmethod
    def _build_amplifier_log(
        rows: Sequence[SceneIntensityScore],
        scene_map: Dict[str, SceneMatrixRow],
        fake_climax: str,
        true_climax: str,
    ) -> List[AmplifierUsageEntry]:
        out: List[AmplifierUsageEntry] = []
        for idx, row in enumerate(rows):
            prev = rows[idx - 1] if idx > 0 else None
            scene = scene_map.get(clean_text(row.scene_id))
            blob = " ".join(
                [
                    clean_text(scene.scene_goal if scene else ""),
                    clean_text(scene.power_shift if scene else ""),
                    clean_text(scene.info_rearrangement if scene else ""),
                    clean_text(scene.cost_a if scene else ""),
                    clean_text(scene.cost_b if scene else ""),
                ]
            )

            amplifiers: List[str] = []
            if row.time_pressure >= 4:
                amplifiers.append("时间压缩")
            if row.irreversibility >= 4:
                amplifiers.append("不可逆机制")
            if prev and row.impact_scope > prev.impact_scope:
                amplifiers.append("扩大波及范围")
            if prev and row.risk_level > prev.risk_level and row.impact_scope >= 3:
                amplifiers.append("连带损伤")
            if contains_any(blob, ["名誉", "身份", "曝光", "污点", "公开处刑", "体面"]):
                amplifiers.append("身份风险")
            if row.scene_id == fake_climax:
                amplifiers.append("假高潮布局")
            if row.scene_id == true_climax:
                amplifiers.append("终极爆发")
            amplifiers.extend(list(row.amplifiers_applied))
            amplifiers = unique_keep_order(amplifiers)
            if not amplifiers:
                amplifiers = ["无显式放大器"]

            evidence = (
                f"时压={row.time_pressure}，不可逆={row.irreversibility}，"
                f"风险={row.risk_level}，波及={row.impact_scope}。"
            )
            out.append(
                AmplifierUsageEntry(
                    scene_id=row.scene_id,
                    amplifiers=amplifiers,
                    evidence=evidence,
                )
            )
        return out

    @staticmethod
    def _build_emotion_map(
        rows: Sequence[SceneIntensityScore],
        buffer_scenes: Sequence[str],
        fake_climax: str,
        true_climax: str,
    ) -> List[EmotionTemperatureEntry]:
        out: List[EmotionTemperatureEntry] = []
        buffer_set = set(buffer_scenes)
        for row in rows:
            temperature = round((row.risk_level + row.time_pressure + row.irreversibility) / 3)
            temperature = max(1, min(5, temperature))
            state = {
                1: "低温",
                2: "压抑",
                3: "紧绷",
                4: "高压",
                5: "爆裂",
            }[temperature]

            if row.scene_id == true_climax:
                function = "真高潮"
            elif row.scene_id == fake_climax:
                function = "假高潮"
            elif row.scene_id in buffer_set:
                function = "缓冲蓄压"
            elif row.delta_from_previous > 0:
                function = "升压推进"
            else:
                function = "压力整理"

            reason = f"温度由风险/时压/不可逆综合得出，delta={row.delta_from_previous}。"
            out.append(
                EmotionTemperatureEntry(
                    scene_id=row.scene_id,
                    temperature=temperature,
                    state=state,
                    function=function,
                    reason=reason,
                )
            )
        return out
