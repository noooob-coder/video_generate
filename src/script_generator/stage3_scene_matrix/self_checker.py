"""
Step 3 validation: check scene matrix playability and progression.
"""

from __future__ import annotations

from typing import Sequence

from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...models import SceneMatrixRow, Step3SelfCheck


class SceneMatrixSelfChecker:
    def evaluate(self, rows: Sequence[SceneMatrixRow]) -> Step3SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step3SelfCheck,
                note="Production mode: Step3 checker skipped.",
            )

        notes = []

        has_time_pressure = self._has_time_pressure(rows)
        if not has_time_pressure:
            notes.append("至少一部分场景缺少“必须现在行动”的时间压力。")

        has_forced_choice = self._has_forced_choice(rows)
        if not has_forced_choice:
            notes.append("存在可拖延或可两全的场景，尚未形成不可两全选择。")

        has_power_shift = self._has_power_shift(rows)
        if not has_power_shift:
            notes.append("场景结束后权力结构变化不明显。")

        has_info_rearrangement = self._has_info_rearrangement(rows)
        if not has_info_rearrangement:
            notes.append("部分场景未提供新的结构信息，信息重排不足。")

        has_level_progression = self._has_level_progression(rows)
        if not has_level_progression:
            notes.append("升级等级未形成整体递增曲线。")

        passed = (
            has_time_pressure
            and has_forced_choice
            and has_power_shift
            and has_info_rearrangement
            and has_level_progression
        )
        retry_suggestions = self._build_retry_suggestions(
            has_time_pressure=has_time_pressure,
            has_forced_choice=has_forced_choice,
            has_power_shift=has_power_shift,
            has_info_rearrangement=has_info_rearrangement,
            has_level_progression=has_level_progression,
        )
        if passed:
            notes.append("场景矩阵满足最小可运转条件。")

        return Step3SelfCheck(
            has_time_pressure=has_time_pressure,
            has_forced_choice=has_forced_choice,
            has_power_shift=has_power_shift,
            has_info_rearrangement=has_info_rearrangement,
            has_level_progression=has_level_progression,
            passed=passed,
            notes=notes,
            retry_suggestions=retry_suggestions,
        )

    @staticmethod
    def _has_time_pressure(rows: Sequence[SceneMatrixRow]) -> bool:
        if not rows:
            return False
        for row in rows:
            if not row.time_pressure.strip():
                return False
        return True

    @staticmethod
    def _has_forced_choice(rows: Sequence[SceneMatrixRow]) -> bool:
        if not rows:
            return False
        for row in rows:
            if not row.forced_chooser.strip():
                return False
            if not row.deep_choice.strip():
                return False
            if not row.cost_a.strip() or not row.cost_b.strip():
                return False
            if row.cost_a.strip() == row.cost_b.strip():
                return False
        return True

    @staticmethod
    def _has_power_shift(rows: Sequence[SceneMatrixRow]) -> bool:
        if not rows:
            return False
        non_empty = 0
        for row in rows:
            if row.power_shift.strip():
                non_empty += 1
        return non_empty >= len(rows)

    @staticmethod
    def _has_info_rearrangement(rows: Sequence[SceneMatrixRow]) -> bool:
        if not rows:
            return False
        infos = [r.info_rearrangement.strip() for r in rows if r.info_rearrangement.strip()]
        if len(infos) != len(rows):
            return False
        unique = len(set(infos))
        return unique >= max(1, len(rows) // 3)

    @staticmethod
    def _has_level_progression(rows: Sequence[SceneMatrixRow]) -> bool:
        if not rows:
            return False
        levels = [int(r.escalation_level) for r in rows]
        if any(levels[i] > levels[i + 1] for i in range(len(levels) - 1)):
            return False
        if max(levels) < 4:
            return False
        if len(set(levels)) < 3:
            return False
        return True

    @staticmethod
    def _build_retry_suggestions(
        *,
        has_time_pressure: bool,
        has_forced_choice: bool,
        has_power_shift: bool,
        has_info_rearrangement: bool,
        has_level_progression: bool,
    ) -> list[str]:
        suggestions: list[str] = []
        if not has_time_pressure:
            suggestions.append("为每场补充“若此刻不行动将失去Y”的明确倒计时或窗口期。")
        if not has_forced_choice:
            suggestions.append("重写深层选择，确保A/B不可两全且代价A与代价B不同。")
        if not has_power_shift:
            suggestions.append("每场结尾明确写出矩阵变化：权力转移/同盟瓦解/依赖断裂/立场强化。")
        if not has_info_rearrangement:
            suggestions.append("每场新增一个结构信息揭示点（证据、身份、误解翻转或秘密曝光）。")
        if not has_level_progression:
            suggestions.append("按升级等级重排场景，保证整体从试探到不可逆崩塌递增。")
        if not suggestions:
            suggestions.append("无需重试，场景矩阵已通过自检。")
        return suggestions
