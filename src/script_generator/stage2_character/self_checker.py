"""
Step 2 (12): validate whether the character matrix can run as a drama system.
"""

from __future__ import annotations

from typing import Sequence

from ...core.runtime_flags import build_bypassed_self_check, should_disable_all_checkers
from ...models import CharacterMatrixRole, DependencyArrow, Step2SelfCheck, VariabilityType


class CharacterMatrixSelfChecker:
    def evaluate(
        self,
        roles: Sequence[CharacterMatrixRole],
        dependency_arrows: Sequence[DependencyArrow],
    ) -> Step2SelfCheck:
        if should_disable_all_checkers():
            return build_bypassed_self_check(
                Step2SelfCheck,
                note="Production mode: Step2 checker skipped.",
            )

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
        retry_suggestions = self._build_retry_suggestions(
            has_blocking_relations=has_blocking_relations,
            has_dependencies=has_dependencies,
            has_power_resources=has_power_resources,
            has_change_roles=has_change_roles,
        )
        if passed:
            notes.append("人物矩阵满足可持续运转的最小条件。")

        return Step2SelfCheck(
            has_blocking_relations=has_blocking_relations,
            has_dependencies=has_dependencies,
            has_power_resources=has_power_resources,
            has_change_roles=has_change_roles,
            passed=passed,
            notes=notes,
            retry_suggestions=retry_suggestions,
        )

    @staticmethod
    def _build_retry_suggestions(
        *,
        has_blocking_relations: bool,
        has_dependencies: bool,
        has_power_resources: bool,
        has_change_roles: bool,
    ) -> list[str]:
        suggestions: list[str] = []
        if not has_blocking_relations:
            suggestions.append(
                "为至少一半角色重写对抗对象，确保其目标与对抗对象目标直接冲突（不是抽象价值冲突）。"
            )
        if not has_dependencies:
            suggestions.append(
                "为每个角色补充至少1个依赖对象，并明确依赖类型（经济/情感/身份/道德）与具体原因。"
            )
        if not has_power_resources:
            suggestions.append(
                "检查所有角色的权力资源，确保每人至少1张可执行的牌（权限/证据/资金/组织/舆论等）。"
            )
        if not has_change_roles:
            suggestions.append(
                "至少指定1-2个摇摆型或颠覆型角色，并让其触发器可导致阵营转换或结构破局。"
            )
        if not suggestions:
            suggestions.append("无需重试，人物矩阵已通过自检。")
        return suggestions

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
