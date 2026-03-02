"""
Stage 7 pipeline: information release -> emotion temperature curve.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Sequence

from ...models import (
    AmplifierUsageEntry,
    CausalChainNodeTable,
    CausalEdge,
    CharacterMatrixRole,
    CognitiveObjectEntry,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    EmotionTemperatureCurvePlan,
    EmotionTemperatureEntry,
    InformationKIP,
    InformationReleaseRow,
    InspirationAnalysis,
    IrreversibleNodeEntry,
    KIPQuestionMapRow,
    MisleadOverturnRow,
    PhilosophicalPropositionCard,
    PressureRhythmPlan,
    RetreatContractionEntry,
    SceneCausalCard,
    SceneConflictAxis,
    SceneConsequenceHook,
    SceneEmotionTemperatureRow,
    SceneIntensityScore,
    SceneMatrixRow,
    Step7SelfCheck,
    SublineReflow,
)
from .rhythm_designer import EmotionRhythmDesigner
from .self_checker import EmotionTemperatureSelfChecker
from .temperature_scorer import SceneEmotionTemperatureScorer
from .utils import clean_text


@dataclass(frozen=True)
class Step7Artifacts:
    user_input: str
    analysis: InspirationAnalysis
    card: PhilosophicalPropositionCard
    conflict_matrix: ConflictRealitySliceMatrix
    character_matrix: list[CharacterMatrixRole]
    dependency_arrows: list[DependencyArrow]
    axes: list[SceneConflictAxis]
    scenes: list[SceneMatrixRow]
    causal_cards: list[SceneCausalCard]
    hooks: list[SceneConsequenceHook]
    candidate_edges: list[CausalEdge]
    weak_edges: list[CausalEdge]
    main_chain: list[str]
    subline_reflows: list[SublineReflow]
    node_table: CausalChainNodeTable
    intensity_rows: list[SceneIntensityScore]
    retreat_map: list[RetreatContractionEntry]
    irreversible_nodes: list[IrreversibleNodeEntry]
    rhythm_plan: PressureRhythmPlan
    amplifier_log: list[AmplifierUsageEntry]
    emotion_map: list[EmotionTemperatureEntry]
    cognitive_objects: list[CognitiveObjectEntry]
    kips: list[InformationKIP]
    kip_question_map: list[KIPQuestionMapRow]
    information_release_table: list[InformationReleaseRow]
    mislead_overturn_map: list[MisleadOverturnRow]
    emotion_rows: list[SceneEmotionTemperatureRow]
    curve_plan: EmotionTemperatureCurvePlan
    self_check: Step7SelfCheck


class Stage7EmotionTemperaturePipeline:
    def __init__(
        self,
        *,
        scorer: Optional[SceneEmotionTemperatureScorer] = None,
        rhythm_designer: Optional[EmotionRhythmDesigner] = None,
        self_checker: Optional[EmotionTemperatureSelfChecker] = None,
    ):
        self._scorer = scorer or SceneEmotionTemperatureScorer()
        self._rhythm_designer = rhythm_designer or EmotionRhythmDesigner()
        self._self_checker = self_checker or EmotionTemperatureSelfChecker()

    def run(
        self,
        user_input: str,
        *,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        dependency_arrows: Sequence[DependencyArrow],
        axes: Sequence[SceneConflictAxis],
        scenes: Sequence[SceneMatrixRow],
        causal_cards: Sequence[SceneCausalCard],
        hooks: Sequence[SceneConsequenceHook],
        candidate_edges: Sequence[CausalEdge],
        weak_edges: Sequence[CausalEdge],
        main_chain: Sequence[str],
        subline_reflows: Sequence[SublineReflow],
        node_table: CausalChainNodeTable,
        intensity_rows: Sequence[SceneIntensityScore],
        retreat_map: Sequence[RetreatContractionEntry],
        irreversible_nodes: Sequence[IrreversibleNodeEntry],
        rhythm_plan: PressureRhythmPlan,
        amplifier_log: Sequence[AmplifierUsageEntry],
        emotion_map: Sequence[EmotionTemperatureEntry],
        cognitive_objects: Sequence[CognitiveObjectEntry],
        kips: Sequence[InformationKIP],
        kip_question_map: Sequence[KIPQuestionMapRow],
        information_release_table: Sequence[InformationReleaseRow],
        mislead_overturn_map: Sequence[MisleadOverturnRow],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Step7Artifacts:
        user_input = (user_input or "").strip()
        if not user_input:
            raise ValueError("user_input cannot be empty")

        rows = self._scorer.score(
            self._scene_payloads(
                scenes=scenes,
                intensity_rows=intensity_rows,
                information_release_table=information_release_table,
                main_chain=main_chain,
            ),
            revision_notes=revision_notes,
        )
        curve_plan = self._rhythm_designer.design(rows=rows, revision_notes=revision_notes)
        if not curve_plan:
            curve_plan = EmotionTemperatureCurvePlan(
                opening_emotion="",
                ending_emotion="",
                echo_note="",
                reversal_points=[],
                empathy_peak_scene="",
                cold_burst_scenes=[],
                numb_segment_notes=[],
                rhythm_explanation="",
            )

        self_check = self._self_checker.evaluate(rows=rows, curve_plan=curve_plan)

        return Step7Artifacts(
            user_input=user_input,
            analysis=analysis,
            card=card,
            conflict_matrix=conflict_matrix,
            character_matrix=list(character_matrix),
            dependency_arrows=list(dependency_arrows),
            axes=list(axes),
            scenes=list(scenes),
            causal_cards=list(causal_cards),
            hooks=list(hooks),
            candidate_edges=list(candidate_edges),
            weak_edges=list(weak_edges),
            main_chain=list(main_chain),
            subline_reflows=list(subline_reflows),
            node_table=node_table,
            intensity_rows=list(intensity_rows),
            retreat_map=list(retreat_map),
            irreversible_nodes=list(irreversible_nodes),
            rhythm_plan=rhythm_plan,
            amplifier_log=list(amplifier_log),
            emotion_map=list(emotion_map),
            cognitive_objects=list(cognitive_objects),
            kips=list(kips),
            kip_question_map=list(kip_question_map),
            information_release_table=list(information_release_table),
            mislead_overturn_map=list(mislead_overturn_map),
            emotion_rows=rows,
            curve_plan=curve_plan,
            self_check=self_check,
        )

    @staticmethod
    def _scene_payloads(
        *,
        scenes: Sequence[SceneMatrixRow],
        intensity_rows: Sequence[SceneIntensityScore],
        information_release_table: Sequence[InformationReleaseRow],
        main_chain: Sequence[str],
    ) -> list[dict]:
        scene_map: Dict[str, SceneMatrixRow] = {clean_text(s.scene_id): s for s in scenes if clean_text(s.scene_id)}
        intensity_map: Dict[str, SceneIntensityScore] = {clean_text(r.scene_id): r for r in intensity_rows if clean_text(r.scene_id)}

        ordered_scene_ids: list[str] = []
        for sid in main_chain:
            key = clean_text(sid)
            if key in scene_map and key not in ordered_scene_ids:
                ordered_scene_ids.append(key)
        if not ordered_scene_ids:
            ordered_scene_ids = [clean_text(s.scene_id) for s in scenes if clean_text(s.scene_id)]

        question_glimpse = [
            clean_text(row.audience_question)
            for row in information_release_table
            if clean_text(row.audience_question)
        ][:5]

        payloads: list[dict] = []
        for sid in ordered_scene_ids:
            scene = scene_map.get(sid)
            intensity = intensity_map.get(sid)
            payloads.append(
                {
                    "scene_id": sid,
                    "intensity_level": int(scene.escalation_level) if scene else 3,
                    "combined_intensity": int(intensity.combined_score) if intensity else 0,
                    "scene_goal": clean_text(scene.scene_goal if scene else ""),
                    "time_pressure": clean_text(scene.time_pressure if scene else ""),
                    "surface_action": clean_text(scene.surface_action if scene else ""),
                    "deep_choice": clean_text(scene.deep_choice if scene else ""),
                    "cost_a": clean_text(scene.cost_a if scene else ""),
                    "cost_b": clean_text(scene.cost_b if scene else ""),
                    "info_rearrangement": clean_text(scene.info_rearrangement if scene else ""),
                    "power_shift": clean_text(scene.power_shift if scene else ""),
                    "audience_question_glimpse": list(question_glimpse),
                }
            )
        return payloads
