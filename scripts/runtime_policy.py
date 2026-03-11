"""
Runtime policy helpers for script entrypoints.
"""

from __future__ import annotations

from argparse import Namespace

from src.core.runtime_flags import should_disable_all_retries, should_force_disable_auto_revise


def enforce_no_retry_in_production(args: Namespace) -> Namespace:
    """
    Disable runtime retries and auto-revise reruns when runtime policy requests it.

    Triggers:
    - Environment variable `VG_PRODUCTION=1` (or true/yes/on)
    - Config flag `runtime.disable_all_retries=true`
    """
    if not should_disable_all_retries():
        return args

    for name in vars(args).keys():
        if name == "max_retries" or name.endswith("_max_retries"):
            setattr(args, name, 0)

    if hasattr(args, "disable_auto_revise") and should_force_disable_auto_revise():
        setattr(args, "disable_auto_revise", True)

    return args
