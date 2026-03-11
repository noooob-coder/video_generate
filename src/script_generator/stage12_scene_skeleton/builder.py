"""
Model-first builder for Step 12 strict multi-scene skeleton cards.
"""

from __future__ import annotations

import json
import re
import time
from typing import Callable, Dict, List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    CharacterGenerationSpec,
    CharacterMatrixRole,
    ConflictRealitySliceMatrix,
    GlobalExpressionRules,
    InformationReleaseRow,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    RetreatContractionEntry,
    SceneConsequenceHook,
    SceneEmotionTemperatureRow,
    SceneExpressionSheetRow,
    SceneIntensityScore,
    SceneMatrixRow,
    SceneOverviewMatrixRow,
    SceneSkeletonCard,
    Step12SceneSkeletonCard,
)
from ..prompt_trace_projection import (
    compact_character_spec_for_environment,
    compact_global_expression_rules,
    compact_step1_core,
)
from ..parallel_utils import DEFAULT_MAX_WORKERS, parallel_map_ordered, resolve_max_workers
from .utils import clean_text, scene_id_key, unique_keep_order, parse_json_object


REQUIRED_SOURCE_RULES: Dict[str, List[str]] = {
    "participants": ["step3.scenes", "step11.character_specs"],
    "entry_point": ["step4.hooks", "step10.scene_skeleton_cards"],
    "target_and_resistance": ["step1.card", "step2.character_matrix", "step3.scenes"],
    "action_probe": ["step9.scene_expression_sheets", "step10.scene_skeleton_cards"],
    "action_escalation": ["step9.scene_expression_sheets", "step10.scene_skeleton_cards"],
    "action_commit_or_retreat": ["step9.scene_expression_sheets", "step10.scene_skeleton_cards", "step11.character_specs"],
    "key_choice": ["step3.scenes", "step5.intensity_rows", "step10.scene_skeleton_cards"],
    "result": ["step4.hooks", "step10.scene_skeleton_cards"],
    "hook": ["step4.hooks", "step5.retreat_map", "step10.scene_skeleton_cards"],
    "kip_marker": ["step6.information_release_table"],
    "emotion_marker": ["step7.emotion_rows"],
    "theme_marker": ["step8.scene_overview_matrix", "step9.global_expression_rules"],
}

KEY_SOURCE_FIELDS = list(REQUIRED_SOURCE_RULES.keys())


class Step12SceneSkeletonBuilder:
    """Build Step12 strict scene skeleton cards anchored to Step1-Step11 artifacts."""

    _MAX_INVOKE_RETRIES = 3

    def __init__(
        self,
        llm: Optional[ILLMProvider] = None,
        *,
        llm_factory: Optional[Callable[[], ILLMProvider]] = None,
        worker_max_concurrency: int = DEFAULT_MAX_WORKERS,
    ):
        self._prompt_manager = PromptManager()
        self._llm_factory = llm_factory
        self._worker_max_concurrency = max(1, int(worker_max_concurrency))
        self._llm = llm or (llm_factory() if llm_factory is not None else self._create_default_llm())

    def build(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        scenes: Sequence[SceneMatrixRow],
        hooks: Sequence[SceneConsequenceHook],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        character_specs: Sequence[CharacterGenerationSpec],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[Step12SceneSkeletonCard]:
        if not scenes:
            return []

        fallback_cards = self._build_fallback_cards(
            character_matrix=character_matrix,
            scenes=scenes,
            hooks=hooks,
            intensity_rows=intensity_rows,
            retreat_map=retreat_map,
            information_release_table=information_release_table,
            emotion_rows=emotion_rows,
            scene_overview_matrix=scene_overview_matrix,
            scene_expression_sheets=scene_expression_sheets,
            scene_skeleton_cards=scene_skeleton_cards,
            character_specs=character_specs,
        )
        shared_payload = self._build_worker_shared_payload(
            user_input=user_input,
            analysis=analysis,
            card=card,
            conflict_matrix=conflict_matrix,
            character_matrix=character_matrix,
            hooks=hooks,
            main_chain=main_chain,
            intensity_rows=intensity_rows,
            retreat_map=retreat_map,
            information_release_table=information_release_table,
            emotion_rows=emotion_rows,
            scene_overview_matrix=scene_overview_matrix,
            global_expression_rules=global_expression_rules,
            scene_expression_sheets=scene_expression_sheets,
            scene_skeleton_cards=scene_skeleton_cards,
            character_specs=character_specs,
        )
        worker_system_prompt = self._prompt_manager.get("step12_scene_skeleton_scene_worker")
        tasks = [
            {
                "scene": scene,
                "system_prompt": worker_system_prompt,
                "worker_prompt": self._build_worker_prompt(
                    shared_payload=shared_payload,
                    scene=scene,
                    character_specs=character_specs,
                    hooks=hooks,
                    intensity_rows=intensity_rows,
                    retreat_map=retreat_map,
                    information_release_table=information_release_table,
                    emotion_rows=emotion_rows,
                    scene_overview_matrix=scene_overview_matrix,
                    scene_expression_sheets=scene_expression_sheets,
                    scene_skeleton_cards=scene_skeleton_cards,
                    revision_notes=revision_notes,
                ),
            }
            for scene in scenes
        ]
        max_workers = resolve_max_workers(
            task_count=len(tasks),
            requested_max_workers=self._worker_max_concurrency,
            allow_parallel=self._supports_parallel_workers(),
        )
        parsed_cards = {
            card.scene_id: card
            for card in parallel_map_ordered(tasks, self._run_worker_task, max_workers=max_workers)
            if card is not None
        }
        return self._merge_with_fallback(
            parsed_cards=parsed_cards,
            fallback_cards=fallback_cards,
            scenes=scenes,
        )

    def _create_default_llm(self) -> ILLMProvider:
        return LangChainLLMProvider("step12_scene_skeleton_builder")

    def _create_worker_llm(self) -> ILLMProvider:
        if self._llm_factory is not None:
            return self._llm_factory()
        if isinstance(self._llm, LangChainLLMProvider):
            return LangChainLLMProvider("step12_scene_skeleton_builder")
        return self._llm

    def _supports_parallel_workers(self) -> bool:
        return self._llm_factory is not None or isinstance(self._llm, LangChainLLMProvider)

    def _invoke_with_llm(
        self,
        *,
        llm: ILLMProvider,
        system_prompt: str,
        user_prompt: str,
    ) -> Optional[str]:
        for attempt in range(self._MAX_INVOKE_RETRIES):
            try:
                response = llm.invoke([
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_prompt),
                ])
            except Exception:
                response = None

            if isinstance(response, str) and clean_text(response):
                return response
            if response is not None:
                text = clean_text(str(response))
                if text:
                    return text

            if attempt + 1 < self._MAX_INVOKE_RETRIES:
                time.sleep(2 + attempt)
        return None

    def _invoke(self, *, system_prompt: str, user_prompt: str) -> Optional[str]:
        return self._invoke_with_llm(
            llm=self._llm,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )

    def _run_worker_task(self, task: dict) -> Optional[Step12SceneSkeletonCard]:
        scene = task["scene"]
        response_text = self._invoke_with_llm(
            llm=self._create_worker_llm(),
            system_prompt=task["system_prompt"],
            user_prompt=task["worker_prompt"],
        )
        payload = parse_json_object(response_text or "")
        if response_text and not payload:
            strict_prompt = "上一轮输出不是合法 JSON。请仅输出单个 scene_skeleton_card JSON 对象。\n" + task["worker_prompt"]
            response_text = self._invoke_with_llm(
                llm=self._create_worker_llm(),
                system_prompt=task["system_prompt"],
                user_prompt=strict_prompt,
            )
            payload = parse_json_object(response_text or "")
        candidate = payload.get("scene_skeleton_card") or payload.get("card") or payload
        parsed = self._parse_cards([candidate], scenes=[scene])
        return parsed.get(clean_text(scene.scene_id))

    def _build_worker_shared_payload(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        hooks: Sequence[SceneConsequenceHook],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        character_specs: Sequence[CharacterGenerationSpec],
    ) -> dict:
        return {
            "user_input": user_input,
            "step1": compact_step1_core(
                analysis=analysis,
                card=card,
                conflict_matrix=conflict_matrix,
            ),
            "step2_character_matrix": [
                {
                    "role_code": x.role_code,
                    "slot": x.slot,
                    "goal": x.actionable_goal,
                    "desire": x.desire,
                    "fear": x.fear,
                    "antagonist": x.antagonist,
                    "ally": x.ally,
                }
                for x in character_matrix
            ],
            "step4_main_chain": list(main_chain),
            "step4_hooks_overview": [x.model_dump(mode="json") for x in hooks],
            "step5_retreat_overview": [x.model_dump(mode="json") for x in retreat_map],
            "step5_intensity_overview": [
                {"scene_id": x.scene_id, "combined_score": x.combined_score}
                for x in intensity_rows
            ],
            "step6_information_release_overview": [
                {
                    "kip_id": x.kip_id,
                    "audience_question": x.audience_question,
                    "release_carrier": x.release_carrier,
                }
                for x in information_release_table[:6]
            ],
            "step7_emotion_overview": [
                {
                    "scene_id": x.scene_id,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                }
                for x in emotion_rows[:6]
            ],
            "step8_scene_overview": [
                {
                    "scene_id": x.scene_id,
                    "theme_function": x.theme_function,
                    "is_climax_node": x.is_climax_node,
                }
                for x in scene_overview_matrix
            ],
            "step9_global_expression_rules": compact_global_expression_rules(global_expression_rules),
            "step9_scene_expression_overview": [
                {
                    "scene_id": x.scene_id,
                    "audience_experience_goal": x.audience_experience_goal,
                    "scene_end_hook": x.scene_end_hook,
                }
                for x in scene_expression_sheets
            ],
            "step10_scene_skeleton_overview": [
                {
                    "scene_id": x.scene_id,
                    "scene_title": x.scene_title,
                    "key_choice": x.key_choice,
                    "ending_hook": x.ending_hook,
                }
                for x in scene_skeleton_cards
            ],
            "step11_character_spec_overview": [
                compact_character_spec_for_environment(x)
                for x in character_specs
            ],
            "step12_hard_source_rules": REQUIRED_SOURCE_RULES,
        }

    def _build_worker_prompt(
        self,
        *,
        shared_payload: dict,
        scene: SceneMatrixRow,
        character_specs: Sequence[CharacterGenerationSpec],
        hooks: Sequence[SceneConsequenceHook],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        scene_id = clean_text(scene.scene_id)
        participants = {clean_text(x) for x in scene.participants}
        payload = {
            "shared_context": shared_payload,
            "scene": {
                "scene_id": scene.scene_id,
                "participants": list(scene.participants),
                "scene_goal": scene.scene_goal,
                "deep_choice": scene.deep_choice,
                "cost_a": scene.cost_a,
                "cost_b": scene.cost_b,
                "surface_action": scene.surface_action,
                "power_shift": scene.power_shift,
                "escalation_level": scene.escalation_level,
            },
            "step4_hooks": [x.model_dump(mode="json") for x in hooks if clean_text(x.scene_id) == scene_id],
            "step5_intensity": [
                x.model_dump(mode="json") for x in intensity_rows if clean_text(x.scene_id) == scene_id
            ],
            "step5_retreat": [
                x.model_dump(mode="json") for x in retreat_map if clean_text(x.scene_id) == scene_id
            ],
            "step6_information": [
                {
                    "kip_id": x.kip_id,
                    "audience_question": x.audience_question,
                    "release_carrier": x.release_carrier,
                    "post_release_change": x.post_release_change,
                }
                for x in information_release_table[:2]
            ],
            "step7_emotion": [
                {
                    "scene_id": x.scene_id,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                    "emotion_target": x.emotion_target,
                }
                for x in emotion_rows
                if clean_text(x.scene_id) == scene_id
            ],
            "step8_overview": [
                x.model_dump(mode="json") for x in scene_overview_matrix if clean_text(x.scene_id) == scene_id
            ],
            "step9_expression": [
                {
                    "scene_id": x.scene_id,
                    "audience_experience_goal": x.audience_experience_goal,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_point_of_no_return": x.action_point_of_no_return,
                    "scene_end_hook": x.scene_end_hook,
                }
                for x in scene_expression_sheets
                if clean_text(x.scene_id) == scene_id
            ],
            "step10_scene_skeleton": [
                {
                    "scene_id": x.scene_id,
                    "scene_title": x.scene_title,
                    "entry_state": x.entry_state,
                    "a_goal_irreplaceability": x.a_goal_irreplaceability,
                    "b_goal": x.b_goal,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_no_return_or_retreat": x.action_no_return_or_retreat,
                    "key_choice": x.key_choice,
                    "option_a": x.option_a,
                    "option_b": x.option_b,
                    "cost_a": x.cost_a,
                    "cost_b": x.cost_b,
                    "result": x.result,
                    "cost": x.cost,
                    "ending_hook": x.ending_hook,
                    "kip_reference": x.kip_reference,
                    "marker_emotion": x.marker_emotion,
                    "marker_theme": x.marker_theme,
                }
                for x in scene_skeleton_cards
                if clean_text(x.scene_id) == scene_id
            ],
            "step11_character_specs": [
                compact_character_spec_for_environment(x)
                for x in character_specs
                if clean_text(x.character_id) in participants or clean_text(x.entity_name) in participants
            ][:3],
        }
        text = "请基于以下聚焦数据，仅为当前 scene 输出一个 Step12 scene_skeleton_card JSON 对象：\n"
        text += f"{json.dumps(payload, ensure_ascii=False)}\n"
        if revision_notes:
            text += "\n上一轮修改建议（本轮必须优先修复）：\n"
            text += f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
        return text

    def _build_user_prompt(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        scenes: Sequence[SceneMatrixRow],
        hooks: Sequence[SceneConsequenceHook],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        character_specs: Sequence[CharacterGenerationSpec],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        payload = {
            "user_input": user_input,
            "step1": compact_step1_core(
                analysis=analysis,
                card=card,
                conflict_matrix=conflict_matrix,
            ),
            "step2_character_matrix": [
                {
                    "role_code": x.role_code,
                    "slot": x.slot,
                    "goal": x.actionable_goal,
                    "desire": x.desire,
                    "fear": x.fear,
                    "antagonist": x.antagonist,
                    "ally": x.ally,
                    "trigger": x.trigger,
                    "escalation_action": x.escalation_action,
                }
                for x in character_matrix
            ],
            "step3_scenes": [
                {
                    "scene_id": x.scene_id,
                    "participants": list(x.participants),
                    "scene_goal": x.scene_goal,
                    "deep_choice": x.deep_choice,
                    "cost_a": x.cost_a,
                    "cost_b": x.cost_b,
                    "surface_action": x.surface_action,
                    "power_shift": x.power_shift,
                    "escalation_level": x.escalation_level,
                }
                for x in scenes
            ],
            "step4_hooks": [x.model_dump(mode="json") for x in hooks],
            "step4_main_chain": list(main_chain),
            "step5_intensity_rows": [
                {
                    "scene_id": x.scene_id,
                    "combined_score": x.combined_score,
                    "delta_from_previous": x.delta_from_previous,
                }
                for x in intensity_rows
            ],
            "step5_retreat_map": [x.model_dump(mode="json") for x in retreat_map],
            "step6_information_release_table": [
                {
                    "kip_id": x.kip_id,
                    "audience_question": x.audience_question,
                    "release_carrier": x.release_carrier,
                    "post_release_change": x.post_release_change,
                }
                for x in information_release_table
            ],
            "step7_emotion_rows": [
                {
                    "scene_id": x.scene_id,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                    "emotion_target": x.emotion_target,
                    "has_reversal": x.has_reversal,
                    "is_buffer": x.is_buffer,
                }
                for x in emotion_rows
            ],
            "step8_scene_overview_matrix": [
                {
                    "scene_id": x.scene_id,
                    "intensity_level": x.intensity_level,
                    "retreat_change": x.retreat_change,
                    "information_function_kip": x.information_function_kip,
                    "theme_function": x.theme_function,
                    "is_climax_node": x.is_climax_node,
                }
                for x in scene_overview_matrix
            ],
            "step9_global_expression_rules": compact_global_expression_rules(global_expression_rules),
            "step9_scene_expression_sheets": [
                {
                    "scene_id": x.scene_id,
                    "audience_experience_goal": x.audience_experience_goal,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_point_of_no_return": x.action_point_of_no_return,
                    "scene_end_hook": x.scene_end_hook,
                }
                for x in scene_expression_sheets
            ],
            "step10_scene_skeleton_cards": [
                {
                    "scene_id": x.scene_id,
                    "scene_title": x.scene_title,
                    "entry_state": x.entry_state,
                    "a_goal_irreplaceability": x.a_goal_irreplaceability,
                    "b_goal": x.b_goal,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_no_return_or_retreat": x.action_no_return_or_retreat,
                    "key_choice": x.key_choice,
                    "option_a": x.option_a,
                    "option_b": x.option_b,
                    "cost_a": x.cost_a,
                    "cost_b": x.cost_b,
                    "result": x.result,
                    "cost": x.cost,
                    "ending_hook": x.ending_hook,
                    "kip_reference": x.kip_reference,
                    "marker_emotion": x.marker_emotion,
                    "marker_theme": x.marker_theme,
                }
                for x in scene_skeleton_cards
            ],
            "step11_character_specs": [
                compact_character_spec_for_environment(x)
                for x in character_specs
            ],
            "step12_hard_source_rules": REQUIRED_SOURCE_RULES,
        }
        text = "请基于以下 Step1-Step11 数据生成 Step12 多场景骨架卡（严格 JSON）：\n"
        text += f"{json.dumps(payload, ensure_ascii=False)}\n"
        if revision_notes:
            text += "\n上一轮修改建议（本轮必须优先修复）：\n"
            text += f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
        return text

    def _parse_cards(
        self,
        raw: object,
        *,
        scenes: Sequence[SceneMatrixRow],
    ) -> Dict[str, Step12SceneSkeletonCard]:
        if not isinstance(raw, list):
            return {}
        allowed_ids = {clean_text(x.scene_id) for x in scenes if clean_text(x.scene_id)}
        out: Dict[str, Step12SceneSkeletonCard] = {}

        for item in raw:
            if not isinstance(item, dict):
                continue
            scene_id = clean_text(str(item.get("scene_id") or item.get("id") or ""))
            if not scene_id or scene_id not in allowed_ids:
                continue
            participants = self._to_list(item.get("participants"))
            source_refs = self._normalize_source_refs(item.get("source_refs"), scene_id=scene_id)
            card = Step12SceneSkeletonCard(
                scene_id=scene_id,
                scene_title=self._clean_generated_text(item.get("scene_title") or item.get("title") or ""),
                participants=participants,
                entry_point=self._clean_generated_text(item.get("entry_point") or ""),
                target_and_resistance=self._clean_generated_text(item.get("target_and_resistance") or ""),
                action_probe=self._clean_generated_text(item.get("action_probe") or ""),
                action_escalation=self._clean_generated_text(item.get("action_escalation") or ""),
                action_commit_or_retreat=self._clean_generated_text(item.get("action_commit_or_retreat") or ""),
                key_choice=self._clean_generated_text(item.get("key_choice") or ""),
                option_a=self._clean_generated_text(item.get("option_a") or ""),
                option_b=self._clean_generated_text(item.get("option_b") or ""),
                cost_a=self._clean_generated_text(item.get("cost_a") or ""),
                cost_b=self._clean_generated_text(item.get("cost_b") or ""),
                result=self._clean_generated_text(item.get("result") or ""),
                cost=self._clean_generated_text(item.get("cost") or ""),
                hook=self._clean_generated_text(item.get("hook") or item.get("ending_hook") or ""),
                kip_marker=self._clean_generated_text(item.get("kip_marker") or ""),
                emotion_marker=self._clean_generated_text(item.get("emotion_marker") or ""),
                theme_marker=self._clean_generated_text(item.get("theme_marker") or ""),
                source_refs=source_refs,
            )
            out[scene_id] = card
        return out

    def _build_fallback_cards(
        self,
        *,
        character_matrix: Sequence[CharacterMatrixRole],
        scenes: Sequence[SceneMatrixRow],
        hooks: Sequence[SceneConsequenceHook],
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        character_specs: Sequence[CharacterGenerationSpec],
    ) -> Dict[str, Step12SceneSkeletonCard]:
        role_goal_map = {clean_text(x.role_code): clean_text(x.actionable_goal) for x in character_matrix}
        hook_map = {clean_text(x.scene_id): x for x in hooks if clean_text(x.scene_id)}
        intensity_map = {clean_text(x.scene_id): x for x in intensity_rows if clean_text(x.scene_id)}
        retreat_map_by_scene = {clean_text(x.scene_id): x for x in retreat_map if clean_text(x.scene_id)}
        emotion_map = {clean_text(x.scene_id): x for x in emotion_rows if clean_text(x.scene_id)}
        overview_map = {clean_text(x.scene_id): x for x in scene_overview_matrix if clean_text(x.scene_id)}
        sheet_map = {clean_text(x.scene_id): x for x in scene_expression_sheets if clean_text(x.scene_id)}
        step10_map = {clean_text(x.scene_id): x for x in scene_skeleton_cards if clean_text(x.scene_id)}

        cards: Dict[str, Step12SceneSkeletonCard] = {}
        for scene in sorted(scenes, key=lambda x: scene_id_key(x.scene_id)):
            sid = clean_text(scene.scene_id)
            if not sid:
                continue
            hook = hook_map.get(sid)
            intensity = intensity_map.get(sid)
            retreat = retreat_map_by_scene.get(sid)
            emotion = emotion_map.get(sid)
            overview = overview_map.get(sid)
            sheet = sheet_map.get(sid)
            step10 = step10_map.get(sid)
            kip_row = self._pick_kip_row(
                sid=sid,
                scene_overview=overview,
                step10_card=step10,
                information_release_table=information_release_table,
            )
            participants = unique_keep_order(list(scene.participants))
            role_hint = role_goal_map.get(participants[0], "") if participants else ""
            scene_title = self._first_non_empty(step10.scene_title if step10 else "", f"{sid} 做出选择")
            entry_point = self._first_non_empty(
                step10.entry_state if step10 else "",
                hook.world_state_hook if hook else "",
                f"承接上一场后果进入{sid}",
            )
            target_and_resistance = self._first_non_empty(
                self._join_non_empty(
                    [
                        step10.a_goal_irreplaceability if step10 else "",
                        f"阻力：{step10.b_goal}" if step10 and clean_text(step10.b_goal) else "",
                    ],
                    sep="；",
                ),
                self._join_non_empty(
                    [
                        scene.scene_goal,
                        f"阻力：{scene.conflict_axis}",
                    ],
                    sep="；",
                ),
                role_hint,
            )
            action_probe = self._first_non_empty(
                step10.action_probe if step10 else "",
                sheet.action_probe if sheet else "",
                scene.surface_action,
            )
            action_escalation = self._first_non_empty(
                step10.action_escalation if step10 else "",
                sheet.action_escalation if sheet else "",
                scene.deep_choice,
            )
            action_commit_or_retreat = self._first_non_empty(
                step10.action_no_return_or_retreat if step10 else "",
                sheet.action_point_of_no_return if sheet else "",
                hook.trigger_hook if hook else "",
                "做出不可回头动作或带代价撤退",
            )
            key_choice = self._first_non_empty(
                step10.key_choice if step10 else "",
                scene.deep_choice,
                "A或B的两难选择",
            )
            option_a = self._first_non_empty(step10.option_a if step10 else "", "方案A：推进目标")
            option_b = self._first_non_empty(step10.option_b if step10 else "", "方案B：止损撤退")
            cost_a = self._first_non_empty(step10.cost_a if step10 else "", scene.cost_a)
            cost_b = self._first_non_empty(step10.cost_b if step10 else "", scene.cost_b)
            result = self._first_non_empty(
                step10.result if step10 else "",
                scene.power_shift,
                hook.world_state_hook if hook else "",
            )
            cost = self._first_non_empty(
                step10.cost if step10 else "",
                hook.debt_hook if hook else "",
                "新增债务或失去退路",
            )
            hook_text = self._first_non_empty(
                step10.ending_hook if step10 else "",
                hook.unresolved_need if hook else "",
                "下一场必须处理新的后果",
            )
            kip_marker = self._first_non_empty(
                self._join_non_empty(
                    [
                        kip_row.kip_id if kip_row else "",
                        kip_row.audience_question if kip_row else "",
                    ],
                    sep=": ",
                ),
                step10.kip_reference if step10 else "",
                "KIP待补齐(MISSING_SOURCE: step6.information_release_table)",
            )
            emotion_marker = self._first_non_empty(
                self._join_non_empty(
                    [
                        f"T{emotion.emotion_temperature}" if emotion else "",
                        emotion.emotion_direction.value if emotion else "",
                        emotion.emotion_target if emotion else "",
                    ],
                    sep=" / ",
                ),
                step10.marker_emotion if step10 else "",
                "情绪标记待补齐(MISSING_SOURCE: step7.emotion_rows)",
            )
            theme_marker = self._first_non_empty(
                overview.theme_function if overview else "",
                step10.marker_theme if step10 else "",
                "主题功能待补齐(MISSING_SOURCE: step8.scene_overview_matrix)",
            )
            refs = self._default_source_refs(
                scene_id=sid,
                role_codes=participants,
                kip_id=kip_row.kip_id if kip_row else "",
                character_specs=character_specs,
            )

            if intensity is not None and retreat is not None:
                refs["key_choice"] = unique_keep_order(
                    refs["key_choice"] + [f"step5.intensity_rows.{sid}", f"step5.retreat_map.{sid}"]
                )

            cards[sid] = Step12SceneSkeletonCard(
                scene_id=sid,
                scene_title=scene_title,
                participants=participants,
                entry_point=entry_point,
                target_and_resistance=target_and_resistance,
                action_probe=action_probe,
                action_escalation=action_escalation,
                action_commit_or_retreat=action_commit_or_retreat,
                key_choice=key_choice,
                option_a=option_a,
                option_b=option_b,
                cost_a=cost_a,
                cost_b=cost_b,
                result=result,
                cost=cost,
                hook=hook_text,
                kip_marker=kip_marker,
                emotion_marker=emotion_marker,
                theme_marker=theme_marker,
                source_refs=refs,
            )
        return cards

    def _merge_with_fallback(
        self,
        *,
        parsed_cards: Dict[str, Step12SceneSkeletonCard],
        fallback_cards: Dict[str, Step12SceneSkeletonCard],
        scenes: Sequence[SceneMatrixRow],
    ) -> List[Step12SceneSkeletonCard]:
        out: List[Step12SceneSkeletonCard] = []
        for scene in sorted(scenes, key=lambda x: scene_id_key(x.scene_id)):
            sid = clean_text(scene.scene_id)
            if not sid or sid not in fallback_cards:
                continue
            fallback = fallback_cards[sid]
            parsed = parsed_cards.get(sid)
            if parsed is None:
                out.append(fallback)
                continue

            merged_refs = self._merge_source_refs(
                parsed_refs=parsed.source_refs,
                fallback_refs=fallback.source_refs,
            )
            out.append(
                Step12SceneSkeletonCard(
                    scene_id=sid,
                    scene_title=self._first_non_empty(parsed.scene_title, fallback.scene_title),
                    participants=parsed.participants or fallback.participants,
                    entry_point=self._first_non_empty(parsed.entry_point, fallback.entry_point),
                    target_and_resistance=self._first_non_empty(
                        parsed.target_and_resistance,
                        fallback.target_and_resistance,
                    ),
                    action_probe=self._first_non_empty(parsed.action_probe, fallback.action_probe),
                    action_escalation=self._first_non_empty(parsed.action_escalation, fallback.action_escalation),
                    action_commit_or_retreat=self._first_non_empty(
                        parsed.action_commit_or_retreat,
                        fallback.action_commit_or_retreat,
                    ),
                    key_choice=self._first_non_empty(parsed.key_choice, fallback.key_choice),
                    option_a=self._first_non_empty(parsed.option_a, fallback.option_a),
                    option_b=self._first_non_empty(parsed.option_b, fallback.option_b),
                    cost_a=self._first_non_empty(parsed.cost_a, fallback.cost_a),
                    cost_b=self._first_non_empty(parsed.cost_b, fallback.cost_b),
                    result=self._first_non_empty(parsed.result, fallback.result),
                    cost=self._first_non_empty(parsed.cost, fallback.cost),
                    hook=self._first_non_empty(parsed.hook, fallback.hook),
                    kip_marker=self._first_non_empty(parsed.kip_marker, fallback.kip_marker),
                    emotion_marker=self._first_non_empty(parsed.emotion_marker, fallback.emotion_marker),
                    theme_marker=self._first_non_empty(parsed.theme_marker, fallback.theme_marker),
                    source_refs=merged_refs,
                )
            )
        return out

    def _normalize_source_refs(self, raw: object, *, scene_id: str) -> Dict[str, List[str]]:
        out: Dict[str, List[str]] = {}
        if not isinstance(raw, dict):
            raw = {}
        for key in KEY_SOURCE_FIELDS:
            values = raw.get(key) if isinstance(raw, dict) else None
            refs = self._to_list(values)
            if not refs:
                refs = [f"MISSING_SOURCE: {REQUIRED_SOURCE_RULES[key][0]}.{scene_id}"]
            out[key] = refs
        return out

    def _merge_source_refs(
        self,
        *,
        parsed_refs: Dict[str, List[str]],
        fallback_refs: Dict[str, List[str]],
    ) -> Dict[str, List[str]]:
        out: Dict[str, List[str]] = {}
        for key in KEY_SOURCE_FIELDS:
            merged = unique_keep_order(list(parsed_refs.get(key) or []) + list(fallback_refs.get(key) or []))
            if not merged:
                merged = [f"MISSING_SOURCE: {REQUIRED_SOURCE_RULES[key][0]}"]
            out[key] = merged
        return out

    def _default_source_refs(
        self,
        *,
        scene_id: str,
        role_codes: Sequence[str],
        kip_id: str,
        character_specs: Sequence[CharacterGenerationSpec],
    ) -> Dict[str, List[str]]:
        role_refs = [f"step2.character_matrix.{x}" for x in role_codes if clean_text(x)]
        spec_refs = []
        for spec in character_specs[:2]:
            spec_refs.append(f"step11.character_specs.{spec.character_id}")
        kip_ref = f"step6.information_release_table.{kip_id}" if clean_text(kip_id) else "step6.information_release_table"
        refs: Dict[str, List[str]] = {
            "participants": unique_keep_order([f"step3.scenes.{scene_id}.participants"] + spec_refs),
            "entry_point": unique_keep_order(
                [
                    f"step4.hooks.{scene_id}.world_state_hook",
                    f"step10.scene_skeleton_cards.{scene_id}.entry_state",
                ]
            ),
            "target_and_resistance": unique_keep_order(
                [f"step1.card.dramatic_question"] + role_refs + [f"step3.scenes.{scene_id}.scene_goal"]
            ),
            "action_probe": unique_keep_order(
                [
                    f"step9.scene_expression_sheets.{scene_id}.action_probe",
                    f"step10.scene_skeleton_cards.{scene_id}.action_probe",
                ]
            ),
            "action_escalation": unique_keep_order(
                [
                    f"step9.scene_expression_sheets.{scene_id}.action_escalation",
                    f"step10.scene_skeleton_cards.{scene_id}.action_escalation",
                ]
            ),
            "action_commit_or_retreat": unique_keep_order(
                [
                    f"step9.scene_expression_sheets.{scene_id}.action_point_of_no_return",
                    f"step10.scene_skeleton_cards.{scene_id}.action_no_return_or_retreat",
                    "step11.character_specs",
                ]
            ),
            "key_choice": unique_keep_order(
                [
                    f"step3.scenes.{scene_id}.deep_choice",
                    f"step5.intensity_rows.{scene_id}",
                    f"step10.scene_skeleton_cards.{scene_id}.key_choice",
                ]
            ),
            "result": unique_keep_order(
                [
                    f"step4.hooks.{scene_id}.world_state_hook",
                    f"step10.scene_skeleton_cards.{scene_id}.result",
                ]
            ),
            "hook": unique_keep_order(
                [
                    f"step4.hooks.{scene_id}.unresolved_need",
                    f"step5.retreat_map.{scene_id}",
                    f"step10.scene_skeleton_cards.{scene_id}.ending_hook",
                ]
            ),
            "kip_marker": [kip_ref],
            "emotion_marker": [f"step7.emotion_rows.{scene_id}"],
            "theme_marker": unique_keep_order(
                [
                    f"step8.scene_overview_matrix.{scene_id}.theme_function",
                    "step9.global_expression_rules.theme_presentation_strategy",
                ]
            ),
        }
        return refs

    @staticmethod
    def _to_list(raw: object) -> List[str]:
        if isinstance(raw, list):
            return unique_keep_order([str(x) for x in raw if clean_text(str(x))])
        if isinstance(raw, str):
            text = clean_text(raw)
            if not text:
                return []
            parts = re.split(r"[、,，;/\|]+", text)
            return unique_keep_order([x for x in parts if clean_text(x)])
        return []

    @staticmethod
    def _first_non_empty(*values: str) -> str:
        for value in values:
            text = clean_text(str(value))
            if text:
                return text
        return ""

    @staticmethod
    def _join_non_empty(values: Sequence[str], *, sep: str) -> str:
        cleaned = [clean_text(x) for x in values if clean_text(x)]
        return sep.join(cleaned)

    @staticmethod
    def _clean_generated_text(value: object) -> str:
        text = clean_text(str(value))
        if "MISSING_SOURCE" in text.upper():
            return ""
        return text

    def _pick_kip_row(
        self,
        *,
        sid: str,
        scene_overview: Optional[SceneOverviewMatrixRow],
        step10_card: Optional[SceneSkeletonCard],
        information_release_table: Sequence[InformationReleaseRow],
    ) -> Optional[InformationReleaseRow]:
        if not information_release_table:
            return None
        kip_by_id = {clean_text(x.kip_id): x for x in information_release_table if clean_text(x.kip_id)}

        for text in (
            scene_overview.information_function_kip if scene_overview else "",
            step10_card.kip_reference if step10_card else "",
        ):
            kip_id = self._extract_kip_id(text)
            if kip_id and kip_id in kip_by_id:
                return kip_by_id[kip_id]

        idx = max(0, scene_id_key(sid) - 1)
        if idx < len(information_release_table):
            return information_release_table[idx]
        return information_release_table[0]

    @staticmethod
    def _extract_kip_id(text: str) -> str:
        s = clean_text(text)
        m = re.search(r"(K\d+)", s, flags=re.IGNORECASE)
        if not m:
            return ""
        return m.group(1).upper()
