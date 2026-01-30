"""
Deliverable 2: Conflict & Reality Slice Matrix (1 page table).

Rows: value conflicts (3-6)
Cols: reality containers (family/hospital/company/justice/war/school/immigration...)
Cell: one-sentence reality slice (conceptual mechanism, no concrete scene design).

Constraint:
- Do NOT write specific characters / time / location / actions.
- Keep it conceptual: describe the mechanism/tension that makes the value-conflict visible in that container.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    ConflictRealitySliceMatrix,
    ConflictRealitySliceRow,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
)
from .reality_container_selector import RealityContainerSelector


class ConflictRealitySliceMatrixBuilder:
    _DEFAULT_CONTAINERS: Sequence[str] = (
        "家庭",
        "医院",
        "公司",
        "司法",
        "战争",
        "学校",
        "移民",
    )
    _BANNED_SUBSTRINGS: Sequence[str] = (
        "我想表达",
        "所以观众应该",
        "观众应该",
    )

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("conflict_reality_matrix")
        self._container_selector = RealityContainerSelector()

    def build(
        self,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        *,
        containers: Optional[Sequence[str]] = None,
        min_rows: int = 3,
        max_rows: int = 6,
        max_context_chars: int = 2500,
    ) -> ConflictRealitySliceMatrix:
        if containers is None:
            selection = self._container_selector.select(analysis, card, top_n=7, min_n=5, fallback=self._DEFAULT_CONTAINERS)
            container_list = selection.containers
        else:
            container_list = [c.strip() for c in containers if str(c).strip()]
            container_list = list(dict.fromkeys(container_list))
            if not container_list:
                container_list = list(self._DEFAULT_CONTAINERS)

        retrieved_context = (analysis.retrieved_context or "").strip()
        if len(retrieved_context) > max_context_chars:
            retrieved_context = retrieved_context[:max_context_chars]

        system_prompt = self._prompt_manager.get("conflict_reality_matrix")
        user_prompt = (
            f"用户灵感：\n{analysis.inspiration_source}\n\n"
            f"灵感核心价值：\n{analysis.core_value}\n\n"
            f"命题卡：\n"
            f"- 主张：{card.assertion}\n"
            f"- 反主张：{card.counter_assertion}\n"
            f"- 困境：{card.dilemma}\n"
            f"- 戏剧问题：{card.dramatic_question}\n"
            f"- 关键词：{card.theme_keywords}\n\n"
            f"现实容器列（必须使用这些列）：\n{container_list}\n\n"
            f"检索片段（只允许基于此与用户输入做抽象，不要编造具体事实）：\n{retrieved_context}\n\n"
            f"行数要求：{min_rows}–{max_rows}\n"
        )

        try:
            response = self._llm.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
        except Exception:
            return self._fallback(container_list, analysis, card, min_rows=min_rows, max_rows=max_rows)

        if not isinstance(response, str):
            response = str(response)

        try:
            data = json.loads(response)
        except Exception:
            return self._fallback(container_list, analysis, card, min_rows=min_rows, max_rows=max_rows)

        rows_payload = data.get("rows") or []
        rows: List[ConflictRealitySliceRow] = []
        for r in rows_payload:
            if not isinstance(r, dict):
                continue
            value_conflict = self._clean_text(str(r.get("value_conflict", "")))
            scenes = r.get("scenes_by_container") or {}
            if not isinstance(scenes, dict):
                scenes = {}
            normalized: Dict[str, str] = {}
            for c in container_list:
                normalized[c] = self._clean_text(str(scenes.get(c, "")))
            rows.append(ConflictRealitySliceRow(value_conflict=value_conflict, scenes_by_container=normalized))

        matrix = ConflictRealitySliceMatrix(containers=container_list, rows=rows)
        required_keywords = self._required_keywords(analysis, card)
        if not self._is_valid(matrix, min_rows=min_rows, max_rows=max_rows, required_keywords=required_keywords):
            return self._fallback(container_list, analysis, card, min_rows=min_rows, max_rows=max_rows)
        return matrix

    def _is_valid(
        self,
        matrix: ConflictRealitySliceMatrix,
        *,
        min_rows: int,
        max_rows: int,
        required_keywords: Sequence[str],
    ) -> bool:
        if not (min_rows <= len(matrix.rows) <= max_rows):
            return False
        if not matrix.containers:
            return False

        required_keywords = [k for k in (required_keywords or []) if str(k).strip()]
        required_keywords = [str(k).strip() for k in required_keywords if len(str(k).strip()) >= 2]

        for row in matrix.rows:
            value_conflict = self._clean_text(row.value_conflict)
            if not value_conflict or "\n" in value_conflict:
                return False
            for bad in self._BANNED_SUBSTRINGS:
                if bad and bad in value_conflict:
                    return False
            if required_keywords and not self._contains_any(value_conflict, required_keywords):
                return False
            for c in matrix.containers:
                cell = self._clean_text((row.scenes_by_container or {}).get(c, ""))
                if not cell or "\n" in cell:
                    return False
                for bad in self._BANNED_SUBSTRINGS:
                    if bad and bad in cell:
                        return False
                if required_keywords and not self._contains_any(cell, required_keywords):
                    return False
        return True

    def _fallback(
        self,
        containers: List[str],
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        *,
        min_rows: int,
        max_rows: int,
    ) -> ConflictRealitySliceMatrix:
        base_rows = [
            "生存/收入 vs 尊严/自我价值",
            "服从指标 vs 真实需求",
            "效率/绩效 vs 意义/关系",
            "被看见/被认可 vs 保持自由",
            "短期安全 vs 长期崩溃",
        ][:max_rows]

        rows: List[ConflictRealitySliceRow] = []
        for conflict in base_rows:
            scenes: Dict[str, str] = {}
            for c in containers:
                scenes[c] = self._fallback_scene(c, conflict, analysis, card)
            rows.append(ConflictRealitySliceRow(value_conflict=conflict, scenes_by_container=scenes))

        rows = rows[: max(min_rows, min(max_rows, len(rows)))]
        return ConflictRealitySliceMatrix(containers=list(containers), rows=rows)

    def _fallback_scene(
        self,
        container: str,
        conflict: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
    ) -> str:
        keywords = [k for k in (card.theme_keywords or []) if str(k).strip()]
        anchor = keywords[0] if len(keywords) >= 1 else "抉择"
        anchor2 = keywords[1] if len(keywords) >= 2 else "代价"

        # Keep it conceptual: no concrete character/time/place/action.
        if container == "家庭":
            return f"家庭责任与情感债务把“{anchor}”包装成义务，使{conflict}变成无法逃避的道德选择。"
        if container == "医院":
            return f"医疗制度的流程化与风险规避，把照护压缩成指标与记录，使{conflict}以“合规/关怀”的张力显形。"
        if container == "公司":
            return f"绩效与排名把“{anchor}”转译为可量化的目标，迫使主体自我监控并内化标准，从而放大{conflict}。"
        if container == "司法":
            return f"法律的形式理性把复杂处境压成证据与条款，{conflict}被迫以“可证明/不可证明”的方式被裁决。"
        if container == "战争":
            return f"极端匮乏与暴力风险把{conflict}推到最尖锐处：生存逻辑与伦理底线互相撕扯，任何选择都带来{anchor2}。"
        if container == "学校":
            return f"标准化评价与同辈凝视制造羞耻与竞争，使{conflict}以“合格/真实”的对立持续再生产。"
        if container == "移民":
            return f"身份门槛与文书体系把“{anchor}”变成可撤销的资格，{conflict}以“被承认/被驱逐”的制度性不确定呈现。"
        return f"在{container}这个容器里，规则与关系会把{conflict}转译成一种可被评估的压力结构（{anchor}/{anchor2}）。"

    @staticmethod
    def _required_keywords(analysis: InspirationAnalysis, card: PhilosophicalPropositionCard) -> List[str]:
        keywords: List[str] = []
        for item in list(card.theme_keywords or []):
            item = str(item or "").strip()
            if not item or item in keywords:
                continue
            keywords.append(item)
        return keywords[:20]

    @staticmethod
    def _contains_any(text: str, needles: Sequence[str]) -> bool:
        text = text or ""
        for n in needles:
            n = str(n or "").strip()
            if n and n in text:
                return True
        return False

    @staticmethod
    def _clean_text(text: str) -> str:
        text = (text or "").replace("\ufeff", "").replace("\u200b", "").replace("\u200c", "").replace("\u200d", "")
        text = text.replace("\u2060", "").strip()
        return text
