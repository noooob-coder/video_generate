"""
Stage 10 pipeline: scene-writing skeleton cards.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from ...core.runtime_flags import build_bypassed_self_check, should_disable_step10_pressure_test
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
    ExpressionConsistencyReport,
    GlobalExpressionRules,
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
    SceneExpressionSheetRow,
    SceneIntensityScore,
    SceneMatrixRow,
    SceneOverviewMatrixRow,
    SceneSkeletonCard,
    SceneSkeletonChainReport,
    SegmentExpressionStrategyRow,
    Step10PressureSelfCheck,
    Step10PressureTestReport,
    Step10SelfCheck,
    SublineReflow,
    ThemeCouplingNote,
)
from .pressure_self_checker import ScenePressureSelfChecker
from .pressure_tester import ScenePressureTester
from .self_checker import SceneSkeletonSelfChecker
from .skeleton_builder import SceneSkeletonBuilder


@dataclass(frozen=True)
class Step10Artifacts:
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
    global_expression_rules: Optional[GlobalExpressionRules]
    segment_expression_strategies: list[SegmentExpressionStrategyRow]
    scene_expression_sheets: list[SceneExpressionSheetRow]
    consistency_report: Optional[ExpressionConsistencyReport]
    scene_skeleton_cards: list[SceneSkeletonCard]
    chain_check_report: Optional[SceneSkeletonChainReport]
    pressure_test_report: Optional[Step10PressureTestReport]
    self_check: Step10SelfCheck
    pressure_self_check: Step10PressureSelfCheck


class Stage10SceneWritingPipeline:
    def __init__(
        self,
        *,
        builder: Optional[SceneSkeletonBuilder] = None,
        pressure_tester: Optional[ScenePressureTester] = None,
        self_checker: Optional[SceneSkeletonSelfChecker] = None,
        pressure_self_checker: Optional[ScenePressureSelfChecker] = None,
    ):
        self._builder = builder or SceneSkeletonBuilder()
        self._pressure_tester = pressure_tester or ScenePressureTester()
        self._self_checker = self_checker or SceneSkeletonSelfChecker()
        self._pressure_self_checker = pressure_self_checker or ScenePressureSelfChecker()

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
        scene_overview_matrix: Sequence[SceneOverviewMatrixRow],
        peak_alignment_report: Optional[PeakAlignmentReport],
        high_pressure_load_fixes: Sequence[HighPressureLoadFixEntry],
        retreat_emotion_sync_records: Sequence[RetreatEmotionSyncEntry],
        info_misalignment_design: Sequence[InfoMisalignmentDesignEntry],
        theme_coupling_notes: Sequence[ThemeCouplingNote],
        climax_structure_confirmation: Optional[ClimaxStructureConfirmation],
        global_expression_rules: Optional[GlobalExpressionRules],
        segment_expression_strategies: Sequence[SegmentExpressionStrategyRow],
        scene_expression_sheets: Sequence[SceneExpressionSheetRow],
        consistency_report: Optional[ExpressionConsistencyReport],
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Step10Artifacts:
        user_input = (user_input or "").strip()
        if not user_input:
            raise ValueError("user_input cannot be empty")

        scene_cards, chain_report = self._builder.build(
            scenes=scenes,
            hooks=hooks,
            main_chain=main_chain,
            intensity_rows=intensity_rows,
            retreat_map=retreat_map,
            information_release_table=information_release_table,
            emotion_rows=emotion_rows,
            scene_overview_matrix=scene_overview_matrix,
            global_expression_rules=global_expression_rules,
            segment_expression_strategies=segment_expression_strategies,
            scene_expression_sheets=scene_expression_sheets,
            revision_notes=revision_notes,
        )

        self_check = self._self_checker.evaluate(
            scene_cards=scene_cards,
            chain_report=chain_report,
        )
        if should_disable_step10_pressure_test():
            pressure_test_report = None
            pressure_self_check = build_bypassed_self_check(
                Step10PressureSelfCheck,
                note="Production mode: Step10 pressure test skipped.",
            )
        else:
            pressure_test_report = self._pressure_tester.build(
                scene_cards=scene_cards,
                intensity_rows=intensity_rows,
                retreat_map=retreat_map,
                emotion_rows=emotion_rows,
                information_release_table=information_release_table,
                theme_coupling_notes=theme_coupling_notes,
                main_chain=main_chain,
                chain_check_report=chain_report,
                revision_notes=revision_notes,
            )
            pressure_self_check = self._pressure_self_checker.evaluate(
                pressure_test_report=pressure_test_report,
            )

        return Step10Artifacts(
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
            scene_overview_matrix=list(scene_overview_matrix),
            peak_alignment_report=peak_alignment_report,
            high_pressure_load_fixes=list(high_pressure_load_fixes),
            retreat_emotion_sync_records=list(retreat_emotion_sync_records),
            info_misalignment_design=list(info_misalignment_design),
            theme_coupling_notes=list(theme_coupling_notes),
            climax_structure_confirmation=climax_structure_confirmation,
            global_expression_rules=global_expression_rules,
            segment_expression_strategies=list(segment_expression_strategies),
            scene_expression_sheets=list(scene_expression_sheets),
            consistency_report=consistency_report,
            scene_skeleton_cards=scene_cards,
            chain_check_report=chain_report,
            pressure_test_report=pressure_test_report,
            self_check=self_check,
            pressure_self_check=pressure_self_check,
        )
