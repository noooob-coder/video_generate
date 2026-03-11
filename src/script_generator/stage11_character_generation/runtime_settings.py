"""
Runtime settings helpers for Step11 character generation.
"""

from __future__ import annotations

from typing import Any, Optional, Protocol

from ...core import ConfigManager
from ..parallel_utils import DEFAULT_MAX_WORKERS


STEP11_WORKER_MAX_CONCURRENCY_KEY = "runtime.step11.worker_max_concurrency"


class SupportsGet(Protocol):
    def get(self, key: str, default: Any = None) -> Any:
        ...


def _coerce_worker_max_concurrency(value: Any) -> int:
    if value is None:
        return DEFAULT_MAX_WORKERS
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return DEFAULT_MAX_WORKERS


def resolve_step11_worker_max_concurrency(
    cli_value: Optional[int],
    *,
    config: Optional[SupportsGet] = None,
) -> int:
    if cli_value is not None:
        return _coerce_worker_max_concurrency(cli_value)

    config_manager = config or ConfigManager()
    configured = config_manager.get(STEP11_WORKER_MAX_CONCURRENCY_KEY, None)
    return _coerce_worker_max_concurrency(configured)
