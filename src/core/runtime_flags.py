"""
Runtime flag helpers shared by scripts and stage-level components.
"""

from __future__ import annotations

import os
from typing import Type, TypeVar, get_origin

from .config_manager import ConfigManager

SelfCheckModel = TypeVar("SelfCheckModel")

_STEP14_NEGATIVE_FIELDS = {
    "has_post_climax_no_aftershock",
    "has_high_pressure_info_overload",
    "has_duplicate_revelations",
    "has_preachy_dialogue",
}


def is_truthy(value: str) -> bool:
    text = str(value or "").strip().lower()
    return text in ("1", "true", "yes", "y", "on")


def _get_flag(name: str, default: bool = False) -> bool:
    if is_truthy(os.getenv("VG_PRODUCTION", "")):
        return True

    config = ConfigManager()
    return bool(config.get(f"runtime.{name}", default))


def should_disable_all_retries() -> bool:
    return _get_flag("disable_all_retries", False)


def should_force_disable_auto_revise() -> bool:
    return _get_flag("force_disable_auto_revise", False)


def should_disable_all_checkers() -> bool:
    return _get_flag("disable_all_checkers", False)


def should_disable_step10_pressure_test() -> bool:
    return _get_flag("disable_step10_pressure_test", False)


def build_bypassed_self_check(model_cls: Type[SelfCheckModel], *, note: str) -> SelfCheckModel:
    """
    Build a synthetic passed self-check object for production mode.
    """
    false_fields = _STEP14_NEGATIVE_FIELDS if model_cls.__name__ == "Step14SelfCheck" else set()
    payload = {}

    for name, field in model_cls.model_fields.items():
        annotation = field.annotation
        origin = get_origin(annotation)
        if annotation is bool:
            payload[name] = False if name in false_fields else True
            continue
        if origin is list or annotation is list:
            payload[name] = []
            continue
        payload[name] = field.default if field.default is not None else None

    payload["passed"] = True
    payload["notes"] = [note]
    payload["retry_suggestions"] = []
    return model_cls(**payload)
