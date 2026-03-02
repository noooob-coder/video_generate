"""
Step 7 validation for emotion-temperature curve quality.
"""

from __future__ import annotations

from typing import Sequence

from ...models import EmotionTemperatureCurvePlan, SceneEmotionTemperatureRow, Step7SelfCheck


class EmotionTemperatureSelfChecker:
    def evaluate(
        self,
        *,
        rows: Sequence[SceneEmotionTemperatureRow],
        curve_plan: EmotionTemperatureCurvePlan,
    ) -> Step7SelfCheck:
        notes = []

        has_emotion_diversity = self._has_emotion_diversity(rows)
        if not has_emotion_diversity:
            notes.append("情绪方向过于单一，缺少类型变化。")

        avoids_emotion_numb_segment = self._avoids_emotion_numb_segment(rows)
        if not avoids_emotion_numb_segment:
            notes.append("存在连续高温麻木段，缺少有效缓冲。")

        has_empathy_peak = self._has_empathy_peak(rows, curve_plan)
        if not has_empathy_peak:
            notes.append("未形成有效共情峰值场景。")

        has_two_reversals = self._has_two_reversals(rows, curve_plan)
        if not has_two_reversals:
            notes.append("情绪逆转不足，至少需要两次逆转。")

        has_opening_ending_echo = self._has_opening_ending_echo(curve_plan)
        if not has_opening_ending_echo:
            notes.append("结尾情绪与开头缺少呼应。")

        passed = (
            has_emotion_diversity
            and avoids_emotion_numb_segment
            and has_empathy_peak
            and has_two_reversals
            and has_opening_ending_echo
        )
        retry_suggestions = self._build_retry_suggestions(
            has_emotion_diversity=has_emotion_diversity,
            avoids_emotion_numb_segment=avoids_emotion_numb_segment,
            has_empathy_peak=has_empathy_peak,
            has_two_reversals=has_two_reversals,
            has_opening_ending_echo=has_opening_ending_echo,
        )
        if passed:
            notes.append("情绪温度曲线通过五项观众视角检测。")

        return Step7SelfCheck(
            has_emotion_diversity=has_emotion_diversity,
            avoids_emotion_numb_segment=avoids_emotion_numb_segment,
            has_empathy_peak=has_empathy_peak,
            has_two_reversals=has_two_reversals,
            has_opening_ending_echo=has_opening_ending_echo,
            passed=passed,
            notes=notes,
            retry_suggestions=retry_suggestions,
        )

    @staticmethod
    def _has_emotion_diversity(rows: Sequence[SceneEmotionTemperatureRow]) -> bool:
        if len(rows) < 4:
            return False
        direction_count = len({row.emotion_direction for row in rows})
        return direction_count >= 3

    @staticmethod
    def _avoids_emotion_numb_segment(rows: Sequence[SceneEmotionTemperatureRow]) -> bool:
        if not rows:
            return False
        for idx in range(len(rows) - 2):
            window = rows[idx : idx + 3]
            if all(row.emotion_temperature >= 4 for row in window):
                if not any(row.is_buffer for row in window):
                    return False
        return True

    @staticmethod
    def _has_empathy_peak(rows: Sequence[SceneEmotionTemperatureRow], curve_plan: EmotionTemperatureCurvePlan) -> bool:
        scene_map = {row.scene_id: row for row in rows}
        peak = scene_map.get(curve_plan.empathy_peak_scene)
        if not peak:
            return False
        return peak.emotion_temperature >= 3 and bool(peak.emotion_target.strip())

    @staticmethod
    def _has_two_reversals(rows: Sequence[SceneEmotionTemperatureRow], curve_plan: EmotionTemperatureCurvePlan) -> bool:
        count = sum(1 for row in rows if row.has_reversal)
        listed = len([x for x in curve_plan.reversal_points if x.strip()])
        return max(count, listed) >= 2

    @staticmethod
    def _has_opening_ending_echo(curve_plan: EmotionTemperatureCurvePlan) -> bool:
        if not curve_plan.opening_emotion.strip():
            return False
        if not curve_plan.ending_emotion.strip():
            return False
        if not curve_plan.echo_note.strip():
            return False
        return True

    @staticmethod
    def _build_retry_suggestions(
        *,
        has_emotion_diversity: bool,
        avoids_emotion_numb_segment: bool,
        has_empathy_peak: bool,
        has_two_reversals: bool,
        has_opening_ending_echo: bool,
    ) -> list[str]:
        suggestions: list[str] = []
        if not has_emotion_diversity:
            suggestions.append("补充情绪方向切换，至少覆盖三种不同情绪方向。")
        if not avoids_emotion_numb_segment:
            suggestions.append("在连续高温段插入缓冲场景，形成“高压-缓冲-再升压”呼吸。")
        if not has_empathy_peak:
            suggestions.append("重设共情峰值场景：让角色暴露真实恐惧并付出代价。")
        if not has_two_reversals:
            suggestions.append("增加至少两次情绪逆转（如愤怒->羞愧、轻松->寒意）。")
        if not has_opening_ending_echo:
            suggestions.append("补写开结尾情绪呼应，明确终局情绪如何反照开场。")
        if not suggestions:
            suggestions.append("无需重试，情绪温度曲线已通过自检。")
        return suggestions

