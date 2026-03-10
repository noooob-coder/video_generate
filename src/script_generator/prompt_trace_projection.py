"""
Prompt payload projections for staged trace consumption.

These helpers keep trace completeness intact while reducing the amount of
upstream data injected into later-step prompts.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from ..models import (
    CharacterGenerationSpec,
    CharacterSpecModule,
    ConflictRealitySliceMatrix,
    GlobalExpressionRules,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    PressureRhythmPlan,
    SceneObservableItem,
    Step10PressureTestReport,
    Step12SceneSkeletonCard,
    Step13SceneEnvironmentSpec,
)


def compact_step1_core(
    *,
    analysis: InspirationAnalysis,
    card: PhilosophicalPropositionCard,
    conflict_matrix: Optional[ConflictRealitySliceMatrix] = None,
    max_conflict_rows: int = 4,
    max_container_samples: int = 3,
) -> dict:
    return {
        "inspiration_type": analysis.inspiration_type,
        "core_value": analysis.core_value,
        "key_themes": list(analysis.key_themes)[:8],
        "assertion": card.assertion,
        "counter_assertion": card.counter_assertion,
        "dilemma": card.dilemma,
        "dramatic_question": card.dramatic_question,
        "theme_keywords": list(card.theme_keywords)[:8],
        "conflict_matrix_focus": _compact_conflict_matrix_focus(
            conflict_matrix=conflict_matrix,
            max_rows=max_conflict_rows,
            max_container_samples=max_container_samples,
        ),
    }


def compact_global_expression_rules(rules: Optional[GlobalExpressionRules]) -> Optional[dict]:
    if rules is None:
        return None
    return {
        "lead_type": rules.lead_type.value,
        "lead_statement": rules.lead_statement,
        "expression_priority_stack": list(rules.expression_priority_stack)[:4],
        "priority_enforcement_rule": rules.priority_enforcement_rule,
        "information_carrier_strategy": rules.information_carrier_strategy,
        "emotion_syntax_rules": list(rules.emotion_syntax_rules)[:3],
        "theme_presentation_strategy": rules.theme_presentation_strategy,
        "direct_proposition_allowance": rules.direct_proposition_allowance,
    }


def compact_pressure_summary(report: Optional[Step10PressureTestReport]) -> Optional[dict]:
    if report is None:
        return None
    return {
        "overall_deformation_risk": report.overall_deformation_risk,
        "has_mid_section_collapse": report.has_mid_section_collapse,
        "has_early_climax": report.has_early_climax,
        "has_post_climax_no_aftershock": report.has_post_climax_no_aftershock,
        "has_dialogue_dilution": report.has_dialogue_dilution,
        "has_continuous_high_temp_numbness": report.has_continuous_high_temp_numbness,
        "has_expository_segments": report.has_expository_segments,
        "has_high_pressure_info_overload": report.has_high_pressure_info_overload,
        "has_duplicate_revelations": report.has_duplicate_revelations,
        "theme_action_expression_ok": report.theme_action_expression_ok,
        "has_preachy_dialogue": report.has_preachy_dialogue,
        "ending_rewrites_opening": report.ending_rewrites_opening,
        "mandatory_fix_actions": list(report.mandatory_fix_actions)[:8],
    }


def compact_rhythm_plan(plan: PressureRhythmPlan) -> dict:
    return {
        "phase_one_scenes": list(plan.phase_one_scenes),
        "phase_two_scenes": list(plan.phase_two_scenes),
        "phase_three_scenes": list(plan.phase_three_scenes),
        "fake_climax_scene": plan.fake_climax_scene,
        "true_climax_scene": plan.true_climax_scene,
        "buffer_scenes": list(plan.buffer_scenes),
        "explanation": plan.explanation,
    }


def compact_character_spec_for_environment(spec: CharacterGenerationSpec) -> dict:
    return {
        "character_id": spec.character_id,
        "entity_name": spec.entity_name,
        "entity_type": spec.entity_type,
        "profile_mode": spec.profile_mode.value,
        "identity_summary": spec.identity_summary,
        "visual_presence": {
            "wardrobe": _module_brief(spec, "06_wardrobe_system"),
            "props": _module_brief(spec, "07_prop_system"),
            "body_language": _module_brief(spec, "08_body_language"),
        },
        "anchor_from_steps": list(spec.anchor_from_steps)[:6],
    }


def compact_character_spec_for_dialogue(spec: CharacterGenerationSpec) -> dict:
    return {
        "character_id": spec.character_id,
        "entity_name": spec.entity_name,
        "entity_type": spec.entity_type,
        "profile_mode": spec.profile_mode.value,
        "identity_summary": spec.identity_summary,
        "dialogue_profile": {
            "voice": _module_brief(spec, "09_voice_speech"),
            "pressure_tells": _module_brief(spec, "08_body_language"),
            "psychology": _module_brief(spec, "10_psychology_engine"),
            "relationships": _module_brief(spec, "11_relationship_vectors"),
        },
        "anchor_from_steps": list(spec.anchor_from_steps)[:6],
    }


def compact_step12_card_for_environment(card: Step12SceneSkeletonCard) -> dict:
    return {
        "scene_id": card.scene_id,
        "scene_title": card.scene_title,
        "participants": list(card.participants),
        "entry_point": card.entry_point,
        "target_and_resistance": card.target_and_resistance,
        "action_escalation": card.action_escalation,
        "action_commit_or_retreat": card.action_commit_or_retreat,
        "result": card.result,
        "hook": card.hook,
        "kip_marker": card.kip_marker,
        "emotion_marker": card.emotion_marker,
        "theme_marker": card.theme_marker,
        "source_anchor_bundle": {
            "scene_identity": _source_ref_head(card.source_refs, "entry_point", 2),
            "structure": _source_ref_head(card.source_refs, "target_and_resistance", 3),
            "result": _source_ref_head(card.source_refs, "result", 2),
            "theme": _source_ref_head(card.source_refs, "theme_marker", 2),
        },
    }


def compact_step12_card_for_dialogue(card: Step12SceneSkeletonCard) -> dict:
    return {
        "scene_id": card.scene_id,
        "scene_title": card.scene_title,
        "participants": list(card.participants),
        "entry_point": card.entry_point,
        "target_and_resistance": card.target_and_resistance,
        "action_probe": card.action_probe,
        "action_escalation": card.action_escalation,
        "action_commit_or_retreat": card.action_commit_or_retreat,
        "key_choice": card.key_choice,
        "option_a": card.option_a,
        "option_b": card.option_b,
        "cost_a": card.cost_a,
        "cost_b": card.cost_b,
        "result": card.result,
        "cost": card.cost,
        "hook": card.hook,
        "kip_marker": card.kip_marker,
        "emotion_marker": card.emotion_marker,
        "theme_marker": card.theme_marker,
        "source_anchor_bundle": {
            "scene_goal": _source_ref_head(card.source_refs, "target_and_resistance", 3),
            "hook": _source_ref_head(card.source_refs, "hook", 3),
        },
    }


def compact_step13_environment_for_dialogue(spec: Step13SceneEnvironmentSpec) -> dict:
    return {
        "scene_id": spec.scene_id,
        "scene_identity": spec.scene_identity,
        "morphology_profile": spec.morphology_profile,
        "sensory_layer": {
            "visual": spec.sensory_layer.visual,
            "audio": spec.sensory_layer.audio,
            "tactile": spec.sensory_layer.tactile,
        },
        "foreground_plan": spec.foreground_plan,
        "midground_plan": spec.midground_plan,
        "observable_focus": [_compact_observable_item(x) for x in list(spec.observable_inventory)[:3]],
        "controllability_and_risks": list(spec.controllability_and_risks)[:3],
        "source_anchor_bundle": {
            "environment": _source_ref_head(spec.source_refs, "scene_identity", 2),
            "observables": _source_ref_head(spec.source_refs, "observable_inventory", 2),
        },
    }


def _compact_conflict_matrix_focus(
    *,
    conflict_matrix: Optional[ConflictRealitySliceMatrix],
    max_rows: int,
    max_container_samples: int,
) -> List[dict]:
    if conflict_matrix is None:
        return []
    rows: List[dict] = []
    for row in list(conflict_matrix.rows)[:max_rows]:
        container_samples = []
        for container, text in list((row.scenes_by_container or {}).items())[:max_container_samples]:
            container_samples.append(
                {
                    "container": container,
                    "slice": text,
                }
            )
        rows.append(
            {
                "value_conflict": row.value_conflict,
                "container_samples": container_samples,
            }
        )
    return rows


def _module_brief(spec: CharacterGenerationSpec, module_code: str, limit: int = 2) -> List[str]:
    module = _module_map(spec).get(module_code)
    if module is None:
        return []
    values = list(module.executable_details)[:limit]
    if not values:
        values = list(module.observable_interaction)[:limit]
    if not values:
        values = list(module.observable_visual)[:limit]
    return values


def _module_map(spec: CharacterGenerationSpec) -> Dict[str, CharacterSpecModule]:
    return {module.module_code: module for module in spec.modules}


def _source_ref_head(source_refs: Dict[str, List[str]], key: str, limit: int) -> List[str]:
    values = list(source_refs.get(key) or [])
    return values[:limit]


def _compact_observable_item(item: SceneObservableItem) -> dict:
    return {
        "obs_id": item.obs_id,
        "modality": item.modality,
        "object_name": item.object_name,
        "location_zone": item.location_zone,
        "time_slice": item.time_slice,
        "state_change": item.state_change,
        "capture_method": item.capture_method,
    }
