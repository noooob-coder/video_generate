"""
Stage 2 pipeline: conflict matrix -> character matrix.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from ...models import (
    CharacterChoiceScene,
    CharacterMatrixRole,
    CharacterSlot,
    ConflictRealitySliceMatrix,
    DependencyArrow,
    InspirationAnalysis,
    PhilosophicalPropositionCard,
    Step2SelfCheck,
)
from .matrix_builder import CharacterMatrixBuilder
from .scene_generator import CharacterChoiceSceneGenerator
from .self_checker import CharacterMatrixSelfChecker
from .slot_translator import RoleSlotTranslator


@dataclass(frozen=True)
class Step2Artifacts:
    user_input: str
    analysis: InspirationAnalysis
    card: PhilosophicalPropositionCard
    matrix: ConflictRealitySliceMatrix
    slots: list[CharacterSlot]
    character_matrix: list[CharacterMatrixRole]
    dependency_arrows: list[DependencyArrow]
    must_scenes: list[CharacterChoiceScene]
    self_check: Step2SelfCheck


class Stage2CharacterPipeline:
    def __init__(
        self,
        *,
        slot_translator: Optional[RoleSlotTranslator] = None,
        matrix_builder: Optional[CharacterMatrixBuilder] = None,
        scene_generator: Optional[CharacterChoiceSceneGenerator] = None,
        self_checker: Optional[CharacterMatrixSelfChecker] = None,
    ):
        self._slot_translator = slot_translator or RoleSlotTranslator()
        self._matrix_builder = matrix_builder or CharacterMatrixBuilder()
        self._scene_generator = scene_generator or CharacterChoiceSceneGenerator()
        self._self_checker = self_checker or CharacterMatrixSelfChecker()

    def run(
        self,
        user_input: str,
        *,
        analysis: InspirationAnalysis,
        card: PhilosophicalPropositionCard,
        matrix: ConflictRealitySliceMatrix,
        slot_min: int = 6,
        slot_max: int = 10,
        revision_notes: Optional[Sequence[str]] = None,
    ) -> Step2Artifacts:
        user_input = (user_input or "").strip()
        if not user_input:
            raise ValueError("user_input cannot be empty")

        slots = self._slot_translator.translate(
            analysis=analysis,
            card=card,
            matrix=matrix,
            min_slots=slot_min,
            max_slots=slot_max,
            revision_notes=revision_notes,
        )

        character_matrix, dependency_arrows = self._matrix_builder.build(
            analysis=analysis,
            card=card,
            matrix=matrix,
            slots=slots,
            revision_notes=revision_notes,
        )
        must_scenes = self._scene_generator.generate(character_matrix)
        self_check = self._self_checker.evaluate(character_matrix, dependency_arrows)

        return Step2Artifacts(
            user_input=user_input,
            analysis=analysis,
            card=card,
            matrix=matrix,
            slots=slots,
            character_matrix=character_matrix,
            dependency_arrows=dependency_arrows,
            must_scenes=must_scenes,
            self_check=self_check,
        )
