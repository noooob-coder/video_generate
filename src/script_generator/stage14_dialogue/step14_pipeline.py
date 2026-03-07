"""
Stage 14 pipeline: scene-level dialogue orchestration.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from ...models import (
    AmplifierUsageEntry,
    CausalChainNodeTable,
    CausalEdge,
    CharacterGenerationSpec,
    CharacterMatrixRole,
    ClimaxStructureConfirmation,
    CognitiveObjectEntry,
    ConflictRealitySliceMatrix,
    CrossStageBindingReport,
    DependencyArrow,
    DialoguePlanMatrixRow,
    DialogueRewriteAction,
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
    LineSourceMapRow,
    MisleadOverturnRow,
    PeakAlignmentReport,
    PhilosophicalPropositionCard,
    PressureRhythmPlan,
    RetreatContractionEntry,
    RetreatEmotionSyncEntry,
    SceneCausalCard,
    SceneConflictAxis,
    SceneConsequenceHook,
    SceneDialogueCard,
    SceneEmotionTemperatureRow,
    SceneExpressionSheetRow,
    SceneIntensityScore,
    SceneMatrixRow,
    SceneOverviewMatrixRow,
    SceneSkeletonCard,
    SceneSkeletonChainReport,
    SegmentExpressionStrategyRow,
    Step10GateReport,
    Step10PressureSelfCheck,
    Step10PressureTestReport,
    Step10SelfCheck,
    Step11SelfCheck,
    Step12SceneSkeletonCard,
    Step12SelfCheck,
    Step13SceneEnvironmentSpec,
    Step13SelfCheck,
    Step14SelfCheck,
    SublineReflow,
    ThemeCouplingNote,
)
from .builder import Step14BuilderOutput, Step14DialogueBuilder
from .self_checker import Step14DialogueSelfChecker


@dataclass(frozen=True)
class Step14Artifacts:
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
    step10_self_check: Step10SelfCheck
    pressure_self_check: Step10PressureSelfCheck
    character_specs: list[CharacterGenerationSpec]
    step11_self_check: Step11SelfCheck
    step12_scene_skeleton_cards: list[Step12SceneSkeletonCard]
    step12_self_check: Step12SelfCheck
    step13_scene_environment_specs: list[Step13SceneEnvironmentSpec]
    step13_self_check: Step13SelfCheck
    dialogue_plan_matrix: list[DialoguePlanMatrixRow]
    scene_dialogue_cards: list[SceneDialogueCard]
    line_source_map: list[LineSourceMapRow]
    cross_stage_binding_report: CrossStageBindingReport
    step10_gate_report: Step10GateReport
    targeted_rewrite_actions: list[DialogueRewriteAction]
    self_check: Step14SelfCheck


class Stage14DialoguePipeline:
    """Build Step14 dialogue orchestration artifacts and model self-check."""

    def __init__(
        self,
        *,
        builder: Optional[Step14DialogueBuilder] = None,
        self_checker: Optional[Step14DialogueSelfChecker] = None,
    ):
        self._builder = builder or Step14DialogueBuilder()
        self._self_checker = self_checker or Step14DialogueSelfChecker()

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
        scene_skeleton_cards: Sequence[SceneSkeletonCard],
        chain_check_report: Optional[SceneSkeletonChainReport],
        pressure_test_report: Optional[Step10PressureTestReport],
        step10_self_check: Step10SelfCheck,
        pressure_self_check: Step10PressureSelfCheck,
        character_specs: Sequence[CharacterGenerationSpec],
        step11_self_check: Step11SelfCheck,
        step12_scene_skeleton_cards: Sequence[Step12SceneSkeletonCard],
        step12_self_check: Step12SelfCheck,
        step13_scene_environment_specs: Sequence[Step13SceneEnvironmentSpec],
        step13_self_check: Step13SelfCheck,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Step14Artifacts:
        user_input = (user_input or "").strip()
        if not user_input:
            raise ValueError("user_input cannot be empty")

        built: Step14BuilderOutput = self._builder.build(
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
            step13_scene_environment_specs=step13_scene_environment_specs,
            revision_notes=revision_notes,
        )
        expected_scene_ids = [x.scene_id for x in step12_scene_skeleton_cards]
        self_check = self._self_checker.evaluate(
            dialogue_plan_matrix=built.dialogue_plan_matrix,
            scene_dialogue_cards=built.scene_dialogue_cards,
            line_source_map=built.line_source_map,
            cross_stage_binding_report=built.cross_stage_binding_report,
            step10_gate_report=built.step10_gate_report,
            targeted_rewrite_actions=built.targeted_rewrite_actions,
            expected_scene_ids=expected_scene_ids,
        )

        return Step14Artifacts(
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
            scene_skeleton_cards=list(scene_skeleton_cards),
            chain_check_report=chain_check_report,
            pressure_test_report=pressure_test_report,
            step10_self_check=step10_self_check,
            pressure_self_check=pressure_self_check,
            character_specs=list(character_specs),
            step11_self_check=step11_self_check,
            step12_scene_skeleton_cards=list(step12_scene_skeleton_cards),
            step12_self_check=step12_self_check,
            step13_scene_environment_specs=list(step13_scene_environment_specs),
            step13_self_check=step13_self_check,
            dialogue_plan_matrix=list(built.dialogue_plan_matrix),
            scene_dialogue_cards=list(built.scene_dialogue_cards),
            line_source_map=list(built.line_source_map),
            cross_stage_binding_report=built.cross_stage_binding_report,
            step10_gate_report=built.step10_gate_report,
            targeted_rewrite_actions=list(built.targeted_rewrite_actions),
            self_check=self_check,
        )

