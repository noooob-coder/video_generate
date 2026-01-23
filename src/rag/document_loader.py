"""
Document loader for building local knowledge bases.

This implementation is intentionally lightweight and avoids pulling in optional
deps from `langchain_community` that may transitively import heavy NLP stacks.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from langchain_core.documents import Document


class DocumentLoader:
    """Load local files/directories into LangChain `Document` objects."""

    def load_file(self, file_path: str) -> List[Document]:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        if path.is_dir():
            raise ValueError(f"Expected a file, got a directory: {file_path}")

        suffix = path.suffix.lower()

        if suffix in {".md", ".txt"}:
            content = path.read_text(encoding="utf-8")
            return [Document(page_content=content, metadata={"source": str(path)})]

        if suffix == ".pdf":
            return self._load_pdf(path)

        # Fallback: treat as UTF-8 text
        content = path.read_text(encoding="utf-8")
        return [Document(page_content=content, metadata={"source": str(path)})]

    def load_directory(
        self,
        directory_path: str,
        glob_pattern: str = "**/*.md",
        recursive: bool = True,
    ) -> List[Document]:
        base = Path(directory_path)
        if not base.exists():
            raise FileNotFoundError(f"Directory not found: {directory_path}")
        if not base.is_dir():
            raise ValueError(f"Expected a directory: {directory_path}")

        paths = base.rglob(glob_pattern) if recursive else base.glob(glob_pattern)
        documents: List[Document] = []

        for path in paths:
            if not path.is_file():
                continue
            if path.name.startswith("."):
                continue
            documents.extend(self.load_file(str(path)))

        return documents

    def create_document(self, content: str, metadata: Optional[dict] = None) -> Document:
        return Document(page_content=content, metadata=metadata or {})

    def _load_pdf(self, path: Path) -> List[Document]:
        try:
            from pypdf import PdfReader
        except Exception as e:  # pragma: no cover
            raise ImportError("PDF support requires `pypdf` (pip install pypdf).") from e

        reader = PdfReader(str(path))
        texts: List[str] = []
        for page in reader.pages:
            texts.append(page.extract_text() or "")

        content = "\n\n".join(texts).strip()
        return [Document(page_content=content, metadata={"source": str(path)})]

