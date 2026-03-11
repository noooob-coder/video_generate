"""
Stage 11: character-generation specs.
"""

from .character_builder import CharacterSpecBuilder
from .runtime_settings import (
    resolve_step11_module_batch_size,
    STEP11_DEFAULT_WORKER_MAX_CONCURRENCY,
    resolve_step11_worker_max_concurrency,
)
from .self_checker import CharacterSpecSelfChecker
from .step11_pipeline import Stage11CharacterGenerationPipeline, Step11Artifacts

__all__ = [
    "CharacterSpecBuilder",
    "resolve_step11_module_batch_size",
    "STEP11_DEFAULT_WORKER_MAX_CONCURRENCY",
    "resolve_step11_worker_max_concurrency",
    "CharacterSpecSelfChecker",
    "Stage11CharacterGenerationPipeline",
    "Step11Artifacts",
]
