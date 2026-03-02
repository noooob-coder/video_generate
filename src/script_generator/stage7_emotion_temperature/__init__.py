"""
Stage 7: emotion-temperature curve construction.
"""

from .temperature_scorer import SceneEmotionTemperatureScorer
from .rhythm_designer import EmotionRhythmDesigner
from .self_checker import EmotionTemperatureSelfChecker
from .step7_pipeline import Stage7EmotionTemperaturePipeline, Step7Artifacts

__all__ = [
    "SceneEmotionTemperatureScorer",
    "EmotionRhythmDesigner",
    "EmotionTemperatureSelfChecker",
    "Stage7EmotionTemperaturePipeline",
    "Step7Artifacts",
]

