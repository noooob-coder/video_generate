"""
Query the artifact RAG index for fast retrieval.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.rag import RAGRetriever


def _trim(text: str, limit: int) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


def main() -> None:
    parser = argparse.ArgumentParser(description="Query artifact vectorstore.")
    parser.add_argument("query", type=str, help="Search query text")
    parser.add_argument("--kb-name", type=str, default="pipeline_artifacts")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--preview-chars", type=int, default=260)
    args = parser.parse_args()

    retriever = RAGRetriever(args.kb_name, auto_load=True)
    if not retriever.is_available():
        raise SystemExit(
            f"Knowledge base '{args.kb_name}' is not available. "
            "Build it first: python scripts/build_artifact_rag.py"
        )

    top_k = max(1, int(args.top_k))
    results = retriever.retrieve(args.query, top_k=top_k, with_score=True)
    fallback_used = False
    if not results:
        # Fallback to non-score retrieval to avoid empty output when score threshold is strict.
        results = retriever.retrieve(args.query, top_k=top_k, with_score=False)
        fallback_used = True
    if not results:
        print("No results.")
        return

    print("=" * 60)
    print(f"Query: {args.query}")
    print(f"KB: {args.kb_name}")
    if fallback_used:
        print("Mode: fallback (no-score retrieval)")
    print("=" * 60)

    for idx, item in enumerate(results, 1):
        score = None
        doc = item
        if isinstance(item, tuple) and len(item) == 2:
            doc, score = item
        source = ""
        if getattr(doc, "metadata", None):
            source = str(doc.metadata.get("source", ""))
        preview = _trim(getattr(doc, "page_content", ""), max(80, int(args.preview_chars)))
        score_text = f"{float(score):.4f}" if score is not None else "-"
        print(f"[{idx}] score={score_text} source={source}")
        print(preview)
        print("-" * 60)


if __name__ == "__main__":
    main()
