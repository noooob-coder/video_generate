"""
Step 5 validation for pressure blueprint quality.
"""

from __future__ import annotations

from typing import Sequence

from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...models import (
    AmplifierUsageEntry,
    EmotionTemperatureEntry,
    IrreversibleNodeEntry,
    PressureRhythmPlan,
    RetreatContractionEntry,
    SceneIntensityScore,
    Step5SelfCheck,
)


class PressureBlueprintSelfChecker:
    def evaluate(
        self,
        *,
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        irreversible_nodes: Sequence[IrreversibleNodeEntry],
        rhythm_plan: PressureRhythmPlan,
        amplifier_log: Sequence[AmplifierUsageEntry],
        emotion_map: Sequence[EmotionTemperatureEntry],
    ) -> Step5SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step5SelfCheck,
                note="Production mode: Step5 checker skipped.",
            )

        notes = []

        has_intensity_table = self._has_intensity_table(intensity_rows)
        if not has_intensity_table:
            notes.append("场景强度评分表不完整（字段缺失或场景数量不足）。")

        has_curve_progression = self._has_curve_progression(intensity_rows, rhythm_plan)
        if not has_curve_progression:
            notes.append("强度曲线缺少“前缓后陡 + 终段峰值”的递进。")

        has_retreat_contraction = self._has_retreat_contraction(retreat_map)
        if not has_retreat_contraction:
            notes.append("退路收缩不足，存在无代价拖延空间。")

        has_irreversible_nodes = self._has_irreversible_nodes(irreversible_nodes)
        if not has_irreversible_nodes:
            notes.append("不可逆节点信息不完整（缺少关键节点类型或场景映射）。")

        has_climax_design = self._has_climax_design(rhythm_plan)
        if not has_climax_design:
            notes.append("高潮设计不完整（缺假高潮/真高潮区分或无缓冲设计）。")

        has_advanced_outputs = self._has_advanced_outputs(
            intensity_rows=intensity_rows,
            amplifier_log=amplifier_log,
            emotion_map=emotion_map,
        )
        if not has_advanced_outputs:
            notes.append("进阶产物不完整（放大器记录或情绪温度图缺失）。")

        passed = (
            has_intensity_table
            and has_curve_progression
            and has_retreat_contraction
            and has_irreversible_nodes
            and has_climax_design
            and has_advanced_outputs
        )
        retry_suggestions = self._build_retry_suggestions(
            has_intensity_table=has_intensity_table,
            has_curve_progression=has_curve_progression,
            has_retreat_contraction=has_retreat_contraction,
            has_irreversible_nodes=has_irreversible_nodes,
            has_climax_design=has_climax_design,
            has_advanced_outputs=has_advanced_outputs,
        )
        if passed:
            notes.append("压力结构蓝图满足最小可运转条件。")

        return Step5SelfCheck(
            has_intensity_table=has_intensity_table,
            has_curve_progression=has_curve_progression,
            has_retreat_contraction=has_retreat_contraction,
            has_irreversible_nodes=has_irreversible_nodes,
            has_climax_design=has_climax_design,
            has_advanced_outputs=has_advanced_outputs,
            passed=passed,
            notes=notes,
            retry_suggestions=retry_suggestions,
        )

    @staticmethod
    def _has_intensity_table(rows: Sequence[SceneIntensityScore]) -> bool:
        if len(rows) < 3:
            return False
        for row in rows:
            if not row.scene_id.strip():
                return False
            if not (1 <= row.risk_level <= 5):
                return False
            if not (1 <= row.irreversibility <= 5):
                return False
            if not (1 <= row.time_pressure <= 5):
                return False
            if not (1 <= row.impact_scope <= 5):
                return False
        return True

    @staticmethod
    def _has_curve_progression(rows: Sequence[SceneIntensityScore], rhythm_plan: PressureRhythmPlan) -> bool:
        if len(rows) < 3:
            return False
        first = rows[0].combined_score
        last = rows[-1].combined_score
        if last <= first:
            return False
        non_negative = sum(1 for row in rows[1:] if row.delta_from_previous >= 0)
        if non_negative < max(1, (len(rows) - 1) // 2):
            return False
        true_climax = rhythm_plan.true_climax_scene
        tail = [rows[-1].scene_id, rows[-2].scene_id] if len(rows) >= 2 else [rows[-1].scene_id]
        if true_climax not in tail:
            return False
        return True

    @staticmethod
    def _has_retreat_contraction(rows: Sequence[RetreatContractionEntry]) -> bool:
        if not rows:
            return False
        counts = [row.remaining_route_count for row in rows]
        if any(counts[i] < counts[i + 1] for i in range(len(counts) - 1)):
            return False
        closed_hits = sum(1 for row in rows if row.closed_routes)
        return closed_hits >= max(1, len(rows) // 2)

    @staticmethod
    def _has_irreversible_nodes(nodes: Sequence[IrreversibleNodeEntry]) -> bool:
        required = {"第一次重大代价", "第一次结构损伤", "中段不可逆", "崩塌点", "终局选择点"}
        got = {node.node_type for node in nodes if node.scene_id.strip()}
        return required.issubset(got)

    @staticmethod
    def _has_climax_design(plan: PressureRhythmPlan) -> bool:
        if not plan.fake_climax_scene.strip():
            return False
        if not plan.true_climax_scene.strip():
            return False
        if plan.fake_climax_scene == plan.true_climax_scene:
            return False
        if not plan.explanation.strip():
            return False
        return True

    @staticmethod
    def _has_advanced_outputs(
        *,
        intensity_rows: Sequence[SceneIntensityScore],
        amplifier_log: Sequence[AmplifierUsageEntry],
        emotion_map: Sequence[EmotionTemperatureEntry],
    ) -> bool:
        if len(intensity_rows) != len(amplifier_log):
            return False
        if len(intensity_rows) != len(emotion_map):
            return False
        for row in amplifier_log:
            if not row.scene_id.strip():
                return False
            if not row.amplifiers:
                return False
        for row in emotion_map:
            if not row.scene_id.strip():
                return False
            if not (1 <= row.temperature <= 5):
                return False
        return True

    @staticmethod
    def _build_retry_suggestions(
        *,
        has_intensity_table: bool,
        has_curve_progression: bool,
        has_retreat_contraction: bool,
        has_irreversible_nodes: bool,
        has_climax_design: bool,
        has_advanced_outputs: bool,
    ) -> list[str]:
        suggestions: list[str] = []
        if not has_intensity_table:
            suggestions.append("补齐每场四维评分（风险/不可逆/时压/波及），并确保主链至少3场。")
        if not has_curve_progression:
            suggestions.append("在中后段增加放大器（时间压缩/不可逆机制），让真高潮落在末段。")
        if not has_retreat_contraction:
            suggestions.append("为弱场景补“退路关闭动作”，避免连续两场都能拖延。")
        if not has_irreversible_nodes:
            suggestions.append("补齐五类关键节点并写明不可逆原因与矩阵变化。")
        if not has_climax_design:
            suggestions.append("补假高潮与真高潮分离设计，并给至少1个缓冲场景。")
        if not has_advanced_outputs:
            suggestions.append("补齐放大器使用记录和情绪温度图，确保逐场覆盖。")
        if not suggestions:
            suggestions.append("无需重试，压力结构蓝图已通过自检。")
        return suggestions
