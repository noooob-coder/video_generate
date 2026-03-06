"""
Runtime policy helpers for script entrypoints.
"""

from __future__ import annotations

import os
from argparse import Namespace


def _is_truthy(value: str) -> bool:
    text = str(value or "").strip().lower()
    return text in ("1", "true", "yes", "y", "on")


def enforce_no_retry_in_production(args: Namespace) -> Namespace:
    """
    In production mode, disable all runtime retries and auto-revise reruns.

    Trigger:
    - Environment variable `VG_PRODUCTION=1` (or true/yes/on)
    """
    if not _is_truthy(os.getenv("VG_PRODUCTION", "")):
        return args

    for name in vars(args).keys():
        if name == "max_retries" or name.endswith("_max_retries"):
            setattr(args, name, 0)

    if hasattr(args, "disable_auto_revise"):
        setattr(args, "disable_auto_revise", True)

    return args
