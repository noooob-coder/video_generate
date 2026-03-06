"""
Model-first builder for Step 13 scene environment system.
"""

from __future__ import annotations

import json
import re
import time
from typing import Dict, List, Optional, Sequence, Tuple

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
    SceneAdaptiveModule,
    SceneBuildRecipe,
    SceneColorSystem,
    SceneEmotionTemperatureRow,
    SceneExpressionSheetRow,
    SceneObservableItem,
    SceneOverviewMatrixRow,
    SceneSeasonalState,
    SceneSensoryLayer,
    SceneSkeletonCard,
    Step12SceneSkeletonCard,
    Step13SceneEnvironmentSpec,
)
from .utils import clean_text, scene_id_key, unique_keep_order, parse_json_object


STEP13_REQUIRED_SOURCE_RULES: Dict[str, List[str]] = {
    "scene_identity": ["step12.step12_scene_skeleton_cards", "step10.scene_skeleton_cards"],
    "morphology_profile": ["step12.step12_scene_skeleton_cards", "step11.character_specs"],
    "color_system": ["step11.character_specs", "step7.emotion_rows"],
    "seasonal_state": ["step12.step12_scene_skeleton_cards", "step7.emotion_rows"],
    "micro_weather_signature": ["step12.step12_scene_skeleton_cards", "step8.scene_overview_matrix"],
    "surrounding_environment_200m": ["step12.step12_scene_skeleton_cards", "step6.information_release_table"],
    "sensory_layer": ["step12.step12_scene_skeleton_cards", "step11.character_specs", "step7.emotion_rows"],
    "set_construction_recipe": ["step11.character_specs", "step10.scene_skeleton_cards", "step12.step12_scene_skeleton_cards"],
    "adaptive_modules": ["step12.step12_scene_skeleton_cards", "step11.character_specs", "step10.scene_skeleton_cards"],
    "observable_inventory": [
        "step12.step12_scene_skeleton_cards",
        "step11.character_specs",
        "step10.scene_skeleton_cards",
        "step8.scene_overview_matrix",
    ],
}

STEP13_KEY_SOURCE_FIELDS = list(STEP13_REQUIRED_SOURCE_RULES.keys())

ZONE_ORDER = ["entry_zone", "action_zone", "pressure_zone", "exit_zone"]
TIME_SLICES = ["entry", "mid", "exit"]
MODALITIES = ["visual", "audio", "tactile", "odor", "dynamic"]


class Step13SceneEnvironmentBuilder:
    """Build Step13 scene-environment specs with exhaustive observables."""

    _MAX_INVOKE_RETRIES = 3

    def __init__(self, llm: Optional[ILLMProvider] = None):
        self._prompt_manager = PromptManager()
        self._llm = llm or LangChainLLMProvider("step13_scene_environment_builder")

    def build(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        character_specs: Sequence[CharacterGenerationSpec],
        step12_scene_skeleton_cards: Sequence[Step12SceneSkeletonCard],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> List[Step13SceneEnvironmentSpec]:
        if not step12_scene_skeleton_cards:
            return []

        system_prompt = self._prompt_manager.get("step13_scene_environment_builder")
        user_prompt = self._build_user_prompt(
            user_input=user_input,
            analysis=analysis,
            card=card,
            conflict_matrix=conflict_matrix,
            character_matrix=character_matrix,
            information_release_table=information_release_table,
            emotion_rows=emotion_rows,
            scene_overview_matrix=scene_overview_matrix,
            global_expression_rules=global_expression_rules,
            scene_expression_sheets=scene_expression_sheets,
            scene_skeleton_cards=scene_skeleton_cards,
            character_specs=character_specs,
            step12_scene_skeleton_cards=step12_scene_skeleton_cards,
            revision_notes=revision_notes,
        )
        response_text = self._invoke(system_prompt=system_prompt, user_prompt=user_prompt)
        payload = parse_json_object(response_text or "")
        if response_text and not payload:
            strict_prompt = (
                "Previous output was not valid JSON. Return strict JSON only.\n"
                + user_prompt
            )
            response_text = self._invoke(system_prompt=system_prompt, user_prompt=strict_prompt)
            payload = parse_json_object(response_text or "")

        parsed_specs = self._parse_specs(
            payload.get("scene_environment_specs") or payload.get("specs"),
            step12_scene_skeleton_cards=step12_scene_skeleton_cards,
        )
        fallback_specs = self._build_fallback_specs(
            step12_scene_skeleton_cards=step12_scene_skeleton_cards,
            scene_skeleton_cards=scene_skeleton_cards,
            character_specs=character_specs,
            scene_overview_matrix=scene_overview_matrix,
            emotion_rows=emotion_rows,
            information_release_table=information_release_table,
        )
        return self._merge_specs(
            parsed_specs=parsed_specs,
            fallback_specs=fallback_specs,
            step12_scene_skeleton_cards=step12_scene_skeleton_cards,
        )

    def _invoke(self, *, system_prompt: str, user_prompt: str) -> Optional[str]:
        for attempt in range(self._MAX_INVOKE_RETRIES):
            try:
                response = self._llm.invoke([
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

    def _build_user_prompt(
        self,
        *,
        user_input: str,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        information_release_table: Sequence[InformationReleaseRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        global_expression_rules: Optional[GlobalExpressionRules],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        character_specs: Sequence[CharacterGenerationSpec],
        step12_scene_skeleton_cards: Sequence[Step12SceneSkeletonCard],
        revision_notes: Optional[Sequence[str]],
    ) -> str:
        payload = {
            "user_input": user_input,
            "step1": {
                "analysis": analysis.model_dump(mode="json"),
                "card": card.model_dump(mode="json"),
                "conflict_matrix": conflict_matrix.model_dump(mode="json"),
            },
            "step2_character_matrix": [
                {
                    "role_code": x.role_code,
                    "slot": x.slot,
                    "goal": x.actionable_goal,
                    "fear": x.fear,
                    "trigger": x.trigger,
                }
                for x in character_matrix
            ],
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
                }
                for x in emotion_rows
            ],
            "step8_scene_overview_matrix": [
                {
                    "scene_id": x.scene_id,
                    "information_function_kip": x.information_function_kip,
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
                    "entry_state": x.entry_state,
                    "space_power": x.space_power,
                    "result": x.result,
                    "cost": x.cost,
                    "ending_hook": x.ending_hook,
                }
                for x in scene_skeleton_cards
            ],
            "step11_character_specs": [
                {
                    "character_id": x.character_id,
                    "entity_name": x.entity_name,
                    "identity_summary": x.identity_summary,
                    "anchor_from_steps": list(x.anchor_from_steps),
                }
                for x in character_specs
            ],
            "step12_scene_skeleton_cards": [x.model_dump(mode="json") for x in step12_scene_skeleton_cards],
            "step13_required_source_rules": STEP13_REQUIRED_SOURCE_RULES,
        }
        text = (
            "Build Step13 scene environment specs with exhaustive observable inventory. "
            "Return JSON only.\n"
        )
        text += f"{json.dumps(payload, ensure_ascii=False)}\n"
        if revision_notes:
            text += "Previous revision notes (must address first):\n"
            text += f"{json.dumps([str(x) for x in revision_notes], ensure_ascii=False)}\n"
        return text

    def _parse_specs(
        self,
        raw: object,
        *,
        step12_scene_skeleton_cards: Sequence[Step12SceneSkeletonCard],
    ) -> Dict[str, Step13SceneEnvironmentSpec]:
        if not isinstance(raw, list):
            return {}
        allowed_ids = {clean_text(x.scene_id) for x in step12_scene_skeleton_cards if clean_text(x.scene_id)}
        out: Dict[str, Step13SceneEnvironmentSpec] = {}

        for item in raw:
            if not isinstance(item, dict):
                continue
            scene_id = clean_text(str(item.get("scene_id") or item.get("id") or ""))
            if not scene_id or scene_id not in allowed_ids:
                continue

            source_refs = self._normalize_source_refs(item.get("source_refs"), scene_id=scene_id)
            spec = Step13SceneEnvironmentSpec(
                scene_id=scene_id,
                scene_type_tags=self._to_list(item.get("scene_type_tags")),
                scene_identity=self._first_non_empty(
                    clean_text(str(item.get("scene_identity") or "")),
                    f"{scene_id} environment identity pending",
                ),
                morphology_profile=self._first_non_empty(
                    clean_text(str(item.get("morphology_profile") or "")),
                    "Primary morphology profile pending.",
                ),
                color_system=self._parse_color_system(item.get("color_system")),
                seasonal_state=self._parse_seasonal_state(item.get("seasonal_state")),
                micro_weather_signature=self._first_non_empty(
                    clean_text(str(item.get("micro_weather_signature") or "")),
                    "Micro weather signature pending.",
                ),
                surrounding_environment_200m=self._first_non_empty(
                    clean_text(str(item.get("surrounding_environment_200m") or "")),
                    "200m surrounding environment pending.",
                ),
                sensory_layer=self._parse_sensory_layer(item.get("sensory_layer")),
                foreground_plan=self._first_non_empty(
                    clean_text(str(item.get("foreground_plan") or "")),
                    "Foreground layout pending.",
                ),
                midground_plan=self._first_non_empty(
                    clean_text(str(item.get("midground_plan") or "")),
                    "Midground layout pending.",
                ),
                background_plan=self._first_non_empty(
                    clean_text(str(item.get("background_plan") or "")),
                    "Background layout pending.",
                ),
                set_construction_recipe=self._parse_build_recipe(item.get("set_construction_recipe")),
                controllability_and_risks=self._to_list(item.get("controllability_and_risks")),
                fallback_scene_strategy=self._first_non_empty(
                    clean_text(str(item.get("fallback_scene_strategy") or "")),
                    "Fallback to practical setup while preserving action geometry and evidence paths.",
                ),
                continuity_rules=self._to_list(item.get("continuity_rules")),
                adaptive_modules=self._parse_adaptive_modules(
                    item.get("adaptive_modules"),
                    scene_id=scene_id,
                    source_refs=source_refs,
                ),
                observable_inventory=self._parse_observable_inventory(
                    item.get("observable_inventory"),
                    scene_id=scene_id,
                    source_refs=source_refs,
                ),
                source_refs=source_refs,
            )
            out[scene_id] = spec
        return out

    def _build_fallback_specs(
        self,
        *,
        step12_scene_skeleton_cards: Sequence[Step12SceneSkeletonCard],
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        character_specs: Sequence[CharacterGenerationSpec],
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        information_release_table: Sequence[InformationReleaseRow],
    ) -> Dict[str, Step13SceneEnvironmentSpec]:
        step10_map = {clean_text(x.scene_id): x for x in scene_skeleton_cards if clean_text(x.scene_id)}
        overview_map = {clean_text(x.scene_id): x for x in scene_overview_matrix if clean_text(x.scene_id)}
        emotion_map = {clean_text(x.scene_id): x for x in emotion_rows if clean_text(x.scene_id)}

        out: Dict[str, Step13SceneEnvironmentSpec] = {}
        for card in sorted(step12_scene_skeleton_cards, key=lambda x: scene_id_key(x.scene_id)):
            scene_id = clean_text(card.scene_id)
            if not scene_id:
                continue
            step10_card = step10_map.get(scene_id)
            overview = overview_map.get(scene_id)
            emotion = emotion_map.get(scene_id)
            kip_row = self._pick_kip_row(
                scene_id=scene_id,
                card=card,
                information_release_table=information_release_table,
            )
            source_refs = self._default_source_refs(
                scene_id=scene_id,
                character_specs=character_specs,
                kip_id=kip_row.kip_id if kip_row else "",
            )
            color_system = self._fallback_color_system(emotion=emotion)
            seasonal_state = self._fallback_seasonal_state(emotion=emotion)
            sensory_layer = self._fallback_sensory_layer(
                card=card,
                step10_card=step10_card,
                emotion=emotion,
            )
            set_recipe = self._fallback_build_recipe(overview=overview)
            observable_inventory = self._build_observable_inventory(
                scene_id=scene_id,
                card=card,
                step10_card=step10_card,
                source_refs=source_refs,
            )
            adaptive_modules = self._build_adaptive_modules(
                scene_id=scene_id,
                card=card,
                observable_inventory=observable_inventory,
                source_refs=source_refs,
            )
            scene_type_tags = self._derive_scene_type_tags(
                scene_id=scene_id,
                values=[
                    card.scene_title,
                    card.theme_marker,
                    step10_card.scene_title if step10_card else "",
                    step10_card.space_power if step10_card else "",
                ],
            )

            scene_identity = self._join_non_empty(
                [
                    self._first_non_empty(card.scene_title, step10_card.scene_title if step10_card else ""),
                    self._first_non_empty(card.entry_point, step10_card.entry_state if step10_card else ""),
                    self._first_non_empty(card.target_and_resistance, step10_card.space_power if step10_card else ""),
                ],
                sep=" | ",
            )
            morphology_profile = self._join_non_empty(
                [
                    f"Primary plane: {self._first_non_empty(card.entry_point, 'compressed entry path')}",
                    f"Pressure corridor: {self._first_non_empty(card.action_escalation, 'mid-scene conflict axis')}",
                    f"Exit gradient: {self._first_non_empty(card.hook, 'post-choice consequence corridor')}",
                ],
                sep="; ",
            )
            micro_weather_signature = self._join_non_empty(
                [
                    self._weather_from_emotion(emotion),
                    f"Visibility stress anchored to {scene_id} climax pressure"
                    if bool(getattr(overview, "is_climax_node", False))
                    else "Visibility stable with localized turbulence near action zone",
                ],
                sep="; ",
            )
            surrounding_environment_200m = self._join_non_empty(
                [
                    f"0-50m: threshold and control points tied to {scene_id} entry pressure",
                    f"50-120m: transitional path carrying consequences from {self._first_non_empty(card.result, card.hook)}",
                    "120-200m: peripheral witness flow and service infrastructure",
                    f"KIP anchor: {kip_row.audience_question}" if kip_row else "",
                ],
                sep="; ",
            )

            out[scene_id] = Step13SceneEnvironmentSpec(
                scene_id=scene_id,
                scene_type_tags=scene_type_tags,
                scene_identity=self._first_non_empty(scene_identity, f"{scene_id} anchored environment"),
                morphology_profile=self._first_non_empty(
                    morphology_profile,
                    "Layered spatial corridor with pressure gradient from entry to exit.",
                ),
                color_system=color_system,
                seasonal_state=seasonal_state,
                micro_weather_signature=micro_weather_signature,
                surrounding_environment_200m=surrounding_environment_200m,
                sensory_layer=sensory_layer,
                foreground_plan=self._first_non_empty(
                    card.action_probe,
                    "Foreground hosts immediate interaction surfaces and decision props.",
                ),
                midground_plan=self._first_non_empty(
                    card.action_escalation,
                    "Midground carries pressure movement and vector crossings.",
                ),
                background_plan=self._first_non_empty(
                    card.action_commit_or_retreat,
                    "Background preserves witness flow and delayed structural feedback.",
                ),
                set_construction_recipe=set_recipe,
                controllability_and_risks=[
                    "Control risk: movement vectors can block action corridor if entry and pressure zones overlap.",
                    "Continuity risk: moisture and residue marks must stay stable across timeline slices.",
                    "Logistics risk: ambient traffic and practical sound bed can mask key consequence cues.",
                ],
                fallback_scene_strategy=(
                    "Fallback strategy: preserve action and pressure zones first, compress decorative layers second, "
                    "keep all observable evidence paths intact."
                ),
                continuity_rules=[
                    "Do not reset debris and residue before exit slice unless explicit cleanup action appears.",
                    "Maintain threshold orientation to preserve spatial memory of power dominance.",
                    "Keep object-state progression from probe -> escalation -> commit/retreat without reversal jumps.",
                    "Ambient sound floor must track timeline: entry controlled, mid compressed, exit residual.",
                ],
                adaptive_modules=adaptive_modules,
                observable_inventory=observable_inventory,
                source_refs=source_refs,
            )
        return out

    def _merge_specs(
        self,
        *,
        parsed_specs: Dict[str, Step13SceneEnvironmentSpec],
        fallback_specs: Dict[str, Step13SceneEnvironmentSpec],
        step12_scene_skeleton_cards: Sequence[Step12SceneSkeletonCard],
    ) -> List[Step13SceneEnvironmentSpec]:
        out: List[Step13SceneEnvironmentSpec] = []
        for card in sorted(step12_scene_skeleton_cards, key=lambda x: scene_id_key(x.scene_id)):
            scene_id = clean_text(card.scene_id)
            if not scene_id or scene_id not in fallback_specs:
                continue
            fallback = fallback_specs[scene_id]
            parsed = parsed_specs.get(scene_id)
            if parsed is None:
                out.append(fallback)
                continue

            merged_source_refs = self._merge_source_refs(
                parsed_refs=parsed.source_refs,
                fallback_refs=fallback.source_refs,
                scene_id=scene_id,
            )
            merged_observables = self._merge_observable_inventory(
                parsed_inventory=parsed.observable_inventory,
                fallback_inventory=fallback.observable_inventory,
            )
            merged_modules = self._merge_adaptive_modules(
                parsed_modules=parsed.adaptive_modules,
                fallback_modules=fallback.adaptive_modules,
                fallback_observables=[x.obs_id for x in merged_observables],
            )

            out.append(
                Step13SceneEnvironmentSpec(
                    scene_id=scene_id,
                    scene_type_tags=parsed.scene_type_tags or fallback.scene_type_tags,
                    scene_identity=self._first_non_empty(parsed.scene_identity, fallback.scene_identity),
                    morphology_profile=self._first_non_empty(parsed.morphology_profile, fallback.morphology_profile),
                    color_system=SceneColorSystem(
                        base=self._first_non_empty(parsed.color_system.base, fallback.color_system.base),
                        accent=self._first_non_empty(parsed.color_system.accent, fallback.color_system.accent),
                        contamination=self._first_non_empty(
                            parsed.color_system.contamination,
                            fallback.color_system.contamination,
                        ),
                        dry_wet_shift=self._first_non_empty(
                            parsed.color_system.dry_wet_shift,
                            fallback.color_system.dry_wet_shift,
                        ),
                    ),
                    seasonal_state=SceneSeasonalState(
                        phase=self._first_non_empty(parsed.seasonal_state.phase, fallback.seasonal_state.phase),
                        visible_evidence=parsed.seasonal_state.visible_evidence
                        or fallback.seasonal_state.visible_evidence,
                    ),
                    micro_weather_signature=self._first_non_empty(
                        parsed.micro_weather_signature,
                        fallback.micro_weather_signature,
                    ),
                    surrounding_environment_200m=self._first_non_empty(
                        parsed.surrounding_environment_200m,
                        fallback.surrounding_environment_200m,
                    ),
                    sensory_layer=SceneSensoryLayer(
                        visual=self._first_non_empty(parsed.sensory_layer.visual, fallback.sensory_layer.visual),
                        audio=self._first_non_empty(parsed.sensory_layer.audio, fallback.sensory_layer.audio),
                        tactile=self._first_non_empty(parsed.sensory_layer.tactile, fallback.sensory_layer.tactile),
                        odor=self._first_non_empty(parsed.sensory_layer.odor, fallback.sensory_layer.odor),
                    ),
                    foreground_plan=self._first_non_empty(parsed.foreground_plan, fallback.foreground_plan),
                    midground_plan=self._first_non_empty(parsed.midground_plan, fallback.midground_plan),
                    background_plan=self._first_non_empty(parsed.background_plan, fallback.background_plan),
                    set_construction_recipe=SceneBuildRecipe(
                        practical_set_ratio=self._first_non_empty(
                            parsed.set_construction_recipe.practical_set_ratio,
                            fallback.set_construction_recipe.practical_set_ratio,
                        ),
                        location_dress_ratio=self._first_non_empty(
                            parsed.set_construction_recipe.location_dress_ratio,
                            fallback.set_construction_recipe.location_dress_ratio,
                        ),
                        digital_extension_ratio=self._first_non_empty(
                            parsed.set_construction_recipe.digital_extension_ratio,
                            fallback.set_construction_recipe.digital_extension_ratio,
                        ),
                        materials_and_process=parsed.set_construction_recipe.materials_and_process
                        or fallback.set_construction_recipe.materials_and_process,
                    ),
                    controllability_and_risks=parsed.controllability_and_risks or fallback.controllability_and_risks,
                    fallback_scene_strategy=self._first_non_empty(
                        parsed.fallback_scene_strategy,
                        fallback.fallback_scene_strategy,
                    ),
                    continuity_rules=parsed.continuity_rules or fallback.continuity_rules,
                    adaptive_modules=merged_modules,
                    observable_inventory=merged_observables,
                    source_refs=merged_source_refs,
                )
            )
        return out

    def _parse_color_system(self, raw: object) -> SceneColorSystem:
        if not isinstance(raw, dict):
            raw = {}
        return SceneColorSystem(
            base=self._first_non_empty(clean_text(str(raw.get("base") or "")), "neutral graphite base"),
            accent=self._first_non_empty(clean_text(str(raw.get("accent") or "")), "controlled cyan accent"),
            contamination=self._first_non_empty(
                clean_text(str(raw.get("contamination") or "")),
                "rust and sodium contamination along pressure contact points",
            ),
            dry_wet_shift=self._first_non_empty(
                clean_text(str(raw.get("dry_wet_shift") or "")),
                "dry matte at entry; wet reflective streaks at pressure and exit paths",
            ),
        )

    def _parse_seasonal_state(self, raw: object) -> SceneSeasonalState:
        if not isinstance(raw, dict):
            raw = {}
        visible = self._to_list(raw.get("visible_evidence"))
        if not visible:
            visible = [
                "edge vegetation and residue indicate ongoing seasonal transition",
                "surface moisture pattern shifts between entry-mid-exit timeline",
            ]
        return SceneSeasonalState(
            phase=self._first_non_empty(clean_text(str(raw.get("phase") or "")), "late season transition"),
            visible_evidence=visible,
        )

    def _parse_sensory_layer(self, raw: object) -> SceneSensoryLayer:
        if not isinstance(raw, dict):
            raw = {}
        return SceneSensoryLayer(
            visual=self._first_non_empty(clean_text(str(raw.get("visual") or "")), "visible stress lines and trace marks"),
            audio=self._first_non_empty(clean_text(str(raw.get("audio") or "")), "compressed ambient band with sharp transients"),
            tactile=self._first_non_empty(clean_text(str(raw.get("tactile") or "")), "surface temperature and friction shift"),
            odor=self._first_non_empty(clean_text(str(raw.get("odor") or "")), "mixed metallic, damp, and synthetic residue"),
        )

    def _parse_build_recipe(self, raw: object) -> SceneBuildRecipe:
        if not isinstance(raw, dict):
            raw = {}
        materials = self._to_list(raw.get("materials_and_process"))
        if not materials:
            materials = [
                "Practical hard surfaces with controlled wear map on interaction edges.",
                "Detachable pressure partitions for action escalation blocking.",
                "Targeted wet-down and residue pass tied to timeline continuity marks.",
            ]
        return SceneBuildRecipe(
            practical_set_ratio=self._first_non_empty(clean_text(str(raw.get("practical_set_ratio") or "")), "60%"),
            location_dress_ratio=self._first_non_empty(clean_text(str(raw.get("location_dress_ratio") or "")), "30%"),
            digital_extension_ratio=self._first_non_empty(clean_text(str(raw.get("digital_extension_ratio") or "")), "10%"),
            materials_and_process=materials,
        )

    def _parse_adaptive_modules(
        self,
        raw: object,
        *,
        scene_id: str,
        source_refs: Dict[str, List[str]],
    ) -> List[SceneAdaptiveModule]:
        if not isinstance(raw, list):
            return []
        out: List[SceneAdaptiveModule] = []
        default_refs = source_refs.get("adaptive_modules") or [f"MISSING_SOURCE: step12.step12_scene_skeleton_cards.{scene_id}"]
        for idx, item in enumerate(raw, start=1):
            if not isinstance(item, dict):
                continue
            out.append(
                SceneAdaptiveModule(
                    module_name=self._first_non_empty(
                        clean_text(str(item.get("module_name") or "")),
                        f"{scene_id}-adaptive-module-{idx:02d}",
                    ),
                    why_needed=self._first_non_empty(
                        clean_text(str(item.get("why_needed") or "")),
                        "Adaptive module required to keep scene-specific pressure cues observable.",
                    ),
                    observables=self._to_list(item.get("observables")),
                    construction_method=self._to_list(item.get("construction_method")),
                    constraints=self._to_list(item.get("constraints")),
                    source_refs=self._to_list(item.get("source_refs")) or list(default_refs),
                )
            )
        return out

    def _parse_observable_inventory(
        self,
        raw: object,
        *,
        scene_id: str,
        source_refs: Dict[str, List[str]],
    ) -> List[SceneObservableItem]:
        if not isinstance(raw, list):
            return []
        out: List[SceneObservableItem] = []
        default_refs = source_refs.get("observable_inventory") or [f"MISSING_SOURCE: step12.step12_scene_skeleton_cards.{scene_id}"]
        for idx, item in enumerate(raw, start=1):
            if not isinstance(item, dict):
                continue
            modality = self._normalize_modality(item.get("modality"))
            time_slice = self._normalize_time_slice(item.get("time_slice"))
            zone = self._normalize_zone(item.get("location_zone"))
            out.append(
                SceneObservableItem(
                    obs_id=self._first_non_empty(clean_text(str(item.get("obs_id") or "")), f"{scene_id}-OBS-{idx:02d}"),
                    modality=modality,
                    object_name=self._first_non_empty(clean_text(str(item.get("object_name") or "")), f"{zone} {modality} object"),
                    location_zone=zone,
                    time_slice=time_slice,
                    state=self._first_non_empty(clean_text(str(item.get("state") or "")), "observable baseline established"),
                    state_change=self._first_non_empty(
                        clean_text(str(item.get("state_change") or "")),
                        "state shifts under local pressure variation",
                    ),
                    evidence=self._first_non_empty(
                        clean_text(str(item.get("evidence") or "")),
                        "visible or audible trace confirms state change",
                    ),
                    capture_method=self._first_non_empty(
                        clean_text(str(item.get("capture_method") or "")),
                        "multi-angle practical capture with direct evidence framing",
                    ),
                    source_refs=self._to_list(item.get("source_refs")) or list(default_refs),
                )
            )
        return out

    def _fallback_color_system(self, *, emotion: Optional[SceneEmotionTemperatureRow]) -> SceneColorSystem:
        direction = clean_text(emotion.emotion_direction.value if emotion else "").lower()
        temperature = int(getattr(emotion, "emotion_temperature", 3) or 3)
        if direction in ("fear", "恐惧"):
            base, accent, contamination = "cold slate gray", "desaturated cyan", "oxidized orange trace"
        elif direction in ("anger", "愤怒"):
            base, accent, contamination = "dark iron gray", "oxide red", "charred black residue"
        elif direction in ("sadness", "悲伤"):
            base, accent, contamination = "dusty blue-gray", "muted amber", "damp brown streak"
        elif direction in ("hope", "希望"):
            base, accent, contamination = "neutral concrete", "soft warm white", "urban dust haze"
        elif direction in ("love", "爱"):
            base, accent, contamination = "warm taupe", "low-sat coral", "faded olive interference"
        elif direction in ("absurd", "荒诞"):
            base, accent, contamination = "asphalt gray", "acid green edge", "magenta spill artifact"
        elif direction in ("shame", "羞耻"):
            base, accent, contamination = "cold beige", "sickly yellow", "bruise purple shadow"
        else:
            base, accent, contamination = "graphite neutral", "controlled cool white", "rust-brown micro stain"

        if temperature >= 4:
            dry_wet = "entry remains matte; mid and exit surfaces turn reflective with tracked moisture and hand oil"
        elif temperature <= 2:
            dry_wet = "mostly dry matte with isolated wet seams near repeated contact points"
        else:
            dry_wet = "mixed matte-reflective transitions concentrated in pressure corridor"

        return SceneColorSystem(
            base=base,
            accent=accent,
            contamination=contamination,
            dry_wet_shift=dry_wet,
        )

    def _fallback_seasonal_state(self, *, emotion: Optional[SceneEmotionTemperatureRow]) -> SceneSeasonalState:
        temperature = int(getattr(emotion, "emotion_temperature", 3) or 3)
        if temperature >= 5:
            phase = "deep winter pressure front"
            evidence = [
                "air moisture condenses on metal edges and glass boundaries",
                "wind noise sharpens at transitions between enclosed and open pockets",
            ]
        elif temperature == 4:
            phase = "late autumn to early winter shift"
            evidence = [
                "dry debris and damp streaks coexist on floor and threshold lines",
                "surface color temperature drops toward blue-gray during escalation",
            ]
        elif temperature == 3:
            phase = "late summer fading toward autumn"
            evidence = [
                "heat residue remains on hard surfaces but airflow cools quickly",
                "dust accumulation is visible on low-touch vertical planes",
            ]
        else:
            phase = "early spring recovery period"
            evidence = [
                "ambient humidity rises in corners while center zones stay comparatively dry",
                "fresh material patches contrast with older weathered surfaces",
            ]
        return SceneSeasonalState(phase=phase, visible_evidence=evidence)

    def _fallback_sensory_layer(
        self,
        *,
        card: Step12SceneSkeletonCard,
        step10_card: Optional[SceneSkeletonCard],
        emotion: Optional[SceneEmotionTemperatureRow],
    ) -> SceneSensoryLayer:
        direction = clean_text(emotion.emotion_direction.value if emotion else "").lower()
        visual = self._join_non_empty(
            [
                "control lines, wear marks, and residue trajectories stay visible across all zones",
                self._first_non_empty(card.action_escalation, step10_card.action_escalation if step10_card else ""),
            ],
            sep="; ",
        )
        audio = self._join_non_empty(
            [
                "low-frequency room tone plus punctuated transients from movement and contact",
                "speech intelligibility varies with pressure escalation",
            ],
            sep="; ",
        )
        tactile = self._join_non_empty(
            [
                "hand-contact surfaces move from dry friction to slight drag and moisture",
                "air pressure and body temperature perception tighten near pressure zone",
            ],
            sep="; ",
        )
        odor = "metal, dust, damp concrete, and synthetic insulation"
        if direction in ("anger", "愤怒", "fear", "恐惧"):
            odor += "; sharp burnt-plastic spikes during escalation"
        return SceneSensoryLayer(visual=visual, audio=audio, tactile=tactile, odor=odor)

    def _fallback_build_recipe(self, *, overview: Optional[SceneOverviewMatrixRow]) -> SceneBuildRecipe:
        if overview and overview.is_climax_node:
            practical_ratio, location_ratio, digital_ratio = "70%", "20%", "10%"
        else:
            practical_ratio, location_ratio, digital_ratio = "60%", "30%", "10%"
        return SceneBuildRecipe(
            practical_set_ratio=practical_ratio,
            location_dress_ratio=location_ratio,
            digital_extension_ratio=digital_ratio,
            materials_and_process=[
                "Build practical hard surfaces with removable weathering layers for continuity resets.",
                "Use modular partitions to switch corridor width between probe and escalation beats.",
                "Apply directional wet-down maps tied to timeline state changes.",
                "Integrate practical fixtures that can shift dominance without relighting full set.",
                "Reserve digital extension for depth continuation and distant movement traces.",
            ],
        )

    def _build_observable_inventory(
        self,
        *,
        scene_id: str,
        card: Step12SceneSkeletonCard,
        step10_card: Optional[SceneSkeletonCard],
        source_refs: Dict[str, List[str]],
    ) -> List[SceneObservableItem]:
        items: List[SceneObservableItem] = []
        obs_index = 1
        evidence_seed = self._join_non_empty(
            [card.action_probe, card.action_escalation, card.action_commit_or_retreat],
            sep=" -> ",
        )
        timeline_state = {
            "entry": ("ordered but tense", "micro-disturbance begins at contact points"),
            "mid": ("compressed and unstable", "structural order degrades under active pressure"),
            "exit": ("residual and unresolved", "trace marks remain while movement paths split"),
        }
        visual_object = {
            "entry_zone": "threshold seam, door hardware, and control interface",
            "action_zone": "primary interaction table cluster and hand-contact surfaces",
            "pressure_zone": "narrow corridor and choke-point blocker objects",
            "exit_zone": "release path boundary and carry-out residue area",
        }
        capture_visual = {
            "entry_zone": "wide static frame plus threshold-mark inserts",
            "action_zone": "mid-shot with lateral move and contact-point inserts",
            "pressure_zone": "tight lens with compressed depth and edge-tracking pan",
            "exit_zone": "long lens pullback showing unresolved residue and movement split",
        }
        default_refs = source_refs.get("observable_inventory") or [f"MISSING_SOURCE: step12.step12_scene_skeleton_cards.{scene_id}"]

        for time_slice in TIME_SLICES:
            state, change = timeline_state.get(time_slice, ("observable", "state changes"))
            for zone in ZONE_ORDER:
                items.append(
                    SceneObservableItem(
                        obs_id=f"{scene_id}-OBS-{obs_index:02d}",
                        modality="visual",
                        object_name=visual_object.get(zone, f"{zone} visual surface"),
                        location_zone=zone,
                        time_slice=time_slice,
                        state=state,
                        state_change=change,
                        evidence=self._join_non_empty(
                            [evidence_seed, f"{time_slice} slice confirms {zone} geometry shift"],
                            sep="; ",
                        ),
                        capture_method=capture_visual.get(zone, "observational frame with evidence inserts"),
                        source_refs=list(default_refs),
                    )
                )
                obs_index += 1

        modality_matrix: List[Tuple[str, List[str], str]] = [
            (
                "audio",
                [
                    "ambient room tone and infrastructure hum",
                    "movement friction and object-impact transients",
                    "distant external feedback channel",
                ],
                "directional boom + plant mic + isolated ambience stem",
            ),
            (
                "tactile",
                [
                    "contact temperature on handles and edge rails",
                    "surface friction and vibration transfer under movement",
                    "air-pressure feel between open and compressed zones",
                ],
                "close contact insert + actor reaction benchmark",
            ),
            (
                "odor",
                [
                    "metal and damp residue blend",
                    "synthetic insulation and dust lift from active movement",
                    "detergent and stale air mismatch near exit path",
                ],
                "odor cue via actor response and material interaction trace",
            ),
            (
                "dynamic",
                [
                    "crowd and actor flow vectors through entry and action lines",
                    "line-of-sight occlusion changes during escalation",
                    "residual motion decay and consequence drift at exit",
                ],
                "overhead blocking map + moving witness markers",
            ),
        ]
        for modality, objects, capture in modality_matrix:
            for idx, time_slice in enumerate(TIME_SLICES):
                zone = ZONE_ORDER[(idx + 1) % len(ZONE_ORDER)]
                state, change = timeline_state.get(time_slice, ("observable", "state changes"))
                items.append(
                    SceneObservableItem(
                        obs_id=f"{scene_id}-OBS-{obs_index:02d}",
                        modality=modality,
                        object_name=objects[idx],
                        location_zone=zone,
                        time_slice=time_slice,
                        state=state,
                        state_change=change,
                        evidence=self._join_non_empty(
                            [
                                self._first_non_empty(card.result, step10_card.result if step10_card else ""),
                                f"{time_slice} {modality} cue tracks consequence pressure",
                            ],
                            sep="; ",
                        ),
                        capture_method=capture,
                        source_refs=list(default_refs),
                    )
                )
                obs_index += 1
        return items

    def _build_adaptive_modules(
        self,
        *,
        scene_id: str,
        card: Step12SceneSkeletonCard,
        observable_inventory: Sequence[SceneObservableItem],
        source_refs: Dict[str, List[str]],
    ) -> List[SceneAdaptiveModule]:
        default_refs = source_refs.get("adaptive_modules") or [f"MISSING_SOURCE: step12.step12_scene_skeleton_cards.{scene_id}"]
        entry_obs = [x.obs_id for x in observable_inventory if x.time_slice == "entry"][:4]
        mid_obs = [x.obs_id for x in observable_inventory if x.time_slice == "mid"][:4]
        exit_obs = [x.obs_id for x in observable_inventory if x.time_slice == "exit"][:4]
        all_obs = [x.obs_id for x in observable_inventory]
        modules = [
            SceneAdaptiveModule(
                module_name=f"{scene_id}-entry-threshold-control",
                why_needed="Stabilizes first-look power hierarchy and preserves entry pressure evidence.",
                observables=entry_obs or all_obs[:3],
                construction_method=[
                    "Install adjustable threshold blockers and directional wear-map overlays.",
                    "Pre-mark contact hotspots to guarantee repeatable evidence in coverage.",
                ],
                constraints=[
                    "Must not obstruct actor eyelines for first confrontation beat.",
                    "Reset marks between takes without changing baseline orientation.",
                ],
                source_refs=list(default_refs),
            ),
            SceneAdaptiveModule(
                module_name=f"{scene_id}-mid-pressure-compression",
                why_needed="Concentrates escalation into observable spatial and sensory compression.",
                observables=mid_obs or all_obs[3:7],
                construction_method=[
                    "Use modular corridor narrowing units and movable obstacle blocks.",
                    "Synchronize light spill and sound reflections with pressure escalation beat.",
                ],
                constraints=[
                    "Compression must remain safe for actor movement and camera retreat.",
                    "All modules must preserve continuity with entry and exit geometry.",
                ],
                source_refs=list(default_refs),
            ),
            SceneAdaptiveModule(
                module_name=f"{scene_id}-exit-aftershock-residue",
                why_needed="Makes consequence and unfinished debt visible after key choice.",
                observables=exit_obs or all_obs[-4:],
                construction_method=[
                    "Layer residual traces on exit path (moisture, displaced objects, disturbed sound bed).",
                    "Keep removable residue maps linked to timeline continuity chart.",
                ],
                constraints=[
                    "Residue must indicate change, not full reset.",
                    "Support quick fallback cleanup while preserving one core evidence trail.",
                ],
                source_refs=list(default_refs),
            ),
        ]
        if clean_text(card.theme_marker):
            modules.append(
                SceneAdaptiveModule(
                    module_name=f"{scene_id}-theme-resonance-surface",
                    why_needed="Embeds value conflict into visible environmental consequences.",
                    observables=all_obs[:2] + all_obs[-2:],
                    construction_method=[
                        "Assign one repeatable motif to each side of the value conflict.",
                        "Map motif degradation to escalation and final cost.",
                    ],
                    constraints=["Motif changes must stay observable without explanatory dialogue."],
                    source_refs=list(default_refs),
                )
            )
        return modules

    def _normalize_source_refs(self, raw: object, *, scene_id: str) -> Dict[str, List[str]]:
        out: Dict[str, List[str]] = {}
        raw_dict = raw if isinstance(raw, dict) else {}
        for key in STEP13_KEY_SOURCE_FIELDS:
            refs = self._to_list(raw_dict.get(key))
            if not refs:
                refs = [f"MISSING_SOURCE: {STEP13_REQUIRED_SOURCE_RULES[key][0]}.{scene_id}"]
            out[key] = refs
        return out

    def _merge_source_refs(
        self,
        *,
        parsed_refs: Dict[str, List[str]],
        fallback_refs: Dict[str, List[str]],
        scene_id: str,
    ) -> Dict[str, List[str]]:
        out: Dict[str, List[str]] = {}
        for key in STEP13_KEY_SOURCE_FIELDS:
            merged = unique_keep_order(list(parsed_refs.get(key) or []) + list(fallback_refs.get(key) or []))
            if not merged:
                merged = [f"MISSING_SOURCE: {STEP13_REQUIRED_SOURCE_RULES[key][0]}.{scene_id}"]
            out[key] = merged
        return out

    def _default_source_refs(
        self,
        *,
        scene_id: str,
        character_specs: Sequence[CharacterGenerationSpec],
        kip_id: str,
    ) -> Dict[str, List[str]]:
        character_refs = [f"step11.character_specs.{x.character_id}" for x in character_specs[:3]]
        out: Dict[str, List[str]] = {}
        for key, rules in STEP13_REQUIRED_SOURCE_RULES.items():
            refs: List[str] = []
            for rule in rules:
                if rule.endswith("character_specs"):
                    refs.extend(character_refs or ["MISSING_SOURCE: step11.character_specs"])
                    continue
                if rule.endswith("information_release_table") and clean_text(kip_id):
                    refs.append(f"{rule}.{kip_id}")
                    continue
                refs.append(f"{rule}.{scene_id}")
            out[key] = unique_keep_order(refs) or [f"MISSING_SOURCE: {rules[0]}.{scene_id}"]
        return out

    def _merge_observable_inventory(
        self,
        *,
        parsed_inventory: Sequence[SceneObservableItem],
        fallback_inventory: Sequence[SceneObservableItem],
    ) -> List[SceneObservableItem]:
        fallback_by_key = {self._obs_key(x): x for x in fallback_inventory}
        merged: Dict[Tuple[str, str, str], SceneObservableItem] = {}
        for item in parsed_inventory:
            key = self._obs_key(item)
            fb = fallback_by_key.get(key)
            if fb is None:
                merged[key] = item
                continue
            merged[key] = SceneObservableItem(
                obs_id=self._first_non_empty(item.obs_id, fb.obs_id),
                modality=self._normalize_modality(item.modality),
                object_name=self._first_non_empty(item.object_name, fb.object_name),
                location_zone=self._normalize_zone(item.location_zone),
                time_slice=self._normalize_time_slice(item.time_slice),
                state=self._first_non_empty(item.state, fb.state),
                state_change=self._first_non_empty(item.state_change, fb.state_change),
                evidence=self._first_non_empty(item.evidence, fb.evidence),
                capture_method=self._first_non_empty(item.capture_method, fb.capture_method),
                source_refs=unique_keep_order(list(item.source_refs) + list(fb.source_refs)),
            )
        for fb in fallback_inventory:
            key = self._obs_key(fb)
            if key not in merged:
                merged[key] = fb
        return sorted(merged.values(), key=lambda x: self._obs_sort_key(x.obs_id))

    def _merge_adaptive_modules(
        self,
        *,
        parsed_modules: Sequence[SceneAdaptiveModule],
        fallback_modules: Sequence[SceneAdaptiveModule],
        fallback_observables: Sequence[str],
    ) -> List[SceneAdaptiveModule]:
        module_map: Dict[str, SceneAdaptiveModule] = {}
        for module in fallback_modules:
            key = clean_text(module.module_name).lower()
            if key:
                module_map[key] = module
        for module in parsed_modules:
            key = clean_text(module.module_name).lower()
            if not key:
                continue
            fb = module_map.get(key)
            if fb is None:
                module_map[key] = SceneAdaptiveModule(
                    module_name=module.module_name,
                    why_needed=module.why_needed,
                    observables=module.observables or list(fallback_observables[:3]),
                    construction_method=module.construction_method,
                    constraints=module.constraints,
                    source_refs=module.source_refs,
                )
                continue
            module_map[key] = SceneAdaptiveModule(
                module_name=self._first_non_empty(module.module_name, fb.module_name),
                why_needed=self._first_non_empty(module.why_needed, fb.why_needed),
                observables=module.observables or fb.observables or list(fallback_observables[:3]),
                construction_method=module.construction_method or fb.construction_method,
                constraints=module.constraints or fb.constraints,
                source_refs=unique_keep_order(list(module.source_refs) + list(fb.source_refs)),
            )
        out = list(module_map.values())
        out.sort(key=lambda x: clean_text(x.module_name).lower())
        return out

    def _derive_scene_type_tags(self, *, scene_id: str, values: Sequence[str]) -> List[str]:
        tags: List[str] = [f"{scene_id.lower()}-environment"]
        for value in values:
            text = clean_text(value)
            if not text:
                continue
            slug = self._slug(text)
            if slug:
                tags.append(slug)
            for token in re.split(r"[^A-Za-z0-9]+", text):
                token = clean_text(token).lower()
                if len(token) >= 4:
                    tags.append(token)
            if any(x in text for x in ("会议", "board", "hearing", "tribunal")):
                tags.append("institutional-negotiation-space")
            if any(x in text for x in ("家", "家庭", "dining", "kitchen", "bedroom")):
                tags.append("domestic-pressure-space")
            if any(x in text for x in ("医院", "clinic", "ward", "icu")):
                tags.append("medical-fragility-space")
            if any(x in text for x in ("山", "森林", "峡谷", "coast", "harbor", "field")):
                tags.append("terrain-exposed-space")
            if any(x in text for x in ("车站", "站", "platform", "terminal", "transit")):
                tags.append("transit-threshold-space")
        return unique_keep_order(tags)[:10]

    def _slug(self, text: str) -> str:
        ascii_text = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
        if ascii_text:
            return ascii_text[:40]
        compact = re.sub(r"\s+", "", text)[:16]
        if compact:
            return f"scene-{compact}"
        return ""

    def _weather_from_emotion(self, emotion: Optional[SceneEmotionTemperatureRow]) -> str:
        temperature = int(getattr(emotion, "emotion_temperature", 3) or 3)
        direction = clean_text(emotion.emotion_direction.value if emotion else "").lower()
        if temperature >= 5:
            if direction in ("anger", "愤怒"):
                return "micro weather: gust front with dry particulate drift, heat pockets, and hard-edged shadows"
            return "micro weather: cold pressure front, intermittent wind shear, and high-contrast condensation"
        if temperature == 4:
            return "micro weather: unstable airflow with short damp bursts and fluctuating visibility"
        if temperature == 3:
            return "micro weather: steady airflow, moderate humidity, and localized temperature inversion"
        return "micro weather: calm baseline with soft haze and low-variance airflow"

    def _pick_kip_row(
        self,
        *,
        scene_id: str,
        card: Step12SceneSkeletonCard,
        information_release_table: Sequence[InformationReleaseRow],
    ) -> Optional[InformationReleaseRow]:
        if not information_release_table:
            return None
        kip_by_id = {clean_text(x.kip_id).upper(): x for x in information_release_table if clean_text(x.kip_id)}
        for probe in (card.kip_marker, card.theme_marker, card.scene_title):
            kip_id = self._extract_kip_id(probe)
            if kip_id and kip_id in kip_by_id:
                return kip_by_id[kip_id]
        idx = max(0, scene_id_key(scene_id) - 1)
        if idx < len(information_release_table):
            return information_release_table[idx]
        return information_release_table[0]

    @staticmethod
    def _extract_kip_id(text: str) -> str:
        cleaned = clean_text(text)
        match = re.search(r"(K\d+)", cleaned, flags=re.IGNORECASE)
        if not match:
            return ""
        return match.group(1).upper()

    @staticmethod
    def _obs_key(item: SceneObservableItem) -> Tuple[str, str, str]:
        return (
            clean_text(item.modality).lower(),
            clean_text(item.time_slice).lower(),
            clean_text(item.location_zone).lower(),
        )

    @staticmethod
    def _obs_sort_key(obs_id: str) -> int:
        match = re.search(r"(\d+)$", clean_text(obs_id))
        if not match:
            return 10**9
        try:
            return int(match.group(1))
        except Exception:
            return 10**9

    @staticmethod
    def _normalize_modality(raw: object) -> str:
        value = clean_text(str(raw)).lower()
        if value in MODALITIES:
            return value
        return "visual"

    @staticmethod
    def _normalize_time_slice(raw: object) -> str:
        value = clean_text(str(raw)).lower()
        if value in TIME_SLICES:
            return value
        return "mid"

    @staticmethod
    def _normalize_zone(raw: object) -> str:
        value = clean_text(str(raw)).lower()
        if value in ZONE_ORDER:
            return value
        return "action_zone"

    @staticmethod
    def _to_list(raw: object) -> List[str]:
        if isinstance(raw, list):
            return unique_keep_order([str(x) for x in raw if clean_text(str(x))])
        if isinstance(raw, str):
            text = clean_text(raw)
            if not text:
                return []
            parts = re.split(r"[;,/|]+", text)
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
