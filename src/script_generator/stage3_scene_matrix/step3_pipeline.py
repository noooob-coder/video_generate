"""
Stage 3 pipeline: character matrix -> scene matrix.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from ...models import (
    CharacterMatrixRole,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    SceneConflictAxis,
    SceneMatrixRow,
    Step3SelfCheck,
)
from .axis_extractor import SceneConflictAxisExtractor
from .matrix_builder import SceneMatrixBuilder
from .self_checker import SceneMatrixSelfChecker


@dataclass(frozen=True)
class Step3Artifacts:
    user_input: str
    analysis: InspirationAnalysis
    card: PhilosophicalPropositionCard
    conflict_matrix: ConflictRealitySliceMatrix
    character_matrix: list[CharacterMatrixRole]
    dependency_arrows: list[DependencyArrow]
    axes: list[SceneConflictAxis]
    scenes: list[SceneMatrixRow]
    self_check: Step3SelfCheck


class Stage3SceneMatrixPipeline:
    def __init__(
        self,
        *,
        axis_extractor: Optional[SceneConflictAxisExtractor] = None,
        matrix_builder: Optional[SceneMatrixBuilder] = None,
        self_checker: Optional[SceneMatrixSelfChecker] = None,
    ):
        self._axis_extractor = axis_extractor or SceneConflictAxisExtractor()
        self._matrix_builder = matrix_builder or SceneMatrixBuilder()
        self._self_checker = self_checker or SceneMatrixSelfChecker()

    def run(
        self,
        user_input: str,
        *,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        conflict_matrix: ConflictRealitySliceMatrix,
        character_matrix: Sequence[CharacterMatrixRole],
        dependency_arrows: Sequence[DependencyArrow],
        axes_min: int = 6,
        axes_max: int = 12,
        scenes_min: int = 8,
        scenes_max: int = 15,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Step3Artifacts:
        user_input = (user_input or "").strip()
        if not user_input:
            raise ValueError("user_input cannot be empty")

        axes = self._axis_extractor.extract(
            analysis=analysis,
            card=card,
            conflict_matrix=conflict_matrix,
            character_matrix=character_matrix,
            dependency_arrows=dependency_arrows,
            min_axes=axes_min,
            max_axes=axes_max,
            revision_notes=revision_notes,
        )

        scenes = self._matrix_builder.build(
            analysis=analysis,
            card=card,
            character_matrix=character_matrix,
            dependency_arrows=dependency_arrows,
            axes=axes,
            min_scenes=scenes_min,
            max_scenes=scenes_max,
            revision_notes=revision_notes,
        )

        self_check = self._self_checker.evaluate(scenes)

        return Step3Artifacts(
            user_input=user_input,
            analysis=analysis,
            card=card,
            conflict_matrix=conflict_matrix,
            character_matrix=list(character_matrix),
            dependency_arrows=list(dependency_arrows),
            axes=axes,
            scenes=scenes,
            self_check=self_check,
        )

