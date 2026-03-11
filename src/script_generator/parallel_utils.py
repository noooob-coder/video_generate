"""
Utilities for ordered parallel execution in late-stage builders.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Callable, List, Sequence, TypeVar


T = TypeVar("T")
R = TypeVar("R")

DEFAULT_MAX_WORKERS = 4


def resolve_max_workers(
    *,
    task_count: int,
    requested_max_workers: int,
    allow_parallel: bool,
) -> int:
    if task_count <= 1 or not allow_parallel:
        return 1
    return max(1, min(int(requested_max_workers), int(task_count)))


def parallel_map_ordered(
    tasks: Sequence[T],
    worker: Callable[[T], R],
    *,
    max_workers: int,
) -> List[R]:
    if max_workers <= 1 or len(tasks) <= 1:
        return [worker(task) for task in tasks]

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        return list(executor.map(worker, tasks))
