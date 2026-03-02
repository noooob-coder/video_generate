"""
Step 5 (3): map retreat-space contraction across main chain scenes.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from ...models import RetreatContractionEntry, SceneConsequenceHook, SceneIntensityScore, SceneMatrixRow
from .retreat_judge import SceneRetreatJudge
from .utils import clean_text, contains_any, unique_keep_order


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
    _BLOB_ROUTE_RULES = [
        ("信息封锁", ["曝光", "公开", "媒体", "舆论", "全网"]),
        ("关系修复", ["背叛", "决裂", "离婚", "翻脸", "断绝"]),
        ("资金补救", ["冻结", "断供", "资金", "资产", "账户", "合同作废"]),
        ("组织内协调", ["立案", "开庭", "警方", "纪委", "董事会", "审查"]),
        ("低成本止损", ["死亡", "重伤", "住院", "崩溃"]),
    ]
    _LOSS_RULES = [
        ("资金与资源机动性", ["资金", "资产", "账户", "合同", "冻结"]),
        ("信息优势", ["证据", "秘密", "录音", "聊天记录", "黑料"]),
        ("同盟稳定性", ["同盟", "支持", "人脉", "组织", "靠山"]),
        ("身份安全边界", ["名誉", "身份", "曝光", "污点"]),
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
            scene = scene_map.get(clean_text(row.scene_id))
            hook = hook_map.get(clean_text(row.scene_id))

            blob = " ".join(
                [
                    clean_text(scene.scene_goal if scene else ""),
                    clean_text(scene.power_shift if scene else ""),
                    clean_text(scene.info_rearrangement if scene else ""),
                    clean_text(scene.time_pressure if scene else ""),
                    clean_text(hook.world_state_hook if hook else ""),
                    clean_text(hook.trigger_hook if hook else ""),
                ]
            )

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

            # Fallback rules: applied only when model misses a field.
            if not closed:
                if row.time_pressure >= 4:
                    close_route("拖延观察")
                if row.irreversibility >= 4:
                    close_route("庭外解决")
                for route, keywords in self._BLOB_ROUTE_RULES:
                    if contains_any(blob, keywords):
                        close_route(route)
                if row.delta_from_previous > 1 and not closed:
                    close_route("拖延观察")

            if not lost:
                for loss_item, keywords in self._LOSS_RULES:
                    if contains_any(blob, keywords):
                        lost.append(loss_item)

            if row.time_pressure >= 3:
                constraints.append("明确期限压近")
            if row.irreversibility >= 4:
                constraints.append("不可逆机制启动")
            if row.impact_scope >= 4:
                constraints.append("波及范围扩大到组织层")
            if not constraints:
                constraints.append("局部压力维持")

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
