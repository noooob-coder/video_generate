"""
Stage 1 helper: select relevant reality containers (matrix columns).

Constraints:
- Must be grounded in the existing conceptual knowledge base.
- Allowed container names are only those defined in `conceptual/reality_containers/*`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ...rag.knowledge_base import KnowledgeBase
from ...models import InspirationAnalysis, PhilosophicalPropositionCard


@dataclass(frozen=True)
class ContainerSelection:
    containers: List[str]
    sources: List[str]


class RealityContainerSelector:
    def __init__(self, *, kb_name: str = "conceptual_design"):
        self._kb = KnowledgeBase(kb_name)
        if not self._kb.load():
            raise RuntimeError(
                f"Knowledge base '{kb_name}' is not available. Build it first: "
                f"python scripts/build_knowledge_base.py --type conceptual --conceptual-kb-name {kb_name}"
            )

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
        candidates: List[Tuple[str, float]] = []
        sources: List[str] = []
        for q in queries:
            for doc, score in self._kb.search_with_score(q, top_k=max(30, top_n * 6), score_threshold=0.0):
                md = doc.metadata or {}
                if str(md.get("thought") or "").strip() != "reality_containers":
                    continue
                concept_name = str(md.get("concept_name") or "").strip()
                container = self._parse_container_name(concept_name)
                if not container:
                    continue
                candidates.append((container, float(score)))
                src = str(md.get("source") or "").strip()
                if src:
                    sources.append(src)

        ranked = self._rank_unique(candidates)
        containers = [c for c, _ in ranked][:top_n]

        if len(containers) < min_n:
            containers = list(fallback or ["家庭", "公司", "学校", "医院", "司法", "移民", "战争"])

        return ContainerSelection(containers=containers, sources=self._unique_preserve_order(sources)[:20])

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

    @staticmethod
    def _rank_unique(items: Sequence[Tuple[str, float]]) -> List[Tuple[str, float]]:
        best: Dict[str, float] = {}
        for name, score in items:
            if not name:
                continue
            best[name] = max(best.get(name, 0.0), float(score))
        return sorted(best.items(), key=lambda x: (-x[1], x[0]))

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
