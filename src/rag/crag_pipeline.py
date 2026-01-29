"""
CRAG Pipeline

整合查询重写、检索评估、知识融合的完整流程
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
from langchain_core.documents import Document

from ..core import ConfigManager
from .knowledge_base import KnowledgeBase
from .query_rewriter import QueryRewriter
from .retrieval_evaluator import RetrievalEvaluator, RetrievalQuality, DocumentRelevance
from .knowledge_fusion import KnowledgeFusion
from .web_search import WebSearcher, MockWebSearcher


class CRAGPipeline:
    """
    CRAG (Corrective RAG) Pipeline

    自适应的检索增强生成流程：
    1. 查询重写
    2. 知识库检索
    3. 质量评估
    4. 纠正措施（过滤/Web搜索）
    5. 知识融合
    """

    def __init__(
        self,
        kb_name: str,
        config_manager: Optional[ConfigManager] = None,
        enable_query_rewrite: bool = True,
        enable_web_search: bool = False
    ):
        """
        初始化CRAG Pipeline

        Args:
            kb_name: 知识库名称
            config_manager: 配置管理器
            enable_query_rewrite: 是否启用查询重写
            enable_web_search: 是否启用Web搜索
        """
        self._kb_name = kb_name
        self._config_manager = config_manager or ConfigManager()

        # 初始化组件
        self._knowledge_base = KnowledgeBase(kb_name, config_manager=config_manager)
        if not self._knowledge_base.load():
            raise RuntimeError(
                f"Knowledge base '{kb_name}' is not available. "
                f"Build it first: python scripts/build_knowledge_base.py --type conceptual "
                f"--conceptual-kb-name {kb_name}"
            )

        max_rewrites = int(self._config_manager.get("crag.query_rewrite.max_rewrites", 2))
        self._query_rewriter = QueryRewriter(max_rewrites=max_rewrites) if enable_query_rewrite else None
        self._retrieval_evaluator = RetrievalEvaluator()
        self._knowledge_fusion = KnowledgeFusion()

        # Web搜索（可选）
        if enable_web_search:
            try:
                self._web_searcher = WebSearcher()
                if not self._web_searcher.is_available():
                    print("Web搜索不可用，使用模拟搜索器")
                    self._web_searcher = MockWebSearcher()
            except Exception as e:
                print(f"Web搜索初始化失败: {e}, 使用模拟搜索器")
                self._web_searcher = MockWebSearcher()
        else:
            self._web_searcher = None

        # 配置参数
        self._enable_query_rewrite = enable_query_rewrite
        self._enable_web_search = enable_web_search

        # 统计信息
        self._stats = {
            "total_queries": 0,
            "query_rewrites": 0,
            "web_searches": 0,
            "quality_good": 0,
            "quality_ambiguous": 0,
            "quality_bad": 0
        }

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        verbose: bool = False
    ) -> Tuple[str, Dict]:
        """
        执行CRAG检索

        Args:
            query: 用户查询
            top_k: 返回文档数量
            verbose: 是否打印详细信息

        Returns:
            (格式化的上下文, 元数据)
        """
        self._stats["total_queries"] += 1

        if verbose:
            print(f"\n{'='*60}")
            print(f"CRAG Pipeline: {self._kb_name}")
            print(f"{'='*60}")
            print(f"原始查询: {query}")

        metadata: Dict[str, Any] = {
            "original_query": query,
            "rewritten_queries": [],
            "retrieval_quality": None,
            "web_search_used": False,
            "num_internal_docs": 0,
            "num_external_docs": 0,
            # Traceability helpers (JSON-friendly).
            "bootstrap_document_infos": [],
            "document_infos": [],
        }

        # 步骤1: bootstrap 检索（用于提取 KB 术语，确保改写“立足于数据库”）
        bootstrap_docs = self._knowledge_base.search_with_score(
            query,
            top_k=top_k * 2,
            score_threshold=0.0,
        )
        bootstrap_docs = self._knowledge_fusion.fuse(bootstrap_docs, [])
        metadata["bootstrap_document_infos"] = [self._to_document_info(d, s) for d, s in bootstrap_docs]

        allowed_terms = self._collect_allowed_terms(bootstrap_docs)
        rewrite_context = self._build_rewrite_context(bootstrap_docs, allowed_terms)

        # 步骤2: 查询重写（可选）
        queries_to_search = [query]
        if self._enable_query_rewrite and self._query_rewriter:
            rewritten = self._query_rewriter.rewrite(
                query,
                context=rewrite_context,
                allowed_terms=sorted(allowed_terms),
            )
            rewritten = [q for q in rewritten if q and q.strip()]
            rewritten = [q.strip() for q in rewritten if q.strip() and q.strip() != query]
            if rewritten:
                queries_to_search = [query] + rewritten
                metadata["rewritten_queries"] = rewritten
                self._stats["query_rewrites"] += 1

                if verbose:
                    print("\n[查询重写]")
                    for i, q in enumerate(rewritten, 1):
                        print(f"  {i}. {q}")

        # 步骤3: 知识库检索
        all_internal_docs: List[Tuple[Document, float]] = []
        for q in queries_to_search:
            docs = self._knowledge_base.search_with_score(q, top_k=top_k * 2, score_threshold=0.0)
            all_internal_docs.extend(docs)

        # 去重并排序
        all_internal_docs = self._knowledge_fusion.fuse(all_internal_docs, [])

        if verbose:
            print(f"\n[内部检索] 找到 {len(all_internal_docs)} 个文档")

        # 步骤4: 质量评估
        retrieval_quality = self._retrieval_evaluator.evaluate_retrieval(
            query,
            all_internal_docs
        )
        metadata["retrieval_quality"] = retrieval_quality.value

        if verbose:
            print(f"[质量评估] {retrieval_quality.value.upper()}")

        # 更新统计
        if retrieval_quality == RetrievalQuality.GOOD:
            self._stats["quality_good"] += 1
        elif retrieval_quality == RetrievalQuality.AMBIGUOUS:
            self._stats["quality_ambiguous"] += 1
        else:
            self._stats["quality_bad"] += 1

        # 步骤5: 纠正措施
        external_docs = []

        if retrieval_quality == RetrievalQuality.AMBIGUOUS:
            # 中等质量：过滤文档
            if verbose:
                print("[纠正措施] 过滤低相关性文档")

            all_internal_docs = self._retrieval_evaluator.filter_documents(
                query,
                all_internal_docs,
                min_relevance=DocumentRelevance.PARTIALLY_RELEVANT
            )

            if verbose:
                print(f"  过滤后剩余: {len(all_internal_docs)} 个文档")

        elif retrieval_quality == RetrievalQuality.BAD:
            # 低质量：触发Web搜索
            if self._enable_web_search and self._web_searcher:
                if verbose:
                    print("[纠正措施] 触发Web搜索")

                external_docs = self._web_searcher.search(query)
                metadata["web_search_used"] = True
                self._stats["web_searches"] += 1

                if verbose:
                    print(f"  Web搜索返回: {len(external_docs)} 个结果")
            else:
                if verbose:
                    print("[纠正措施] Web搜索未启用，保留现有结果")

        # 步骤6: 知识融合
        final_docs = self._knowledge_fusion.fuse(
            all_internal_docs,
            external_docs
        )

        metadata["num_internal_docs"] = len([d for d in final_docs if d[0].metadata.get('source_type') != 'external'])
        metadata["num_external_docs"] = len([d for d in final_docs if d[0].metadata.get('source_type') == 'external'])

        if verbose:
            print(f"\n[知识融合]")
            print(f"  内部文档: {metadata['num_internal_docs']}")
            print(f"  外部文档: {metadata['num_external_docs']}")
            print(f"  总计: {len(final_docs)}")

        # 用于上游追溯：保留最终文档对象 + JSON 友好的简化信息
        metadata["documents"] = [doc for doc, _ in final_docs]
        metadata["scored_documents"] = final_docs
        metadata["document_infos"] = [self._to_document_info(d, s) for d, s in final_docs]

        # 步骤7: 格式化上下文
        context = self._format_context(final_docs, query)

        if verbose:
            print(f"\n[上下文生成] 长度: {len(context)} 字符")
            print(f"{'='*60}\n")

        return context, metadata

    @staticmethod
    def _to_document_info(doc: Document, score: float) -> Dict[str, Any]:
        md = dict(doc.metadata or {})
        return {
            "source": md.get("source", ""),
            "source_type": md.get("source_type", "internal"),
            "thought": md.get("thought", ""),
            "philosopher": md.get("philosopher", ""),
            "section": md.get("section", ""),
            "concept_name": md.get("concept_name", ""),
            "use_case": md.get("use_case", ""),
            "score": float(score),
        }

    @staticmethod
    def _collect_allowed_terms(docs: Sequence[Tuple[Document, float]]) -> Set[str]:
        terms: Set[str] = set()
        for doc, _ in docs:
            md = doc.metadata or {}
            # Only keep human-meaningful KB terms; avoid internal keys like section/use_case
            # and avoid file paths to prevent noisy rewrites.
            for key in ("thought", "philosopher", "concept_name"):
                value = md.get(key)
                if isinstance(value, str) and value.strip():
                    terms.add(value.strip())

            # Also allow terms that actually appear in KB text, so query rewrite can stay grounded
            # without being limited to metadata labels only.
            for token in CRAGPipeline._extract_kb_tokens(doc.page_content or ""):
                terms.add(token)
        cleaned: Set[str] = set()
        for term in terms:
            term = (term or "").strip()
            if not term:
                continue
            if len(term) > 80:
                continue
            if any(x in term for x in ("/", "\\", ":", ".md")):
                continue
            cleaned.add(term)
        return cleaned

    @staticmethod
    def _extract_kb_tokens(text: str, *, max_tokens: int = 300) -> Set[str]:
        import re

        tokens: Set[str] = set()
        if not text:
            return tokens

        sample = text[:1200]
        for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]{1,}|[\u4e00-\u9fff]{2,}", sample):
            token = token.strip()
            if not token:
                continue
            if len(token) > 20:
                continue
            tokens.add(token)
            if len(tokens) >= max_tokens:
                break
        return tokens

    @staticmethod
    def _build_rewrite_context(
        docs: Sequence[Tuple[Document, float]],
        allowed_terms: Set[str],
        *,
        max_snippet_chars: int = 600,
    ) -> str:
        if not docs:
            return ""

        parts: List[str] = []
        if allowed_terms:
            parts.append("KB术语提示（来自本地conceptual知识库检索结果）：")
            for term in sorted(list(allowed_terms))[:80]:
                parts.append(f"- {term}")

        parts.append("\n检索片段（用于改写时的语义锚点）：")
        for idx, (doc, _) in enumerate(docs[:3], 1):
            snippet = (doc.page_content or "").strip().replace("\n", " ")
            if len(snippet) > max_snippet_chars:
                snippet = snippet[:max_snippet_chars] + "..."
            parts.append(f"[{idx}] {snippet}")

        return "\n".join(parts).strip()

    def _format_context(
        self,
        documents: List[Tuple[Document, float]],
        query: str
    ) -> str:
        """
        格式化检索上下文

        Args:
            documents: 文档列表
            query: 查询

        Returns:
            格式化的上下文字符串
        """
        if not documents:
            return f"未找到与'{query}'相关的参考资料。"

        context_parts = [f"基于查询'{query}'的参考资料：\n"]

        for idx, (doc, score) in enumerate(documents, 1):
            source = doc.metadata.get('source', 'unknown')
            source_type = doc.metadata.get('source_type', 'internal')

            type_label = "内部知识库" if source_type != 'external' else "外部知识源"

            context_parts.append(
                f"\n[参考{idx}] ({type_label}, 相关度: {score:.2f})\n"
                f"来源: {source}\n"
                f"{doc.page_content}\n"
            )

        return "\n".join(context_parts)

    def get_stats(self) -> Dict:
        """获取统计信息"""
        return self._stats.copy()

    def reset_stats(self):
        """重置统计信息"""
        self._stats = {
            "total_queries": 0,
            "query_rewrites": 0,
            "web_searches": 0,
            "quality_good": 0,
            "quality_ambiguous": 0,
            "quality_bad": 0
        }

    def is_available(self) -> bool:
        """检查Pipeline是否可用"""
        return self._knowledge_base.get_vectorstore() is not None
