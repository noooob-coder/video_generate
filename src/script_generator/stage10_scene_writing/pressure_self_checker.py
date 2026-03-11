"""
Step 10 model-only self-check for pressure-test quality.
"""

from __future__ import annotations

import json
from typing import Optional

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...interfaces import ILLMProvider
from ...models import Step10PressureSelfCheck, Step10PressureTestReport
from .utils import clean_text, parse_json_object


class ScenePressureSelfChecker:
    """Model-only self-check for Step10 pressure-test outputs."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("scene_pressure_self_checker")

    def evaluate(
        self,
        *,
        pressure_test_report: Optional[Step10PressureTestReport],
    ) -> Step10PressureSelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step10PressureSelfCheck,
                note="Production mode: Step10 pressure checker skipped.",
            )

        if pressure_test_report is None:
            return Step10PressureSelfCheck(
                has_intensity_retest=False,
                has_emotion_retest=False,
                has_information_retest=False,
                has_theme_retest=False,
                passed=False,
                notes=["结构压力测试报告为空，无法执行 Step10 压力自检。"],
                retry_suggestions=["先生成完整压力测试报告（四条曲线重跑）再重试。"],
            )

        system_prompt = self._prompt_manager.get("scene_pressure_self_checker")
        user_prompt = (
            "请对以下 Step10 压力测试结果执行质量检测：\n"
            f"{json.dumps({'pressure_test_report': pressure_test_report.model_dump(mode='json')}, ensure_ascii=False)}\n"
        )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return Step10PressureSelfCheck(
                has_intensity_retest=False,
                has_emotion_retest=False,
                has_information_retest=False,
                has_theme_retest=False,
                passed=False,
                notes=["模型压力自检调用失败。"],
                retry_suggestions=["重试 Step10 压力测试，自检由模型完成。"],
            )

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        parsed = self._parse(payload.get("self_check"))
        return self._enforce_hard_gates(
            parsed=parsed,
            pressure_test_report=pressure_test_report,
        )

    @staticmethod
    def _parse(raw: object) -> Step10PressureSelfCheck:
        if not isinstance(raw, dict):
            return Step10PressureSelfCheck(
                has_intensity_retest=False,
                has_emotion_retest=False,
                has_information_retest=False,
                has_theme_retest=False,
                passed=False,
                notes=["模型未返回可解析的压力自检结构。"],
                retry_suggestions=["按 JSON 结构输出 self_check，再重试。"],
            )

        def to_bool(value: object) -> bool:
            if isinstance(value, bool):
                return value
            text = clean_text(str(value)).lower()
            return text in ("true", "1", "yes", "y", "是", "通过")

        notes = raw.get("notes")
        if not isinstance(notes, list):
            notes = []
        notes = [clean_text(str(x)) for x in notes if clean_text(str(x))]

        retry_suggestions = raw.get("retry_suggestions")
        if not isinstance(retry_suggestions, list):
            retry_suggestions = []
        retry_suggestions = [clean_text(str(x)) for x in retry_suggestions if clean_text(str(x))]

        if not notes:
            notes = ["模型未提供说明。"]
        if not retry_suggestions:
            retry_suggestions = ["按失败项补齐压力测试报告后重试。"]

        return Step10PressureSelfCheck(
            has_intensity_retest=to_bool(raw.get("has_intensity_retest")),
            has_emotion_retest=to_bool(raw.get("has_emotion_retest")),
            has_information_retest=to_bool(raw.get("has_information_retest")),
            has_theme_retest=to_bool(raw.get("has_theme_retest")),
            passed=to_bool(raw.get("passed")),
            notes=notes,
            retry_suggestions=retry_suggestions,
        )

    @staticmethod
    def _enforce_hard_gates(
        *,
        parsed: Step10PressureSelfCheck,
        pressure_test_report: Step10PressureTestReport,
    ) -> Step10PressureSelfCheck:
        """Hard constraints: these risks are not allowed to pass Step10."""
        blockers: list[str] = []
        if pressure_test_report.has_high_pressure_info_overload:
            blockers.append("存在高压信息超载（has_high_pressure_info_overload=true）")
        if pressure_test_report.has_duplicate_revelations:
            blockers.append("存在重复揭示（has_duplicate_revelations=true）")
        if pressure_test_report.has_preachy_dialogue:
            blockers.append("存在说教风险（has_preachy_dialogue=true）")

        if not blockers:
            return parsed

        notes = list(parsed.notes)
        notes.append("触发 Step10 硬门槛：信息超载 / 重复揭示 / 说教风险 任一存在即判定失败。")
        notes.extend(blockers)
        retry_suggestions = list(parsed.retry_suggestions)
        retry_suggestions.extend(
            [
                "必须将 has_high_pressure_info_overload 降为 false（优先重跑 Step6 信息释放表并收敛单场单主证据）。",
                "必须将 has_duplicate_revelations 降为 false（重排 KIP 与场景信息功能，避免同结论重复揭露）。",
                "必须将 has_preachy_dialogue 降为 false（优先重跑 Step9 表达系统，把主题改为动作与代价呈现）。",
            ]
        )
        return Step10PressureSelfCheck(
            has_intensity_retest=parsed.has_intensity_retest,
            has_emotion_retest=parsed.has_emotion_retest,
            has_information_retest=parsed.has_information_retest,
            has_theme_retest=parsed.has_theme_retest,
            passed=False,
            notes=notes,
            retry_suggestions=retry_suggestions,
        )
