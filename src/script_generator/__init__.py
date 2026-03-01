"""
Script generation module (script-building only).

Stages:
- Stage 1: inspiration analysis + concept design
- Stage 2: character matrix construction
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
from .stage2_character import (
    RoleSlotTranslator,
    CharacterMatrixBuilder,
    CharacterChoiceSceneGenerator,
    CharacterMatrixSelfChecker,
    Stage2CharacterPipeline,
    Step2Artifacts,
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
    "RoleSlotTranslator",
    "CharacterMatrixBuilder",
    "CharacterChoiceSceneGenerator",
    "CharacterMatrixSelfChecker",
    "Stage2CharacterPipeline",
    "Step2Artifacts",
    "ScriptGenerator",
    "ScriptReviewer",
    "ChineseScriptParser",
]
