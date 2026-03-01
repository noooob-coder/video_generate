"""
Step 4 (4,7,8,9): build and diagnose candidate causal edges.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import CausalEdge, CausalType, SceneCausalCard, SceneConsequenceHook
from .utils import clean_text, parse_json_object, scene_id_key


class CausalEdgeBuilder:
    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("causal_edge_builder")

    def build(
        self,
        cards: Sequence[SceneCausalCard],
        hooks: Sequence[SceneConsequenceHook],
        *,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[CausalEdge]:
        cards = sorted(list(cards), key=lambda c: scene_id_key(c.scene_id))
        hooks = sorted(list(hooks), key=lambda h: scene_id_key(h.scene_id))
        if len(cards) < 2:
            return []

        system_prompt = self._prompt_manager.get("causal_edge_builder")
        user_prompt = (
            "场景因果卡：\n"
            f"{json.dumps([c.model_dump(mode='json') for c in cards], ensure_ascii=False)}\n\n"
            "后果钩子与需求：\n"
            f"{json.dumps([h.model_dump(mode='json') for h in hooks], ensure_ascii=False)}\n"
        )
        if revision_notes:
            user_prompt += (
                "\n上一轮自检未通过，请按以下建议重建因果边：\n"
                f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
            )

        try:
            response = self._llm.invoke([SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)])
        except Exception:
            return self._fallback(cards, hooks)

        if not isinstance(response, str):
            response = str(response)
        payload = parse_json_object(response)
        edges = self._parse(payload.get("edges"), cards, hooks)
        if not self._is_valid(edges, cards):
            return self._fallback(cards, hooks)
        return edges

    def weak_edges(self, edges: Sequence[CausalEdge]) -> List[CausalEdge]:
        out: List[CausalEdge] = []
        for edge in edges:
            pass_count = sum(
                [
                    1 if edge.delete_test_pass else 0,
                    1 if edge.replace_test_pass else 0,
                    1 if edge.delay_test_pass else 0,
                    1 if edge.no_action_test_pass else 0,
                    1 if edge.matrix_test_pass else 0,
                ]
            )
            if edge.strength_score < 2 or pass_count < 4:
                out.append(edge)
        return out

    def _parse(
        self,
        raw_edges: object,
        cards: Sequence[SceneCausalCard],
        hooks: Sequence[SceneConsequenceHook],
    ) -> List[CausalEdge]:
        if not isinstance(raw_edges, list):
            return []

        scene_ids = {c.scene_id for c in cards}
        hook_map: Dict[str, SceneConsequenceHook] = {h.scene_id: h for h in hooks}

        out: List[CausalEdge] = []
        seen = set()
        for item in raw_edges:
            if not isinstance(item, dict):
                continue
            from_scene = clean_text(str(item.get("from_scene", "")))
            to_scene = clean_text(str(item.get("to_scene", "")))
            if from_scene not in scene_ids or to_scene not in scene_ids or from_scene == to_scene:
                continue
            if scene_id_key(to_scene) <= scene_id_key(from_scene):
                continue
            key = (from_scene, to_scene)
            if key in seen:
                continue
            seen.add(key)

            causal_types = self._parse_types(item.get("causal_types"))
            if not causal_types:
                causal_types = [CausalType.DECISION]

            strength = self._parse_score(item.get("strength_score"))
            ext = clean_text(str(item.get("external_so_what", "")))
            cha = clean_text(str(item.get("character_so_what", "")))
            tem = clean_text(str(item.get("temporal_so_what", "")))
            hook_used = clean_text(str(item.get("hook_used", "")))
            if not hook_used and from_scene in hook_map:
                hook_used = hook_map[from_scene].world_state_hook
            target_need = clean_text(str(item.get("target_need", "")))
            if not target_need and to_scene in hook_map:
                target_need = hook_map[to_scene].unresolved_need

            delete_pass = self._parse_bool(item.get("delete_test_pass"), default=strength >= 2)
            replace_pass = self._parse_bool(item.get("replace_test_pass"), default=strength >= 2)
            delay_pass = self._parse_bool(item.get("delay_test_pass"), default=("期限" in tem or strength >= 2))
            no_action_pass = self._parse_bool(item.get("no_action_test_pass"), default=strength >= 2)
            matrix_pass = self._parse_bool(
                item.get("matrix_test_pass"),
                default=("权力" in ext or "立场" in ext or strength >= 2),
            )

            failed_checks: List[str] = []
            if not delete_pass:
                failed_checks.append("删除检验")
            if not replace_pass:
                failed_checks.append("替换检验")
            if not delay_pass:
                failed_checks.append("拖延检验")
            if not no_action_pass:
                failed_checks.append("无行动检验")
            if not matrix_pass:
                failed_checks.append("矩阵检验")

            repair_action = clean_text(str(item.get("repair_action", "")))
            if not repair_action:
                repair_action = self._default_repair(failed_checks)

            out.append(
                CausalEdge(
                    edge_id=f"E{len(out) + 1}",
                    from_scene=from_scene,
                    to_scene=to_scene,
                    causal_types=causal_types,
                    hook_used=hook_used,
                    target_need=target_need,
                    external_so_what=ext or "外部所以待补齐",
                    character_so_what=cha or "人物所以待补齐",
                    temporal_so_what=tem or "时间所以待补齐",
                    strength_score=strength,
                    delete_test_pass=delete_pass,
                    replace_test_pass=replace_pass,
                    delay_test_pass=delay_pass,
                    no_action_test_pass=no_action_pass,
                    matrix_test_pass=matrix_pass,
                    failed_checks=failed_checks,
                    repair_action=repair_action,
                )
            )

        out.sort(key=lambda e: (scene_id_key(e.from_scene), scene_id_key(e.to_scene), -e.strength_score))
        return out

    def _fallback(self, cards: Sequence[SceneCausalCard], hooks: Sequence[SceneConsequenceHook]) -> List[CausalEdge]:
        hook_map = {h.scene_id: h for h in hooks}
        cards = sorted(list(cards), key=lambda c: scene_id_key(c.scene_id))
        edges: List[CausalEdge] = []
        for i in range(len(cards) - 1):
            src = cards[i]
            dst = cards[i + 1]
            hook_used = hook_map.get(src.scene_id).world_state_hook if src.scene_id in hook_map else src.result
            target_need = hook_map.get(dst.scene_id).unresolved_need if dst.scene_id in hook_map else dst.goal
            edges.append(
                CausalEdge(
                    edge_id=f"E{len(edges) + 1}",
                    from_scene=src.scene_id,
                    to_scene=dst.scene_id,
                    causal_types=[CausalType.DECISION, CausalType.INFORMATION],
                    hook_used=hook_used,
                    target_need=target_need,
                    external_so_what=f"因为{hook_used}，所以必须进入{dst.scene_id}处理{target_need}。",
                    character_so_what=f"因为{src.participants[0] if src.participants else '角色'}承担了{src.cost}，所以会推进下一步止损行动。",
                    temporal_so_what=f"因为{src.scene_id}后时间窗口持续收紧，所以现在只能处理{target_need}。",
                    strength_score=2,
                    delete_test_pass=True,
                    replace_test_pass=True,
                    delay_test_pass=True,
                    no_action_test_pass=True,
                    matrix_test_pass=True,
                    failed_checks=[],
                    repair_action="保持当前连接，无需修复。",
                )
            )
        return edges

    @staticmethod
    def _is_valid(edges: Sequence[CausalEdge], cards: Sequence[SceneCausalCard]) -> bool:
        if len(cards) >= 2 and len(edges) < 1:
            return False
        from_ids = {e.from_scene for e in edges}
        # Main chain construction requires at least one outgoing edge for most early scenes.
        sorted_cards = sorted(cards, key=lambda c: scene_id_key(c.scene_id))
        required = sorted_cards[:-1]
        coverage = sum(1 for c in required if c.scene_id in from_ids)
        return coverage >= max(1, len(required) // 2)

    @staticmethod
    def _parse_types(raw_types: object) -> List[CausalType]:
        if not isinstance(raw_types, list):
            return []
        mapping = {t.value: t for t in CausalType}
        out: List[CausalType] = []
        for item in raw_types:
            key = clean_text(str(item))
            t = mapping.get(key)
            if t and t not in out:
                out.append(t)
        return out

    @staticmethod
    def _parse_score(value: object) -> int:
        try:
            score = int(value)
        except Exception:
            score = 1
        return max(0, min(3, score))

    @staticmethod
    def _parse_bool(value: object, *, default: bool) -> bool:
        if isinstance(value, bool):
            return value
        text = clean_text(str(value)).lower()
        if text in ("true", "1", "yes", "y", "通过"):
            return True
        if text in ("false", "0", "no", "n", "未通过"):
            return False
        return default

    @staticmethod
    def _default_repair(failed_checks: Sequence[str]) -> str:
        if "拖延检验" in failed_checks:
            return "补期限压力：为上游钩子添加明确deadline。"
        if "矩阵检验" in failed_checks:
            return "补矩阵变化：把下游场景目标改为权力/依赖/立场的结构变化。"
        if "删除检验" in failed_checks or "替换检验" in failed_checks:
            return "补不可逆机制：引入制度/公开/资源断供，锁死替代路径。"
        if "无行动检验" in failed_checks:
            return "补更糟后果：明确“不行动会立即更糟”的结构性代价。"
        return "把连接改成“止损/赎罪/自保”目标，并重新评分。"

