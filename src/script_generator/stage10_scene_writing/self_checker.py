"""
Step 10 model-only self-check for scene skeleton quality.
"""

from __future__ import annotations

import json
from typing import Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...interfaces import ILLMProvider
from ...models import SceneSkeletonCard, SceneSkeletonChainReport, Step10SelfCheck
from .utils import clean_text, parse_json_object


class SceneSkeletonSelfChecker:
    """Model-only self-check for Step10 outputs."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("scene_skeleton_self_checker")

    def evaluate(
        self,
        *,
        scene_cards: Sequence[SceneSkeletonCard],
        chain_report: Optional[SceneSkeletonChainReport],
    ) -> Step10SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step10SelfCheck,
                note="Production mode: Step10 skeleton checker skipped.",
            )

        if not scene_cards or chain_report is None:
            return Step10SelfCheck(
                has_scene_cards=False,
                has_input_headers=False,
                has_three_step_actions=False,
                has_hard_choices=False,
                has_chain_report=False,
                passed=False,
                notes=["Step10 关键产物为空，无法执行模型自检。"],
                retry_suggestions=["先补齐逐场骨架卡与全片串联校验，再执行 Step10 自检。"],
            )

        system_prompt = self._prompt_manager.get("scene_skeleton_self_checker")
        user_prompt = (
            "请对以下 Step10 产出执行场景骨架质量检测：\n"
            f"{json.dumps(self._payload(scene_cards=scene_cards, chain_report=chain_report), ensure_ascii=False)}\n"
        )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return Step10SelfCheck(
                has_scene_cards=False,
                has_input_headers=False,
                has_three_step_actions=False,
                has_hard_choices=False,
                has_chain_report=False,
                passed=False,
                notes=["模型自检调用失败。"],
                retry_suggestions=["重试 Step10，自检由模型完成。"],
            )

        if not isinstance(response, str):
            response = str(response)

        payload = parse_json_object(response)
        return self._parse(payload.get("self_check"))

    @staticmethod
    def _payload(
        *,
        scene_cards: Sequence[SceneSkeletonCard],
        chain_report: Optional[SceneSkeletonChainReport],
    ) -> dict:
        return {
            "scene_skeleton_cards": [x.model_dump(mode="json") for x in scene_cards],
            "chain_check_report": chain_report.model_dump(mode="json") if chain_report else None,
        }

    @staticmethod
    def _parse(raw: object) -> Step10SelfCheck:
        if not isinstance(raw, dict):
            return Step10SelfCheck(
                has_scene_cards=False,
                has_input_headers=False,
                has_three_step_actions=False,
                has_hard_choices=False,
                has_chain_report=False,
                passed=False,
                notes=["模型未返回可解析的自检结构。"],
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
            retry_suggestions = ["按失败项补齐 Step10 产物后重试。"]

        return Step10SelfCheck(
            has_scene_cards=to_bool(raw.get("has_scene_cards")),
            has_input_headers=to_bool(raw.get("has_input_headers")),
            has_three_step_actions=to_bool(raw.get("has_three_step_actions")),
            has_hard_choices=to_bool(raw.get("has_hard_choices")),
            has_chain_report=to_bool(raw.get("has_chain_report")),
            passed=to_bool(raw.get("passed")),
            notes=notes,
            retry_suggestions=retry_suggestions,
        )
