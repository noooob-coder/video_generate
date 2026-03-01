"""
Step 2 (12): validate whether the character matrix can run as a drama system.
"""

from __future__ import annotations

from typing import Sequence

from ...models import CharacterMatrixRole, DependencyArrow, Step2SelfCheck, VariabilityType


class CharacterMatrixSelfChecker:
    def evaluate(
        self,
        roles: Sequence[CharacterMatrixRole],
        dependency_arrows: Sequence[DependencyArrow],
    ) -> Step2SelfCheck:
        notes = []

        has_blocking_relations = self._has_blocking_relations(roles)
        if not has_blocking_relations:
            notes.append("未形成明确的目标互相阻碍链。")

        has_dependencies = self._has_dependencies(roles, dependency_arrows)
        if not has_dependencies:
            notes.append("依赖关系不足，角色之间可替代性过强。")

        has_power_resources = self._has_power_resources(roles)
        if not has_power_resources:
            notes.append("至少一个角色没有有效权力资源。")

        has_change_roles = self._has_change_roles(roles)
        if not has_change_roles:
            notes.append("缺少摇摆型/颠覆型角色，系统难以自我推进。")

        passed = has_blocking_relations and has_dependencies and has_power_resources and has_change_roles
        if passed:
            notes.append("人物矩阵满足可持续运转的最小条件。")

        return Step2SelfCheck(
            has_blocking_relations=has_blocking_relations,
            has_dependencies=has_dependencies,
            has_power_resources=has_power_resources,
            has_change_roles=has_change_roles,
            passed=passed,
            notes=notes,
        )

    @staticmethod
    def _has_blocking_relations(roles: Sequence[CharacterMatrixRole]) -> bool:
        if not roles:
            return False
        slots = {r.slot for r in roles}
        antagonists = 0
        for role in roles:
            if role.antagonist and role.antagonist in slots and role.antagonist != role.slot:
                antagonists += 1
        return antagonists >= max(1, len(roles) // 2)

    @staticmethod
    def _has_dependencies(roles: Sequence[CharacterMatrixRole], arrows: Sequence[DependencyArrow]) -> bool:
        if not roles:
            return False
        if not arrows:
            return False
        dep_count = 0
        for role in roles:
            if role.dependency_targets:
                dep_count += 1
        return dep_count >= max(1, len(roles) // 2)

    @staticmethod
    def _has_power_resources(roles: Sequence[CharacterMatrixRole]) -> bool:
        if not roles:
            return False
        for role in roles:
            if len(role.power_resources) < 1:
                return False
        return True

    @staticmethod
    def _has_change_roles(roles: Sequence[CharacterMatrixRole]) -> bool:
        if not roles:
            return False
        change_count = 0
        for role in roles:
            if role.variability in (VariabilityType.SWING, VariabilityType.SUBVERSIVE):
                change_count += 1
        return change_count >= 1

