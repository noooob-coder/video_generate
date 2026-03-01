"""
Step 2 (1-3): translate conflict matrix into role slots.
"""

from __future__ import annotations

import json
from typing import List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import CharacterSlot, ConflictRealitySliceMatrix, InspirationAnalysis, PhilosophicalPropositionCard


class RoleSlotTranslator:
    _DEFAULT_SLOTS: Sequence[str] = (
        "规则维护者（保秩序）",
        "规则挑战者（要改变）",
        "受益者（靠现状获利）",
        "受损者（被结构压迫）",
        "执行者（替系统办事）",
        "观察者/记录者（见证真相）",
        "摇摆者（两边可拉动）",
        "交易者（谁给好处帮谁）",
    )

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("character_slot_translator")

    def translate(
        self,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        matrix: ConflictRealitySliceMatrix,
        *,
        min_slots: int = 6,
        max_slots: int = 10,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[CharacterSlot]:
        min_slots = max(4, int(min_slots))
        max_slots = max(min_slots, int(max_slots))
        target_slots = max(min_slots, min(max_slots, 8))

        system_prompt = self._prompt_manager.get("character_slot_translator")
        user_prompt = (
            f"用户输入：\n{analysis.inspiration_source}\n\n"
            f"核心价值：\n{analysis.core_value}\n\n"
            f"命题卡：\n"
            f"- 主张：{card.assertion}\n"
            f"- 反主张：{card.counter_assertion}\n"
            f"- 困境：{card.dilemma}\n"
            f"- 戏剧问题：{card.dramatic_question}\n"
            f"- 关键词：{card.theme_keywords}\n\n"
            f"冲突矩阵容器列：\n{matrix.containers}\n\n"
            f"冲突矩阵行：\n{self._render_rows(matrix)}\n\n"
            f"槽位数量要求：{min_slots}-{max_slots}（建议 {target_slots}）\n"
        )
        if revision_notes:
            user_prompt += (
                "\n上一轮自检未通过，请优先按以下修改建议重建槽位（逐条落实）：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return self._fallback(card, n=target_slots)

        if not isinstance(response, str):
            response = str(response)

        slots = self._parse_slots(response)
        slots = self._deduplicate_slots(slots)
        if not self._is_valid(slots, min_slots=min_slots, max_slots=max_slots):
            return self._fallback(card, n=target_slots)
        return slots

    def _parse_slots(self, text: str) -> List[CharacterSlot]:
        try:
            payload = json.loads(text)
        except Exception:
            return []
        raw_slots = payload.get("slots") or []
        if not isinstance(raw_slots, list):
            return []

        slots: List[CharacterSlot] = []
        for item in raw_slots:
            if not isinstance(item, dict):
                continue
            slot_name = self._clean_text(str(item.get("slot", "")))
            stance = self._normalize_stance(self._clean_text(str(item.get("stance", ""))))
            goal = self._clean_text(str(item.get("goal", "")))
            if not (slot_name and stance and goal):
                continue
            slots.append(CharacterSlot(slot=slot_name, stance=stance, actionable_goal=goal))
        return slots

    def _fallback(self, card: PhilosophicalPropositionCard, *, n: int) -> List[CharacterSlot]:
        keywords = [k for k in (card.theme_keywords or []) if str(k).strip()]
        x = keywords[0] if len(keywords) > 0 else "稳定"
        y = keywords[1] if len(keywords) > 1 else "个体自由"
        z = keywords[2] if len(keywords) > 2 else "身份尊严"

        templates = {
            "规则维护者（保秩序）": (
                f"Ta 认为：为了{x}，必须牺牲{y}。",
                "阻止一份可能引发系统连锁反应的公开证据流出。",
            ),
            "规则挑战者（要改变）": (
                f"Ta 认为：为了{y}，必须牺牲{x}。",
                "在关键节点公开发布能改写局势的证据与叙事。",
            ),
            "受益者（靠现状获利）": (
                f"Ta 认为：为了既得利益，必须牺牲{z}。",
                "拿下一份绑定现有规则的长期合同。",
            ),
            "受损者（被结构压迫）": (
                f"Ta 认为：为了保住生存，必须牺牲自我定义与{z}。",
                "在最后期限前夺回一项被剥夺的关键权益。",
            ),
            "执行者（替系统办事）": (
                f"Ta 认为：为了完成考核，必须牺牲例外与同情。",
                "按制度流程完成一次会造成实质后果的执行动作。",
            ),
            "观察者/记录者（见证真相）": (
                "Ta 认为：为了让真相可被追责，必须牺牲安全与沉默。",
                "在公开场合提交可核验的记录链条。",
            ),
            "摇摆者（两边可拉动）": (
                f"Ta 认为：为了自保，必须在{x}与{y}之间不断换边。",
                "在最终表态前决定把关键资源交给哪一方。",
            ),
            "交易者（谁给好处帮谁）": (
                "Ta 认为：为了可持续获利，必须牺牲道义一致性。",
                "用手中的通道资源完成一次高风险交换。",
            ),
        }

        out: List[CharacterSlot] = []
        for slot_name in self._DEFAULT_SLOTS[:n]:
            stance, goal = templates.get(
                slot_name,
                (f"Ta 认为：为了{x}，必须牺牲{y}。", "完成一项能改变力量分配的关键行动。"),
            )
            out.append(CharacterSlot(slot=slot_name, stance=stance, actionable_goal=goal))
        return out

    @staticmethod
    def _render_rows(matrix: ConflictRealitySliceMatrix, *, max_rows: int = 6, max_cell_chars: int = 90) -> str:
        lines: List[str] = []
        for i, row in enumerate(matrix.rows[:max_rows], start=1):
            lines.append(f"{i}. 冲突：{row.value_conflict}")
            for container in matrix.containers:
                cell = str((row.scenes_by_container or {}).get(container, "")).strip()
                if len(cell) > max_cell_chars:
                    cell = cell[:max_cell_chars] + "..."
                lines.append(f"   - {container}: {cell}")
        return "\n".join(lines)

    @staticmethod
    def _normalize_stance(stance: str) -> str:
        stance = stance.strip()
        if not stance:
            return ""
        if "为了" not in stance or "必须牺牲" not in stance:
            stance = f"Ta 认为：为了{stance}，必须牺牲某些既有利益。"
        if not stance.endswith(("。", "！", "？")):
            stance = stance + "。"
        return stance

    @staticmethod
    def _deduplicate_slots(slots: Sequence[CharacterSlot]) -> List[CharacterSlot]:
        seen = set()
        out: List[CharacterSlot] = []
        for slot in slots:
            key = slot.slot.strip()
            if not key or key in seen:
                continue
            seen.add(key)
            out.append(slot)
        return out

    @staticmethod
    def _is_valid(slots: Sequence[CharacterSlot], *, min_slots: int, max_slots: int) -> bool:
        if not (min_slots <= len(slots) <= max_slots):
            return False
        for slot in slots:
            if not slot.slot.strip():
                return False
            if not slot.stance.strip():
                return False
            if not slot.actionable_goal.strip():
                return False
        return True

    @staticmethod
    def _clean_text(text: str) -> str:
        text = (text or "").replace("\ufeff", "").replace("\u200b", "").replace("\u200c", "").replace("\u200d", "")
        text = text.replace("\u2060", "").replace("\r", " ").replace("\n", " ").strip()
        return text
