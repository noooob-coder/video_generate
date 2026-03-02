"""
Model-first intensity scorer for Step 5.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from .utils import clean_text, parse_json_object, unique_keep_order


class SceneIntensityScorer:
    """Use LLM to score scene intensity dimensions."""

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("pressure_intensity_scorer")

    def score(
        self,
        scene_payloads: Sequence[dict],
        *,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Dict[str, dict]:
        if not scene_payloads:
            return {}

        system_prompt = self._prompt_manager.get("pressure_intensity_scorer")
        user_prompt = (
            "场景输入（按主链顺序）：\n"
            f"{json.dumps(list(scene_payloads), ensure_ascii=False)}\n"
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
        return self._parse(payload.get("scores"))

    @staticmethod
    def _parse(raw_items: object) -> Dict[str, dict]:
        if not isinstance(raw_items, list):
            return {}
        out: Dict[str, dict] = {}
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            scene_id = clean_text(str(item.get("scene_id", "")))
            if not scene_id:
                continue

            def clamp_score(value: object) -> int:
                try:
                    v = int(value)
                except Exception:
                    v = 1
                return max(1, min(5, v))

            try:
                combined = int(item.get("combined_score", 0))
            except Exception:
                combined = 0

            amps = []
            raw_amps = item.get("amplifiers_applied")
            if isinstance(raw_amps, list):
                amps = [clean_text(str(x)) for x in raw_amps if clean_text(str(x))]

            out[scene_id] = {
                "risk_level": clamp_score(item.get("risk_level")),
                "irreversibility": clamp_score(item.get("irreversibility")),
                "time_pressure": clamp_score(item.get("time_pressure")),
                "impact_scope": clamp_score(item.get("impact_scope")),
                "combined_score": combined,
                "amplifiers_applied": unique_keep_order(amps),
                "rationale": clean_text(str(item.get("rationale", ""))),
            }
        return out
