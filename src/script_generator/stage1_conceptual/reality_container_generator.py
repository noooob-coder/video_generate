"""
Stage 1 helper: generate reality containers (matrix columns) via LLM.

Notes:
- Containers are per-run temporary artifacts, not part of the knowledge base.
- Generation is based on user input + PhilosophicalPropositionCard.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import ConfigManager, LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import InspirationAnalysis, PhilosophicalPropositionCard


@dataclass(frozen=True)
class ContainerGeneration:
    containers: List[str]


class RealityContainerGenerator:
    _DEFAULT_CONTAINERS: Sequence[str] = (
        "家庭责任结构",
        "绩效考核链条",
        "算法分配系统",
        "信用评分体系",
        "资格门槛机制",
        "公共舆论凝视",
        "法律归责程序",
    )

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("reality_container_generator")
        self._config = ConfigManager()

    def generate(
        self,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        *,
        n: Optional[int] = None,
        max_name_chars: int = 20,
    ) -> ContainerGeneration:
        target_n = n
        if target_n is None:
            target_n = int(self._config.get("stage1.step1.reality_containers.n", 7) or 7)
        target_n = max(1, min(12, int(target_n)))

        system_prompt = self._prompt_manager.get("reality_container_generator")
        user_prompt = (
            f"N={target_n}\n\n"
            f"用户灵感：\n{(analysis.inspiration_source or '').strip()}\n\n"
            f"灵感核心价值：\n{(analysis.core_value or '').strip()}\n\n"
            f"命题卡：\n"
            f"- 主张：{(card.assertion or '').strip()}\n"
            f"- 反主张：{(card.counter_assertion or '').strip()}\n"
            f"- 困境：{(card.dilemma or '').strip()}\n"
            f"- 戏剧问题：{(card.dramatic_question or '').strip()}\n"
            f"- 关键词：{card.theme_keywords}\n"
        )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return ContainerGeneration(containers=list(self._DEFAULT_CONTAINERS)[:target_n])

        if not isinstance(response, str):
            response = str(response)

        containers = self._parse_containers(response, max_name_chars=max_name_chars)
        containers = self._dedup_preserve_order([c for c in containers if c])

        if len(containers) < target_n:
            containers.extend([c for c in self._DEFAULT_CONTAINERS if c not in containers])

        return ContainerGeneration(containers=containers[:target_n])

    @staticmethod
    def _parse_containers(text: str, *, max_name_chars: int) -> List[str]:
        try:
            data = json.loads(text)
        except Exception:
            return []
        raw_list = data.get("containers")
        if not isinstance(raw_list, list):
            return []
        out: List[str] = []
        for raw in raw_list:
            name = str(raw or "").strip()
            name = name.replace("\r", " ").replace("\n", " ").strip()
            if not name:
                continue
            if len(name) > max_name_chars:
                name = name[:max_name_chars].strip()
            out.append(name)
        return out

    @staticmethod
    def _dedup_preserve_order(items: Sequence[str]) -> List[str]:
        seen = set()
        out: List[str] = []
        for item in items:
            if item in seen:
                continue
            seen.add(item)
            out.append(item)
        return out

