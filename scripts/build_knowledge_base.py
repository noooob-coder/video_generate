"""
Build vector indexes for local knowledge bases.

Supported types:
- concept:           data/knowledge_base/concepts        -> data/vectorstore/<concept_kb_name>
- conceptual:        data/knowledge_base/conceptual      -> data/vectorstore/<conceptual_kb_name>
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional


PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.rag.knowledge_base import KnowledgeBase
from src.rag.document_loader import DocumentLoader
from src.rag.conceptual_loader import ConceptualKnowledgeLoader


def _build_concept_kb(
    kb_name: str,
    chunk_size: Optional[int],
    chunk_overlap: Optional[int],
) -> None:
    source_dir = PROJECT_ROOT / "data" / "knowledge_base" / "concepts"
    if not source_dir.exists():
        raise FileNotFoundError(f"Missing source dir: {source_dir}")

    loader = DocumentLoader()
    documents = loader.load_directory(str(source_dir), glob_pattern="**/*.md")

    kb = KnowledgeBase(kb_name)
    kb.build_index(documents, chunk_size=chunk_size, chunk_overlap=chunk_overlap)


def _build_conceptual_kb(
    kb_name: str,
    chunk_size: Optional[int],
    chunk_overlap: Optional[int],
) -> None:
    source_dir = PROJECT_ROOT / "data" / "knowledge_base" / "conceptual"
    if not source_dir.exists():
        raise FileNotFoundError(f"Missing source dir: {source_dir}")

    loader = ConceptualKnowledgeLoader(str(source_dir))
    documents = loader.load_all()

    kb = KnowledgeBase(kb_name)
    kb.build_index(documents, chunk_size=chunk_size, chunk_overlap=chunk_overlap)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build local vectorstores for knowledge bases.")
    parser.add_argument(
        "--type",
        type=str,
        default="concept",
        choices=["concept", "conceptual", "all"],
        help="Which KB to build.",
    )
    parser.add_argument("--chunk-size", type=int, default=None, help="Chunk size override.")
    parser.add_argument("--chunk-overlap", type=int, default=None, help="Chunk overlap override.")
    parser.add_argument("--concept-kb-name", type=str, default="concept", help="KB name for concepts.")
    parser.add_argument(
        "--conceptual-kb-name",
        type=str,
        default="conceptual_design",
        help="KB name for conceptual knowledge base.",
    )

    args = parser.parse_args()

    if args.type in ("concept", "all"):
        print("=" * 60)
        print(f"Building KB: {args.concept_kb_name}")
        print("=" * 60)
        _build_concept_kb(args.concept_kb_name, args.chunk_size, args.chunk_overlap)

    if args.type in ("conceptual", "all"):
        print("=" * 60)
        print(f"Building KB: {args.conceptual_kb_name}")
        print("=" * 60)
        _build_conceptual_kb(args.conceptual_kb_name, args.chunk_size, args.chunk_overlap)


if __name__ == "__main__":
    main()
