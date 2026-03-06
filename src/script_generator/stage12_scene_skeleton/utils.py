"""
Utilities for Step 12 strict scene-skeleton construction.
"""

from __future__ import annotations

import json
import re
from enum import Enum
from typing import Iterable, Optional, Type, TypeVar


E = TypeVar("E", bound=Enum)


def clean_text(text: str) -> str:
    text = (text or "").replace("\ufeff", "").replace("\u200b", "").replace("\u200c", "").replace("\u200d", "")
    text = text.replace("\u2060", "").replace("\r", " ").replace("\n", " ").strip()
    return text


def parse_json_object(text: str) -> dict:
    text = clean_text(text)
    if not text:
        return {}
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except Exception:
        pass

    block = re.search(r"```json\s*(\{[\s\S]*?\})\s*```", text)
    if block:
        try:
            data = json.loads(block.group(1))
            if isinstance(data, dict):
                return data
        except Exception:
            pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            data = json.loads(text[start : end + 1])
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def parse_enum(enum_cls: Type[E], value: object) -> Optional[E]:
    text = clean_text(str(value))
    if not text:
        return None
    for item in enum_cls:
        if text == str(item.value) or text.lower() == str(item.name).lower():
            return item
    return None


def unique_keep_order(items: Iterable[str]) -> list[str]:
    seen = set()
    out: list[str] = []
    for item in items:
        key = clean_text(str(item))
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(key)
    return out


def scene_id_key(scene_id: str) -> int:
    scene_id = clean_text(scene_id)
    if not scene_id:
        return 10**9
    m = re.search(r"(\d+)", scene_id)
    if not m:
        return 10**9
    try:
        return int(m.group(1))
    except Exception:
        return 10**9

