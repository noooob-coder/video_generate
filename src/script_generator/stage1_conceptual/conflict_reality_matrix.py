"""
Deliverable 2: Conflict & Reality Slice Matrix (1 page table).

Rows: value conflicts (3-6)
Cols: reality containers (family/hospital/company/justice/war/school/immigration...)
Cell: one-sentence shootable scene prototype (specific, concrete).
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
        container_list = [c.strip() for c in (containers or self._DEFAULT_CONTAINERS) if str(c).strip()]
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
            value_conflict = str(r.get("value_conflict", "")).strip()
            scenes = r.get("scenes_by_container") or {}
            if not isinstance(scenes, dict):
                scenes = {}
            normalized: Dict[str, str] = {}
            for c in container_list:
                normalized[c] = str(scenes.get(c, "")).strip()
            rows.append(ConflictRealitySliceRow(value_conflict=value_conflict, scenes_by_container=normalized))

        matrix = ConflictRealitySliceMatrix(containers=container_list, rows=rows)
        if not self._is_valid(matrix, min_rows=min_rows, max_rows=max_rows):
            return self._fallback(container_list, analysis, card, min_rows=min_rows, max_rows=max_rows)
        return matrix

    def _is_valid(self, matrix: ConflictRealitySliceMatrix, *, min_rows: int, max_rows: int) -> bool:
        if not (min_rows <= len(matrix.rows) <= max_rows):
            return False
        if not matrix.containers:
            return False
        for row in matrix.rows:
            if not row.value_conflict or "\n" in row.value_conflict:
                return False
            for bad in self._BANNED_SUBSTRINGS:
                if bad and bad in row.value_conflict:
                    return False
            for c in matrix.containers:
                cell = (row.scenes_by_container or {}).get(c, "")
                if not cell or "\n" in cell:
                    return False
                for bad in self._BANNED_SUBSTRINGS:
                    if bad and bad in cell:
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

        # Keep it “shootable”: time + place + action + stakes.
        if container == "家庭":
            return f"晚饭时家人要求他/她立刻做决定，他/她看着与“{anchor}”相关的消息提示，咬牙把真实感受吞回去（{conflict}）。"
        if container == "医院":
            return f"医院走廊里他/她攥着检查单却被一通电话叫走，下一秒就要为“{anchor2}”付出代价（{conflict}）。"
        if container == "公司":
            return f"会议室里主管把“{anchor}”写进考核条款，要求当场签字，他/她盯着那一行字迟迟不落笔（{conflict}）。"
        if container == "司法":
            return f"办事窗口里对方只重复“按规定”，他/她被迫在一句话的认错和更大的损失之间选一个（{conflict}）。"
        if container == "战争":
            return f"避难所里广播用冷冰冰的数字播报消息，他/她在“{anchor}”与“{anchor2}”之间做出一个会被记一辈子的选择（{conflict}）。"
        if container == "学校":
            return f"教室里老师要求当众表态，他/她的手机震动不停，最终把想说的话改成一句最安全的回答（{conflict}）。"
        if container == "移民":
            return f"窗口前他/她被要求补交材料，否则就失去资格；回头一看，自己唯一的“{anchor}”也会被一并带走（{conflict}）。"
        return f"{container}里，他在一次具体决定上被迫押注自己的人生方向（{conflict}）。"
