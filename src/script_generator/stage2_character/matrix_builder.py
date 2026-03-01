"""
Step 2 (4-10): build full character matrix from role slots.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence, Tuple

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    CharacterMatrixRole,
    CharacterSlot,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    VariabilityType,
)


class CharacterMatrixBuilder:
    _VALID_POWER_RESOURCES: Sequence[str] = (
        "钱/资产",
        "职位/制度权限",
        "信息/秘密/证据",
        "人脉/组织",
        "舆论/媒体渠道",
        "暴力/威胁能力",
        "情感绑架能力（亲情、爱情、恩情）",
    )
    _VALID_DEP_TYPES: Sequence[str] = ("经济依赖", "情感依赖", "身份依赖", "道德依赖")
    _VARIABILITY_ORDER: Sequence[VariabilityType] = (
        VariabilityType.FIXED,
        VariabilityType.SUBVERSIVE,
        VariabilityType.SWING,
        VariabilityType.COLLAPSE,
    )

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("character_matrix_builder")

    def build(
        self,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        matrix: ConflictRealitySliceMatrix,
        slots: Sequence[CharacterSlot],
        *,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Tuple[List[CharacterMatrixRole], List[DependencyArrow]]:
        normalized_slots = [s for s in slots if s.slot.strip()]
        if not normalized_slots:
            return [], []

        system_prompt = self._prompt_manager.get("character_matrix_builder")
        user_prompt = (
            f"用户输入：\n{analysis.inspiration_source}\n\n"
            f"核心价值：\n{analysis.core_value}\n\n"
            f"命题卡关键词：{card.theme_keywords}\n\n"
            f"冲突矩阵核心冲突：\n{self._render_conflicts(matrix)}\n\n"
            f"槽位清单（必须逐一完备）：\n"
            f"{json.dumps([s.model_dump() for s in normalized_slots], ensure_ascii=False)}\n"
        )
        if revision_notes:
            user_prompt += (
                "\n上一轮自检未通过，请按以下修改建议修复人物矩阵（逐条落实）：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return self._fallback(normalized_slots)

        if not isinstance(response, str):
            response = str(response)

        roles, arrows = self._parse_and_normalize(response, normalized_slots)
        if not self._is_valid(roles):
            return self._fallback(normalized_slots)
        return roles, arrows

    def _parse_and_normalize(
        self,
        text: str,
        slots: Sequence[CharacterSlot],
    ) -> Tuple[List[CharacterMatrixRole], List[DependencyArrow]]:
        try:
            payload = json.loads(text)
        except Exception:
            return self._fallback(slots)

        slot_map: Dict[str, CharacterSlot] = {s.slot: s for s in slots}
        raw_chars = payload.get("characters") or []
        if not isinstance(raw_chars, list):
            raw_chars = []

        roles: List[CharacterMatrixRole] = []
        arrows: List[DependencyArrow] = []
        used_slots = set()
        for idx, slot in enumerate(slots):
            matched = self._find_char_payload(raw_chars, slot.slot)
            if matched is None:
                role, role_arrows = self._fallback_role(slot, idx, slots)
            else:
                role, role_arrows = self._normalize_role(matched, slot=slot, idx=idx, all_slots=slots)
            roles.append(role)
            used_slots.add(role.slot)
            arrows.extend(role_arrows)

        unique_arrows = self._dedup_arrows(arrows)
        return roles, unique_arrows

    def _normalize_role(
        self,
        payload: Dict[str, object],
        *,
        slot: CharacterSlot,
        idx: int,
        all_slots: Sequence[CharacterSlot],
    ) -> Tuple[CharacterMatrixRole, List[DependencyArrow]]:
        slot_name = slot.slot
        stance = slot.stance
        goal = slot.actionable_goal

        desire = self._clean_text(str(payload.get("desire", ""))) or f"获得对“{slot_name}”位置的主动解释权。"
        fear = self._clean_text(str(payload.get("fear", ""))) or "失去当前关系网络中的位置与体面。"

        power_resources = self._normalize_power_resources(payload.get("power_resources"))
        if not power_resources:
            power_resources = [self._default_resource(slot_name)]

        dep_payload = payload.get("dependencies")
        dep_targets, dep_arrows = self._normalize_dependencies(
            dep_payload,
            source_slot=slot_name,
            all_slots=all_slots,
        )

        antagonist = self._normalize_target(
            str(payload.get("antagonist", "")),
            current_slot=slot_name,
            all_slots=all_slots,
            fallback=self._pick_other_slot(slot_name, all_slots, offset=1),
        )
        ally = self._normalize_target(
            str(payload.get("ally", "")),
            current_slot=slot_name,
            all_slots=all_slots,
            fallback=self._pick_other_slot(slot_name, all_slots, offset=2),
        )

        alliance_trade = self._clean_text(str(payload.get("alliance_trade", ""))) or "以信息与行动窗口交换临时支持。"
        hostage_tie = self._clean_text(str(payload.get("hostage_tie", ""))) or "一段无法切断的利益与信誉绑定关系。"

        variability = self._parse_variability(str(payload.get("variability", "")), idx=idx)
        trigger = self._clean_text(str(payload.get("trigger", ""))) or "当其最核心恐惧被公开触发时。"
        escalation_action = self._clean_text(str(payload.get("escalation_action", ""))) or "发动一次不可逆的公开行动，迫使局势升级。"

        role = CharacterMatrixRole(
            role_code=self._role_code(idx),
            slot=slot_name,
            stance=stance,
            actionable_goal=goal,
            desire=desire,
            fear=fear,
            power_resources=power_resources[:3],
            dependency_targets=dep_targets,
            antagonist=antagonist,
            ally=ally,
            alliance_trade=alliance_trade,
            hostage_tie=hostage_tie,
            variability=variability,
            trigger=trigger,
            escalation_action=escalation_action,
        )
        return role, dep_arrows

    def _fallback(self, slots: Sequence[CharacterSlot]) -> Tuple[List[CharacterMatrixRole], List[DependencyArrow]]:
        roles: List[CharacterMatrixRole] = []
        arrows: List[DependencyArrow] = []
        for idx, slot in enumerate(slots):
            role, role_arrows = self._fallback_role(slot, idx, slots)
            roles.append(role)
            arrows.extend(role_arrows)
        return roles, self._dedup_arrows(arrows)

    def _fallback_role(
        self,
        slot: CharacterSlot,
        idx: int,
        all_slots: Sequence[CharacterSlot],
    ) -> Tuple[CharacterMatrixRole, List[DependencyArrow]]:
        current = slot.slot
        dep_target = self._pick_other_slot(current, all_slots, offset=1)
        ally = self._pick_other_slot(current, all_slots, offset=2)
        antagonist = self._pick_other_slot(current, all_slots, offset=3)
        variability = self._VARIABILITY_ORDER[idx % len(self._VARIABILITY_ORDER)]
        resource = self._default_resource(current)

        dep_arrow = DependencyArrow(
            source_slot=current,
            target_slot=dep_target,
            dependency_type=self._VALID_DEP_TYPES[idx % len(self._VALID_DEP_TYPES)],
            reason="其关键目标需要该对象的资源/授权/关系背书才能完成。",
        )

        role = CharacterMatrixRole(
            role_code=self._role_code(idx),
            slot=current,
            stance=slot.stance,
            actionable_goal=slot.actionable_goal,
            desire="在不失去自我定义的前提下保住自身位置。",
            fear="被公开剥夺资格并失去最后的谈判空间。",
            power_resources=[resource],
            dependency_targets=[dep_target],
            antagonist=antagonist,
            ally=ally,
            alliance_trade="以信息、资源或关键时点交换协作。",
            hostage_tie="既有承诺与利益绑定让其无法轻易退出。",
            variability=variability,
            trigger="当最核心恐惧被公开放大并无法回避时。",
            escalation_action="采取一次高风险动作，强行改变当前力量平衡。",
        )
        return role, [dep_arrow]

    def _normalize_dependencies(
        self,
        dep_payload: object,
        *,
        source_slot: str,
        all_slots: Sequence[CharacterSlot],
    ) -> Tuple[List[str], List[DependencyArrow]]:
        targets: List[str] = []
        arrows: List[DependencyArrow] = []
        if not isinstance(dep_payload, list):
            dep_payload = []

        valid_slot_names = [s.slot for s in all_slots]
        for item in dep_payload:
            if not isinstance(item, dict):
                continue
            target = self._clean_text(str(item.get("target", "")))
            if target not in valid_slot_names or target == source_slot:
                continue
            dep_type = self._clean_text(str(item.get("dependency_type", "")))
            if dep_type not in self._VALID_DEP_TYPES:
                dep_type = "经济依赖"
            reason = self._clean_text(str(item.get("reason", ""))) or "该目标掌握其行动必需的关键资源。"
            if target not in targets:
                targets.append(target)
            arrows.append(
                DependencyArrow(
                    source_slot=source_slot,
                    target_slot=target,
                    dependency_type=dep_type,
                    reason=reason,
                )
            )

        if not targets:
            fallback = self._pick_other_slot(source_slot, all_slots, offset=1)
            targets = [fallback]
            arrows = [
                DependencyArrow(
                    source_slot=source_slot,
                    target_slot=fallback,
                    dependency_type="经济依赖",
                    reason="其关键目标执行依赖该对象的资源供给。",
                )
            ]
        return targets, arrows

    def _normalize_power_resources(self, resources: object) -> List[str]:
        if not isinstance(resources, list):
            return []
        out: List[str] = []
        for item in resources:
            text = self._clean_text(str(item))
            if text in self._VALID_POWER_RESOURCES and text not in out:
                out.append(text)
        return out[:3]

    def _is_valid(self, roles: Sequence[CharacterMatrixRole]) -> bool:
        if not roles:
            return False
        for role in roles:
            if not role.slot.strip():
                return False
            if not role.stance.strip():
                return False
            if not role.actionable_goal.strip():
                return False
            if not role.desire.strip() or not role.fear.strip():
                return False
            if len(role.power_resources) < 1:
                return False
            if not role.antagonist.strip() or not role.ally.strip():
                return False
            if not role.trigger.strip() or not role.escalation_action.strip():
                return False
        return True

    @staticmethod
    def _find_char_payload(raw_chars: Sequence[object], slot_name: str) -> Optional[Dict[str, object]]:
        for item in raw_chars:
            if not isinstance(item, dict):
                continue
            if str(item.get("slot", "")).strip() == slot_name:
                return item
        return None

    @staticmethod
    def _render_conflicts(matrix: ConflictRealitySliceMatrix, *, max_rows: int = 6) -> str:
        lines: List[str] = []
        for i, row in enumerate(matrix.rows[:max_rows], start=1):
            lines.append(f"{i}. {row.value_conflict}")
        return "\n".join(lines)

    @staticmethod
    def _parse_variability(text: str, *, idx: int) -> VariabilityType:
        text = (text or "").strip()
        mapping = {
            "固定型": VariabilityType.FIXED,
            "摇摆型": VariabilityType.SWING,
            "崩溃型": VariabilityType.COLLAPSE,
            "颠覆型": VariabilityType.SUBVERSIVE,
        }
        if text in mapping:
            return mapping[text]
        order = [
            VariabilityType.FIXED,
            VariabilityType.SWING,
            VariabilityType.COLLAPSE,
            VariabilityType.SUBVERSIVE,
        ]
        return order[idx % len(order)]

    @staticmethod
    def _normalize_target(target: str, *, current_slot: str, all_slots: Sequence[CharacterSlot], fallback: str) -> str:
        target = (target or "").strip()
        valid = [s.slot for s in all_slots]
        if target in valid and target != current_slot:
            return target
        return fallback

    @staticmethod
    def _pick_other_slot(current_slot: str, all_slots: Sequence[CharacterSlot], *, offset: int) -> str:
        names = [s.slot for s in all_slots]
        if not names:
            return ""
        if current_slot not in names:
            return names[0]
        idx = names.index(current_slot)
        candidate = names[(idx + offset) % len(names)]
        if candidate == current_slot and len(names) > 1:
            candidate = names[(idx + 1) % len(names)]
        return candidate

    @staticmethod
    def _default_resource(slot_name: str) -> str:
        slot_name = slot_name or ""
        if "维护" in slot_name or "执行" in slot_name:
            return "职位/制度权限"
        if "观察" in slot_name or "记录" in slot_name:
            return "信息/秘密/证据"
        if "交易" in slot_name or "受益" in slot_name:
            return "钱/资产"
        if "挑战" in slot_name:
            return "舆论/媒体渠道"
        return "人脉/组织"

    @staticmethod
    def _role_code(index: int) -> str:
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        if 0 <= index < len(letters):
            return letters[index]
        return f"R{index + 1}"

    @staticmethod
    def _dedup_arrows(arrows: Sequence[DependencyArrow]) -> List[DependencyArrow]:
        seen = set()
        out: List[DependencyArrow] = []
        for arrow in arrows:
            key = (arrow.source_slot, arrow.target_slot, arrow.dependency_type)
            if key in seen:
                continue
            seen.add(key)
            out.append(arrow)
        return out

    @staticmethod
    def _clean_text(text: str) -> str:
        text = (text or "").replace("\ufeff", "").replace("\u200b", "").replace("\u200c", "").replace("\u200d", "")
        text = text.replace("\u2060", "").replace("\r", " ").replace("\n", " ").strip()
        return text
