"""
Step 10 model-only self-check for pressure-test quality.
"""

from __future__ import annotations

import json
from typing import Optional

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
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
        return self._parse(payload.get("self_check"))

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
