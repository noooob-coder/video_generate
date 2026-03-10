"""
Runtime policy helpers for script entrypoints.
"""

from __future__ import annotations

import os
from argparse import Namespace

from src.core.config_manager import ConfigManager


def _is_truthy(value: str) -> bool:
    text = str(value or "").strip().lower()
    return text in ("1", "true", "yes", "y", "on")


def _should_disable_all_retries() -> bool:
    if _is_truthy(os.getenv("VG_PRODUCTION", "")):
        return True

    config = ConfigManager()
    return bool(config.get("runtime.disable_all_retries", False))


def _should_force_disable_auto_revise() -> bool:
    if _is_truthy(os.getenv("VG_PRODUCTION", "")):
        return True

    config = ConfigManager()
    return bool(config.get("runtime.force_disable_auto_revise", False))


def enforce_no_retry_in_production(args: Namespace) -> Namespace:
    """
    Disable runtime retries and auto-revise reruns when runtime policy requests it.

    Triggers:
    - Environment variable `VG_PRODUCTION=1` (or true/yes/on)
    - Config flag `runtime.disable_all_retries=true`
    """
    if not _should_disable_all_retries():
        return args

    for name in vars(args).keys():
        if name == "max_retries" or name.endswith("_max_retries"):
            setattr(args, name, 0)

    if hasattr(args, "disable_auto_revise") and _should_force_disable_auto_revise():
        setattr(args, "disable_auto_revise", True)

    return args
