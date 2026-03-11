"""
Step 6 validation for information-release table quality.
"""

from __future__ import annotations

from typing import Sequence

from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...models import InformationReleaseRow, Step6SelfCheck


class InformationReleaseSelfChecker:
    def evaluate(self, *, rows: Sequence[InformationReleaseRow]) -> Step6SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step6SelfCheck,
                note="Production mode: Step6 checker skipped.",
            )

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

        has_no_high_pressure_overload = self._has_no_high_pressure_overload(rows)
        if not has_no_high_pressure_overload:
            notes.append("存在高压信息超载风险：强度5信息点出现口述承载或多结论并发。")

        has_no_duplicate_revelations = self._has_no_duplicate_revelations(rows)
        if not has_no_duplicate_revelations:
            notes.append("存在重复揭示风险：多个 KIP 在同一认知结论上重复宣告。")

        passed = (
            has_continuous_question_chain
            and has_non_exposition_carriers
            and has_structural_change_after_release
            and has_no_high_pressure_overload
            and has_no_duplicate_revelations
        )
        retry_suggestions = self._build_retry_suggestions(
            has_continuous_question_chain=has_continuous_question_chain,
            has_non_exposition_carriers=has_non_exposition_carriers,
            has_structural_change_after_release=has_structural_change_after_release,
            has_no_high_pressure_overload=has_no_high_pressure_overload,
            has_no_duplicate_revelations=has_no_duplicate_revelations,
        )
        if passed:
            notes.append("信息释放表通过质量检测，且满足 Step10 对齐约束。")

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

    @classmethod
    def _has_no_high_pressure_overload(cls, rows: Sequence[InformationReleaseRow]) -> bool:
        if not rows:
            return False
        for row in rows:
            intensity = row.intensity_position.strip()
            if "5" not in intensity:
                continue
            if row.release_carrier.strip() == "口述说明":
                return False
            if cls._looks_multi_claim(row.audience_cognitive_state) or cls._looks_multi_claim(row.post_release_change):
                return False
        return True

    @classmethod
    def _has_no_duplicate_revelations(cls, rows: Sequence[InformationReleaseRow]) -> bool:
        if not rows:
            return False
        reveal_keys = set()
        question_keys = set()
        for row in rows:
            question_key = cls._normalize_text(row.audience_question)
            if question_key in question_keys:
                return False
            question_keys.add(question_key)

            reveal_key = (
                f"{cls._normalize_text(row.audience_cognitive_state)}|"
                f"{cls._normalize_text(row.post_release_change)}"
            )
            if reveal_key in reveal_keys:
                return False
            reveal_keys.add(reveal_key)
        return True

    @staticmethod
    def _looks_multi_claim(text: str) -> bool:
        signal = str(text or "").strip()
        if not signal:
            return False
        markers = ("并且", "同时", "以及", "另外", "；", ";", "、")
        return any(marker in signal for marker in markers)

    @staticmethod
    def _normalize_text(text: str) -> str:
        normalized = str(text or "").strip().lower()
        for token in (" ", "，", ",", "。", ".", "：", ":", "！", "!", "？", "?", "；", ";", "、"):
            normalized = normalized.replace(token, "")
        return normalized

    @staticmethod
    def _build_retry_suggestions(
        *,
        has_continuous_question_chain: bool,
        has_non_exposition_carriers: bool,
        has_structural_change_after_release: bool,
        has_no_high_pressure_overload: bool,
        has_no_duplicate_revelations: bool,
    ) -> list[str]:
        suggestions: list[str] = []
        if not has_continuous_question_chain:
            suggestions.append("重排 KIP 顺序，让每行观众问题形成“问题-部分解答-更尖锐问题”的连续链。")
        if not has_non_exposition_carriers:
            suggestions.append("将连续口述说明改为行动证据、代价落地或第三方宣判。")
        if not has_structural_change_after_release:
            suggestions.append("每条信息释放后补写结构变化：明确哪条退路关闭、风险升级或关系重排。")
        if not has_no_high_pressure_overload:
            suggestions.append("对强度5信息点执行“单行单结论、单主载体”裁剪，禁止口述说明承载关键信息。")
        if not has_no_duplicate_revelations:
            suggestions.append("去重重复揭示：将同结论行改为‘前置提示/后置推翻’递进关系，避免重复宣告。")
        if not suggestions:
            suggestions.append("无需重试，信息释放表已通过自检。")
        return suggestions
