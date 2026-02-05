"""
Script generation module (script-building only).

Stages:
- Stage 1: inspiration analysis + concept design
- Stage 3: script generation + review
"""

from .stage1_conceptual import (
    InspirationAnalyzer,
    PhilosophicalPropositionCardBuilder,
    ConflictRealitySliceMatrixBuilder,
    Stage1Step1Pipeline,
    Step1Artifacts,
    ConceptualDesigner,
    ConceptualReviewer,
)
from .stage3_script import ScriptGenerator, ScriptReviewer, ChineseScriptParser

__all__ = [
    "InspirationAnalyzer",
    "PhilosophicalPropositionCardBuilder",
    "ConflictRealitySliceMatrixBuilder",
    "Stage1Step1Pipeline",
    "Step1Artifacts",
    "ConceptualDesigner",
    "ConceptualReviewer",
    "ScriptGenerator",
    "ScriptReviewer",
    "ChineseScriptParser",
]
