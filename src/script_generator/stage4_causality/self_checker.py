"""
Step 4 validation for causal chain quality.
"""

from __future__ import annotations

from typing import Sequence

from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...models import CausalEdge, SceneCausalCard, SceneConsequenceHook, Step4SelfCheck, SublineReflow


class CausalChainSelfChecker:
    def evaluate(
        self,
        *,
        cards: Sequence[SceneCausalCard],
        hooks: Sequence[SceneConsequenceHook],
        edges: Sequence[CausalEdge],
        main_chain: Sequence[str],
        subline_reflows: Sequence[SublineReflow],
        weak_edges: Sequence[CausalEdge],
    ) -> Step4SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step4SelfCheck,
                note="Production mode: Step4 checker skipped.",
            )

        notes = []

        has_complete_cards = self._has_complete_cards(cards)
        if not has_complete_cards:
            notes.append("场景因果卡存在缺失字段。")

        has_hooks_and_needs = self._has_hooks_and_needs(cards, hooks)
        if not has_hooks_and_needs:
            notes.append("后果钩子或未解决需求未覆盖全部场景。")

        has_hard_main_chain = self._has_hard_main_chain(edges, main_chain)
        if not has_hard_main_chain:
            notes.append("主因果链中强连接（2-3分）比例不足。")

        has_subline_backflow = self._has_subline_backflow(subline_reflows)
        if not has_subline_backflow:
            notes.append("副线回流不足，未形成对主线的有效反噬。")

        has_weak_edge_fixes = self._has_weak_edge_fixes(weak_edges)
        if not has_weak_edge_fixes:
            notes.append("弱连接缺少有效修复动作。")

        passed = (
            has_complete_cards
            and has_hooks_and_needs
            and has_hard_main_chain
            and has_subline_backflow
            and has_weak_edge_fixes
        )
        retry_suggestions = self._build_retry_suggestions(
            has_complete_cards=has_complete_cards,
            has_hooks_and_needs=has_hooks_and_needs,
            has_hard_main_chain=has_hard_main_chain,
            has_subline_backflow=has_subline_backflow,
            has_weak_edge_fixes=has_weak_edge_fixes,
        )
        if passed:
            notes.append("因果链满足最小可运转条件。")

        return Step4SelfCheck(
            has_complete_cards=has_complete_cards,
            has_hooks_and_needs=has_hooks_and_needs,
            has_hard_main_chain=has_hard_main_chain,
            has_subline_backflow=has_subline_backflow,
            has_weak_edge_fixes=has_weak_edge_fixes,
            passed=passed,
            notes=notes,
            retry_suggestions=retry_suggestions,
        )

    @staticmethod
    def _has_complete_cards(cards: Sequence[SceneCausalCard]) -> bool:
        if not cards:
            return False
        for c in cards:
            if not c.scene_id.strip():
                return False
            if not c.goal.strip():
                return False
            if not c.resistance.strip():
                return False
            if not c.choice.strip():
                return False
            if not c.action.strip():
                return False
            if not c.result.strip():
                return False
            if not c.cost.strip():
                return False
            if not c.new_information.strip():
                return False
            if not c.matrix_change.strip():
                return False
        return True

    @staticmethod
    def _has_hooks_and_needs(cards: Sequence[SceneCausalCard], hooks: Sequence[SceneConsequenceHook]) -> bool:
        if len(cards) != len(hooks):
            return False
        hook_map = {h.scene_id: h for h in hooks}
        for c in cards:
            h = hook_map.get(c.scene_id)
            if not h:
                return False
            if not h.world_state_hook.strip():
                return False
            if not h.debt_hook.strip():
                return False
            if not h.trigger_hook.strip():
                return False
            if not h.unresolved_need.strip():
                return False
        return True

    @staticmethod
    def _has_hard_main_chain(edges: Sequence[CausalEdge], main_chain: Sequence[str]) -> bool:
        if len(main_chain) < 3:
            return False
        edge_map = {(e.from_scene, e.to_scene): e for e in edges}
        strong = 0
        total = 0
        for i in range(len(main_chain) - 1):
            total += 1
            edge = edge_map.get((main_chain[i], main_chain[i + 1]))
            if edge and edge.strength_score >= 2:
                strong += 1
        if total == 0:
            return False
        return strong / total >= 0.6

    @staticmethod
    def _has_subline_backflow(subline_reflows: Sequence[SublineReflow]) -> bool:
        return len(subline_reflows) >= 2

    @staticmethod
    def _has_weak_edge_fixes(weak_edges: Sequence[CausalEdge]) -> bool:
        for edge in weak_edges:
            if not edge.repair_action.strip():
                return False
        return True

    @staticmethod
    def _build_retry_suggestions(
        *,
        has_complete_cards: bool,
        has_hooks_and_needs: bool,
        has_hard_main_chain: bool,
        has_subline_backflow: bool,
        has_weak_edge_fixes: bool,
    ) -> list[str]:
        suggestions: list[str] = []
        if not has_complete_cards:
            suggestions.append("补齐每张场景因果卡的10个字段，尤其是阻力、代价与矩阵变化。")
        if not has_hooks_and_needs:
            suggestions.append("为每场补齐结果钩子/债务钩子/触发钩子，并写1条未解决需求。")
        if not has_hard_main_chain:
            suggestions.append("重排主链，优先保留强度2-3的硬因果边。")
        if not has_subline_backflow:
            suggestions.append("增加副线回流：至少2条副线在后续节点反噬主线。")
        if not has_weak_edge_fixes:
            suggestions.append("为每条弱连接补修复动作（期限压力/不可逆代价/第三方机制/更糟二选一）。")
        if not suggestions:
            suggestions.append("无需重试，因果链已通过自检。")
        return suggestions
