"""
Model-first builder for Step 11 character-generation specs.
"""

from __future__ import annotations

import json
import re
from typing import Callable, Dict, List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import (
    CharacterGenerationSpec,
    CharacterMatrixRole,
    CharacterProfileMode,
    CharacterSpecModule,
    GlobalExpressionRules,
    InformationReleaseRow,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    PressureRhythmPlan,
    SceneConflictAxis,
    SceneEmotionTemperatureRow,
    SceneIntensityScore,
    SceneMatrixRow,
    SceneOverviewMatrixRow,
    SceneSkeletonCard,
    SceneExpressionSheetRow,
    Step10PressureTestReport,
)
from ..prompt_trace_projection import (
    compact_global_expression_rules,
    compact_pressure_summary,
    compact_rhythm_plan,
    compact_step1_core,
)
from ..parallel_utils import parallel_map_ordered, resolve_max_workers
from .runtime_settings import STEP11_DEFAULT_WORKER_MAX_CONCURRENCY
from .utils import clean_text, parse_enum, parse_json_object, unique_keep_order


HUMAN_MODULE_ORDER = [
    "01_identity_core",
    "02_anthropometry",
    "03_face_topology",
    "04_skin_makeup_spec",
    "05_hair_spec",
    "06_wardrobe_system",
    "07_prop_system",
    "08_body_language",
    "09_voice_speech",
    "10_psychology_engine",
    "11_relationship_vectors",
    "12_arc_visual_map",
]

UNIVERSAL_MODULE_ORDER = [
    "01_entity_type",
    "02_physical_or_operational_form",
    "03_scale_and_boundaries",
    "04_perception_system",
    "05_action_system",
    "06_energy_or_resource_model",
    "07_constraints_and_rules",
    "08_goal_system",
    "09_behavior_patterns",
    "10_expression_language",
    "11_relationship_vectors",
    "12_temporal_behavior",
    "13_failure_modes",
    "14_arc_transformation",
]

UNIVERSAL_STRICT_FALLBACK_CODES = {
    "02_physical_or_operational_form",
    "07_constraints_and_rules",
    "10_expression_language",
    "12_temporal_behavior",
}


DEFAULT_MODULE_TITLES: Dict[str, str] = {
    "01_identity_core": "Identity Core",
    "02_anthropometry": "Anthropometry",
    "03_face_topology": "Face Topology",
    "04_skin_makeup_spec": "Skin & Makeup Spec",
    "05_hair_spec": "Hair Spec",
    "06_wardrobe_system": "Wardrobe System",
    "07_prop_system": "Prop System",
    "08_body_language": "Body Language",
    "09_voice_speech": "Voice & Speech",
    "10_psychology_engine": "Psychology Engine",
    "11_relationship_vectors": "Relationship Vectors",
    "12_arc_visual_map": "Arc Visual Map",
    "01_entity_type": "Entity Type",
    "02_physical_or_operational_form": "Physical/Operational Form",
    "03_scale_and_boundaries": "Scale and Boundaries",
    "04_perception_system": "Perception System",
    "05_action_system": "Action System",
    "06_energy_or_resource_model": "Energy/Resource Model",
    "07_constraints_and_rules": "Constraints and Rules",
    "08_goal_system": "Goal System",
    "09_behavior_patterns": "Behavior Patterns",
    "10_expression_language": "Expression Language",
    "12_temporal_behavior": "Temporal Behavior",
    "13_failure_modes": "Failure Modes",
    "14_arc_transformation": "Arc Transformation",
}


class CharacterSpecBuilder:
    """Build Step11 role/entity specs from Step1-Step10 artifacts."""

    def __init__(
        self,
        llm: Optional[ILLMProvider] = None,
        *,
        llm_factory: Optional[Callable[[], ILLMProvider]] = None,
        worker_max_concurrency: int = STEP11_DEFAULT_WORKER_MAX_CONCURRENCY,
        module_batch_size: int = 0,
    ):
        self._prompt_manager = PromptManager()
        self._llm_factory = llm_factory
        self._worker_max_concurrency = max(1, int(worker_max_concurrency))
        self._module_batch_size = max(0, int(module_batch_size))
        self._llm = llm or (llm_factory() if llm_factory is not None else self._create_default_llm())

    def build(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        character_matrix: Sequence[CharacterMatrixRole],
        axes: Sequence[SceneConflictAxis],
        scenes: Sequence[SceneMatrixRow],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        rhythm_plan: PressureRhythmPlan,
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        pressure_test_report: Optional[Step10PressureTestReport],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[CharacterGenerationSpec]:
        if not character_matrix:
            return []

        fallback_specs = self._build_fallback_specs_from_matrix(
            character_matrix=character_matrix,
            scenes=scenes,
        )
        fallback_map = {
            clean_text(role.role_code): fallback
            for role, fallback in zip(character_matrix, fallback_specs)
            if clean_text(role.role_code)
        }

        shared_payload = self._build_worker_shared_payload(
            user_input=user_input,
            analysis=analysis,
            card=card,
            axes=axes,
            scenes=scenes,
            main_chain=main_chain,
            intensity_rows=intensity_rows,
            rhythm_plan=rhythm_plan,
            information_release_table=information_release_table,
            emotion_rows=emotion_rows,
            scene_overview_matrix=scene_overview_matrix,
            global_expression_rules=global_expression_rules,
            scene_expression_sheets=scene_expression_sheets,
            scene_skeleton_cards=scene_skeleton_cards,
            pressure_test_report=pressure_test_report,
        )

        if self._should_use_module_batches(fallback_specs=fallback_specs):
            partial_specs_by_role = self._build_specs_by_module_batches(
                shared_payload=shared_payload,
                character_matrix=character_matrix,
                fallback_specs=fallback_specs,
                scenes=scenes,
                intensity_rows=intensity_rows,
                information_release_table=information_release_table,
                emotion_rows=emotion_rows,
                scene_overview_matrix=scene_overview_matrix,
                scene_expression_sheets=scene_expression_sheets,
                scene_skeleton_cards=scene_skeleton_cards,
                revision_notes=revision_notes,
            )
            return [
                self._merge_partial_specs_with_fallback(
                    partials=partial_specs_by_role.get(clean_text(role.role_code), []),
                    fallback=fallback,
                    role=role,
                )
                for role, fallback in zip(character_matrix, fallback_specs)
            ]

        worker_system_prompt = self._prompt_manager.get("character_spec_worker_builder")
        tasks = [
            {
                "task_type": "full_spec",
                "role": role,
                "fallback": fallback_map.get(clean_text(role.role_code)),
                "worker_prompt": self._build_worker_prompt(
                    shared_payload=shared_payload,
                    role=role,
                    scenes=scenes,
                    intensity_rows=intensity_rows,
                    information_release_table=information_release_table,
                    emotion_rows=emotion_rows,
                    scene_overview_matrix=scene_overview_matrix,
                    scene_expression_sheets=scene_expression_sheets,
                    scene_skeleton_cards=scene_skeleton_cards,
                    revision_notes=revision_notes,
                ),
                "system_prompt": worker_system_prompt,
            }
            for role in character_matrix
        ]

        max_workers = resolve_max_workers(
            task_count=len(tasks),
            requested_max_workers=self._worker_max_concurrency,
            allow_parallel=self._supports_parallel_workers(),
        )
        worker_specs = parallel_map_ordered(
            tasks,
            self._run_worker_task,
            max_workers=max_workers,
        )

        out: List[CharacterGenerationSpec] = []
        for role, fallback in zip(character_matrix, fallback_specs):
            worker_spec = worker_specs[len(out)] if len(out) < len(worker_specs) else None
            out.append(
                self._merge_spec_with_fallback(
                    parsed=worker_spec,
                    fallback=fallback,
                    role=role,
                )
            )
        return out

    def _create_default_llm(self) -> ILLMProvider:
        return LangChainLLMProvider("character_spec_builder")

    def _create_worker_llm(self) -> ILLMProvider:
        if self._llm_factory is not None:
            return self._llm_factory()
        if isinstance(self._llm, LangChainLLMProvider):
            return LangChainLLMProvider("character_spec_builder")
        return self._llm

    def _supports_parallel_workers(self) -> bool:
        return self._llm_factory is not None or isinstance(self._llm, LangChainLLMProvider)

    def _should_use_module_batches(
        self,
        *,
        fallback_specs: Sequence[CharacterGenerationSpec],
    ) -> bool:
        if self._module_batch_size <= 0:
            return False
        return any(
            len(self._required_modules(spec.profile_mode)) > self._module_batch_size
            for spec in fallback_specs
        )

    def _invoke_with_llm(
        self,
        *,
        llm: ILLMProvider,
        system_prompt: str,
        user_prompt: str,
    ) -> Optional[str]:
        try:
            response = llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ])
        except Exception:
            return None
        if not isinstance(response, str):
            response = str(response)
        return response

    def _invoke(self, *, system_prompt: str, user_prompt: str) -> Optional[str]:
        return self._invoke_with_llm(
            llm=self._llm,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )

    def _run_worker_task(self, task: dict) -> Optional[CharacterGenerationSpec]:
        role = task["role"]
        task_type = clean_text(str(task.get("task_type") or "full_spec"))
        payload_key = "character_module_batch" if task_type == "module_batch" else "character_spec"
        response_text = self._invoke_with_llm(
            llm=self._create_worker_llm(),
            system_prompt=task["system_prompt"],
            user_prompt=task["worker_prompt"],
        )
        if not response_text:
            return None

        payload = parse_json_object(response_text)
        if not payload:
            strict_prompt = (
                f"上一轮输出无法解析为 JSON。请仅输出单个 {payload_key} JSON 对象。\n"
                + task["worker_prompt"]
            )
            response_text = self._invoke_with_llm(
                llm=self._create_worker_llm(),
                system_prompt=task["system_prompt"],
                user_prompt=strict_prompt,
            )
            payload = parse_json_object(response_text or "")

        candidate = payload.get(payload_key) or payload.get("character_spec") or payload.get("spec") or payload
        parsed = self._parse_specs([candidate], character_matrix=[role])
        if parsed:
            return parsed[0]
        return None

    def _build_specs_by_module_batches(
        self,
        *,
        shared_payload: dict,
        character_matrix: Sequence[CharacterMatrixRole],
        fallback_specs: Sequence[CharacterGenerationSpec],
        scenes: Sequence[SceneMatrixRow],
        intensity_rows: Sequence[SceneIntensityScore],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        revision_notes: Optional[Sequence[str]],
    ) -> Dict[str, List[CharacterGenerationSpec]]:
        worker_system_prompt = self._prompt_manager.get("character_spec_module_batch_worker_builder")
        tasks: List[dict] = []
        role_batch_counts: List[int] = []

        for role, fallback in zip(character_matrix, fallback_specs):
            module_batches = self._chunk_module_codes(self._required_modules(fallback.profile_mode))
            role_batch_counts.append(len(module_batches))
            for batch_index, module_codes in enumerate(module_batches, start=1):
                tasks.append(
                    {
                        "task_type": "module_batch",
                        "role": role,
                        "fallback": fallback,
                        "module_codes": list(module_codes),
                        "worker_prompt": self._build_module_batch_prompt(
                            shared_payload=shared_payload,
                            role=role,
                            fallback=fallback,
                            module_codes=module_codes,
                            batch_index=batch_index,
                            batch_count=len(module_batches),
                            scenes=scenes,
                            intensity_rows=intensity_rows,
                            information_release_table=information_release_table,
                            emotion_rows=emotion_rows,
                            scene_overview_matrix=scene_overview_matrix,
                            scene_expression_sheets=scene_expression_sheets,
                            scene_skeleton_cards=scene_skeleton_cards,
                            revision_notes=revision_notes,
                        ),
                        "system_prompt": worker_system_prompt,
                    }
                )

        requested_max_workers = self._resolve_module_batch_concurrency(role_batch_counts=role_batch_counts)
        max_workers = resolve_max_workers(
            task_count=len(tasks),
            requested_max_workers=requested_max_workers,
            allow_parallel=self._supports_parallel_workers(),
        )
        worker_specs = parallel_map_ordered(
            tasks,
            self._run_worker_task,
            max_workers=max_workers,
        )

        partials_by_role: Dict[str, List[CharacterGenerationSpec]] = {}
        for task, parsed in zip(tasks, worker_specs):
            if parsed is None:
                continue
            role_code = clean_text(task["role"].role_code)
            if not role_code:
                continue
            partials_by_role.setdefault(role_code, []).append(parsed)
        return partials_by_role

    def _build_worker_shared_payload(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        axes: Sequence[SceneConflictAxis],
        scenes: Sequence[SceneMatrixRow],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        rhythm_plan: PressureRhythmPlan,
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        pressure_test_report: Optional[Step10PressureTestReport],
    ) -> dict:
        return {
            "user_input": user_input,
            "step1": compact_step1_core(
                analysis=analysis,
                card=card,
            ),
            "step3_scene_axes": [
                {
                    "axis_id": x.axis_id,
                    "axis_statement": x.axis_statement,
                    "burst_condition": x.burst_condition,
                }
                for x in axes
            ],
            "step4_main_chain": list(main_chain),
            "step5_rhythm_plan": compact_rhythm_plan(rhythm_plan),
            "step5_intensity_overview": [
                {
                    "scene_id": x.scene_id,
                    "combined_score": x.combined_score,
                }
                for x in intensity_rows
            ],
            "step6_information_release_overview": [
                {
                    "kip_id": x.kip_id,
                    "release_carrier": x.release_carrier,
                    "post_release_change": x.post_release_change,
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
            "step8_overview": [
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
            "step10_pressure_summary": compact_pressure_summary(pressure_test_report),
            "available_scene_ids": [x.scene_id for x in scenes if clean_text(x.scene_id)],
        }

    def _build_worker_prompt(
        self,
        *,
        shared_payload: dict,
        role: CharacterMatrixRole,
        scenes: Sequence[SceneMatrixRow],
        intensity_rows: Sequence[SceneIntensityScore],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        related_scene_ids = self._related_scene_ids(role=role, scenes=scenes)
        payload = {
            "shared_context": shared_payload,
            "role": {
                "role_code": role.role_code,
                "slot": role.slot,
                "stance": role.stance,
                "actionable_goal": role.actionable_goal,
                "desire": role.desire,
                "fear": role.fear,
                "power_resources": list(role.power_resources),
                "dependency_targets": list(role.dependency_targets),
                "antagonist": role.antagonist,
                "ally": role.ally,
                "variability": role.variability.value,
                "trigger": role.trigger,
                "escalation_action": role.escalation_action,
            },
            "related_scene_ids": related_scene_ids,
            "step3_related_scenes": [
                {
                    "scene_id": x.scene_id,
                    "scene_goal": x.scene_goal,
                    "deep_choice": x.deep_choice,
                    "power_shift": x.power_shift,
                    "escalation_level": x.escalation_level,
                }
                for x in scenes
                if clean_text(x.scene_id) in related_scene_ids
            ],
            "step5_related_intensity": [
                {
                    "scene_id": x.scene_id,
                    "combined_score": x.combined_score,
                    "delta_from_previous": x.delta_from_previous,
                }
                for x in intensity_rows
                if clean_text(x.scene_id) in related_scene_ids
            ],
            "step6_related_information": [
                {
                    "kip_id": x.kip_id,
                    "cognitive_state": x.audience_cognitive_state,
                    "release_carrier": x.release_carrier,
                    "post_release_change": x.post_release_change,
                }
                for x in information_release_table[: max(2, len(related_scene_ids))]
            ],
            "step7_related_emotions": [
                {
                    "scene_id": x.scene_id,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                    "emotion_target": x.emotion_target,
                }
                for x in emotion_rows
                if clean_text(x.scene_id) in related_scene_ids
            ],
            "step8_related_overview": [
                {
                    "scene_id": x.scene_id,
                    "intensity_level": x.intensity_level,
                    "theme_function": x.theme_function,
                    "is_climax_node": x.is_climax_node,
                }
                for x in scene_overview_matrix
                if clean_text(x.scene_id) in related_scene_ids
            ],
            "step9_related_expression": [
                {
                    "scene_id": x.scene_id,
                    "audience_experience_goal": x.audience_experience_goal,
                    "information_carrier": x.information_carrier,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_point_of_no_return": x.action_point_of_no_return,
                }
                for x in scene_expression_sheets
                if clean_text(x.scene_id) in related_scene_ids
            ],
            "step10_related_scene_skeletons": [
                {
                    "scene_id": x.scene_id,
                    "scene_title": x.scene_title,
                    "key_choice": x.key_choice,
                    "result": x.result,
                    "cost": x.cost,
                    "ending_hook": x.ending_hook,
                }
                for x in scene_skeleton_cards
                if clean_text(x.scene_id) in related_scene_ids
            ],
        }
        text = "请基于以下聚焦数据，仅为当前角色输出一个 Step11 character_spec JSON 对象：\n"
        text += f"{json.dumps(payload, ensure_ascii=False)}\n"
        if revision_notes:
            text += "\n上一轮修改建议（本轮优先修复）：\n"
            text += f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
        return text

    def _build_module_batch_prompt(
        self,
        *,
        shared_payload: dict,
        role: CharacterMatrixRole,
        fallback: CharacterGenerationSpec,
        module_codes: Sequence[str],
        batch_index: int,
        batch_count: int,
        scenes: Sequence[SceneMatrixRow],
        intensity_rows: Sequence[SceneIntensityScore],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        related_scene_ids = self._related_scene_ids(role=role, scenes=scenes)
        payload = {
            "step1": shared_payload.get("step1"),
            "step5_rhythm_plan": shared_payload.get("step5_rhythm_plan"),
            "step9_global_expression_rules": shared_payload.get("step9_global_expression_rules"),
            "step10_pressure_summary": shared_payload.get("step10_pressure_summary"),
            "role": {
                "role_code": role.role_code,
                "slot": role.slot,
                "stance": role.stance,
                "actionable_goal": role.actionable_goal,
                "desire": role.desire,
                "fear": role.fear,
                "power_resources": list(role.power_resources),
                "dependency_targets": list(role.dependency_targets),
                "antagonist": role.antagonist,
                "ally": role.ally,
                "variability": role.variability.value,
                "trigger": role.trigger,
                "escalation_action": role.escalation_action,
            },
            "module_batch": {
                "profile_mode": fallback.profile_mode.value,
                "entity_type": fallback.entity_type,
                "batch_index": batch_index,
                "batch_count": batch_count,
                "requested_module_codes": list(module_codes),
                "requested_module_titles": [
                    DEFAULT_MODULE_TITLES.get(code, code)
                    for code in module_codes
                ],
            },
            "related_scene_ids": related_scene_ids,
            "step3_related_scenes": [
                {
                    "scene_id": x.scene_id,
                    "scene_goal": x.scene_goal,
                    "deep_choice": x.deep_choice,
                    "power_shift": x.power_shift,
                    "escalation_level": x.escalation_level,
                }
                for x in scenes
                if clean_text(x.scene_id) in related_scene_ids
            ],
            "step5_related_intensity": [
                {
                    "scene_id": x.scene_id,
                    "combined_score": x.combined_score,
                    "delta_from_previous": x.delta_from_previous,
                }
                for x in intensity_rows
                if clean_text(x.scene_id) in related_scene_ids
            ],
            "step6_related_information": [
                {
                    "kip_id": x.kip_id,
                    "cognitive_state": x.audience_cognitive_state,
                    "release_carrier": x.release_carrier,
                    "post_release_change": x.post_release_change,
                }
                for x in information_release_table[: max(2, len(related_scene_ids))]
            ],
            "step7_related_emotions": [
                {
                    "scene_id": x.scene_id,
                    "emotion_temperature": x.emotion_temperature,
                    "emotion_direction": x.emotion_direction.value,
                    "emotion_target": x.emotion_target,
                }
                for x in emotion_rows
                if clean_text(x.scene_id) in related_scene_ids
            ],
            "step8_related_overview": [
                {
                    "scene_id": x.scene_id,
                    "intensity_level": x.intensity_level,
                    "theme_function": x.theme_function,
                    "is_climax_node": x.is_climax_node,
                }
                for x in scene_overview_matrix
                if clean_text(x.scene_id) in related_scene_ids
            ],
            "step9_related_expression": [
                {
                    "scene_id": x.scene_id,
                    "audience_experience_goal": x.audience_experience_goal,
                    "information_carrier": x.information_carrier,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_point_of_no_return": x.action_point_of_no_return,
                }
                for x in scene_expression_sheets
                if clean_text(x.scene_id) in related_scene_ids
            ],
            "step10_related_scene_skeletons": [
                {
                    "scene_id": x.scene_id,
                    "scene_title": x.scene_title,
                    "key_choice": x.key_choice,
                    "result": x.result,
                    "cost": x.cost,
                    "ending_hook": x.ending_hook,
                }
                for x in scene_skeleton_cards
                if clean_text(x.scene_id) in related_scene_ids
            ],
        }
        text = "请基于以下聚焦数据，仅为当前角色输出一个 Step11 character_module_batch JSON 对象：\n"
        text += f"{json.dumps(payload, ensure_ascii=False)}\n"
        if revision_notes:
            text += "\n上一轮修改建议（本轮优先修复）：\n"
            text += f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
        return text

    def _merge_partial_specs_with_fallback(
        self,
        *,
        partials: Sequence[CharacterGenerationSpec],
        fallback: CharacterGenerationSpec,
        role: CharacterMatrixRole,
    ) -> CharacterGenerationSpec:
        valid_partials = [spec for spec in partials if spec is not None]
        if not valid_partials:
            return fallback

        merged_modules: List[CharacterSpecModule] = []
        for spec in valid_partials:
            merged_modules.extend(spec.modules)
        if not merged_modules:
            return fallback

        profile_mode = fallback.profile_mode
        entity_type = fallback.entity_type if profile_mode == CharacterProfileMode.HUMAN_12 else self._first_non_empty(
            *[spec.entity_type for spec in valid_partials],
            fallback.entity_type,
            "human",
        )
        if profile_mode == CharacterProfileMode.HUMAN_12:
            entity_type = "human"

        return CharacterGenerationSpec(
            character_id=self._first_non_empty(
                *[spec.character_id for spec in valid_partials],
                fallback.character_id,
                role.role_code,
            ),
            entity_name=self._first_non_empty(
                *[spec.entity_name for spec in valid_partials],
                fallback.entity_name,
                role.slot,
            ),
            entity_type=entity_type,
            profile_mode=profile_mode,
            identity_summary=self._first_non_empty(
                *[spec.identity_summary for spec in valid_partials],
                fallback.identity_summary,
                f"{role.slot} in {profile_mode.value} mode",
            ),
            anchor_from_steps=unique_keep_order(
                [anchor for spec in valid_partials for anchor in spec.anchor_from_steps]
                + list(fallback.anchor_from_steps)
            ),
            modules=self._merge_modules(
                parsed_modules=merged_modules,
                fallback_modules=fallback.modules,
                profile_mode=profile_mode,
            ),
            production_handoff=unique_keep_order(
                [note for spec in valid_partials for note in spec.production_handoff]
                + list(fallback.production_handoff)
            ),
            risk_notes=unique_keep_order(
                [note for spec in valid_partials for note in spec.risk_notes]
                + list(fallback.risk_notes)
            ),
        )

    def _related_scene_ids(
        self,
        *,
        role: CharacterMatrixRole,
        scenes: Sequence[SceneMatrixRow],
    ) -> List[str]:
        out: List[str] = []
        role_code = clean_text(role.role_code)
        slot = clean_text(role.slot)
        for scene in scenes:
            scene_id = clean_text(scene.scene_id)
            if not scene_id:
                continue
            participants = {clean_text(x) for x in scene.participants}
            text_blob = " ".join(
                [
                    clean_text(scene.scene_goal),
                    clean_text(scene.deep_choice),
                    clean_text(scene.conflict_axis),
                ]
            )
            if role_code in participants or slot in participants:
                out.append(scene_id)
                continue
            if role_code and role_code in text_blob:
                out.append(scene_id)
                continue
            if slot and slot in text_blob:
                out.append(scene_id)
        return unique_keep_order(out)[:6]

    def _chunk_module_codes(self, module_codes: Sequence[str]) -> List[List[str]]:
        codes = [clean_text(code) for code in module_codes if clean_text(code)]
        if not codes:
            return []
        if self._module_batch_size <= 0 or len(codes) <= self._module_batch_size:
            return [codes]
        return [
            codes[index: index + self._module_batch_size]
            for index in range(0, len(codes), self._module_batch_size)
        ]

    def _resolve_module_batch_concurrency(
        self,
        *,
        role_batch_counts: Sequence[int],
    ) -> int:
        normalized = [max(1, int(count)) for count in role_batch_counts if int(count) > 0]
        if not normalized:
            return 1
        return max(normalized)

    def _merge_spec_with_fallback(
        self,
        *,
        parsed: Optional[CharacterGenerationSpec],
        fallback: CharacterGenerationSpec,
        role: CharacterMatrixRole,
    ) -> CharacterGenerationSpec:
        if parsed is None:
            return fallback

        profile_mode = parsed.profile_mode or fallback.profile_mode
        required_codes = set(self._required_modules(profile_mode))
        parsed_codes = {clean_text(x.module_code) for x in parsed.modules if clean_text(x.module_code)}
        if len(parsed_codes & required_codes) < len(required_codes):
            return fallback
        entity_type = self._first_non_empty(parsed.entity_type, fallback.entity_type, "human")
        if profile_mode == CharacterProfileMode.HUMAN_12:
            entity_type = "human"
        return CharacterGenerationSpec(
            character_id=fallback.character_id,
            entity_name=self._first_non_empty(parsed.entity_name, fallback.entity_name, role.slot),
            entity_type=entity_type,
            profile_mode=profile_mode,
            identity_summary=self._first_non_empty(parsed.identity_summary, fallback.identity_summary),
            anchor_from_steps=unique_keep_order(
                [role.role_code] + list(parsed.anchor_from_steps) + list(fallback.anchor_from_steps)
            ),
            modules=self._merge_modules(
                parsed_modules=parsed.modules,
                fallback_modules=fallback.modules,
                profile_mode=profile_mode,
            ),
            production_handoff=unique_keep_order(
                list(parsed.production_handoff) + list(fallback.production_handoff)
            ),
            risk_notes=unique_keep_order(list(parsed.risk_notes) + list(fallback.risk_notes)),
        )

    def _merge_modules(
        self,
        *,
        parsed_modules: Sequence[CharacterSpecModule],
        fallback_modules: Sequence[CharacterSpecModule],
        profile_mode: CharacterProfileMode,
    ) -> List[CharacterSpecModule]:
        fallback_map = {x.module_code: x for x in fallback_modules if clean_text(x.module_code)}
        parsed_map = {x.module_code: x for x in parsed_modules if clean_text(x.module_code)}
        ordered_codes = self._required_modules(profile_mode)
        merged: List[CharacterSpecModule] = []
        for code in ordered_codes:
            fallback = fallback_map.get(code)
            parsed = parsed_map.get(code)
            if parsed is None and fallback is not None:
                merged.append(fallback)
                continue
            if parsed is None:
                continue
            if (
                profile_mode == CharacterProfileMode.UNIVERSAL_14
                and fallback is not None
                and self._should_force_universal_fallback(code=code, module=parsed)
            ):
                merged.append(fallback)
                continue
            merged.append(
                CharacterSpecModule(
                    module_code=code,
                    module_title=self._first_non_empty(
                        parsed.module_title,
                        fallback.module_title if fallback else "",
                        DEFAULT_MODULE_TITLES.get(code, code),
                    ),
                    objective=self._first_non_empty(
                        fallback.objective if fallback and self._is_meta_instruction(parsed.objective) else parsed.objective,
                        fallback.objective if fallback else "",
                    ),
                    executable_details=unique_keep_order(
                        list(fallback.executable_details if fallback else [])
                        + [
                            x
                            for x in parsed.executable_details
                            if not self._is_meta_instruction(x)
                        ]
                    ),
                    observable_visual=unique_keep_order(
                        list(fallback.observable_visual if fallback else [])
                        + list(parsed.observable_visual)
                    ),
                    observable_audio=unique_keep_order(
                        list(fallback.observable_audio if fallback else [])
                        + list(parsed.observable_audio)
                    ),
                    observable_interaction=unique_keep_order(
                        list(fallback.observable_interaction if fallback else [])
                        + list(parsed.observable_interaction)
                    ),
                    continuity_rules=unique_keep_order(
                        list(parsed.continuity_rules)
                        + list(fallback.continuity_rules if fallback else [])
                    ),
                    source_refs=unique_keep_order(
                        list(parsed.source_refs)
                        + list(fallback.source_refs if fallback else [])
                    ),
                )
            )
        return merged

    @staticmethod
    def _first_non_empty(*values: str) -> str:
        for value in values:
            text = clean_text(str(value))
            if text:
                return text
        return ""

    @staticmethod
    def _is_meta_instruction(value: object) -> bool:
        text = clean_text(str(value)).lower()
        if not text:
            return False
        prefixes = (
            "define ",
            "write ",
            "specify ",
            "assign ",
            "list ",
            "record ",
            "capture ",
            "state ",
        )
        return text.startswith(prefixes)

    def _should_force_universal_fallback(
        self,
        *,
        code: str,
        module: CharacterSpecModule,
    ) -> bool:
        if code not in UNIVERSAL_STRICT_FALLBACK_CODES:
            return False
        details = [clean_text(x) for x in module.executable_details if clean_text(x)]
        if len(details) < 3:
            return True
        joined = "\n".join(details).lower()
        if any(self._is_meta_instruction(x) for x in details):
            return True
        if code == "02_physical_or_operational_form":
            has_top = any(token in joined for token in ("top", "header", "顶部", "顶栏"))
            has_middle = any(token in joined for token in ("middle", "center", "中部", "中栏"))
            has_bottom = any(token in joined for token in ("bottom", "footer", "底部", "底栏"))
            return not (has_top and has_middle and has_bottom)
        if code == "07_constraints_and_rules":
            return not all(
                "condition:" in x.lower() and "response:" in x.lower() and "evidence:" in x.lower()
                for x in details[:3]
            )
        if code == "10_expression_language":
            has_color = any(re.search(r"#[0-9a-fA-F]{6}", x) for x in details)
            has_motion = any(any(token in x.lower() for token in ("ms", "px", "%")) for x in details)
            has_rhythm = any(any(token in x.lower() for token in ("char", "line", "punct", "字", "行", "标点")) for x in details)
            return not (has_color and has_motion and has_rhythm)
        if code == "12_temporal_behavior":
            numeric_count = sum(1 for x in details if re.search(r"\d", x))
            has_clock = any(any(token in x.lower() for token in ("countdown", "timestamp", "倒计时", "时间戳")) for x in details)
            return not (numeric_count >= 3 and has_clock)
        return False

    def _build_user_prompt(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        character_matrix: Sequence[CharacterMatrixRole],
        axes: Sequence[SceneConflictAxis],
        scenes: Sequence[SceneMatrixRow],
        main_chain: Sequence[str],
        intensity_rows: Sequence[SceneIntensityScore],
        rhythm_plan: PressureRhythmPlan,
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        pressure_test_report: Optional[Step10PressureTestReport],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        payload = {
            "user_input": user_input,
            "step1": compact_step1_core(
                analysis=analysis,
                card=card,
            ),
            "step2_character_matrix": [
                {
                    "role_code": x.role_code,
                    "slot": x.slot,
                    "stance": x.stance,
                    "actionable_goal": x.actionable_goal,
                    "desire": x.desire,
                    "fear": x.fear,
                    "power_resources": list(x.power_resources),
                    "dependency_targets": list(x.dependency_targets),
                    "antagonist": x.antagonist,
                    "ally": x.ally,
                    "variability": x.variability.value,
                    "trigger": x.trigger,
                    "escalation_action": x.escalation_action,
                }
                for x in character_matrix
            ],
            "step3_scene_axes": [
                {
                    "axis_id": x.axis_id,
                    "axis_statement": x.axis_statement,
                    "burst_condition": x.burst_condition,
                }
                for x in axes
            ],
            "step3_scenes": [
                {
                    "scene_id": x.scene_id,
                    "participants": list(x.participants),
                    "scene_goal": x.scene_goal,
                    "deep_choice": x.deep_choice,
                    "power_shift": x.power_shift,
                    "escalation_level": x.escalation_level,
                }
                for x in scenes
            ],
            "step4_main_chain": list(main_chain),
            "step5_intensity": [
                {
                    "scene_id": x.scene_id,
                    "combined_score": x.combined_score,
                    "delta_from_previous": x.delta_from_previous,
                }
                for x in intensity_rows
            ],
            "step5_rhythm_plan": compact_rhythm_plan(rhythm_plan),
            "step6_information_release": [
                {
                    "kip_id": x.kip_id,
                    "cognitive_state": x.audience_cognitive_state,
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
                }
                for x in emotion_rows
            ],
            "step8_overview": [
                {
                    "scene_id": x.scene_id,
                    "intensity_level": x.intensity_level,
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
                    "information_carrier": x.information_carrier,
                    "action_probe": x.action_probe,
                    "action_escalation": x.action_escalation,
                    "action_point_of_no_return": x.action_point_of_no_return,
                }
                for x in scene_expression_sheets
            ],
            "step10_scene_skeleton_cards": [
                {
                    "scene_id": x.scene_id,
                    "scene_title": x.scene_title,
                    "key_choice": x.key_choice,
                    "result": x.result,
                    "cost": x.cost,
                    "ending_hook": x.ending_hook,
                }
                for x in scene_skeleton_cards
            ],
            "step10_pressure_summary": compact_pressure_summary(pressure_test_report),
        }
        text = "请基于以下 Step1-Step10 数据构建 Step11《角色规格书》，严格输出 JSON：\n"
        text += f"{json.dumps(payload, ensure_ascii=False)}\n"
        if revision_notes:
            text += "\n上一轮修改建议（本轮优先修复）：\n"
            text += f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
        return text

    def _build_fallback_user_prompt(
        self,
        *,
        user_input: str,
        card: PhilosophicalPropositionCard,
        character_matrix: Sequence[CharacterMatrixRole],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
    ) -> str:
        payload = {
            "user_input": user_input,
            "dramatic_question": card.dramatic_question,
            "theme_keywords": list(card.theme_keywords),
            "roles": [
                {
                    "role_code": x.role_code,
                    "slot": x.slot,
                    "goal": x.actionable_goal,
                    "fear": x.fear,
                }
                for x in character_matrix
            ],
            "scene_briefs": [
                {
                    "scene_id": x.scene_id,
                    "title": x.scene_title,
                    "key_choice": x.key_choice,
                }
                for x in scene_skeleton_cards
            ],
        }
        return (
            "请基于以下精简数据输出 Step11 角色规格书（严格 JSON，禁止额外文本）：\n"
            f"{json.dumps(payload, ensure_ascii=False)}\n"
        )

    def _parse_specs(
        self,
        raw: object,
        *,
        character_matrix: Sequence[CharacterMatrixRole],
    ) -> List[CharacterGenerationSpec]:
        if not isinstance(raw, list):
            return []

        role_codes = {clean_text(x.role_code) for x in character_matrix if clean_text(x.role_code)}
        out: List[CharacterGenerationSpec] = []
        seen_ids = set()

        for item in raw:
            if not isinstance(item, dict):
                continue

            character_id = clean_text(
                str(item.get("character_id") or item.get("role_id") or item.get("id") or "")
            )
            if not character_id or character_id in seen_ids:
                continue

            entity_name = clean_text(
                str(item.get("entity_name") or item.get("name") or item.get("role_name") or "")
            )
            if not entity_name:
                continue

            entity_type = clean_text(str(item.get("entity_type") or item.get("type") or "human"))
            profile_mode = parse_enum(CharacterProfileMode, item.get("profile_mode"))
            if profile_mode is None:
                profile_mode = self._infer_profile_mode(entity_type=entity_type)

            identity_summary = clean_text(
                str(item.get("identity_summary") or item.get("summary") or item.get("identity") or "")
            )
            if not identity_summary:
                identity_summary = f"{entity_name} in {profile_mode.value} mode"

            anchor_from_steps = item.get("anchor_from_steps")
            if not isinstance(anchor_from_steps, list):
                anchor_from_steps = []
            anchors = unique_keep_order([str(x) for x in anchor_from_steps if clean_text(str(x))])
            anchors = [x for x in anchors if not role_codes or self._anchor_allowed(x, role_codes)]

            modules = self._parse_modules(
                item.get("modules"),
                profile_mode=profile_mode,
                item=item,
            )
            if not modules:
                continue

            production_handoff = item.get("production_handoff")
            if not isinstance(production_handoff, list):
                production_handoff = []
            production_handoff = unique_keep_order([str(x) for x in production_handoff if clean_text(str(x))])

            risk_notes = item.get("risk_notes")
            if not isinstance(risk_notes, list):
                risk_notes = []
            risk_notes = unique_keep_order([str(x) for x in risk_notes if clean_text(str(x))])

            out.append(
                CharacterGenerationSpec(
                    character_id=character_id,
                    entity_name=entity_name,
                    entity_type=entity_type,
                    profile_mode=profile_mode,
                    identity_summary=identity_summary,
                    anchor_from_steps=anchors,
                    modules=modules,
                    production_handoff=production_handoff,
                    risk_notes=risk_notes,
                )
            )
            seen_ids.add(character_id)

        return out

    def _parse_modules(
        self,
        raw: object,
        *,
        profile_mode: CharacterProfileMode,
        item: Optional[dict] = None,
    ) -> List[CharacterSpecModule]:
        raw_items = self._coerce_module_items(raw, profile_mode=profile_mode, item=item)
        if not raw_items:
            return []

        required_order = self._required_modules(profile_mode)
        required_set = set(required_order)

        by_code: Dict[str, CharacterSpecModule] = {}
        for raw_item in raw_items:
            if not isinstance(raw_item, dict):
                continue

            module_code = clean_text(
                str(raw_item.get("module_code") or raw_item.get("module_id") or raw_item.get("id") or "")
            )
            if not module_code:
                module_code = self._module_code_from_title(
                    clean_text(str(raw_item.get("module_title") or raw_item.get("title") or ""))
                )
            if not module_code:
                continue

            module_title = clean_text(
                str(raw_item.get("module_title") or raw_item.get("title") or DEFAULT_MODULE_TITLES.get(module_code, module_code))
            )
            objective = clean_text(str(raw_item.get("objective") or raw_item.get("goal") or ""))
            if not objective:
                objective = f"Deliver executable details for {module_title}"

            executable_details = raw_item.get("executable_details")
            if not isinstance(executable_details, list):
                executable_details = []
            executable_details = unique_keep_order([str(x) for x in executable_details if clean_text(str(x))])

            observable_visual = raw_item.get("observable_visual")
            if not isinstance(observable_visual, list):
                observable_visual = []
            observable_visual = unique_keep_order([str(x) for x in observable_visual if clean_text(str(x))])

            observable_audio = raw_item.get("observable_audio")
            if not isinstance(observable_audio, list):
                observable_audio = []
            observable_audio = unique_keep_order([str(x) for x in observable_audio if clean_text(str(x))])

            observable_interaction = raw_item.get("observable_interaction")
            if not isinstance(observable_interaction, list):
                observable_interaction = []
            observable_interaction = unique_keep_order([str(x) for x in observable_interaction if clean_text(str(x))])

            continuity_rules = raw_item.get("continuity_rules")
            if not isinstance(continuity_rules, list):
                continuity_rules = []
            continuity_rules = unique_keep_order([str(x) for x in continuity_rules if clean_text(str(x))])

            source_refs = raw_item.get("source_refs")
            if not isinstance(source_refs, list):
                source_refs = []
            source_refs = unique_keep_order([str(x) for x in source_refs if clean_text(str(x))])

            if module_code in required_set or module_code not in by_code:
                by_code[module_code] = CharacterSpecModule(
                    module_code=module_code,
                    module_title=module_title,
                    objective=objective,
                    executable_details=executable_details,
                    observable_visual=observable_visual,
                    observable_audio=observable_audio,
                    observable_interaction=observable_interaction,
                    continuity_rules=continuity_rules,
                    source_refs=source_refs,
                )

        ordered: List[CharacterSpecModule] = []
        for code in required_order:
            module = by_code.get(code)
            if module is not None:
                ordered.append(module)

        extra = [x for k, x in by_code.items() if k not in set(required_order)]
        ordered.extend(extra)
        return ordered

    def _coerce_module_items(
        self,
        raw: object,
        *,
        profile_mode: CharacterProfileMode,
        item: Optional[dict],
    ) -> List[dict]:
        if isinstance(raw, list):
            return [x for x in raw if isinstance(x, dict)]
        if isinstance(raw, dict):
            out: List[dict] = []
            for code, value in raw.items():
                code_text = clean_text(str(code))
                if isinstance(value, dict):
                    row = dict(value)
                else:
                    row = {"objective": str(value)}
                row["module_code"] = code_text
                if not row.get("module_title"):
                    row["module_title"] = DEFAULT_MODULE_TITLES.get(code_text, code_text)
                out.append(row)
            return out

        # Some model outputs flatten module blocks onto character-level fields.
        if isinstance(item, dict):
            required = self._required_modules(profile_mode)
            out = []
            for code in required:
                if code not in item:
                    continue
                value = item.get(code)
                if isinstance(value, dict):
                    row = dict(value)
                else:
                    row = {"objective": str(value)}
                row["module_code"] = code
                row.setdefault("module_title", DEFAULT_MODULE_TITLES.get(code, code))
                out.append(row)
            return out
        return []

    @staticmethod
    def _module_code_from_title(title: str) -> str:
        normalized = "".join(ch for ch in clean_text(title).lower() if ch.isalnum() or ch == "_")
        if not normalized:
            return ""
        for code in list(HUMAN_MODULE_ORDER) + list(UNIVERSAL_MODULE_ORDER):
            c_norm = "".join(ch for ch in code.lower() if ch.isalnum() or ch == "_")
            if normalized == c_norm:
                return code
            if c_norm.endswith(normalized) or normalized.endswith(c_norm):
                return code
        return ""

    @staticmethod
    def _anchor_allowed(anchor: str, role_codes: set[str]) -> bool:
        normalized = clean_text(anchor)
        if not normalized:
            return False
        if normalized in role_codes:
            return True
        if normalized.startswith("S") or normalized.startswith("K"):
            return True
        for role_code in role_codes:
            if role_code and role_code in normalized:
                return True
        return True

    @staticmethod
    def _infer_profile_mode(*, entity_type: str) -> CharacterProfileMode:
        text = clean_text(entity_type).lower()
        if text in {"human", "person", "人物", "角色"}:
            return CharacterProfileMode.HUMAN_12
        return CharacterProfileMode.UNIVERSAL_14

    @staticmethod
    def _required_modules(profile_mode: CharacterProfileMode) -> List[str]:
        if profile_mode == CharacterProfileMode.HUMAN_12:
            return list(HUMAN_MODULE_ORDER)
        return list(UNIVERSAL_MODULE_ORDER)

    def _build_fallback_specs_from_matrix(
        self,
        *,
        character_matrix: Sequence[CharacterMatrixRole],
        scenes: Sequence[SceneMatrixRow],
    ) -> List[CharacterGenerationSpec]:
        scene_ids = [clean_text(x.scene_id) for x in scenes if clean_text(x.scene_id)]
        scene_anchor = scene_ids[0] if scene_ids else "S1"
        out: List[CharacterGenerationSpec] = []
        for idx, role in enumerate(character_matrix, start=1):
            mode, entity_type = self._infer_fallback_mode_and_entity_type(role)
            module_order = self._required_modules(mode)
            modules: List[CharacterSpecModule] = []
            for code in module_order:
                title = DEFAULT_MODULE_TITLES.get(code, code)
                objective, executable, visual, audio, interaction, continuity = self._fallback_module_payload(
                    code=code,
                    role=role,
                    scene_anchor=scene_anchor,
                    profile_mode=mode,
                    entity_type=entity_type,
                )
                modules.append(
                    CharacterSpecModule(
                        module_code=code,
                        module_title=title,
                        objective=objective,
                        executable_details=executable,
                        observable_visual=visual,
                        observable_audio=audio,
                        observable_interaction=interaction,
                        continuity_rules=continuity,
                        source_refs=[
                            f"role:{role.role_code}",
                            f"scene:{scene_anchor}",
                            f"ally:{role.ally}",
                            f"antagonist:{role.antagonist}",
                        ],
                    )
                )

            out.append(
                CharacterGenerationSpec(
                    character_id=f"C{idx:02d}",
                    entity_name=role.slot,
                    entity_type=entity_type,
                    profile_mode=mode,
                    identity_summary=self._fallback_identity_summary(
                        role=role,
                        profile_mode=mode,
                        entity_type=entity_type,
                    ),
                    anchor_from_steps=[
                        role.role_code,
                        scene_anchor,
                        f"ally:{role.ally}",
                        f"antagonist:{role.antagonist}",
                    ],
                    modules=modules,
                    production_handoff=self._fallback_production_handoff(
                        role=role,
                        profile_mode=mode,
                    ),
                    risk_notes=[
                        f"If module drift appears, re-anchor to trigger={role.trigger} and goal={role.actionable_goal}.",
                    ],
                )
            )
        return out

    def _fallback_module_payload(
        self,
        *,
        code: str,
        role: CharacterMatrixRole,
        scene_anchor: str,
        profile_mode: CharacterProfileMode,
        entity_type: str,
    ) -> tuple[str, List[str], List[str], List[str], List[str], List[str]]:
        if profile_mode == CharacterProfileMode.UNIVERSAL_14:
            return self._fallback_universal_module_payload(
                code=code,
                role=role,
                scene_anchor=scene_anchor,
                entity_type=entity_type,
            )
        slot = role.slot
        antagonist = role.antagonist
        if code == "01_identity_core":
            return (
                f"Define three-layer identity logic for {slot}.",
                [
                    f"First impression line: {slot} appears to chase {role.actionable_goal} with strict control.",
                    f"Second impression line: visible micro-cracks appear whenever {role.trigger}.",
                    f"Deep truth line: core fear={role.fear} drives escalation={role.escalation_action}.",
                ],
                [f"On first close-up in {scene_anchor}, keep posture controlled before micro-tension leaks."],
                [f"Speech starts steady, then breath shortens when {role.trigger} is mentioned."],
                [f"When confronted by {antagonist}, identity shifts from mask to defensive control."],
                [f"Identity shift only after trigger={role.trigger}; never before scene pressure rises."],
            )
        if code == "02_anthropometry":
            return (
                f"Set measurable body profile for {slot}.",
                [
                    "Height range: 172-178cm; weight range: 62-72kg; body-fat estimate: 16%-22%.",
                    "Movement cadence: fast start, short deceleration within 1.5s after stop.",
                    "Shoulder-to-waist visual ratio must read as 'carrying pressure' in medium shot.",
                ],
                ["Use full-body shot to confirm center-of-gravity shifts forward under stress."],
                ["Footstep rhythm accelerates before verbal confrontation."],
                ["Body distance closes by one step when pressing for goal execution."],
                ["Do not change baseline body profile unless injury/major event is explicitly shown."],
            )
        if code == "03_face_topology":
            return (
                f"Define face landmarks for camera consistency of {slot}.",
                [
                    "Record brow peak, eye opening ratio, mouth-corner baseline angle in neutral state.",
                    "Stress state adds one visible sign: under-eye shadow or jaw clench line.",
                    "Capture a 3-point expression grid: neutral / probe / escalation.",
                ],
                ["Close-up must reveal one stable landmark and one stress landmark."],
                ["Silence beat includes audible swallow or breath reset before escalation."],
                ["Face reaction should invert opponent power moment within one shot-reverse-shot pair."],
                ["Expression grid remains stable across scenes unless trigger forces breakdown."],
            )
        if code == "04_skin_makeup_spec":
            return (
                f"Define makeup continuity layers for {slot}.",
                [
                    "Normal layer: matte base, low-saturation lip, controlled under-eye correction.",
                    "Pressure layer: deepen under-eye shadow by one grade; add slight nose-wing oil sheen.",
                    "Collapse layer: reduce touch-up; keep redness and fatigue visible for consequence scenes.",
                ],
                ["Lighting test must preserve texture; avoid over-smoothing skin in high-pressure scenes."],
                ["Breathy voice plus dry mouth sound marks prolonged pressure state."],
                ["Makeup shift syncs with retreat loss events, not random scene changes."],
                ["Layer transition follows intensity rise and cannot jump from normal to collapse without trigger."],
            )
        if code == "05_hair_spec":
            return (
                f"Set hair structure and stress-change rule for {slot}.",
                [
                    "Base shape: controlled parting with defined front silhouette and side volume.",
                    "Pressure change: texture roughness increases; flyaways appear near temples.",
                    "Collapse change: grooming trace drops, oil/flatness becomes camera-visible.",
                ],
                ["Hair silhouette must be readable in profile and over-shoulder shots."],
                ["Hair-adjusting motion acts as pre-escalation tell."],
                ["Opponent proximity triggers one involuntary hair-touch correction."],
                ["Hair continuity chart updates only at phase boundaries, not within same pressure tier."],
            )
        if code == "06_wardrobe_system":
            return (
                f"Define wardrobe strategy tiers for {slot}.",
                [
                    "Palette: one dominant dark tone + one neutral support tone + one functional accent.",
                    "Normal tier: clean lines and intact fastenings; pressure tier: visible wrinkle/loosening.",
                    "Collapse tier: missing closure, rolled sleeves, or asymmetry with narrative cause.",
                ],
                ["Wardrobe must visually separate this role from ally and antagonist in shared frame."],
                ["Fabric friction sound increases when tension peaks."],
                ["Costume adjustment action appears before high-stakes choice."],
                ["Tier change must align with scene intensity progression and debt consequences."],
            )
        if code == "07_prop_system":
            return (
                f"Define 3+ props and usage grammar for {slot}.",
                [
                    "Prop set: phone + transport key + one personal token; each has wear level and owner logic.",
                    "Each prop gets one repeatable action verb (unlock, swipe, fold, grip, hide).",
                    "At least one prop must become evidence carrier in chain scene after " + scene_anchor + ".",
                ],
                ["Prop close-up must include ID/time marker when it changes plot state."],
                ["Distinct prop sound cue marks control transfer."],
                ["Prop handover should alter dependency relation with ally/opponent."],
                ["Never introduce a new critical prop without prior visual seeding."],
            )
        if code == "08_body_language":
            return (
                f"Define body-language triggers for {slot}.",
                [
                    "Neutral pattern: controlled hand position and stable eye-contact window (2-3s).",
                    "Stress tell: sleeve pull, neck touch, or fist tighten appears before hard choice.",
                    "Escalation move: step-in + angle change + interruption gesture in one beat.",
                ],
                ["Body blocking shows who controls exit and center line."],
                ["Breath interruption aligns with gesture breakpoints."],
                ["Body-language change should force opponent to reposition."],
                ["Do not reuse same stress tell in 3 consecutive scenes."],
            )
        if code == "09_voice_speech":
            return (
                f"Define voice performance envelope for {slot}.",
                [
                    "Base register: mid-low; speech rate target: 3.5-4.5 words/second equivalent.",
                    "Pressure state shortens sentence length and increases interruption frequency.",
                    "Forbidden: explanatory monologue; allowed: pressure, exchange, disguise functions only.",
                ],
                ["Mic capture should keep consonant attack clear under stress."],
                ["Silence gaps before key words become audible tension markers."],
                ["Voice drop or cut-off signals power loss in confrontation."],
                ["Voice profile shifts only with measurable trigger or irreversible cost."],
            )
        if code == "10_psychology_engine":
            return (
                f"Encode fear-shame-anger engine for {slot}.",
                [
                    f"Primary fear: {role.fear}; shame source: loss of role control; anger trigger: {role.trigger}.",
                    f"Blind spot: over-trust in resource set {', '.join(role.power_resources) if role.power_resources else 'current leverage'}.",
                    f"Extreme action output must map to escalation_action={role.escalation_action}.",
                ],
                ["Micro-expression change must precede psychological break decision."],
                ["Voice tremor appears only when fear threshold is crossed."],
                ["Psychological trigger should rewire alliance stance in-scene."],
                ["Engine logic cannot contradict declared stance and goal."],
            )
        if code == "11_relationship_vectors":
            return (
                f"Define trust/dependency/competition/fear vectors for {slot}.",
                [
                    f"Trust vector with ally {role.ally}: conditional on trade={role.alliance_trade}.",
                    f"Conflict vector with antagonist {antagonist}: blocks goal {role.actionable_goal}.",
                    "Dependency vector must include one economic or identity lock-in marker.",
                ],
                ["Relationship status should be visible through distance, eye line, and prop control."],
                ["Dialogue overlap rate indicates trust collapse or temporary alignment."],
                ["Any alliance change must be accompanied by an exchange action."],
                ["Vector updates only when cost is paid on screen."],
            )
        # 12_arc_visual_map
        return (
            f"Map 4-phase visual arc for {slot}.",
            [
                "Phase 1 start: controlled surface with hidden crack.",
                "Phase 2 contraction: visible resource loss and posture compression.",
                "Phase 3 collapse: irreversible external consequence becomes visible.",
                "Phase 4 end: new stable state with changed identity boundary.",
            ],
            ["Each phase must have one signature visual marker and one carry-over scar."],
            ["Phase transition includes audible cue (breath, fabric, device tone, or silence break)."],
            ["Arc phase change must coincide with matrix or chain status change."],
            ["Final phase must echo opening image with a reversed power meaning."],
        )

    def _infer_fallback_mode_and_entity_type(
        self,
        role: CharacterMatrixRole,
    ) -> tuple[CharacterProfileMode, str]:
        text = " ".join(
            [
                clean_text(role.slot).lower(),
                clean_text(role.actionable_goal).lower(),
                clean_text(role.desire).lower(),
                clean_text(role.fear).lower(),
            ]
        )
        universal_keywords = [
            "算法",
            "系统",
            "机制",
            "规则",
            "面板",
            "评分",
            "账单",
            "扣款",
            "工单",
            "弹窗",
            "语音",
            "短信",
            "通知",
            "合同",
            "自动",
            "导航",
        ]
        if any(keyword in text for keyword in universal_keywords):
            return CharacterProfileMode.UNIVERSAL_14, "system"
        return CharacterProfileMode.HUMAN_12, "human"

    def _fallback_identity_summary(
        self,
        *,
        role: CharacterMatrixRole,
        profile_mode: CharacterProfileMode,
        entity_type: str,
    ) -> str:
        if profile_mode == CharacterProfileMode.HUMAN_12:
            return f"{role.slot} wants {role.actionable_goal} but fears {role.fear}."
        return (
            f"{role.slot} operates as a {entity_type} entity that enforces {role.actionable_goal} "
            f"and escalates whenever {role.trigger} threatens its control loop."
        )

    def _fallback_production_handoff(
        self,
        *,
        role: CharacterMatrixRole,
        profile_mode: CharacterProfileMode,
    ) -> List[str]:
        if profile_mode == CharacterProfileMode.HUMAN_12:
            return [
                f"Casting: actor must play desire({role.desire}) versus fear({role.fear}) without exposition lines.",
                f"Performance: trigger({role.trigger}) must visibly shift into escalation action({role.escalation_action}).",
            ]
        return [
            f"Design: expose {role.slot} through UI, sound, or procedural surfaces rather than human close-up.",
            f"Post/VFX: every escalation beat must render {role.escalation_action} as a visible state change with timestampable evidence.",
        ]

    def _fallback_universal_module_payload(
        self,
        *,
        code: str,
        role: CharacterMatrixRole,
        scene_anchor: str,
        entity_type: str,
    ) -> tuple[str, List[str], List[str], List[str], List[str], List[str]]:
        slot = role.slot
        goal = role.actionable_goal
        trigger = role.trigger
        fear = role.fear
        surfaces = self._fallback_surface_terms(role)
        visual_surface = surfaces["visual"]
        audio_surface = surfaces["audio"]
        interaction_surface = surfaces["interaction"]
        goal_short = self._short_fragment(goal, 36)
        trigger_short = self._short_fragment(trigger, 36)
        fear_short = self._short_fragment(fear, 24)
        alliance_trade = self._short_fragment(role.alliance_trade or "visible trade item", 32)

        if code == "01_entity_type":
            return (
                f"Ontology lock and narrative carrier for {slot}.",
                [
                    f"Entity class remains {entity_type}; its story carrier is fixed to {visual_surface}, first verified in {scene_anchor}.",
                    f"On-screen label format uses {role.role_code}-SYS plus one status word tied to {goal_short}.",
                    f"No human-face substitution is allowed; control appears only through {visual_surface}, {audio_surface}, and {interaction_surface}.",
                ],
                [f"{visual_surface} must appear with stable labels, IDs, or thresholds."],
                [f"{audio_surface} introduces the entity before or during escalation."],
                [f"{interaction_surface} confirms the entity can change world state in-scene."],
                [f"Entity classification cannot drift once the first enforcement surface is established."],
            )
        if code == "02_physical_or_operational_form":
            return (
                f"Operational shell and state layout for {slot}.",
                [
                    f"Warning layout: top bar shows order/account ID and HH:MM:SS timestamp; middle area holds {visual_surface}; bottom row keeps two controls from {interaction_surface}.",
                    f"Consequence layout: top bar switches to execution time and state code; middle area swaps to penalty or lock reason; bottom row collapses to one disabled acknowledgement strip.",
                    f"When {trigger_short} fires, the header color changes within 200ms, the middle field adds an evidence code, and the footer removes the last free-exit path tied to {goal_short}.",
                ],
                [f"Show the shell through frames that reveal hierarchy, lock state, and field density."],
                [f"{audio_surface} changes when the shell shifts from warning to execution."],
                [f"{interaction_surface} must be reachable, blockable, or acknowledged by the human subject."],
                [f"Operational form changes only at decision or punishment thresholds."],
            )
        if code == "03_scale_and_boundaries":
            return (
                f"Scale and boundary map for {slot}.",
                [
                    "Visible boundary set is locked to three layers: pocket-screen panel, room-level audio spill, and screenshot/printable notice residue.",
                    f"Off-screen data may exist, but it cannot affect the plot until a receipt, badge, or notice enters frame after {goal_short}.",
                    f"Boundary crossing occurs in one beat when {trigger_short} upgrades the entity from background strip to blocking card or forced audio channel.",
                ],
                [f"Frames must indicate whether {slot} occupies pocket-screen, room audio, or public notice space."],
                [f"{audio_surface} must reveal when the entity crosses from background into forced attention."],
                [f"Boundary crossing should interrupt or redirect the protagonist's current action."],
                [f"Do not expand the entity beyond its declared channel set without a new rule trigger."],
            )
        if code == "04_perception_system":
            return (
                f"Sensing fields for {slot}.",
                [
                    "Observed fields are fixed to timestamp, GPS drift, order or account state, answer status, payment status, and evidence-upload count.",
                    f"Blind spot: context explanations tied to {fear_short} do not enter scoring until they are converted into file, time, or location tokens.",
                    "Every read event must leave one visible field bundle: status chip, last-update time, and one traceable evidence code.",
                ],
                [f"Use highlighted fields or counters on {visual_surface} to show sensing logic."],
                [f"{audio_surface} must differentiate warning readout from confirmed detection."],
                [f"{interaction_surface} should force the protagonist to feed or deny data."],
                [f"Sensed inputs remain consistent across scenes unless a new channel is introduced on-screen."],
            )
        if code == "05_action_system":
            return (
                f"Action loop for {slot}.",
                [
                    f"Output ladder is fixed as detect -> warn -> compress choices -> execute -> record, centered on {goal_short}.",
                    f"Execution gesture resolves into {self._short_fragment(role.escalation_action, 40)} and must leave one visible confirmation plus one residue artifact.",
                    "After any execution, a record ID remains on-screen for at least two beats and can be captured by screenshot or ledger view.",
                ],
                [f"Visible outputs include {visual_surface} state flips, locks, badges, countdowns, or deduction marks."],
                [f"{audio_surface} must mark warning, escalation, and execution as separate cues."],
                [f"{interaction_surface} must either narrow choices or force acknowledgement."],
                [f"Action loop cannot skip the record/evidence step once punishment is triggered."],
            )
        if code == "06_energy_or_resource_model":
            return (
                f"Resource model for {slot}.",
                [
                    "Primary resources are live data freshness, authority badge, countdown budget, and reachable channel availability.",
                    "Secondary resources are compliance history, stored evidence, and user attention; low attention is shown by repeat pings rather than narration.",
                    f"When the protagonist evades {goal_short}, drain order is fixed as privilege first, response time second, benefit rows third.",
                ],
                [f"Visual resource cues appear as timers, signal bars, queue counters, or privilege badges on {visual_surface}."],
                [f"{audio_surface} must thin out or repeat when resource pressure increases."],
                [f"{interaction_surface} should expose which resource must be paid, uploaded, or surrendered."],
                [f"Resource rules must align with the same trigger path across all appearances."],
            )
        if code == "07_constraints_and_rules":
            return (
                f"Rule sheet for {slot}.",
                [
                    f"Rule R1 condition: refusal or exit stays on-screen for 2.0s during {goal_short}; response: the free-exit control greys out for 15s and a yellow risk badge appears; evidence: one event row with reason code R1 and exact timestamp is written.",
                    f"Rule R2 condition: {trigger_short} is detected or confirmed by screenshot/log; response: the state upgrades to red enforcement and applies the next penalty surface within one refresh; evidence: UI shows a penalty ID plus one retained screenshot or ledger reference.",
                    f"Rule R3 condition: appeal or negotiation starts without the required proof bundle; response: system refuses reversal, keeps the current punishment state, and routes the user into a closed acknowledgement path; evidence: one rejection stamp or locked-ticket note remains visible.",
                ],
                [f"{visual_surface} must show one rule in plain text or icon-lock form."],
                [f"{audio_surface} must encode rule severity with tone/pace changes."],
                [f"{interaction_surface} should reveal that rules are not negotiable without extra evidence."],
                [f"Rule phrasing must stay consistent across scenes; only severity can escalate."],
            )
        if code == "08_goal_system":
            return (
                f"Layered goal stack for {slot}.",
                [
                    f"Immediate goal is {goal_short}; it occupies the largest text block and highest-priority action path whenever the entity appears.",
                    "Phase goal is visible discipline: every deviation must leave a badge, score loss, or deduction row that other modules can read.",
                    f"Long goal is internalized fear: by late scenes the subject self-adjusts before the prompt finishes, proving {fear_short} has become routine.",
                ],
                [f"Goal priority must be inferable from which element dominates {visual_surface}."],
                [f"{audio_surface} should shorten as the immediate goal overtakes persuasion."],
                [f"{interaction_surface} must show when the entity shifts from option to command."],
                [f"Layered goals cannot contradict the core stance: {role.stance}."],
            )
        if code == "09_behavior_patterns":
            return (
                f"Repeatable behavior patterns for {slot}.",
                [
                    "Pattern A: soft warning appears once with neutral tone and one escape route still open.",
                    "Pattern B: ignored prompt returns as countdown or queue compression, reducing button count or decision time by roughly one third to two thirds.",
                    "Pattern C: refusal or delay ends with irreversible logging, leaving a receipt row, lock badge, or account residue that persists into the next scene.",
                ],
                [f"Patterns must be recognizable via recurring arrangement on {visual_surface}."],
                [f"{audio_surface} should repeat with measurable interval changes rather than random variation."],
                [f"{interaction_surface} must reveal the cost of each ignored prompt."],
                [f"Repeated patterns intensify, but their order remains stable for audience comprehension."],
            )
        if code == "10_expression_language":
            return (
                f"Expression language pack for {slot}.",
                [
                    f"Warning lexicon is limited to three verb families tied to {goal_short}: continue / confirm / accept for compliance, and lock / overdue / downgrade for punishment; each line stays within 12 Chinese characters or 24 Latin characters.",
                    "State colors are fixed as #6B7280 for idle, #F59E0B for warning, and #EF4444 for execution; after punishment the palette cannot return to warm neutral within the same scene.",
                    "Alert motion is fixed to 240ms scale 100%-108%-100% plus 16px vertical shake, while voice or chime repeats every 1.2s; punctuation rhythm keeps one clause per line and never exceeds two lines before the next cue.",
                ],
                [f"{visual_surface} must expose typography, contrast, and state-color rules."],
                [f"{audio_surface} must include voice/alert cadence rules with repeat interval."],
                [f"{interaction_surface} must surface command verbs, disabled states, and acknowledgement wording."],
                [f"Expression language cannot soften after execution; it must stay colder or more final."],
            )
        if code == "11_relationship_vectors":
            return (
                f"Dependency and control vectors for {slot}.",
                [
                    f"Primary control over {self._short_fragment(role.antagonist, 24)} appears as blocked buttons, priced delay, or disabled appeal path, with the current holder marked by one badge or payer label.",
                    f"Alliance with {self._short_fragment(role.ally, 24)} activates only after {alliance_trade}; before that the ally surface stays grey, pending, or rate-limited.",
                    "Any leverage shift requires one visible transaction: payment posted, evidence accepted, authority badge added, or public confirmation stamped.",
                ],
                [f"Relationship power must be visible as access states or highlighted fields on {visual_surface}."],
                [f"{audio_surface} must turn harsher when dependency becomes enforceable."],
                [f"{interaction_surface} should let another actor confirm, deny, or escalate the vector."],
                [f"Vectors only change after payment, evidence, or public confirmation occurs."],
            )
        if code == "12_temporal_behavior":
            return (
                f"Temporal ladder for {slot}.",
                [
                    "Default interval: state refresh every 30s with a visible HH:MM:SS timestamp in the top-right corner and one neutral cue on each refresh.",
                    f"Reminder interval: if no compliant action arrives for 10s, the next prompt repeats every 10s; once {trigger_short} is detected, the open decision window collapses from 30s to 8s.",
                    "Final execution interval: last 5s flash at 1Hz and hard-lock at 0s for 60s, leaving a countdown ring, one execution timestamp, and a retained penalty or route-change record.",
                ],
                [f"{visual_surface} must show shrinking time margins or refreshed timestamps."],
                [f"{audio_surface} must accelerate, repeat, or hard-stop according to deadline phase."],
                [f"{interaction_surface} must deny postponement after the final interval begins."],
                [f"Temporal behavior must match the same escalation ladder in every recurrence."],
            )
        if code == "13_failure_modes":
            return (
                f"Failure and override matrix for {slot}.",
                [
                    "Failure mode FM-1: missing timestamp, GPS, or evidence file turns the panel amber, writes 'pending verification', and pauses punishment for one refresh cycle.",
                    "Failure mode FM-2: public contradiction or manual override inserts an override badge and delays execution until the next authoritative refresh.",
                    f"Failure mode FM-3: exploiting the blind spot tied to {fear_short} creates conflicting logs; only a new authority badge or uploaded proof bundle can resolve it.",
                ],
                [f"Failures must be visible as missing fields, warning states, or paused enforcement on {visual_surface}."],
                [f"{audio_surface} should flatten, loop, or cut when failure mode is active."],
                [f"{interaction_surface} must expose the exact field or proof that can stop enforcement."],
                [f"Failure states are temporary unless a new authority intervenes on-screen."],
            )
        return (
            f"Arc transformation map for {slot}.",
            [
                f"Phase 1 in {scene_anchor}: the entity occupies no more than 20% of the frame or one narrow audio lane and reads as routine background governance.",
                "Phase 2: warning expands into a blocking card or forced audio state, reducing available actions to one compliant path and one costly refusal path.",
                "Phase 3: consequence executes with a timestamped log, a visible loss, and a residue artifact the protagonist can carry into the next scene.",
                "Phase 4: the closing state echoes Phase 1 with changed power meaning, so the same prompt shape now reads as threat, debt, or exposed weakness.",
            ],
            [f"Each phase must alter {visual_surface} in density, contrast, or visibility."],
            [f"{audio_surface} must shift from signal to command to residue."],
            [f"{interaction_surface} must move from optional attention to forced acknowledgement."],
            [f"The final phase must echo the first phase with changed power meaning in {scene_anchor} or later scenes."],
        )

    @staticmethod
    def _short_fragment(value: object, max_length: int) -> str:
        text = clean_text(str(value))
        if len(text) <= max_length:
            return text
        if max_length <= 1:
            return text[:max_length]
        return text[: max_length - 1] + "…"

    def _fallback_surface_terms(self, role: CharacterMatrixRole) -> Dict[str, str]:
        text = " ".join([clean_text(role.slot), clean_text(role.actionable_goal)])
        if any(keyword in text for keyword in ["弹窗", "导航", "派单"]):
            return {
                "visual": "order cards, route overlays, and countdown pop-ups",
                "audio": "navigation chimes and forced-prompt voice lines",
                "interaction": "accept/refuse buttons and auto-redirect controls",
            }
        if any(keyword in text for keyword in ["评分", "分数", "面板", "等级"]):
            return {
                "visual": "score panels, downgraded badges, and greyed-out benefit rows",
                "audio": "penalty pips and rank-drop confirmation tones",
                "interaction": "tap-through score detail drawers and disabled privilege buttons",
            }
        if any(keyword in text for keyword in ["扣款", "账单", "净收入", "罚款"]):
            return {
                "visual": "ledger rows, red deduction chips, and net-income jump fields",
                "audio": "deduction confirmation ticks and settlement buzzers",
                "interaction": "statement expanders, deduction detail toggles, and receipt exports",
            }
        if any(keyword in text for keyword in ["工单", "申诉", "客服", "证据"]):
            return {
                "visual": "ticket forms, evidence checklists, and rejection stamps",
                "audio": "queue prompts and canned-service voice responses",
                "interaction": "upload slots, dropdown verdicts, and resubmit locks",
            }
        if any(keyword in text for keyword in ["短信", "电话", "催收", "还款"]):
            return {
                "visual": "incoming-call banners, repayment reminders, and urgency message stacks",
                "audio": "auto-dial loops and debt-reminder voice prompts",
                "interaction": "answer/decline actions, callback timers, and promise-to-pay fields",
            }
        if any(keyword in text for keyword in ["房租", "合同", "押金", "通知"]):
            return {
                "visual": "contract clauses, deadline notices, and deposit-deduction highlights",
                "audio": "message alerts and confirmation tones",
                "interaction": "notice acknowledgements, signature boxes, and rule links",
            }
        return {
            "visual": "dashboard rows, warning labels, and status fields",
            "audio": "notification pings and execution tones",
            "interaction": "confirm buttons, locked actions, and evidence panels",
        }
