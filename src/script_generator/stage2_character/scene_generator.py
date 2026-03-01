"""
Step 2 (11): generate one must-have choice scene per character role.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import CharacterChoiceScene, CharacterMatrixRole


class CharacterChoiceSceneGenerator:
    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("character_scene_generator")

    def generate(self, roles: Sequence[CharacterMatrixRole]) -> List[CharacterChoiceScene]:
        if not roles:
            return []

        system_prompt = self._prompt_manager.get("character_scene_generator")
        user_prompt = (
            "人物矩阵：\n"
            f"{json.dumps([r.model_dump(mode='json') for r in roles], ensure_ascii=False)}\n\n"
            "每个角色必须输出 1 个“必选场景”。"
        )
        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return self._fallback(roles)

        if not isinstance(response, str):
            response = str(response)

        scenes = self._parse(response, roles)
        if len(scenes) != len(roles):
            return self._fallback(roles)
        return scenes

    def _parse(self, text: str, roles: Sequence[CharacterMatrixRole]) -> List[CharacterChoiceScene]:
        try:
            payload = json.loads(text)
        except Exception:
            return []

        raw_scenes = payload.get("scenes") or []
        if not isinstance(raw_scenes, list):
            raw_scenes = []

        map_by_slot: Dict[str, str] = {}
        for item in raw_scenes:
            if not isinstance(item, dict):
                continue
            slot = self._clean_text(str(item.get("slot", "")))
            scene = self._clean_text(str(item.get("scene", "")))
            if slot and scene:
                map_by_slot[slot] = scene

        out: List[CharacterChoiceScene] = []
        for role in roles:
            scene = map_by_slot.get(role.slot)
            if not scene:
                scene = self._fallback_scene(role)
            out.append(CharacterChoiceScene(slot=role.slot, scene=scene))
        return out

    def _fallback(self, roles: Sequence[CharacterMatrixRole]) -> List[CharacterChoiceScene]:
        out: List[CharacterChoiceScene] = []
        for role in roles:
            out.append(CharacterChoiceScene(slot=role.slot, scene=self._fallback_scene(role)))
        return out

    @staticmethod
    def _fallback_scene(role: CharacterMatrixRole) -> str:
        return (
            f"在公开听证会现场，Ta 为了{role.actionable_goal}必须当场做出选择："
            "A 公开站队并承担连带后果，或 B 暂时沉默保全自身；"
            "无论选哪一个都会付出信誉与关系结构重组的代价。"
        )

    @staticmethod
    def _clean_text(text: str) -> str:
        text = (text or "").replace("\ufeff", "").replace("\u200b", "").replace("\u200c", "").replace("\u200d", "")
        text = text.replace("\u2060", "").replace("\r", " ").replace("\n", " ").strip()
        return text

