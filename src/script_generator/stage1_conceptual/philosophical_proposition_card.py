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
        keywords: List[str] = []
        for k in (analysis.key_themes or []):
            k = (k or "").strip()
            if not k or k in keywords:
                continue
            keywords.append(k)
            if len(keywords) >= 10:
                break

        if len(keywords) < 5:
            keywords = (keywords + ["选择", "代价", "自由", "意义", "冲突"])[:10]

        anchor = keywords[0] if keywords else "处境"
        return PhilosophicalPropositionCard(
            assertion=f"即便在“{anchor}”带来的压力下，人仍能为自己的选择承担后果。",
            counter_assertion=f"当“{anchor}”不断收紧，个体只是在被推着走，选择不过是幻觉。",
            dilemma="想保全现实利益就要妥协，想守住自我就要承担代价。",
            dramatic_question="他/她能否在不逃避现实的前提下，找到一条不自我背叛的路？",
            theme_keywords=keywords[:10],
        )
