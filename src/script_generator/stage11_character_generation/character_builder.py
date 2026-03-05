"""
Model-first builder for Step 11 character-generation specs.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Sequence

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

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("character_spec_builder")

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

        system_prompt = self._prompt_manager.get("character_spec_builder")
        user_prompt = self._build_user_prompt(
            user_input=user_input,
            analysis=analysis,
            card=card,
            character_matrix=character_matrix,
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
            revision_notes=revision_notes,
        )
        response_text = self._invoke(system_prompt=system_prompt, user_prompt=user_prompt)
        if not response_text:
            response_text = self._invoke(
                system_prompt=system_prompt,
                user_prompt=self._build_fallback_user_prompt(
                    user_input=user_input,
                    card=card,
                    character_matrix=character_matrix,
                    scene_skeleton_cards=scene_skeleton_cards,
                ),
            )
        if not response_text:
            return self._build_fallback_specs_from_matrix(character_matrix=character_matrix, scenes=scenes)

        payload = parse_json_object(response_text)
        if not payload:
            strict_prompt = (
                "上一轮输出无法解析为 JSON。请严格按约定结构输出 JSON，不要任何解释文字。\n"
                + self._build_fallback_user_prompt(
                    user_input=user_input,
                    card=card,
                    character_matrix=character_matrix,
                    scene_skeleton_cards=scene_skeleton_cards,
                )
            )
            response_text = self._invoke(system_prompt=system_prompt, user_prompt=strict_prompt)
            payload = parse_json_object(response_text or "")

        parsed_specs = self._parse_specs(
            payload.get("character_specs") or payload.get("specs") or payload.get("characters"),
            character_matrix=character_matrix,
        )
        if parsed_specs:
            return parsed_specs
        return self._build_fallback_specs_from_matrix(character_matrix=character_matrix, scenes=scenes)

    def _invoke(self, *, system_prompt: str, user_prompt: str) -> Optional[str]:
        try:
            response = self._llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ])
        except Exception:
            return None
        if not isinstance(response, str):
            response = str(response)
        return response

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
            "step1": {
                "inspiration_type": analysis.inspiration_type,
                "core_value": analysis.core_value,
                "assertion": card.assertion,
                "counter_assertion": card.counter_assertion,
                "dilemma": card.dilemma,
                "dramatic_question": card.dramatic_question,
                "theme_keywords": list(card.theme_keywords),
            },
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
            "step5_rhythm_plan": rhythm_plan.model_dump(mode="json"),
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
            "step9_global_expression_rules": global_expression_rules.model_dump(mode="json")
            if global_expression_rules
            else None,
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
            "step10_pressure_summary": pressure_test_report.model_dump(mode="json") if pressure_test_report else None,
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
            mode = CharacterProfileMode.HUMAN_12
            modules: List[CharacterSpecModule] = []
            for code in HUMAN_MODULE_ORDER:
                title = DEFAULT_MODULE_TITLES.get(code, code)
                objective, executable, visual, audio, interaction, continuity = self._fallback_module_payload(
                    code=code,
                    role=role,
                    scene_anchor=scene_anchor,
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
                    entity_type="human",
                    profile_mode=mode,
                    identity_summary=f"{role.slot} wants {role.actionable_goal} but fears {role.fear}.",
                    anchor_from_steps=[
                        role.role_code,
                        scene_anchor,
                        f"ally:{role.ally}",
                        f"antagonist:{role.antagonist}",
                    ],
                    modules=modules,
                    production_handoff=[
                        f"Casting: actor must play desire({role.desire}) versus fear({role.fear}) without exposition lines.",
                        f"Performance: trigger({role.trigger}) must visibly shift into escalation action({role.escalation_action}).",
                    ],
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
    ) -> tuple[str, List[str], List[str], List[str], List[str], List[str]]:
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
