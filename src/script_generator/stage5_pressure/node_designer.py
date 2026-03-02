"""
Step 5 (4): select and explain irreversible key nodes.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from ...models import CausalChainNodeTable, IrreversibleNodeEntry, SceneIntensityScore, SceneMatrixRow
from .utils import clean_text, contains_any


class IrreversibleNodeDesigner:
    def build(
        self,
        *,
        intensity_rows: Sequence[SceneIntensityScore],
        scenes: Sequence[SceneMatrixRow],
        step4_node_table: Optional[CausalChainNodeTable] = None,
    ) -> List[IrreversibleNodeEntry]:
        if not intensity_rows:
            return []

        scene_map: Dict[str, SceneMatrixRow] = {clean_text(s.scene_id): s for s in scenes if clean_text(s.scene_id)}
        row_map: Dict[str, SceneIntensityScore] = {clean_text(r.scene_id): r for r in intensity_rows}
        ordered = list(intensity_rows)

        first_major = self._pick_first_major_cost(ordered)
        first_struct = self._pick_first_structural_damage(ordered, scene_map) or first_major
        mid_irreversible = self._pick_mid_irreversible(ordered, step4_node_table, row_map)
        collapse = self._pick_collapse(ordered, step4_node_table, row_map)
        final_choice = self._pick_final(ordered, step4_node_table, row_map)

        plan = [
            ("第一次重大代价", first_major),
            ("第一次结构损伤", first_struct),
            ("中段不可逆", mid_irreversible),
            ("崩塌点", collapse),
            ("终局选择点", final_choice),
        ]

        out: List[IrreversibleNodeEntry] = []
        for node_type, scene_id in plan:
            sid = clean_text(scene_id)
            row = row_map.get(sid)
            scene = scene_map.get(sid)
            out.append(
                IrreversibleNodeEntry(
                    node_type=node_type,
                    scene_id=sid,
                    why_irreversible=self._why(node_type=node_type, row=row, scene=scene),
                    impact_scope_note=self._impact_scope_note(row.impact_scope if row else 1),
                    matrix_change_note=clean_text(scene.power_shift if scene else "") or "矩阵变化待补充",
                )
            )
        return out

    @staticmethod
    def _pick_first_major_cost(rows: Sequence[SceneIntensityScore]) -> str:
        for row in rows:
            if row.risk_level >= 3 or row.combined_score >= 11:
                return row.scene_id
        return rows[min(1, len(rows) - 1)].scene_id

    @staticmethod
    def _pick_first_structural_damage(rows: Sequence[SceneIntensityScore], scene_map: Dict[str, SceneMatrixRow]) -> str:
        for row in rows:
            scene = scene_map.get(clean_text(row.scene_id))
            blob = " ".join(
                [
                    clean_text(scene.power_shift if scene else ""),
                    clean_text(scene.info_rearrangement if scene else ""),
                    clean_text(scene.scene_goal if scene else ""),
                ]
            )
            if row.impact_scope >= 4:
                return row.scene_id
            if contains_any(blob, ["制度", "组织", "公司", "法院", "警方", "董事会", "平台"]):
                return row.scene_id
        return ""

    @staticmethod
    def _pick_mid_irreversible(
        rows: Sequence[SceneIntensityScore],
        step4_node_table: Optional[CausalChainNodeTable],
        row_map: Dict[str, SceneIntensityScore],
    ) -> str:
        mid_start = len(rows) // 3
        for idx in range(mid_start, len(rows)):
            if rows[idx].irreversibility >= 4:
                return rows[idx].scene_id
        candidate = clean_text(step4_node_table.irreversible_mechanism if step4_node_table else "")
        if candidate in row_map:
            return candidate
        return rows[min(len(rows) // 2, len(rows) - 1)].scene_id

    @staticmethod
    def _pick_collapse(
        rows: Sequence[SceneIntensityScore],
        step4_node_table: Optional[CausalChainNodeTable],
        row_map: Dict[str, SceneIntensityScore],
    ) -> str:
        candidate = clean_text(step4_node_table.collapse_point if step4_node_table else "")
        if candidate in row_map:
            return candidate
        tail = list(rows[max(0, len(rows) - max(2, len(rows) // 3)) :])
        tail_sorted = sorted(tail, key=lambda r: (r.combined_score, r.irreversibility, r.scene_id), reverse=True)
        return tail_sorted[0].scene_id if tail_sorted else rows[-1].scene_id

    @staticmethod
    def _pick_final(
        rows: Sequence[SceneIntensityScore],
        step4_node_table: Optional[CausalChainNodeTable],
        row_map: Dict[str, SceneIntensityScore],
    ) -> str:
        candidate = clean_text(step4_node_table.final_choice if step4_node_table else "")
        if candidate in row_map:
            return candidate
        return rows[-1].scene_id

    @staticmethod
    def _why(node_type: str, row: Optional[SceneIntensityScore], scene: Optional[SceneMatrixRow]) -> str:
        if not row:
            return "该节点缺少评分信息，需补齐。"
        if node_type == "第一次重大代价":
            return f"风险达到{row.risk_level}级，代价首次跨入结构层，角色无法无损回到前态。"
        if node_type == "第一次结构损伤":
            return f"波及范围达到{row.impact_scope}级，冲突从个体扩展到关系/组织层。"
        if node_type == "中段不可逆":
            return f"不可逆程度达到{row.irreversibility}级，剧情转入“只能止损不能回退”。"
        if node_type == "崩塌点":
            return f"综合强度达到{row.combined_score}，原有平衡被击穿。"
        if node_type == "终局选择点":
            chooser = clean_text(scene.forced_chooser if scene else "")
            return f"{chooser or '核心角色'}必须在当场做终极取舍，任一选项都会留下长期后果。"
        return "节点说明待补齐。"

    @staticmethod
    def _impact_scope_note(level: int) -> str:
        if level >= 5:
            return "系统级影响"
        if level == 4:
            return "组织级影响"
        if level == 3:
            return "家庭/小组织影响"
        if level == 2:
            return "双人关系影响"
        return "个体影响"
