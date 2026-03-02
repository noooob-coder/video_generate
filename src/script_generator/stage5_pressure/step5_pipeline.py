"""
Stage 5 pipeline: causal chain -> pressure blueprint.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from ...models import (
    AmplifierUsageEntry,
    CausalChainNodeTable,
    CausalEdge,
    CharacterMatrixRole,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    EmotionTemperatureEntry,
    InspirationAnalysis,
    IrreversibleNodeEntry,
    PhilosophicalPropositionCard,
    PressureRhythmPlan,
    RetreatContractionEntry,
    SceneCausalCard,
    SceneConflictAxis,
    SceneConsequenceHook,
    SceneIntensityScore,
    SceneMatrixRow,
    Step5SelfCheck,
    SublineReflow,
)
from .intensity_builder import PressureCurveBuilder
from .node_designer import IrreversibleNodeDesigner
from .retreat_mapper import RetreatContractionMapper
from .rhythm_designer import PressureRhythmDesigner
from .self_checker import PressureBlueprintSelfChecker


@dataclass(frozen=True)
class Step5Artifacts:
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
    self_check: Step5SelfCheck


class Stage5PressurePipeline:
    def __init__(
        self,
        *,
        intensity_builder: Optional[PressureCurveBuilder] = None,
        retreat_mapper: Optional[RetreatContractionMapper] = None,
        node_designer: Optional[IrreversibleNodeDesigner] = None,
        rhythm_designer: Optional[PressureRhythmDesigner] = None,
        self_checker: Optional[PressureBlueprintSelfChecker] = None,
    ):
        self._intensity_builder = intensity_builder or PressureCurveBuilder()
        self._retreat_mapper = retreat_mapper or RetreatContractionMapper()
        self._node_designer = node_designer or IrreversibleNodeDesigner()
        self._rhythm_designer = rhythm_designer or PressureRhythmDesigner()
        self._self_checker = self_checker or PressureBlueprintSelfChecker()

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
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Step5Artifacts:
        user_input = (user_input or "").strip()
        if not user_input:
            raise ValueError("user_input cannot be empty")

        intensity_rows = self._intensity_builder.build(
            main_chain=main_chain,
            scenes=scenes,
            revision_notes=revision_notes,
        )
        retreat_map = self._retreat_mapper.build(
            intensity_rows=intensity_rows,
            scenes=scenes,
            hooks=hooks,
            revision_notes=revision_notes,
        )
        irreversible_nodes = self._node_designer.build(
            intensity_rows=intensity_rows,
            scenes=scenes,
            step4_node_table=node_table,
        )
        rhythm_plan, amplifier_log, emotion_map = self._rhythm_designer.build(
            intensity_rows=intensity_rows,
            scenes=scenes,
            revision_notes=revision_notes,
        )
        self_check = self._self_checker.evaluate(
            intensity_rows=intensity_rows,
            retreat_map=retreat_map,
            irreversible_nodes=irreversible_nodes,
            rhythm_plan=rhythm_plan,
            amplifier_log=amplifier_log,
            emotion_map=emotion_map,
        )

        return Step5Artifacts(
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
            intensity_rows=intensity_rows,
            retreat_map=retreat_map,
            irreversible_nodes=irreversible_nodes,
            rhythm_plan=rhythm_plan,
            amplifier_log=amplifier_log,
            emotion_map=emotion_map,
            self_check=self_check,
        )
