"""
Stage 6 pipeline: pressure blueprint -> information-release table.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from ...models import (
    AmplifierUsageEntry,
    CausalChainNodeTable,
    CausalEdge,
    CharacterMatrixRole,
    CognitiveObjectEntry,
    ConflictRealitySliceMatrix,
    DependencyArrow,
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
    SceneIntensityScore,
    SceneMatrixRow,
    Step6SelfCheck,
    SublineReflow,
)
from .info_table_builder import InformationReleaseTableBuilder
from .kip_extractor import InformationKIPExtractor
from .self_checker import InformationReleaseSelfChecker


@dataclass(frozen=True)
class Step6Artifacts:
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
    self_check: Step6SelfCheck


class Stage6InformationReleasePipeline:
    def __init__(
        self,
        *,
        kip_extractor: Optional[InformationKIPExtractor] = None,
        table_builder: Optional[InformationReleaseTableBuilder] = None,
        self_checker: Optional[InformationReleaseSelfChecker] = None,
    ):
        self._kip_extractor = kip_extractor or InformationKIPExtractor()
        self._table_builder = table_builder or InformationReleaseTableBuilder()
        self._self_checker = self_checker or InformationReleaseSelfChecker()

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
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Step6Artifacts:
        user_input = (user_input or "").strip()
        if not user_input:
            raise ValueError("user_input cannot be empty")

        extraction = self._kip_extractor.extract(
            user_input=user_input,
            analysis=analysis,
            card=card,
            conflict_matrix=conflict_matrix,
            character_matrix=character_matrix,
            axes=axes,
            scenes=scenes,
            intensity_rows=intensity_rows,
            main_chain=main_chain,
            revision_notes=revision_notes,
        )
        rows, question_map, mislead_map = self._table_builder.build(
            kips=extraction.kips,
            scenes=scenes,
            intensity_rows=intensity_rows,
            main_chain=main_chain,
            revision_notes=revision_notes,
        )
        self_check = self._self_checker.evaluate(rows=rows)

        return Step6Artifacts(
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
            cognitive_objects=extraction.cognitive_objects,
            kips=extraction.kips,
            kip_question_map=question_map,
            information_release_table=rows,
            mislead_overturn_map=mislead_map,
            self_check=self_check,
        )

