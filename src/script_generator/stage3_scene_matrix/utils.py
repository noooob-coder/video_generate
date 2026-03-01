"""
Utilities for Step 3 scene matrix generation.
"""

from __future__ import annotations

import json
import re
from typing import Any


def clean_text(text: str) -> str:
    text = (text or "").replace("\ufeff", "").replace("\u200b", "").replace("\u200c", "").replace("\u200d", "")
    text = text.replace("\u2060", "").replace("\r", " ").replace("\n", " ").strip()
    return text


def parse_json_object(text: str) -> dict[str, Any]:
    text = (text or "").strip()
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

