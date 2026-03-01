"""
Step 4 (2-3): generate hooks and unresolved needs from scene cards.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import SceneCausalCard, SceneConsequenceHook
from .utils import clean_text, parse_json_object


class SceneHookGenerator:
    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("causal_hook_generator")

    def build(
        self,
        cards: Sequence[SceneCausalCard],
        *,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[SceneConsequenceHook]:
        cards = [c for c in cards if clean_text(c.scene_id)]
        if not cards:
            return []

        system_prompt = self._prompt_manager.get("causal_hook_generator")
        user_prompt = (
            "场景因果卡（10项）：\n"
            f"{json.dumps([c.model_dump(mode='json') for c in cards], ensure_ascii=False)}\n"
        )
        if revision_notes:
            user_prompt += (
                "\n上一轮自检未通过，请优先按以下建议修复后果钩子与需求：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return self._fallback(cards)

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        hooks = self._parse(payload.get("hooks"), cards)
        if not self._is_valid(hooks, cards):
            return self._fallback(cards)
        return hooks

    def _parse(self, raw_hooks: object, cards: Sequence[SceneCausalCard]) -> List[SceneConsequenceHook]:
        if not isinstance(raw_hooks, list):
            return []

        card_map: Dict[str, SceneCausalCard] = {c.scene_id: c for c in cards}
        out: List[SceneConsequenceHook] = []
        seen = set()
        for item in raw_hooks:
            if not isinstance(item, dict):
                continue
            scene_id = clean_text(str(item.get("scene_id", "")))
            if scene_id not in card_map or scene_id in seen:
                continue
            seen.add(scene_id)
            out.append(
                SceneConsequenceHook(
                    scene_id=scene_id,
                    world_state_hook=clean_text(str(item.get("world_state_hook", ""))),
                    debt_hook=clean_text(str(item.get("debt_hook", ""))),
                    trigger_hook=clean_text(str(item.get("trigger_hook", ""))),
                    unresolved_need=clean_text(str(item.get("unresolved_need", ""))),
                )
            )

        if len(out) != len(cards):
            return []
        out.sort(key=lambda h: list(card_map.keys()).index(h.scene_id))
        return out

    @staticmethod
    def _is_valid(hooks: Sequence[SceneConsequenceHook], cards: Sequence[SceneCausalCard]) -> bool:
        if len(hooks) != len(cards):
            return False
        for hook in hooks:
            if not hook.world_state_hook:
                return False
            if not hook.debt_hook:
                return False
            if not hook.trigger_hook:
                return False
            if not hook.unresolved_need:
                return False
        return True

    @staticmethod
    def _fallback(cards: Sequence[SceneCausalCard]) -> List[SceneConsequenceHook]:
        out: List[SceneConsequenceHook] = []
        for card in cards:
            lead = card.participants[0] if card.participants else "角色"
            out.append(
                SceneConsequenceHook(
                    scene_id=card.scene_id,
                    world_state_hook=f"由于本场行动，世界状态从“{card.goal}未定”变为“{card.result}”。",
                    debt_hook=f"本场之后，{lead}欠下“{card.cost}”这笔代价债。",
                    trigger_hook=f"本场触发了“{card.resistance}”的反制机制与下一轮升级窗口。",
                    unresolved_need=f"本场结束后，必须解决的问题是：如何处理“{card.result}”并承担“{card.cost}”。",
                )
            )
        return out

