"""
Database-backed repository for pipeline artifacts and middleware events.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_text(text: str) -> str:
    data = (text or "").encode("utf-8", errors="ignore")
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class ArtifactRecord:
    stage: str
    run_id: str
    run_path: str
    file_name: str
    file_path: str
    extension: str
    content_text: str
    metadata: Dict[str, object]


class ArtifactRepository:
    """SQLite repository for artifacts and middleware-control logs."""

    def __init__(self, db_path: str | Path):
        self._db_path = Path(db_path).expanduser().resolve()
        self._db_path.parent.mkdir(parents=True, exist_ok=True)

    def init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS artifact_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    stage TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    run_path TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(stage, run_id)
                );

                CREATE TABLE IF NOT EXISTS artifacts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    stage TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    run_path TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    content_text TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(file_path, content_hash)
                );

                CREATE INDEX IF NOT EXISTS idx_artifacts_stage_run ON artifacts(stage, run_id);
                CREATE INDEX IF NOT EXISTS idx_artifacts_updated_at ON artifacts(updated_at);

                CREATE TABLE IF NOT EXISTS middleware_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    stage TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    component TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_middleware_stage_run ON middleware_events(stage, run_id);
                """
            )

    def upsert_run(self, *, stage: str, run_id: str, run_path: str) -> None:
        stage = (stage or "").strip()
        run_id = (run_id or "").strip()
        run_path = (run_path or "").strip()
        if not stage or not run_id or not run_path:
            return
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO artifact_runs(stage, run_id, run_path, created_at)
                VALUES(?, ?, ?, ?)
                ON CONFLICT(stage, run_id) DO UPDATE SET
                    run_path=excluded.run_path
                """,
                (stage, run_id, run_path, _utc_now_iso()),
            )

    def upsert_artifacts(self, records: Iterable[ArtifactRecord]) -> int:
        inserted = 0
        with self._connect() as conn:
            for rec in records:
                metadata_json = json.dumps(rec.metadata or {}, ensure_ascii=False)
                content_hash = _sha256_text(rec.content_text)
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO artifacts(
                        stage, run_id, run_path, file_name, file_path, extension,
                        content_text, metadata_json, content_hash, updated_at
                    )
                    VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rec.stage,
                        rec.run_id,
                        rec.run_path,
                        rec.file_name,
                        rec.file_path,
                        rec.extension,
                        rec.content_text,
                        metadata_json,
                        content_hash,
                        _utc_now_iso(),
                    ),
                )
                if cur.rowcount > 0:
                    inserted += 1
        return inserted

    def add_middleware_event(
        self,
        *,
        stage: str,
        run_id: str,
        component: str,
        event_type: str,
        payload: Optional[Dict[str, object]] = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO middleware_events(stage, run_id, component, event_type, payload_json, created_at)
                VALUES(?, ?, ?, ?, ?, ?)
                """,
                (
                    (stage or "").strip() or "unknown",
                    (run_id or "").strip() or "unknown",
                    (component or "").strip() or "unknown",
                    (event_type or "").strip() or "unknown",
                    json.dumps(payload or {}, ensure_ascii=False),
                    _utc_now_iso(),
                ),
            )

    def list_artifacts(
        self,
        *,
        stage: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, object]]:
        query = (
            "SELECT id, stage, run_id, run_path, file_name, file_path, extension, content_text, metadata_json, updated_at "
            "FROM artifacts"
        )
        params: List[object] = []
        if stage:
            query += " WHERE stage = ?"
            params.append(stage)
        query += " ORDER BY updated_at DESC"
        if limit is not None and limit > 0:
            query += " LIMIT ?"
            params.append(int(limit))

        with self._connect() as conn:
            rows = conn.execute(query, tuple(params)).fetchall()

        out: List[Dict[str, object]] = []
        for row in rows:
            metadata_json = row["metadata_json"] or "{}"
            try:
                metadata = json.loads(metadata_json)
                if not isinstance(metadata, dict):
                    metadata = {}
            except Exception:
                metadata = {}
            out.append(
                {
                    "id": row["id"],
                    "stage": row["stage"],
                    "run_id": row["run_id"],
                    "run_path": row["run_path"],
                    "file_name": row["file_name"],
                    "file_path": row["file_path"],
                    "extension": row["extension"],
                    "content_text": row["content_text"],
                    "metadata": metadata,
                    "updated_at": row["updated_at"],
                }
            )
        return out

    def count_artifacts(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(1) AS cnt FROM artifacts").fetchone()
        return int(row["cnt"]) if row else 0

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self._db_path))
        conn.row_factory = sqlite3.Row
        return conn
