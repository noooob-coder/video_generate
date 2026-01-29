"""
Deliverable 1: Philosophical Proposition Card (1 page).

Outputs:
- assertion / counter_assertion / dilemma (3 sentences)
- dramatic_question (1 sentence)
- theme_keywords (5-10)

Constraint:
- Do NOT write patterns like “我想表达……所以观众应该……”.
"""

from __future__ import annotations

import json
from typing import List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import InspirationAnalysis, PhilosophicalPropositionCard


class PhilosophicalPropositionCardBuilder:
    _BANNED_SUBSTRINGS: Sequence[str] = (
        "我想表达",
        "所以观众应该",
        "观众应该",
    )

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("philosophical_proposition_card")

    def build(self, analysis: InspirationAnalysis, *, max_context_chars: int = 4500) -> PhilosophicalPropositionCard:
        retrieved_context = (analysis.retrieved_context or "").strip()
        if len(retrieved_context) > max_context_chars:
            retrieved_context = retrieved_context[:max_context_chars]

        system_prompt = self._prompt_manager.get("philosophical_proposition_card")
        user_prompt = (
            f"用户灵感：\n{analysis.inspiration_source}\n\n"
            f"灵感核心价值（已提炼）：\n{analysis.core_value}\n\n"
            f"关键词（已提炼）：\n{', '.join((analysis.key_themes or [])[:20])}\n\n"
            f"检索命中来源（用于多理论结合，不要编造未命中的框架）：\n"
            f"seed_sources={analysis.seed_sources}\n"
            f"retrieved_sources={analysis.retrieved_sources}\n\n"
            f"检索片段（只允许基于此与用户输入做抽象）：\n{retrieved_context}\n"
        )

        try:
            response = self._llm.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
        except Exception:
            return self._fallback(analysis)

        if not isinstance(response, str):
            response = str(response)

        try:
            data = json.loads(response)
        except Exception:
            return self._fallback(analysis)

        card = PhilosophicalPropositionCard(
            assertion=str(data.get("assertion", "")).strip(),
            counter_assertion=str(data.get("counter_assertion", "")).strip(),
            dilemma=str(data.get("dilemma", "")).strip(),
            dramatic_question=str(data.get("dramatic_question", "")).strip(),
            theme_keywords=[str(x).strip() for x in (data.get("theme_keywords") or []) if str(x).strip()],
        )

        if not self._is_valid(card):
            return self._fallback(analysis)

        return card

    def _is_valid(self, card: PhilosophicalPropositionCard) -> bool:
        text_blobs: List[str] = [
            card.assertion,
            card.counter_assertion,
            card.dilemma,
            card.dramatic_question,
            " ".join(card.theme_keywords or []),
        ]
        for blob in text_blobs:
            for bad in self._BANNED_SUBSTRINGS:
                if bad and bad in blob:
                    return False

        if not (5 <= len(card.theme_keywords) <= 10):
            return False
        if any("\n" in s for s in [card.assertion, card.counter_assertion, card.dilemma, card.dramatic_question]):
            return False
        if not all([card.assertion, card.counter_assertion, card.dilemma, card.dramatic_question]):
            return False

        return True

    def _fallback(self, analysis: InspirationAnalysis) -> PhilosophicalPropositionCard:
        keywords = []
        for k in (analysis.key_themes or []):
            k = (k or "").strip()
            if not k or k in keywords:
                continue
            keywords.append(k)
            if len(keywords) >= 10:
                break

        if len(keywords) < 5:
            keywords = (keywords + ["主体性", "规训", "结构", "算法", "绩效"])[:10]

        # Keep it compact and non-preachy; let the dilemma do the work.
        return PhilosophicalPropositionCard(
            assertion="人在被量化与排名的结构里，仍能夺回对自己生活的解释权。",
            counter_assertion="当生存被分数与绩效绑死，所谓选择只是一种自我安慰。",
            dilemma="要活下去就得服从指标，要做自己就得承担失去收入与认同的代价。",
            dramatic_question="他能否在不退出系统的前提下，夺回主体性而不被再次吞噬？",
            theme_keywords=keywords[:10],
        )

