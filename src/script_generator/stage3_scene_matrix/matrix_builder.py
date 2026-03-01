"""
Step 3 (3-9): build scene matrix from conflict axes.
"""

from __future__ import annotations

import json
from typing import List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    CharacterMatrixRole,
    DependencyArrow,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    SceneConflictAxis,
    SceneMatrixRow,
)
from .utils import clean_text, parse_json_object


class SceneMatrixBuilder:
    _SPACE_CANDIDATES = (
        ("董事会会议室", "制度权力"),
        ("家庭餐桌", "情感权力"),
        ("法庭庭审区", "规则权力"),
        ("医院候诊区", "生命脆弱权力"),
        ("直播控制室", "流量分发权力"),
        ("警局问询室", "合法暴力权力"),
        ("高校公开讲坛", "舆论与声望权力"),
        ("工会临时会议室", "组织动员权力"),
    )

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("scene_matrix_builder")

    def build(
        self,
        *,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        character_matrix: Sequence[CharacterMatrixRole],
        dependency_arrows: Sequence[DependencyArrow],
        axes: Sequence[SceneConflictAxis],
        min_scenes: int = 8,
        max_scenes: int = 15,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[SceneMatrixRow]:
        min_scenes = max(1, int(min_scenes))
        max_scenes = max(min_scenes, int(max_scenes))

        if not axes:
            return []

        system_prompt = self._prompt_manager.get("scene_matrix_builder")
        user_prompt = (
            f"用户输入：\n{analysis.inspiration_source}\n\n"
            f"核心价值：\n{analysis.core_value}\n\n"
            f"命题卡关键词：{card.theme_keywords}\n\n"
            f"冲突轴：\n{json.dumps([a.model_dump(mode='json') for a in axes], ensure_ascii=False)}\n\n"
            f"人物矩阵：\n{json.dumps([r.model_dump(mode='json') for r in character_matrix], ensure_ascii=False)}\n\n"
            f"依赖箭头：\n{json.dumps([d.model_dump() for d in dependency_arrows], ensure_ascii=False)}\n\n"
            f"场景数量要求：{min_scenes}-{max_scenes}\n"
            "升级等级要求：1-5，整体递增，不要乱跳。\n"
        )
        if revision_notes:
            user_prompt += (
                "\n上一轮自检未通过，请按以下修改建议修复场景矩阵：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return self._fallback(axes, min_scenes=min_scenes, max_scenes=max_scenes)

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        rows = self._parse_rows(payload.get("scenes"), min_scenes=min_scenes, max_scenes=max_scenes)
        if not self._is_valid(rows, min_scenes=min_scenes, max_scenes=max_scenes):
            return self._fallback(axes, min_scenes=min_scenes, max_scenes=max_scenes)
        return rows

    def _parse_rows(self, raw_rows: object, *, min_scenes: int, max_scenes: int) -> List[SceneMatrixRow]:
        if not isinstance(raw_rows, list):
            return []

        rows: List[SceneMatrixRow] = []
        for idx, item in enumerate(raw_rows, start=1):
            if not isinstance(item, dict):
                continue
            participants = self._normalize_participants(item.get("participants"))
            forced_chooser = clean_text(str(item.get("forced_chooser", "")))
            if not forced_chooser and participants:
                forced_chooser = participants[0]
            if forced_chooser and forced_chooser not in participants:
                participants = [forced_chooser] + participants

            escalation = self._parse_level(item.get("escalation_level"), idx=idx)

            row = SceneMatrixRow(
                scene_id=f"S{len(rows) + 1}",
                conflict_axis=clean_text(str(item.get("conflict_axis", ""))),
                participants=participants,
                forced_chooser=forced_chooser,
                time_pressure=clean_text(str(item.get("time_pressure", ""))),
                space=clean_text(str(item.get("space", ""))),
                space_power_structure=clean_text(str(item.get("space_power_structure", ""))),
                scene_goal=clean_text(str(item.get("scene_goal", ""))),
                surface_action=clean_text(str(item.get("surface_action", ""))),
                deep_choice=clean_text(str(item.get("deep_choice", ""))),
                cost_a=clean_text(str(item.get("cost_a", ""))),
                cost_b=clean_text(str(item.get("cost_b", ""))),
                reversal_point=clean_text(str(item.get("reversal_point", ""))),
                info_rearrangement=clean_text(str(item.get("info_rearrangement", ""))),
                power_shift=clean_text(str(item.get("power_shift", ""))),
                escalation_level=escalation,
            )
            rows.append(row)
            if len(rows) >= max_scenes:
                break

        if len(rows) < min_scenes:
            return []
        return self._normalize_levels(rows)

    def _fallback(self, axes: Sequence[SceneConflictAxis], *, min_scenes: int, max_scenes: int) -> List[SceneMatrixRow]:
        n = min(max_scenes, max(min_scenes, len(axes)))
        if n <= 0:
            return []
        selected_axes = list(axes)[:n]
        if len(selected_axes) < n:
            while len(selected_axes) < n:
                selected_axes.append(selected_axes[len(selected_axes) % max(1, len(selected_axes))])

        rows: List[SceneMatrixRow] = []
        for idx, axis in enumerate(selected_axes, start=1):
            space, power = self._SPACE_CANDIDATES[(idx - 1) % len(self._SPACE_CANDIDATES)]
            level = self._level_for(idx - 1, n)
            chooser = axis.force_a
            rows.append(
                SceneMatrixRow(
                    scene_id=f"S{idx}",
                    conflict_axis=axis.axis_statement,
                    participants=[axis.force_a, axis.force_b],
                    forced_chooser=chooser,
                    time_pressure=axis.burst_condition,
                    space=space,
                    space_power_structure=power,
                    scene_goal=f"这场戏的目标是：是否允许{chooser}推进核心方案必须被决定。",
                    surface_action=f"{axis.force_a}与{axis.force_b}在{space}正面交锋并抛出相互排斥条件。",
                    deep_choice=f"{chooser}必须在“推进方案”与“暂时退让”之间二选一。",
                    cost_a="选择推进方案：将失去一段关键关系与短期安全。",
                    cost_b="选择暂时退让：将失去议程主导权与长期信誉。",
                    reversal_point=f"{axis.force_b}抛出一项能改写局势的信息，迫使{chooser}提前决断。",
                    info_rearrangement="观众在此场确认：表面冲突背后是结构性分配与解释权之争。",
                    power_shift=f"场后{axis.force_a}与{axis.force_b}的相对话语权发生可见转移。",
                    escalation_level=level,
                )
            )
        return self._normalize_levels(rows)

    @staticmethod
    def _normalize_participants(value: object) -> List[str]:
        if not isinstance(value, list):
            return []
        out: List[str] = []
        for item in value:
            text = clean_text(str(item))
            if text and text not in out:
                out.append(text)
        return out

    @staticmethod
    def _parse_level(value: object, *, idx: int) -> int:
        try:
            num = int(value)
        except Exception:
            num = min(5, max(1, idx))
        return max(1, min(5, num))

    @staticmethod
    def _level_for(index: int, total: int) -> int:
        if total <= 1:
            return 3
        value = round(1 + 4 * index / (total - 1))
        return max(1, min(5, int(value)))

    @staticmethod
    def _normalize_levels(rows: List[SceneMatrixRow]) -> List[SceneMatrixRow]:
        if not rows:
            return rows
        level = rows[0].escalation_level
        rows[0].escalation_level = max(1, min(5, level))
        for i in range(1, len(rows)):
            current = max(1, min(5, rows[i].escalation_level))
            if current < rows[i - 1].escalation_level:
                current = rows[i - 1].escalation_level
            rows[i].escalation_level = current
        return rows

    @staticmethod
    def _is_valid(rows: Sequence[SceneMatrixRow], *, min_scenes: int, max_scenes: int) -> bool:
        if not (min_scenes <= len(rows) <= max_scenes):
            return False
        for row in rows:
            if not row.conflict_axis:
                return False
            if not row.forced_chooser:
                return False
            if not row.time_pressure:
                return False
            if not row.space:
                return False
            if not row.scene_goal:
                return False
            if not row.deep_choice:
                return False
            if not row.cost_a or not row.cost_b:
                return False
            if row.cost_a == row.cost_b:
                return False
            if not row.info_rearrangement:
                return False
            if not row.power_shift:
                return False
        return True

