"""
Step 5 (3): map retreat-space contraction across main chain scenes.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from ...models import RetreatContractionEntry, SceneConsequenceHook, SceneIntensityScore, SceneMatrixRow
from .retreat_judge import SceneRetreatJudge
from .utils import clean_text, unique_keep_order


class RetreatContractionMapper:
    _INITIAL_ROUTES = [
        "拖延观察",
        "庭外解决",
        "信息封锁",
        "关系修复",
        "资金补救",
        "组织内协调",
        "低成本止损",
    ]

    def __init__(self, judge: Optional[SceneRetreatJudge] = None):
        self._judge = judge or SceneRetreatJudge()

    def build(
        self,
        *,
        intensity_rows: Sequence[SceneIntensityScore],
        scenes: Sequence[SceneMatrixRow],
        hooks: Sequence[SceneConsequenceHook],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[RetreatContractionEntry]:
        scene_map: Dict[str, SceneMatrixRow] = {clean_text(s.scene_id): s for s in scenes if clean_text(s.scene_id)}
        hook_map: Dict[str, SceneConsequenceHook] = {clean_text(h.scene_id): h for h in hooks if clean_text(h.scene_id)}
        payloads = self._build_model_payloads(intensity_rows=intensity_rows, scenes=scene_map, hooks=hook_map)
        model_judgments = self._judge.judge(
            payloads,
            allowed_routes=self._INITIAL_ROUTES,
            revision_notes=revision_notes,
        )

        remaining_routes = list(self._INITIAL_ROUTES)
        rows: List[RetreatContractionEntry] = []

        for row in intensity_rows:
            closed: List[str] = []
            lost: List[str] = []
            constraints: List[str] = []

            def close_route(route: str) -> None:
                if route in remaining_routes and route not in closed:
                    remaining_routes.remove(route)
                    closed.append(route)

            scene_id = clean_text(row.scene_id)
            judge_row = model_judgments.get(scene_id, {})
            for route in judge_row.get("closed_routes", []):
                close_route(route)
            lost.extend(list(judge_row.get("lost_resources", [])))
            constraints.extend(list(judge_row.get("new_constraints", [])))

            rows.append(
                RetreatContractionEntry(
                    scene_id=clean_text(row.scene_id),
                    closed_routes=unique_keep_order(closed),
                    lost_resources=unique_keep_order(lost),
                    new_constraints=unique_keep_order(constraints),
                    remaining_routes=list(remaining_routes),
                    remaining_route_count=len(remaining_routes),
                )
            )

        return rows

    @staticmethod
    def _build_model_payloads(
        *,
        intensity_rows: Sequence[SceneIntensityScore],
        scenes: Dict[str, SceneMatrixRow],
        hooks: Dict[str, SceneConsequenceHook],
    ) -> List[dict]:
        payloads: List[dict] = []
        for row in intensity_rows:
            scene = scenes.get(clean_text(row.scene_id))
            hook = hooks.get(clean_text(row.scene_id))
            payloads.append(
                {
                    "scene_id": clean_text(row.scene_id),
                    "scene_goal": clean_text(scene.scene_goal if scene else ""),
                    "time_pressure_text": clean_text(scene.time_pressure if scene else ""),
                    "power_shift": clean_text(scene.power_shift if scene else ""),
                    "info_rearrangement": clean_text(scene.info_rearrangement if scene else ""),
                    "hook_world_state": clean_text(hook.world_state_hook if hook else ""),
                    "hook_trigger": clean_text(hook.trigger_hook if hook else ""),
                    "risk_level": row.risk_level,
                    "irreversibility": row.irreversibility,
                    "time_pressure": row.time_pressure,
                    "impact_scope": row.impact_scope,
                }
            )
        return payloads
