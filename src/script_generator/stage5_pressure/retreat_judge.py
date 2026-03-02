"""
Model-first retreat/loss judge for Step 5.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from .utils import clean_text, parse_json_object, unique_keep_order


class SceneRetreatJudge:
    """Use LLM to infer closed routes, losses, and structural constraints."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("pressure_retreat_judge")

    def judge(
        self,
        scene_payloads: Sequence[dict],
        *,
        allowed_routes: Sequence[str],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Dict[str, dict]:
        if not scene_payloads:
            return {}

        system_prompt = self._prompt_manager.get("pressure_retreat_judge")
        user_prompt = (
            "场景输入（按主链顺序）：\n"
            f"{json.dumps(list(scene_payloads), ensure_ascii=False)}\n\n"
            "允许关闭退路：\n"
            f"{json.dumps(list(allowed_routes), ensure_ascii=False)}\n"
        )
        if revision_notes:
            user_prompt += (
                "\n上一轮修改建议：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return {}

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        return self._parse(payload.get("retreat_map"), allowed_routes)

    @staticmethod
    def _parse(raw_items: object, allowed_routes: Sequence[str]) -> Dict[str, dict]:
        if not isinstance(raw_items, list):
            return {}
        allowed = set(clean_text(x) for x in allowed_routes)
        out: Dict[str, dict] = {}
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            scene_id = clean_text(str(item.get("scene_id", "")))
            if not scene_id:
                continue

            closed = []
            raw_closed = item.get("closed_routes")
            if isinstance(raw_closed, list):
                for route in raw_closed:
                    route_name = clean_text(str(route))
                    if route_name in allowed:
                        closed.append(route_name)

            lost = []
            raw_lost = item.get("lost_resources")
            if isinstance(raw_lost, list):
                lost = [clean_text(str(x)) for x in raw_lost if clean_text(str(x))]

            constraints = []
            raw_constraints = item.get("new_constraints")
            if isinstance(raw_constraints, list):
                constraints = [clean_text(str(x)) for x in raw_constraints if clean_text(str(x))]

            out[scene_id] = {
                "closed_routes": unique_keep_order(closed),
                "lost_resources": unique_keep_order(lost),
                "new_constraints": unique_keep_order(constraints),
                "reason": clean_text(str(item.get("reason", ""))),
            }
        return out
