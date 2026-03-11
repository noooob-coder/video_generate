"""
Runtime settings helpers for Step11 character generation.
"""

from __future__ import annotations

from typing import Any, Optional, Protocol

from ...core import ConfigManager


STEP11_WORKER_MAX_CONCURRENCY_KEY = "runtime.step11.worker_max_concurrency"
STEP11_MODULE_BATCH_SIZE_KEY = "runtime.step11.module_batch_size"
STEP11_DEFAULT_WORKER_MAX_CONCURRENCY = 16


class SupportsGet(Protocol):
    def get(self, key: str, default: Any = None) -> Any:
        ...


def _coerce_worker_max_concurrency(value: Any) -> int:
    if value is None:
        return STEP11_DEFAULT_WORKER_MAX_CONCURRENCY
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return STEP11_DEFAULT_WORKER_MAX_CONCURRENCY


def _coerce_module_batch_size(value: Any) -> int:
    if value is None:
        return 0
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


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


def resolve_step11_module_batch_size(
    cli_value: Optional[int],
    *,
    config: Optional[SupportsGet] = None,
) -> int:
    if cli_value is not None:
        return _coerce_module_batch_size(cli_value)

    config_manager = config or ConfigManager()
    configured = config_manager.get(STEP11_MODULE_BATCH_SIZE_KEY, None)
    return _coerce_module_batch_size(configured)
