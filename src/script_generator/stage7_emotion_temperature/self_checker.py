"""
Step 7 model-only self-check for emotion-temperature curve quality.
"""

from __future__ import annotations

import json
from typing import Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...interfaces import ILLMProvider
from ...models import EmotionTemperatureCurvePlan, SceneEmotionTemperatureRow, Step7SelfCheck
from .utils import clean_text, parse_json_object


class EmotionTemperatureSelfChecker:
    """Model-only self-check: all pass/fail signals come from LLM judgment."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("emotion_self_checker")

    def evaluate(
        self,
        *,
        rows: Sequence[SceneEmotionTemperatureRow],
        curve_plan: EmotionTemperatureCurvePlan,
    ) -> Step7SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step7SelfCheck,
                note="Production mode: Step7 checker skipped.",
            )

        if not rows:
            return Step7SelfCheck(
                has_emotion_diversity=False,
                avoids_emotion_numb_segment=False,
                has_empathy_peak=False,
                has_two_reversals=False,
                has_opening_ending_echo=False,
                passed=False,
                notes=["情绪温度表为空，无法执行模型自检。"],
                retry_suggestions=["先生成完整的逐场情绪温度表，再进行自检。"],
            )

        system_prompt = self._prompt_manager.get("emotion_self_checker")
        user_prompt = (
            "请对以下 Step7 产出执行观众视角质量检测。\n"
            "重点：`avoids_emotion_numb_segment` 以“观众敏感度是否被保全”为准，优先检查中段缓冲、峰值前对比蓄能、以及是否出现连续高温同向同目标。\n"
            f"{json.dumps({'emotion_rows': [x.model_dump(mode='json') for x in rows], 'curve_plan': curve_plan.model_dump(mode='json')}, ensure_ascii=False)}\n"
        )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return Step7SelfCheck(
                has_emotion_diversity=False,
                avoids_emotion_numb_segment=False,
                has_empathy_peak=False,
                has_two_reversals=False,
                has_opening_ending_echo=False,
                passed=False,
                notes=["模型自检调用失败。"],
                retry_suggestions=["重试 Step7，自检由模型完成。"],
            )

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        return self._parse(payload.get("self_check"))

    @staticmethod
    def _parse(raw: object) -> Step7SelfCheck:
        if not isinstance(raw, dict):
            return Step7SelfCheck(
                has_emotion_diversity=False,
                avoids_emotion_numb_segment=False,
                has_empathy_peak=False,
                has_two_reversals=False,
                has_opening_ending_echo=False,
                passed=False,
                notes=["模型未返回可解析的自检结构。"],
                retry_suggestions=["按 JSON 结构输出 self_check，再重试。"],
            )

        def to_bool(value: object) -> bool:
            if isinstance(value, bool):
                return value
            text = clean_text(str(value)).lower()
            if text in ("true", "1", "yes", "y", "是", "通过"):
                return True
            if text in ("false", "0", "no", "n", "否", "未通过"):
                return False
            return False

        notes = raw.get("notes")
        if not isinstance(notes, list):
            notes = []
        notes = [clean_text(str(x)) for x in notes if clean_text(str(x))]

        retry_suggestions = raw.get("retry_suggestions")
        if not isinstance(retry_suggestions, list):
            retry_suggestions = []
        retry_suggestions = [clean_text(str(x)) for x in retry_suggestions if clean_text(str(x))]

        has_emotion_diversity = to_bool(raw.get("has_emotion_diversity"))
        avoids_emotion_numb_segment = to_bool(raw.get("avoids_emotion_numb_segment"))
        has_empathy_peak = to_bool(raw.get("has_empathy_peak"))
        has_two_reversals = to_bool(raw.get("has_two_reversals"))
        has_opening_ending_echo = to_bool(raw.get("has_opening_ending_echo"))
        passed = to_bool(raw.get("passed"))

        if not notes:
            notes = ["模型未提供说明。"]
        if not retry_suggestions:
            retry_suggestions = ["按自检失败项补充情绪温度场景与呼吸结构后重试。"]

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
