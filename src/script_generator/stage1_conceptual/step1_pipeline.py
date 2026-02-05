"""
Stage 1 - Step 1 pipeline (conceptual only).

This pipeline is intentionally limited to:
- Inspiration analysis (with conceptual KB retrieval via CRAGPipeline)
- Deliverable 1: Philosophical proposition card
- Deliverable 2: Conflict & reality slice matrix (conceptual mechanism; no scene/role design)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ...models import ConflictRealitySliceMatrix, InspirationAnalysis, PhilosophicalPropositionCard
from .conflict_reality_matrix import ConflictRealitySliceMatrixBuilder
from .inspiration_analyzer import InspirationAnalyzer
from .philosophical_proposition_card import PhilosophicalPropositionCardBuilder
from .reality_container_generator import RealityContainerGenerator


@dataclass(frozen=True)
class Step1Artifacts:
    user_input: str
    analysis: InspirationAnalysis
    card: PhilosophicalPropositionCard
    containers_n: int
    matrix: ConflictRealitySliceMatrix


class Stage1Step1Pipeline:
    def __init__(
        self,
        *,
        analyzer: Optional[InspirationAnalyzer] = None,
        card_builder: Optional[PhilosophicalPropositionCardBuilder] = None,
        container_generator: Optional[RealityContainerGenerator] = None,
        matrix_builder: Optional[ConflictRealitySliceMatrixBuilder] = None,
    ):
        self._analyzer = analyzer or InspirationAnalyzer()
        self._card_builder = card_builder or PhilosophicalPropositionCardBuilder()
        self._container_generator = container_generator or RealityContainerGenerator()
        self._matrix_builder = matrix_builder or ConflictRealitySliceMatrixBuilder()

    def run(
        self,
        user_input: str,
        *,
        seed_top_files: int = 8,
        retrieve_top_files: int = 12,
        containers_n: Optional[int] = None,
    ) -> Step1Artifacts:
        user_input = (user_input or "").strip()
        if not user_input:
            raise ValueError("user_input cannot be empty")

        analysis = self._analyzer.analyze(
            user_input,
            seed_top_files=seed_top_files,
            retrieve_top_files=retrieve_top_files,
        )
        card = self._card_builder.build(analysis)
        generation = self._container_generator.generate(analysis, card, n=containers_n)
        matrix = self._matrix_builder.build(analysis, card, containers=generation.containers)

        return Step1Artifacts(
            user_input=user_input,
            analysis=analysis,
            card=card,
            containers_n=len(generation.containers),
            matrix=matrix,
        )

