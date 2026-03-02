"""
Stage 8 pipeline: scene overview matrix + coupling calibration.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from ...models import (
    AmplifierUsageEntry,
    CausalChainNodeTable,
    CausalEdge,
    CharacterMatrixRole,
    ClimaxStructureConfirmation,
    CognitiveObjectEntry,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    EmotionTemperatureCurvePlan,
    EmotionTemperatureEntry,
    HighPressureLoadFixEntry,
    InfoMisalignmentDesignEntry,
    InformationKIP,
    InformationReleaseRow,
    InspirationAnalysis,
    IrreversibleNodeEntry,
    KIPQuestionMapRow,
    MisleadOverturnRow,
    PeakAlignmentReport,
    PhilosophicalPropositionCard,
    PressureRhythmPlan,
    RetreatContractionEntry,
    RetreatEmotionSyncEntry,
    SceneCausalCard,
    SceneConflictAxis,
    SceneConsequenceHook,
    SceneEmotionTemperatureRow,
    SceneIntensityScore,
    SceneMatrixRow,
    SceneOverviewMatrixRow,
    Step8SelfCheck,
    SublineReflow,
    ThemeCouplingNote,
)
from .calibration_builder import CouplingCalibrationBuilder
from .self_checker import CouplingCalibrationSelfChecker


@dataclass(frozen=True)
class Step8Artifacts:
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
    scene_overview_matrix: list[SceneOverviewMatrixRow]
    peak_alignment_report: Optional[PeakAlignmentReport]
    high_pressure_load_fixes: list[HighPressureLoadFixEntry]
    retreat_emotion_sync_records: list[RetreatEmotionSyncEntry]
    info_misalignment_design: list[InfoMisalignmentDesignEntry]
    theme_coupling_notes: list[ThemeCouplingNote]
    climax_structure_confirmation: Optional[ClimaxStructureConfirmation]
    self_check: Step8SelfCheck


class Stage8CouplingCalibrationPipeline:
    def __init__(
        self,
        *,
        builder: Optional[CouplingCalibrationBuilder] = None,
        self_checker: Optional[CouplingCalibrationSelfChecker] = None,
    ):
        self._builder = builder or CouplingCalibrationBuilder()
        self._self_checker = self_checker or CouplingCalibrationSelfChecker()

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
        emotion_rows: Sequence[SceneEmotionTemperatureRow],
        curve_plan: EmotionTemperatureCurvePlan,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Step8Artifacts:
        user_input = (user_input or "").strip()
        if not user_input:
            raise ValueError("user_input cannot be empty")

        (
            scene_overview_matrix,
            peak_alignment_report,
            high_pressure_load_fixes,
            retreat_emotion_sync_records,
            info_misalignment_design,
            theme_coupling_notes,
            climax_structure_confirmation,
        ) = self._builder.build(
            scenes=scenes,
            intensity_rows=intensity_rows,
            retreat_map=retreat_map,
            information_release_table=information_release_table,
            emotion_rows=emotion_rows,
            curve_plan=curve_plan,
            main_chain=main_chain,
            revision_notes=revision_notes,
        )

        self_check = self._self_checker.evaluate(
            scene_overview_matrix=scene_overview_matrix,
            peak_alignment_report=peak_alignment_report,
            high_pressure_load_fixes=high_pressure_load_fixes,
            retreat_emotion_sync_records=retreat_emotion_sync_records,
            info_misalignment_design=info_misalignment_design,
            theme_coupling_notes=theme_coupling_notes,
            climax_structure_confirmation=climax_structure_confirmation,
        )

        return Step8Artifacts(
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
            emotion_rows=list(emotion_rows),
            curve_plan=curve_plan,
            scene_overview_matrix=scene_overview_matrix,
            peak_alignment_report=peak_alignment_report,
            high_pressure_load_fixes=high_pressure_load_fixes,
            retreat_emotion_sync_records=retreat_emotion_sync_records,
            info_misalignment_design=info_misalignment_design,
            theme_coupling_notes=theme_coupling_notes,
            climax_structure_confirmation=climax_structure_confirmation,
            self_check=self_check,
        )

