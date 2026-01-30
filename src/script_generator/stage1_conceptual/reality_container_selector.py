"""
Stage 1 helper: select relevant reality containers (matrix columns).

Constraints:
- Must be grounded in the existing conceptual knowledge base.
- Allowed container names are only those defined in `conceptual/reality_containers/*`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...rag.knowledge_base import KnowledgeBase
from ...models import InspirationAnalysis, PhilosophicalPropositionCard


@dataclass(frozen=True)
class ContainerSelection:
    containers: List[str]
    sources: List[str]


class RealityContainerSelector:
    def __init__(
        self,
        *,
        kb_name: str = "conceptual_design",
        llm: Optional[ILLMProvider] = None,
    ):
        self._kb = KnowledgeBase(kb_name)
        if not self._kb.load():
            raise RuntimeError(
                f"Knowledge base '{kb_name}' is not available. Build it first: "
                f"python scripts/build_knowledge_base.py --type conceptual --conceptual-kb-name {kb_name}"
            )
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("reality_container_selector")

    def select(
        self,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        *,
        top_n: int = 7,
        min_n: int = 5,
        fallback: Optional[Sequence[str]] = None,
    ) -> ContainerSelection:
        queries = self._build_queries(analysis, card)
        candidate_records, sources = self._collect_candidates(queries, top_k=max(40, top_n * 10))
        sources = self._unique_preserve_order(sources)[:20]

        if not candidate_records:
            containers = list(fallback or ["家庭", "公司", "学校", "医院", "司法", "移民", "战争"])[:top_n]
            return ContainerSelection(containers=containers, sources=sources)

        ranked_candidates = self._rank_candidate_records(candidate_records)
        similarity_ranked = [c["name"] for c in ranked_candidates if str(c.get("name") or "").strip()]
        similarity_ranked = list(dict.fromkeys(similarity_ranked))

        selected = self._select_with_llm(analysis, card, candidates=ranked_candidates, top_n=top_n)
        if not selected:
            selected = similarity_ranked[:top_n]

        if len(selected) < min_n:
            selected = list(dict.fromkeys((selected + list(fallback or []))))
            selected = [c for c in selected if c][:top_n]

        if len(selected) < min_n:
            selected = similarity_ranked[:top_n]

        return ContainerSelection(containers=selected[:top_n], sources=sources)

    def _build_queries(self, analysis: InspirationAnalysis, card: PhilosophicalPropositionCard) -> List[str]:
        keywords = [k for k in (card.theme_keywords or []) if str(k).strip()]
        core_value = (analysis.core_value or "").strip()
        user = (analysis.inspiration_source or "").strip()
        base = f"{user} {core_value} {', '.join(keywords[:12])}".strip()
        return [
            base,
            f"{base} 现实容器 制度场域 关系结构",
            "现实容器概念清单 制度场域 关系结构 机制 规则 评分 门槛 资源分配",
        ]

    @staticmethod
    def _parse_container_name(concept_name: str) -> str:
        text = (concept_name or "").strip()
        if not text:
            return ""
        if "：" in text:
            return text.split("：", 1)[1].strip()
        if ":" in text:
            return text.split(":", 1)[1].strip()
        return text

    def _collect_candidates(
        self, queries: Sequence[str], *, top_k: int
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        candidates: List[Dict[str, Any]] = []
        sources: List[str] = []

        for q in queries:
            for doc, score in self._kb.search_with_score(q, top_k=top_k, score_threshold=0.0):
                md = doc.metadata or {}
                if str(md.get("thought") or "").strip() != "reality_containers":
                    continue

                concept_name = str(md.get("concept_name") or "").strip()
                name = self._parse_container_name(concept_name)
                if not name:
                    continue

                content = str(getattr(doc, "page_content", "") or "").strip()
                excerpt = self._compact_excerpt(content, max_chars=280)

                candidates.append({"name": name, "score": float(score), "excerpt": excerpt})

                src = str(md.get("source") or "").strip()
                if src:
                    sources.append(src)

        return candidates, sources

    @staticmethod
    def _rank_candidate_records(items: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        best: Dict[str, Dict[str, Any]] = {}
        for it in items:
            name = str(it.get("name") or "").strip()
            if not name:
                continue
            score = float(it.get("score") or 0.0)
            if name not in best or score > float(best[name].get("score") or 0.0):
                best[name] = {
                    "name": name,
                    "score": score,
                    "excerpt": str(it.get("excerpt") or "").strip(),
                }
        ranked = sorted(best.values(), key=lambda x: (-float(x.get("score") or 0.0), str(x.get("name") or "")))
        return ranked

    def _select_with_llm(
        self,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        *,
        candidates: Sequence[Dict[str, Any]],
        top_n: int,
        max_candidates_in_prompt: int = 24,
    ) -> List[str]:
        allowed = [str(c.get("name") or "").strip() for c in candidates if str(c.get("name") or "").strip()]
        allowed = list(dict.fromkeys(allowed))
        if not allowed:
            return []

        prompt_candidates = list(candidates)[:max_candidates_in_prompt]
        candidates_text = "\n".join(
            [
                f"- {c.get('name')}: {c.get('excerpt')}"
                for c in prompt_candidates
                if str(c.get("name") or "").strip()
            ]
        ).strip()

        system_prompt = self._prompt_manager.get("reality_container_selector")
        user_prompt = (
            f"目标列数N={top_n}\n\n"
            f"用户灵感：\n{(analysis.inspiration_source or '').strip()}\n\n"
            f"灵感核心价值：\n{(analysis.core_value or '').strip()}\n\n"
            f"命题卡：\n"
            f"- 主张：{(card.assertion or '').strip()}\n"
            f"- 反主张：{(card.counter_assertion or '').strip()}\n"
            f"- 困境：{(card.dilemma or '').strip()}\n"
            f"- 戏剧问题：{(card.dramatic_question or '').strip()}\n"
            f"- 关键词：{card.theme_keywords}\n\n"
            f"候选现实容器清单（只能从这里选）：\n{candidates_text}\n"
        )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return []

        if not isinstance(response, str):
            response = str(response)

        try:
            data = json.loads(response)
        except Exception:
            return []

        raw_list = data.get("containers")
        if not isinstance(raw_list, list):
            return []

        allowed_set = set(allowed)
        selected: List[str] = []
        for raw in raw_list:
            name = str(raw or "").strip()
            if not name or name not in allowed_set:
                continue
            if name in selected:
                continue
            selected.append(name)
            if len(selected) >= top_n:
                break

        return selected

    @staticmethod
    def _compact_excerpt(text: str, *, max_chars: int) -> str:
        t = " ".join((text or "").replace("\r", "\n").split())
        if len(t) <= max_chars:
            return t
        return t[: max_chars - 1].rstrip() + "…"

    @staticmethod
    def _unique_preserve_order(items: Sequence[str]) -> List[str]:
        seen = set()
        out: List[str] = []
        for item in items:
            if item in seen:
                continue
            seen.add(item)
            out.append(item)
        return out
