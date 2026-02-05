"""
Stage 1: Concept design.

Includes:
- InspirationAnalyzer: inspiration source analysis (step 1)
- ConceptualDesigner: structured concept design generator
- ConceptualReviewer: concept design reviewer
"""

from .inspiration_analyzer import InspirationAnalyzer
from .philosophical_proposition_card import PhilosophicalPropositionCardBuilder
from .conflict_reality_matrix import ConflictRealitySliceMatrixBuilder
from .step1_pipeline import Stage1Step1Pipeline, Step1Artifacts
from .designer import ConceptualDesigner
from .reviewer import ConceptualReviewer

__all__ = [
    "InspirationAnalyzer",
    "PhilosophicalPropositionCardBuilder",
    "ConflictRealitySliceMatrixBuilder",
    "Stage1Step1Pipeline",
    "Step1Artifacts",
    "ConceptualDesigner",
    "ConceptualReviewer",
]
