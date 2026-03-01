"""
Step 4 pre-processing: compress each scene into a 10-field causal card.
"""

from __future__ import annotations

from typing import List, Sequence

from ...models import SceneCausalCard, SceneMatrixRow
from .utils import clean_text, unique_keep_order


class SceneCausalCardBuilder:
    def build(self, scenes: Sequence[SceneMatrixRow]) -> List[SceneCausalCard]:
        cards: List[SceneCausalCard] = []
        for scene in scenes:
            participants = unique_keep_order(scene.participants or [])
            resistance = self._infer_resistance(scene, participants)
            cost = self._merge_cost(scene.cost_a, scene.cost_b)
            cards.append(
                SceneCausalCard(
                    scene_id=clean_text(scene.scene_id),
                    participants=participants,
                    goal=clean_text(scene.scene_goal),
                    resistance=resistance,
                    choice=clean_text(scene.deep_choice),
                    action=clean_text(scene.surface_action),
                    result=clean_text(scene.power_shift),
                    cost=cost,
                    new_information=clean_text(scene.info_rearrangement),
                    matrix_change=clean_text(scene.power_shift),
                )
            )
        return cards

    @staticmethod
    def _infer_resistance(scene: SceneMatrixRow, participants: Sequence[str]) -> str:
        chooser = clean_text(scene.forced_chooser)
        others = [p for p in participants if clean_text(p) and clean_text(p) != chooser]
        if others:
            return " / ".join(others)
        axis = clean_text(scene.conflict_axis)
        if axis:
            return axis
        return "结构压力"

    @staticmethod
    def _merge_cost(cost_a: str, cost_b: str) -> str:
        a = clean_text(cost_a)
        b = clean_text(cost_b)
        if a and b:
            return f"A:{a}；B:{b}"
        return a or b or "代价待补齐"

