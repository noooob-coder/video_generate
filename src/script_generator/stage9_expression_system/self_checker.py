"""
Step 9 model-only self-check for expression-system quality.
"""

from __future__ import annotations

import json
from typing import Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...interfaces import ILLMProvider
from ...models import (
    ExpressionConsistencyReport,
    GlobalExpressionRules,
    SceneExpressionSheetRow,
    SegmentExpressionStrategyRow,
    Step9SelfCheck,
)
from .utils import clean_text, parse_json_object


class ExpressionSystemSelfChecker:
    """Model-only self-check for Step9 outputs."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("expression_system_self_checker")

    def evaluate(
        self,
        *,
        global_rules: Optional[GlobalExpressionRules],
        segment_strategies: Sequence[SegmentExpressionStrategyRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        consistency_report: Optional[ExpressionConsistencyReport],
    ) -> Step9SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step9SelfCheck,
                note="Production mode: Step9 checker skipped.",
            )

        if global_rules is None or not scene_expression_sheets:
            return Step9SelfCheck(
                has_global_rules=False,
                has_segment_strategies=False,
                has_scene_expression_sheets=False,
                has_consistency_report=False,
                passed=False,
                notes=["Step9 关键产物为空，无法执行模型自检。"],
                retry_suggestions=["先生成全局规则与逐场表达说明书，再执行 Step9 自检。"],
            )

        system_prompt = self._prompt_manager.get("expression_system_self_checker")
        user_prompt = (
            "请对以下 Step9 产出执行表达系统质量检测：\n"
            f"{json.dumps(self._payload(global_rules=global_rules, segment_strategies=segment_strategies, scene_expression_sheets=scene_expression_sheets, consistency_report=consistency_report), ensure_ascii=False)}\n"
        )
        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return Step9SelfCheck(
                has_global_rules=False,
                has_segment_strategies=False,
                has_scene_expression_sheets=False,
                has_consistency_report=False,
                passed=False,
                notes=["模型自检调用失败。"],
                retry_suggestions=["重试 Step9，自检由模型完成。"],
            )

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        return self._parse(payload.get("self_check"))

    @staticmethod
    def _payload(
        *,
        global_rules: Optional[GlobalExpressionRules],
        segment_strategies: Sequence[SegmentExpressionStrategyRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        consistency_report: Optional[ExpressionConsistencyReport],
    ) -> dict:
        return {
            "global_expression_rules": global_rules.model_dump(mode="json") if global_rules else None,
            "segment_expression_strategies": [x.model_dump(mode="json") for x in segment_strategies],
            "scene_expression_sheets": [x.model_dump(mode="json") for x in scene_expression_sheets],
            "consistency_report": consistency_report.model_dump(mode="json") if consistency_report else None,
        }

    @staticmethod
    def _parse(raw: object) -> Step9SelfCheck:
        if not isinstance(raw, dict):
            return Step9SelfCheck(
                has_global_rules=False,
                has_segment_strategies=False,
                has_scene_expression_sheets=False,
                has_consistency_report=False,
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

        if not notes:
            notes = ["模型未提供说明。"]
        if not retry_suggestions:
            retry_suggestions = ["按失败项补齐 Step9 四项产物后重试。"]

        return Step9SelfCheck(
            has_global_rules=to_bool(raw.get("has_global_rules")),
            has_segment_strategies=to_bool(raw.get("has_segment_strategies")),
            has_scene_expression_sheets=to_bool(raw.get("has_scene_expression_sheets")),
            has_consistency_report=to_bool(raw.get("has_consistency_report")),
            passed=to_bool(raw.get("passed")),
            notes=notes,
            retry_suggestions=retry_suggestions,
        )
