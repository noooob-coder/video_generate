"""
嵌入模型管理器

支持多种嵌入模型：
- OpenAI Embeddings
- HuggingFace Embeddings
- 本地模型（无外部依赖的哈希 n-gram 向量）
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Optional
from langchain_openai import OpenAIEmbeddings
from langchain.embeddings.base import Embeddings

from ..core import ConfigManager


class EmbeddingManager:
    """
    嵌入模型管理器

    根据配置加载不同的嵌入模型
    """

    def __init__(self, config_manager: Optional[ConfigManager] = None):
        """
        初始化嵌入模型管理器

        Args:
            config_manager: 配置管理器（可选）
        """
        self._config_manager = config_manager or ConfigManager()
        self._embeddings: Optional[Embeddings] = None

    def get_embeddings(self) -> Embeddings:
        """
        获取嵌入模型实例

        Returns:
            Embeddings实例
        """
        if self._embeddings is None:
            self._embeddings = self._create_embeddings()
        return self._embeddings

    def _create_embeddings(self) -> Embeddings:
        """
        根据配置创建嵌入模型

        Returns:
            Embeddings实例
        """
        embedding_config = self._config_manager.get('rag.embedding_model', 'openai')

        if embedding_config == 'openai':
            return self._create_openai_embeddings()
        elif embedding_config == 'huggingface':
            return self._create_huggingface_embeddings()
        elif embedding_config == 'local':
            return self._create_local_embeddings()
        else:
            # 默认使用OpenAI
            return self._create_openai_embeddings()

    def _create_openai_embeddings(self) -> OpenAIEmbeddings:
        """
        创建OpenAI嵌入模型

        Returns:
            OpenAIEmbeddings实例
        """
        model = self._config_manager.get("embeddings.openai.model", "text-embedding-3-small")

        # Keep embeddings consistent with the project's api_sources config (and `.env`),
        # instead of relying on ad-hoc OPENAI_API_BASE/OPENAI_API_KEY environment variables.
        source_name = self._config_manager.get("embeddings.openai.source", "openai")
        source_config = self._config_manager.get_api_source(source_name)
        api_key = source_config.get("api_key")
        base_url = source_config.get("base_url")

        kwargs = {
            'model': model,
        }

        if api_key:
            kwargs['openai_api_key'] = api_key

        if base_url:
            kwargs['openai_api_base'] = base_url

        return OpenAIEmbeddings(**kwargs)

    def _create_huggingface_embeddings(self) -> Embeddings:
        """
        创建HuggingFace嵌入模型

        Returns:
            HuggingFaceEmbeddings实例
        """
        try:
            from langchain_community.embeddings import HuggingFaceEmbeddings

            model_name = self._config_manager.get(
                'embeddings.huggingface.model',
                'sentence-transformers/all-MiniLM-L6-v2'
            )

            return HuggingFaceEmbeddings(model_name=model_name)

        except ImportError:
            raise ImportError(
                "需要安装sentence-transformers: pip install sentence-transformers"
            )

    def _create_local_embeddings(self) -> Embeddings:
        """
        创建本地嵌入模型

        Returns:
            本地Embeddings实例
        """
        dim = int(self._config_manager.get("embeddings.local.dim", 1024))
        ngram = int(self._config_manager.get("embeddings.local.ngram", 2))
        return _HashedNgramEmbeddings(dim=dim, ngram=ngram)


class _HashedNgramEmbeddings(Embeddings):
    """
    A lightweight embedding implementation that does not require external services.

    It uses a stable hashing trick over character n-grams (CJK) and word tokens (Latin)
    to produce fixed-size vectors. This is not as semantically rich as modern embedding
    models, but is sufficient for KB-grounded retrieval without network dependencies.
    """

    def __init__(self, *, dim: int = 1024, ngram: int = 2):
        if dim <= 0:
            raise ValueError(f"dim must be > 0, got {dim}")
        if ngram <= 0:
            raise ValueError(f"ngram must be > 0, got {ngram}")
        self._dim = dim
        self._ngram = ngram

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self._dim
        for token in self._tokenize(text or ""):
            index = self._stable_hash(token) % self._dim
            vector[index] += 1.0
        return self._l2_normalize(vector)

    def _tokenize(self, text: str) -> list[str]:
        tokens: list[str] = []

        # Latin words
        tokens.extend(re.findall(r"[A-Za-z][A-Za-z0-9_-]{1,}", text))

        # CJK unigrams + n-grams (helps retrieval for short queries)
        for segment in re.findall(r"[\u4e00-\u9fff]{2,}", text):
            segment = segment.strip()
            tokens.extend(list(segment))
            if len(segment) <= self._ngram:
                tokens.append(segment)
                continue
            for i in range(0, len(segment) - self._ngram + 1):
                tokens.append(segment[i : i + self._ngram])

        return tokens[:5000]

    def _stable_hash(self, token: str) -> int:
        digest = hashlib.md5(token.encode("utf-8")).digest()
        return int.from_bytes(digest[:4], "little", signed=False)

    def _l2_normalize(self, vector: list[float]) -> list[float]:
        norm = math.sqrt(sum(x * x for x in vector))
        if norm <= 0:
            return vector
        return [x / norm for x in vector]
