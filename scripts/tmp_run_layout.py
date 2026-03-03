"""
Utilities for unified tmp layout with shared run id.

Layout:
tmp/<TMP_ID>/<stepN>/
"""

from __future__ import annotations

import re
import secrets
import string
from pathlib import Path
from typing import Iterable, Optional, Tuple


TMP_ID_LENGTH = 26
_TMP_ID_PATTERN = re.compile(r"^[A-Za-z0-9]{26}$")
_STEP_PATTERN = re.compile(r"^step\d+$", re.IGNORECASE)
_ALPHANUM = string.ascii_letters + string.digits


def is_valid_tmp_id(value: str | None) -> bool:
    if not value:
        return False
    return bool(_TMP_ID_PATTERN.fullmatch(str(value).strip()))


def generate_tmp_id(length: int = TMP_ID_LENGTH) -> str:
    if length <= 0:
        raise ValueError("length must be > 0")
    return "".join(secrets.choice(_ALPHANUM) for _ in range(length))


def extract_tmp_id_from_path(path: Path | str | None) -> Optional[str]:
    if path is None:
        return None
    parts = Path(path).parts
    for i in range(0, max(0, len(parts) - 1)):
        token = str(parts[i]).strip()
        nxt = str(parts[i + 1]).strip().lower()
        if is_valid_tmp_id(token) and _STEP_PATTERN.fullmatch(nxt):
            return token
    return None


def infer_tmp_id_from_paths(paths: Iterable[Path | str | None]) -> Optional[str]:
    for path in paths:
        tmp_id = extract_tmp_id_from_path(path)
        if tmp_id:
            return tmp_id
    return None


def find_latest_trace(root: Path, trace_name: str) -> Optional[Path]:
    """
    Find latest trace by mtime with compatibility for:
    - legacy layout: tmp/stepN/<timestamp>/<trace_name>
    - new layout:    tmp/<tmp_id>/stepN/<trace_name>
    """
    root = Path(root)
    candidates: list[Path] = []

    # Legacy layout under root directory itself.
    if root.exists() and root.is_dir():
        for d in root.iterdir():
            if d.is_dir():
                t = d / trace_name
                if t.exists():
                    candidates.append(t)

    # New layout inferred from `tmp/stepN`.
    step_name = root.name.lower()
    if _STEP_PATTERN.fullmatch(step_name):
        tmp_root = root.parent
        if tmp_root.exists() and tmp_root.is_dir():
            for d in tmp_root.iterdir():
                if not d.is_dir() or not is_valid_tmp_id(d.name):
                    continue
                t = d / step_name / trace_name
                if t.exists():
                    candidates.append(t)

    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def build_step_run_dir(
    *,
    out_root: Path | str,
    step_name: str,
    tmp_id: Optional[str] = None,
    tmp_id_hint: Optional[str] = None,
) -> Tuple[Path, str]:
    root = Path(out_root)
    normalized_step = step_name.strip().lower()
    if root.name.lower() == normalized_step:
        tmp_root = root.parent
    else:
        tmp_root = root

    selected_tmp_id: Optional[str] = None
    if tmp_id is not None and str(tmp_id).strip():
        selected_tmp_id = str(tmp_id).strip()
        if not is_valid_tmp_id(selected_tmp_id):
            raise SystemExit(
                f"Invalid --tmp-id '{selected_tmp_id}'. "
                f"It must be {TMP_ID_LENGTH} alphanumeric characters (A-Z, a-z, 0-9)."
            )
    elif tmp_id_hint and is_valid_tmp_id(tmp_id_hint):
        selected_tmp_id = tmp_id_hint
    else:
        selected_tmp_id = generate_tmp_id()

    run_dir = tmp_root / selected_tmp_id / normalized_step
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir, selected_tmp_id

