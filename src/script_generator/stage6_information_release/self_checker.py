"""
Step 6 validation for information-release table quality.
"""

from __future__ import annotations

from typing import Sequence

from ...models import InformationReleaseRow, Step6SelfCheck


class InformationReleaseSelfChecker:
    def evaluate(self, *, rows: Sequence[InformationReleaseRow]) -> Step6SelfCheck:
        notes = []

        has_continuous_question_chain = self._has_continuous_question_chain(rows)
        if not has_continuous_question_chain:
            notes.append("观众问题链不连续，缺少“问题 -> 部分答案 -> 新问题”的推进。")

        has_non_exposition_carriers = self._has_non_exposition_carriers(rows)
        if not has_non_exposition_carriers:
            notes.append("信息释放载体过度依赖口述说明，缺少行动证据/代价落地/第三方宣判。")

        has_structural_change_after_release = self._has_structural_change_after_release(rows)
        if not has_structural_change_after_release:
            notes.append("信息释放后未明显改变选择空间/风险/关系/权力。")

        passed = has_continuous_question_chain and has_non_exposition_carriers and has_structural_change_after_release
        retry_suggestions = self._build_retry_suggestions(
            has_continuous_question_chain=has_continuous_question_chain,
            has_non_exposition_carriers=has_non_exposition_carriers,
            has_structural_change_after_release=has_structural_change_after_release,
        )
        if passed:
            notes.append("信息释放表通过三项质量检测。")

        return Step6SelfCheck(
            has_continuous_question_chain=has_continuous_question_chain,
            has_non_exposition_carriers=has_non_exposition_carriers,
            has_structural_change_after_release=has_structural_change_after_release,
            passed=passed,
            notes=notes,
            retry_suggestions=retry_suggestions,
        )

    @staticmethod
    def _has_continuous_question_chain(rows: Sequence[InformationReleaseRow]) -> bool:
        if len(rows) < 3:
            return False
        questions = [r.audience_question.strip() for r in rows]
        if any(not q for q in questions):
            return False
        # 连续问题不能完全重复，否则观众问题链断裂。
        for idx in range(len(questions) - 1):
            if questions[idx] == questions[idx + 1]:
                return False
        return True

    @staticmethod
    def _has_non_exposition_carriers(rows: Sequence[InformationReleaseRow]) -> bool:
        if not rows:
            return False
        carriers = [r.release_carrier.strip() for r in rows]
        if all(c == "口述说明" for c in carriers):
            return False
        for idx in range(len(carriers) - 1):
            if carriers[idx] == "口述说明" and carriers[idx + 1] == "口述说明":
                return False
        return True

    @staticmethod
    def _has_structural_change_after_release(rows: Sequence[InformationReleaseRow]) -> bool:
        if not rows:
            return False
        keywords = ("选择", "退路", "风险", "关系", "权力", "依赖", "立场")
        matched = 0
        for row in rows:
            text = row.post_release_change.strip()
            if not text:
                return False
            if any(key in text for key in keywords):
                matched += 1
        return matched >= max(1, len(rows) // 2)

    @staticmethod
    def _build_retry_suggestions(
        *,
        has_continuous_question_chain: bool,
        has_non_exposition_carriers: bool,
        has_structural_change_after_release: bool,
    ) -> list[str]:
        suggestions: list[str] = []
        if not has_continuous_question_chain:
            suggestions.append("重排 KIP 顺序，让每行观众问题形成“问题-部分解答-更尖锐问题”的连续链。")
        if not has_non_exposition_carriers:
            suggestions.append("将连续口述说明改为行动证据、代价落地或第三方宣判。")
        if not has_structural_change_after_release:
            suggestions.append("每条信息释放后补写结构变化：明确哪条退路关闭、风险升级或关系重排。")
        if not suggestions:
            suggestions.append("无需重试，信息释放表已通过自检。")
        return suggestions

