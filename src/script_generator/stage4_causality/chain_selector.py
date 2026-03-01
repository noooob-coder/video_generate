"""
Step 4 (5-6): select main causal chain and subline backflow.
"""

from __future__ import annotations

from typing import Dict, List, Sequence

from ...models import CausalChainNodeTable, CausalEdge, CausalType, SceneCausalCard, SceneMatrixRow, SublineReflow
from .utils import clean_text, scene_id_key


class CausalChainSelector:
    def select_main_chain(
        self,
        cards: Sequence[SceneCausalCard],
        edges: Sequence[CausalEdge],
        scenes: Sequence[SceneMatrixRow],
    ) -> List[str]:
        cards = sorted(cards, key=lambda c: scene_id_key(c.scene_id))
        if not cards:
            return []

        scene_ids = [c.scene_id for c in cards]
        edges_by_from: Dict[str, List[CausalEdge]] = {}
        for edge in edges:
            edges_by_from.setdefault(edge.from_scene, []).append(edge)
        for k in list(edges_by_from.keys()):
            edges_by_from[k] = sorted(
                edges_by_from[k],
                key=lambda e: (-e.strength_score, scene_id_key(e.to_scene)),
            )

        chain = [scene_ids[0]]
        visited = {scene_ids[0]}
        current = scene_ids[0]
        target_len = min(len(scene_ids), max(5, len(scene_ids) // 2 + 1))

        while len(chain) < target_len:
            next_scene = self._pick_next(current, edges_by_from, visited)
            if not next_scene:
                next_scene = self._next_by_order(current, scene_ids, visited)
            if not next_scene:
                break
            chain.append(next_scene)
            visited.add(next_scene)
            current = next_scene

        if chain[-1] != scene_ids[-1] and scene_id_key(scene_ids[-1]) > scene_id_key(chain[-1]):
            chain.append(scene_ids[-1])
        return chain

    def build_subline_reflows(
        self,
        edges: Sequence[CausalEdge],
        main_chain: Sequence[str],
        *,
        max_items: int = 4,
    ) -> List[SublineReflow]:
        if not main_chain:
            return []

        main_set = set(main_chain)
        out: List[SublineReflow] = []
        seen = set()

        for edge in sorted(edges, key=lambda e: (-e.strength_score, scene_id_key(e.from_scene), scene_id_key(e.to_scene))):
            if len(out) >= max_items:
                break
            if edge.from_scene in main_set and edge.to_scene in main_set:
                continue

            enter = edge.to_scene if edge.to_scene in main_set else self._nearest_later_main(edge.to_scene, main_chain)
            if not enter:
                continue
            backflow = self._nearest_later_main(enter, main_chain)
            if not backflow:
                backflow = main_chain[-1]

            key = (edge.from_scene, enter, backflow)
            if key in seen:
                continue
            seen.add(key)

            out.append(
                SublineReflow(
                    sub_scene=edge.from_scene,
                    enter_main_scene=enter,
                    backflow_main_scene=backflow,
                    backflow_statement=f"副线场景 {edge.from_scene} 的后果在 {backflow} 反噬主线：{edge.hook_used}",
                )
            )
        return out

    def build_node_table(
        self,
        main_chain: Sequence[str],
        edges: Sequence[CausalEdge],
        scenes: Sequence[SceneMatrixRow],
    ) -> CausalChainNodeTable:
        if not main_chain:
            return CausalChainNodeTable(
                ignition_point="",
                first_major_cost="",
                irreversible_mechanism="",
                collapse_point="",
                final_choice="",
            )

        scene_map = {s.scene_id: s for s in scenes}
        edge_map = {(e.from_scene, e.to_scene): e for e in edges}

        ignition = main_chain[0]
        first_major = main_chain[min(1, len(main_chain) - 1)]
        collapse = main_chain[-2] if len(main_chain) >= 2 else main_chain[-1]
        final_choice = main_chain[-1]

        irreversible = ""
        for i in range(len(main_chain) - 1):
            edge = edge_map.get((main_chain[i], main_chain[i + 1]))
            if edge and CausalType.INSTITUTIONAL in edge.causal_types:
                irreversible = main_chain[i + 1]
                break
        if not irreversible:
            for scene_id in main_chain:
                scene = scene_map.get(scene_id)
                if scene and scene.escalation_level >= 4:
                    irreversible = scene_id
                    break
        if not irreversible:
            irreversible = main_chain[min(2, len(main_chain) - 1)]

        return CausalChainNodeTable(
            ignition_point=ignition,
            first_major_cost=first_major,
            irreversible_mechanism=irreversible,
            collapse_point=collapse,
            final_choice=final_choice,
        )

    @staticmethod
    def _pick_next(current: str, edges_by_from: Dict[str, List[CausalEdge]], visited: set[str]) -> str:
        for edge in edges_by_from.get(current, []):
            if edge.to_scene in visited:
                continue
            return edge.to_scene
        return ""

    @staticmethod
    def _next_by_order(current: str, ordered_scene_ids: Sequence[str], visited: set[str]) -> str:
        current_key = scene_id_key(current)
        for scene_id in ordered_scene_ids:
            if scene_id in visited:
                continue
            if scene_id_key(scene_id) > current_key:
                return scene_id
        return ""

    @staticmethod
    def _nearest_later_main(scene_id: str, main_chain: Sequence[str]) -> str:
        key = scene_id_key(scene_id)
        for main_scene in main_chain:
            if scene_id_key(main_scene) >= key:
                return main_scene
        return ""

