"""
Step 3 (1-2): extract high-tension conflict axes from character matrix.
"""

from __future__ import annotations

import json
from typing import List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    CharacterMatrixRole,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    SceneAxisSourceType,
    SceneConflictAxis,
    VariabilityType,
)
from .utils import clean_text, parse_json_object


class SceneConflictAxisExtractor:
    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("scene_conflict_axis_extractor")

    def extract(
        self,
        *,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        dependency_arrows: Sequence[DependencyArrow],
        min_axes: int = 6,
        max_axes: int = 12,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[SceneConflictAxis]:
        min_axes = max(1, int(min_axes))
        max_axes = max(min_axes, int(max_axes))

        if not character_matrix:
            return []

        system_prompt = self._prompt_manager.get("scene_conflict_axis_extractor")
        user_prompt = (
            f"用户输入：\n{analysis.inspiration_source}\n\n"
            f"核心价值：\n{analysis.core_value}\n\n"
            f"命题卡关键词：{card.theme_keywords}\n\n"
            f"冲突矩阵核心冲突：\n{self._render_conflicts(conflict_matrix)}\n\n"
            f"人物矩阵：\n{json.dumps([r.model_dump(mode='json') for r in character_matrix], ensure_ascii=False)}\n\n"
            f"依赖箭头：\n{json.dumps([a.model_dump() for a in dependency_arrows], ensure_ascii=False)}\n\n"
            f"数量要求：{min_axes}-{max_axes}\n"
        )
        if revision_notes:
            user_prompt += (
                "\n上一轮自检未通过，请优先按以下建议重建冲突轴：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return self._fallback(character_matrix, min_axes=min_axes, max_axes=max_axes)

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        axes = self._parse_axes(payload.get("axes"), min_axes=min_axes, max_axes=max_axes)
        if not self._is_valid(axes, min_axes=min_axes, max_axes=max_axes):
            return self._fallback(character_matrix, min_axes=min_axes, max_axes=max_axes)
        return axes

    def _parse_axes(self, raw_axes: object, *, min_axes: int, max_axes: int) -> List[SceneConflictAxis]:
        if not isinstance(raw_axes, list):
            return []

        out: List[SceneConflictAxis] = []
        seen_statement = set()
        for idx, item in enumerate(raw_axes, start=1):
            if not isinstance(item, dict):
                continue

            force_a = clean_text(str(item.get("force_a", "")))
            force_b = clean_text(str(item.get("force_b", "")))
            axis_statement = clean_text(str(item.get("axis_statement", "")))
            source_type = self._parse_source_type(str(item.get("source_type", "")))
            burst_condition = clean_text(str(item.get("burst_condition", "")))

            if not (force_a and force_b and axis_statement and burst_condition):
                continue
            if axis_statement in seen_statement:
                continue
            seen_statement.add(axis_statement)

            out.append(
                SceneConflictAxis(
                    axis_id=f"AX{len(out) + 1}",
                    force_a=force_a,
                    force_b=force_b,
                    axis_statement=axis_statement,
                    source_type=source_type,
                    burst_condition=burst_condition,
                )
            )
            if len(out) >= max_axes:
                break

        if len(out) < min_axes:
            return []
        return out

    def _fallback(
        self,
        roles: Sequence[CharacterMatrixRole],
        *,
        min_axes: int,
        max_axes: int,
    ) -> List[SceneConflictAxis]:
        axes: List[SceneConflictAxis] = []
        seen = set()
        for role in roles:
            force_a = clean_text(role.slot)
            force_b = clean_text(role.antagonist)
            if not (force_a and force_b) or force_a == force_b:
                continue
            statement = f"{force_a}要达成“{role.actionable_goal}”，{force_b}必须阻止。"
            if statement in seen:
                continue
            seen.add(statement)
            axes.append(
                SceneConflictAxis(
                    axis_id=f"AX{len(axes) + 1}",
                    force_a=force_a,
                    force_b=force_b,
                    axis_statement=statement,
                    source_type=self._fallback_source_type(role),
                    burst_condition=self._fallback_burst_condition(role),
                )
            )
            if len(axes) >= max_axes:
                break

        if len(axes) < min_axes:
            role_names = [clean_text(r.slot) for r in roles if clean_text(r.slot)]
            for i in range(len(role_names)):
                for j in range(i + 1, len(role_names)):
                    a = role_names[i]
                    b = role_names[j]
                    statement = f"{a}要推进自身方案，{b}必须阻止。"
                    if statement in seen:
                        continue
                    seen.add(statement)
                    axes.append(
                        SceneConflictAxis(
                            axis_id=f"AX{len(axes) + 1}",
                            force_a=a,
                            force_b=b,
                            axis_statement=statement,
                            source_type=SceneAxisSourceType.VALUE_CONFLICT,
                            burst_condition="如果不在当前窗口出手，将失去关键资源与话语先机。",
                        )
                    )
                    if len(axes) >= max_axes:
                        break
                if len(axes) >= max_axes:
                    break

        return axes[:max_axes]

    @staticmethod
    def _parse_source_type(text: str) -> SceneAxisSourceType:
        text = clean_text(text)
        mapping = {
            SceneAxisSourceType.DIRECT_GOAL.value: SceneAxisSourceType.DIRECT_GOAL,
            SceneAxisSourceType.VALUE_CONFLICT.value: SceneAxisSourceType.VALUE_CONFLICT,
            SceneAxisSourceType.DEPENDENCY_CROSS.value: SceneAxisSourceType.DEPENDENCY_CROSS,
            SceneAxisSourceType.SWING_TRIANGLE.value: SceneAxisSourceType.SWING_TRIANGLE,
        }
        return mapping.get(text, SceneAxisSourceType.DIRECT_GOAL)

    @staticmethod
    def _fallback_source_type(role: CharacterMatrixRole) -> SceneAxisSourceType:
        if role.variability == VariabilityType.SWING:
            return SceneAxisSourceType.SWING_TRIANGLE
        if role.dependency_targets:
            return SceneAxisSourceType.DEPENDENCY_CROSS
        return SceneAxisSourceType.DIRECT_GOAL

    @staticmethod
    def _fallback_burst_condition(role: CharacterMatrixRole) -> str:
        trigger = clean_text(role.trigger)
        if trigger:
            return f"如果不在此刻行动，将触发{trigger}并失去主动权。"
        return "如果不在当前节点行动，将失去关键谈判筹码。"

    @staticmethod
    def _is_valid(axes: Sequence[SceneConflictAxis], *, min_axes: int, max_axes: int) -> bool:
        if not (min_axes <= len(axes) <= max_axes):
            return False
        for axis in axes:
            if not axis.force_a or not axis.force_b:
                return False
            if not axis.axis_statement or not axis.burst_condition:
                return False
        return True

    @staticmethod
    def _render_conflicts(conflict_matrix: ConflictRealitySliceMatrix, max_rows: int = 8) -> str:
        lines: List[str] = []
        for i, row in enumerate(conflict_matrix.rows[:max_rows], start=1):
            lines.append(f"{i}. {row.value_conflict}")
        return "\n".join(lines)

