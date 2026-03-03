"""
Build a production-oriented artifact RAG index from database-backed pipeline outputs.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Iterable, List, Tuple

from langchain_core.documents import Document

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.rag.knowledge_base import KnowledgeBase
from src.storage import ArtifactRecord, ArtifactRepository


TEXT_SUFFIXES = {".md", ".json", ".txt", ".yaml", ".yml"}


def _is_text_file(path: Path, *, max_file_size_kb: int) -> bool:
    if not path.is_file():
        return False
    if path.suffix.lower() not in TEXT_SUFFIXES:
        return False
    try:
        size_kb = path.stat().st_size / 1024.0
    except Exception:
        return False
    return size_kb <= float(max_file_size_kb)


def _safe_read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return path.read_text(encoding="utf-8", errors="ignore")


def _classify_artifact(path: Path) -> Tuple[str, str, str]:
    rel = path.resolve().relative_to(PROJECT_ROOT)
    parts = list(rel.parts)
    # New layout: tmp/<tmp_id>/stepN/<artifact>
    if len(parts) >= 4 and parts[0] == "tmp" and parts[2].startswith("step"):
        stage = parts[2]
        run_id = parts[1]
        run_path = str(Path(*parts[:3]))
        return stage, run_id, run_path
    # Legacy layout: tmp/stepN/<timestamp>/<artifact>
    if len(parts) >= 3 and parts[0] == "tmp" and parts[1].startswith("step"):
        stage = parts[1]
        run_id = parts[2]
        run_path = str(Path(*parts[:3]))
        return stage, run_id, run_path
    if len(parts) >= 1 and parts[0] == "docs":
        return "docs", "docs", "docs"
    if len(parts) >= 1 and parts[0] == "config":
        return "config", "config", "config"
    if rel.name.lower() == "readme.md":
        return "readme", "readme", "readme"
    return "misc", "misc", "misc"


def _iter_files(
    *,
    tmp_root: Path,
    include_docs: bool,
    include_config: bool,
    include_readme: bool,
    max_file_size_kb: int,
) -> Iterable[Path]:
    seen = set()

    if tmp_root.exists():
        for path in tmp_root.rglob("*"):
            if _is_text_file(path, max_file_size_kb=max_file_size_kb):
                rp = path.resolve()
                if rp not in seen:
                    seen.add(rp)
                    yield rp

    if include_docs:
        docs_dir = PROJECT_ROOT / "docs"
        if docs_dir.exists():
            for path in docs_dir.rglob("*.md"):
                if _is_text_file(path, max_file_size_kb=max_file_size_kb):
                    rp = path.resolve()
                    if rp not in seen:
                        seen.add(rp)
                        yield rp

    if include_config:
        for path in (PROJECT_ROOT / "config").glob("*.y*ml"):
            if _is_text_file(path, max_file_size_kb=max_file_size_kb):
                rp = path.resolve()
                if rp not in seen:
                    seen.add(rp)
                    yield rp

    if include_readme:
        path = PROJECT_ROOT / "README.md"
        if _is_text_file(path, max_file_size_kb=max_file_size_kb):
            rp = path.resolve()
            if rp not in seen:
                seen.add(rp)
                yield rp


def _to_record(path: Path) -> ArtifactRecord:
    stage, run_id, run_path = _classify_artifact(path)
    rel = str(path.resolve().relative_to(PROJECT_ROOT))
    metadata = {
        "source": rel,
        "size_bytes": int(path.stat().st_size),
        "mtime": int(path.stat().st_mtime),
    }
    return ArtifactRecord(
        stage=stage,
        run_id=run_id,
        run_path=run_path,
        file_name=path.name,
        file_path=rel,
        extension=path.suffix.lower(),
        content_text=_safe_read_text(path),
        metadata=metadata,
    )


def _records_to_documents(rows: List[dict]) -> List[Document]:
    docs: List[Document] = []
    for row in rows:
        content_text = str(row.get("content_text") or "").strip()
        if not content_text:
            continue
        source = str(row.get("file_path") or "")
        stage = str(row.get("stage") or "")
        run_id = str(row.get("run_id") or "")
        wrapper = (
            f"[artifact_id={row.get('id')} stage={stage} run_id={run_id} source={source}]\n"
            + content_text
        )
        metadata = dict(row.get("metadata") or {})
        metadata.update(
            {
                "artifact_id": row.get("id"),
                "stage": stage,
                "run_id": run_id,
                "source": source,
                "file_name": row.get("file_name"),
            }
        )
        docs.append(Document(page_content=wrapper, metadata=metadata))
    return docs


def main() -> None:
    parser = argparse.ArgumentParser(description="Build artifact RAG index from database-backed pipeline outputs.")
    parser.add_argument("--db-path", type=str, default="data/artifacts/artifacts.db")
    parser.add_argument("--kb-name", type=str, default="pipeline_artifacts")
    parser.add_argument("--tmp-root", type=str, default="tmp")
    parser.add_argument("--max-file-size-kb", type=int, default=1024)
    parser.add_argument("--chunk-size", type=int, default=None)
    parser.add_argument("--chunk-overlap", type=int, default=None)
    parser.add_argument("--no-docs", action="store_true", help="Do not include docs/*.md")
    parser.add_argument("--no-config", action="store_true", help="Do not include config/*.yaml")
    parser.add_argument("--no-readme", action="store_true", help="Do not include README.md")
    parser.add_argument("--stage", type=str, default=None, help="Only build vector index from a single stage, e.g. step10")
    parser.add_argument("--limit", type=int, default=None, help="Max artifacts loaded from DB for indexing")
    args = parser.parse_args()

    repo = ArtifactRepository(PROJECT_ROOT / args.db_path)
    repo.init_schema()

    tmp_root = (PROJECT_ROOT / args.tmp_root).resolve()
    files = list(
        _iter_files(
            tmp_root=tmp_root,
            include_docs=not args.no_docs,
            include_config=not args.no_config,
            include_readme=not args.no_readme,
            max_file_size_kb=max(1, int(args.max_file_size_kb)),
        )
    )
    records = [_to_record(path) for path in files]
    for rec in records:
        repo.upsert_run(stage=rec.stage, run_id=rec.run_id, run_path=rec.run_path)
    inserted = repo.upsert_artifacts(records)
    repo.add_middleware_event(
        stage="artifact_rag",
        run_id="latest",
        component="artifact_ingest",
        event_type="upsert_completed",
        payload={"scanned_files": len(files), "inserted_rows": inserted, "db_path": str((PROJECT_ROOT / args.db_path).resolve())},
    )

    rows = repo.list_artifacts(stage=(args.stage or None), limit=args.limit)
    documents = _records_to_documents(rows)
    if not documents:
        raise SystemExit("No documents available for vector indexing.")

    kb = KnowledgeBase(args.kb_name)
    kb.build_index(documents, chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap)
    repo.add_middleware_event(
        stage="artifact_rag",
        run_id="latest",
        component="vector_index",
        event_type="build_completed",
        payload={"kb_name": args.kb_name, "documents": len(documents), "stage_filter": args.stage},
    )

    print("=" * 60)
    print("Artifact RAG build completed")
    print("=" * 60)
    print(f"DB path: {(PROJECT_ROOT / args.db_path).resolve()}")
    print(f"KB name: {args.kb_name}")
    print(f"Scanned files: {len(files)}")
    print(f"Inserted new rows: {inserted}")
    print(f"Indexed documents: {len(documents)}")
    print(f"Total artifacts in DB: {repo.count_artifacts()}")


if __name__ == "__main__":
    main()
