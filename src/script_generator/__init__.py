"""
Script generation module (script-building only).

Stages:
- Stage 1: inspiration analysis + concept design
- Stage 2: character matrix construction
- Stage 3: scene matrix construction
- Stage 4: causal chain construction
- Stage 5: pressure blueprint construction
- Stage 6: information-release table construction
- Stage 7: emotion-temperature curve construction
- Stage 8: coupling calibration construction
- Stage 9: expression-system definition
- Stage 10: scene-writing skeleton cards
- Stage 11: character-generation specs
- Stage 12: strict multi-scene skeleton cards
- Stage 13: scene environment system
- Stage 14: scene-level dialogue orchestration
- Script generation + review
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
from .stage3_scene_matrix import (
    SceneConflictAxisExtractor,
    SceneMatrixBuilder,
    SceneMatrixSelfChecker,
    Stage3SceneMatrixPipeline,
    Step3Artifacts,
)
from .stage4_causality import (
    SceneCausalCardBuilder,
    CausalTypeLibrary,
    SceneHookGenerator,
    CausalEdgeBuilder,
    CausalChainSelector,
    CausalChainSelfChecker,
    Stage4CausalityPipeline,
    Step4Artifacts,
)
from .stage5_pressure import (
    PressureCurveBuilder,
    SceneIntensityScorer,
    SceneLossAugmenter,
    RetreatContractionMapper,
    SceneRetreatJudge,
    IrreversibleNodeDesigner,
    PressureRhythmPlanner,
    PressureRhythmDesigner,
    PressureBlueprintSelfChecker,
    Stage5PressurePipeline,
    Step5Artifacts,
)
from .stage6_information_release import (
    InformationKIPExtractor,
    InformationReleaseTableBuilder,
    InformationReleaseSelfChecker,
    Stage6InformationReleasePipeline,
    Step6Artifacts,
)
from .stage7_emotion_temperature import (
    SceneEmotionTemperatureScorer,
    EmotionRhythmDesigner,
    EmotionTemperatureSelfChecker,
    Stage7EmotionTemperaturePipeline,
    Step7Artifacts,
)
from .stage8_coupling_calibration import (
    CouplingCalibrationBuilder,
    CouplingCalibrationSelfChecker,
    Stage8CouplingCalibrationPipeline,
    Step8Artifacts,
)
from .stage9_expression_system import (
    ExpressionSystemBuilder,
    ExpressionSystemSelfChecker,
    Stage9ExpressionSystemPipeline,
    Step9Artifacts,
)
from .stage10_scene_writing import (
    RemediationSkill,
    ScenePressureSelfChecker,
    ScenePressureTester,
    SceneSkeletonBuilder,
    SceneSkeletonSelfChecker,
    Step10RemediationAgent,
    Stage10SceneWritingPipeline,
    Step10Artifacts,
)
from .stage11_character_generation import (
    CharacterSpecBuilder,
    CharacterSpecSelfChecker,
    Stage11CharacterGenerationPipeline,
    Step11Artifacts,
)
from .stage12_scene_skeleton import (
    Step12SceneSkeletonBuilder,
    Step12SceneSkeletonSelfChecker,
    Stage12SceneSkeletonPipeline,
    Step12Artifacts,
)
from .stage13_scene_environment import (
    Step13SceneEnvironmentBuilder,
    Step13SceneEnvironmentSelfChecker,
    Stage13SceneEnvironmentPipeline,
    Step13Artifacts,
)
from .stage14_dialogue import (
    Step14DialogueBuilder,
    Step14DialogueSelfChecker,
    Stage14DialoguePipeline,
    Step14Artifacts,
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
    "SceneConflictAxisExtractor",
    "SceneMatrixBuilder",
    "SceneMatrixSelfChecker",
    "Stage3SceneMatrixPipeline",
    "Step3Artifacts",
    "SceneCausalCardBuilder",
    "CausalTypeLibrary",
    "SceneHookGenerator",
    "CausalEdgeBuilder",
    "CausalChainSelector",
    "CausalChainSelfChecker",
    "Stage4CausalityPipeline",
    "Step4Artifacts",
    "PressureCurveBuilder",
    "SceneIntensityScorer",
    "SceneLossAugmenter",
    "RetreatContractionMapper",
    "SceneRetreatJudge",
    "IrreversibleNodeDesigner",
    "PressureRhythmPlanner",
    "PressureRhythmDesigner",
    "PressureBlueprintSelfChecker",
    "Stage5PressurePipeline",
    "Step5Artifacts",
    "InformationKIPExtractor",
    "InformationReleaseTableBuilder",
    "InformationReleaseSelfChecker",
    "Stage6InformationReleasePipeline",
    "Step6Artifacts",
    "SceneEmotionTemperatureScorer",
    "EmotionRhythmDesigner",
    "EmotionTemperatureSelfChecker",
    "Stage7EmotionTemperaturePipeline",
    "Step7Artifacts",
    "CouplingCalibrationBuilder",
    "CouplingCalibrationSelfChecker",
    "Stage8CouplingCalibrationPipeline",
    "Step8Artifacts",
    "ExpressionSystemBuilder",
    "ExpressionSystemSelfChecker",
    "Stage9ExpressionSystemPipeline",
    "Step9Artifacts",
    "ScenePressureTester",
    "ScenePressureSelfChecker",
    "SceneSkeletonBuilder",
    "SceneSkeletonSelfChecker",
    "RemediationSkill",
    "Step10RemediationAgent",
    "Stage10SceneWritingPipeline",
    "Step10Artifacts",
    "CharacterSpecBuilder",
    "CharacterSpecSelfChecker",
    "Stage11CharacterGenerationPipeline",
    "Step11Artifacts",
    "Step12SceneSkeletonBuilder",
    "Step12SceneSkeletonSelfChecker",
    "Stage12SceneSkeletonPipeline",
    "Step12Artifacts",
    "Step13SceneEnvironmentBuilder",
    "Step13SceneEnvironmentSelfChecker",
    "Stage13SceneEnvironmentPipeline",
    "Step13Artifacts",
    "Step14DialogueBuilder",
    "Step14DialogueSelfChecker",
    "Stage14DialoguePipeline",
    "Step14Artifacts",
    "ScriptGenerator",
    "ScriptReviewer",
    "ChineseScriptParser",
]
