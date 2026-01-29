"""
Knowledge base manager for RAG.

This module intentionally avoids importing `langchain_text_splitters` at import time,
to keep the repo runnable in environments where optional NLP deps (e.g. nltk/sklearn)
may be broken or unavailable.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from langchain_chroma import Chroma
from langchain_core.documents import Document

from ..core import ConfigManager
from .embeddings import EmbeddingManager


class KnowledgeBase:
    """Vector knowledge base backed by Chroma."""

    def __init__(
        self,
        name: str,
        persist_directory: Optional[str] = None,
        config_manager: Optional[ConfigManager] = None,
    ):
        self._name = name
        self._config_manager = config_manager or ConfigManager()
        self._embedding_manager = EmbeddingManager(self._config_manager)

        if persist_directory is None:
            project_root = Path(__file__).resolve().parents[2]
            persist_directory = str(project_root / "data" / "vectorstore" / name)

        self._persist_directory = persist_directory
        self._vectorstore: Optional[Chroma] = None

    @staticmethod
    def _split_documents(
        documents: List[Document],
        chunk_size: int,
        chunk_overlap: int,
    ) -> List[Document]:
        if chunk_size <= 0:
            raise ValueError(f"chunk_size must be > 0, got {chunk_size}")
        if chunk_overlap < 0:
            raise ValueError(f"chunk_overlap must be >= 0, got {chunk_overlap}")
        if chunk_overlap >= chunk_size:
            raise ValueError(f"chunk_overlap must be < chunk_size, got {chunk_overlap} >= {chunk_size}")

        chunks: List[Document] = []

        for doc in documents:
            text = doc.page_content or ""
            metadata = dict(doc.metadata or {})

            start = 0
            chunk_index = 0
            while start < len(text):
                end = min(len(text), start + chunk_size)
                chunk_text = text[start:end]

                chunk_meta = dict(metadata)
                chunk_meta["chunk_index"] = chunk_index

                chunks.append(Document(page_content=chunk_text, metadata=chunk_meta))

                if end >= len(text):
                    break

                start = end - chunk_overlap
                chunk_index += 1

        return chunks

    def build_index(
        self,
        documents: List[Document],
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
    ) -> None:
        if chunk_size is None:
            chunk_size = int(self._config_manager.get("rag.chunk_size", 1000))
        if chunk_overlap is None:
            chunk_overlap = int(self._config_manager.get("rag.chunk_overlap", 200))

        chunks = self._split_documents(documents, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

        print(f"Split documents: {len(documents)} docs -> {len(chunks)} chunks")

        embeddings = self._embedding_manager.get_embeddings()
        self._vectorstore = Chroma.from_documents(
            documents=chunks,
            embedding=embeddings,
            persist_directory=self._persist_directory,
        )

        print(f"Vectorstore persisted to: {self._persist_directory}")

    def load(self) -> bool:
        try:
            embeddings = self._embedding_manager.get_embeddings()
            self._vectorstore = Chroma(
                persist_directory=self._persist_directory,
                embedding_function=embeddings,
            )
            print(f"Loaded knowledge base: {self._name}")
            return True
        except Exception as e:
            print(f"Failed to load knowledge base '{self._name}': {e}")
            return False

    def add_documents(self, documents: List[Document]) -> None:
        if self._vectorstore is None:
            raise ValueError("Knowledge base not initialized. Call build_index() or load() first.")

        chunk_size = int(self._config_manager.get("rag.chunk_size", 1000))
        chunk_overlap = int(self._config_manager.get("rag.chunk_overlap", 200))
        chunks = self._split_documents(documents, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

        self._vectorstore.add_documents(chunks)
        print(f"Added {len(chunks)} chunks to knowledge base '{self._name}'")

    def search(self, query: str, top_k: Optional[int] = None) -> List[Document]:
        if self._vectorstore is None:
            raise ValueError("Knowledge base not initialized. Call build_index() or load() first.")

        if top_k is None:
            top_k = int(self._config_manager.get("rag.top_k", 5))

        return self._vectorstore.similarity_search(query, k=top_k)

    def search_with_score(
        self,
        query: str,
        top_k: Optional[int] = None,
        score_threshold: Optional[float] = None,
    ) -> List[tuple[Document, float]]:
        if self._vectorstore is None:
            raise ValueError("Knowledge base not initialized. Call build_index() or load() first.")

        if top_k is None:
            top_k = int(self._config_manager.get("rag.top_k", 5))

        if score_threshold is None:
            score_threshold = float(self._config_manager.get("rag.similarity_threshold", 0.7))

        # Chroma's `similarity_search_with_score` returns a distance (lower is better). Convert it
        # to a monotonic relevance score where higher is better, so downstream thresholds/sorting
        # remain consistent across CRAG components.
        #
        # We intentionally avoid relying on vectorstore-provided relevance helpers because the
        # distance->relevance mapping can vary across backends/metrics.
        results = self._vectorstore.similarity_search_with_score(query, k=top_k)

        scored: List[tuple[Document, float]] = []
        for doc, distance in results:
            try:
                d = float(distance)
            except Exception:
                continue
            if d <= 0:
                score = 1.0
            else:
                score = 1.0 / (1.0 + d)
            if score >= score_threshold:
                scored.append((doc, score))

        scored.sort(key=lambda x: x[1], reverse=True)
        return scored

    def get_vectorstore(self) -> Optional[Chroma]:
        return self._vectorstore

    def get_doc_count(self) -> int:
        if self._vectorstore is None:
            return 0
        try:
            return self._vectorstore._collection.count()
        except Exception:
            return 0
