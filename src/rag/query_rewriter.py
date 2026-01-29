"""
查询重写器

将用户查询重写为更适合检索的形式。

当提供 allowed_terms 时：
- 重写查询只能使用「用户原词」+「allowed_terms 中出现过的术语」+「通用检索词」
- 不要凭空发明新的哲学流派/术语/专有名词
"""

from __future__ import annotations

import re
from typing import List, Optional, Sequence, Set
from ..interfaces import ILLMProvider
from ..core import LangChainLLMProvider


class QueryRewriter:
    """
    查询重写器

    使用LLM将用户查询重写为更适合检索的形式
    """

    def __init__(
        self,
        llm_provider: ILLMProvider = None,
        max_rewrites: int = 2
    ):
        """
        初始化查询重写器

        Args:
            llm_provider: LLM提供者
            max_rewrites: 最大重写次数
        """
        self._llm_provider = llm_provider or LangChainLLMProvider("query_rewriter")
        self._max_rewrites = max_rewrites

    _GENERIC_ALLOWED_TOKENS: Set[str] = {
        "哲学",
        "思想",
        "理论",
        "结构",
        "权力",
        "规训",
        "监控",
        "压迫",
        "阶级",
        "劳动",
        "资本",
        "异化",
        "意义",
        "价值",
        "困境",
        "冲突",
        "叙事",
        "创伤",
        "主题",
        "关键词",
        "场景",
        "矛盾",
        "张力",
        "选择",
        "代价",
        "自由",
        "命运",
    }

    def rewrite(
        self,
        query: str,
        context: Optional[str] = None,
        *,
        allowed_terms: Optional[Sequence[str]] = None,
    ) -> List[str]:
        """
        重写查询

        Args:
            query: 原始查询
            context: 额外上下文（可选）

        Returns:
            重写后的查询列表
        """
        context_str = f"\n上下文: {context}" if context else ""
        allowed_terms_list = [t.strip() for t in (allowed_terms or []) if str(t).strip()]
        allowed_terms_str = ""
        if allowed_terms_list:
            preview = "\n".join(f"- {t}" for t in allowed_terms_list[:80])
            allowed_terms_str = f"\n\n可用术语（必须从中选用，不要发明新术语）:\n{preview}\n"

        prompt = f"""你是一个查询优化专家。请将用户查询重写为更适合检索的形式。

原始查询: {query}{context_str}{allowed_terms_str}

要求:
1. 提取核心关键词和概念
2. 扩展同义词和相关词
3. 去除冗余信息
4. 生成{self._max_rewrites}个不同角度的查询变体
5. 如果给出了“可用术语”列表：重写查询只能使用「用户原词」+「可用术语」+「通用检索词」，不要引入列表之外的专有名词/哲学流派/术语
6. 每条重写查询必须保留原始查询中的至少 2 个“原词关键词”（不要只输出流派名/人名）

请按照以下格式输出（每行一个查询）:
1. [第一个重写查询]
2. [第二个重写查询]

输出:"""

        response = self._llm_provider.invoke(prompt)

        # 解析重写查询
        rewrites = []
        for line in response.strip().split('\n'):
            line = line.strip()
            if line and (line[0].isdigit() or line.startswith('-')):
                # 去除编号
                query_text = line.split('.', 1)[-1].strip()
                query_text = query_text.lstrip('-').strip()
                if query_text:
                    rewrites.append(query_text)

        # 如果解析失败，使用原始查询
        if not rewrites:
            rewrites = [query]

        if allowed_terms_list:
            allowed_set = set(allowed_terms_list)
            grounded = [
                q for q in rewrites if self._is_grounded_query(q, original_query=query, allowed_terms=allowed_set)
            ]
            rewrites = grounded if grounded else [query]

        return rewrites[:self._max_rewrites]

    def _is_grounded_query(self, query: str, *, original_query: str, allowed_terms: Set[str]) -> bool:
        if not self._has_minimum_overlap(query, original_query):
            return False

        tokens = self._extract_tokens(query)
        for token in tokens:
            if token in self._GENERIC_ALLOWED_TOKENS:
                continue
            if token and token in original_query:
                continue
            if self._token_in_allowed(token, allowed_terms):
                continue
            return False
        return True

    def _has_minimum_overlap(self, rewritten_query: str, original_query: str) -> bool:
        original_tokens = set(self._extract_tokens(original_query))
        rewritten_tokens = self._extract_tokens(rewritten_query)

        overlap = 0
        for token in rewritten_tokens:
            if token in self._GENERIC_ALLOWED_TOKENS:
                continue
            if token in original_tokens or (token and token in original_query):
                overlap += 1
            if overlap >= 2:
                return True

        return False

    def _extract_tokens(self, text: str) -> List[str]:
        if not text:
            return []
        tokens: List[str] = []
        for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]{1,}|[\u4e00-\u9fff]{2,}", text):
            token = token.strip()
            if not token:
                continue
            tokens.append(token)
        return tokens[:120]

    def _token_in_allowed(self, token: str, allowed_terms: Set[str]) -> bool:
        if not token:
            return False
        if token in allowed_terms:
            return True
        for term in allowed_terms:
            if not term:
                continue
            if token in term or term in token:
                return True
        return False

    def expand_query(self, query: str) -> str:
        """
        扩展查询（添加同义词和相关词）

        Args:
            query: 原始查询

        Returns:
            扩展后的查询
        """
        prompt = f"""请扩展以下查询，添加同义词、相关词和概念：

查询: {query}

要求:
1. 保留原始关键词
2. 添加同义词
3. 添加相关概念
4. 输出为一个简洁的扩展查询

输出:"""

        response = self._llm_provider.invoke(prompt)
        return response.strip()

    def simplify_query(self, query: str) -> str:
        """
        简化查询（提取核心概念）

        Args:
            query: 原始查询

        Returns:
            简化后的查询
        """
        prompt = f"""请将以下查询简化为核心概念和关键词：

查询: {query}

要求:
1. 提取主要概念
2. 去除冗余词汇
3. 保留关键信息
4. 输出为简洁的关键词组合

输出:"""

        response = self._llm_provider.invoke(prompt)
        return response.strip()

    def decompose_query(self, query: str) -> List[str]:
        """
        分解复杂查询为多个子查询

        Args:
            query: 原始查询

        Returns:
            子查询列表
        """
        prompt = f"""请将以下复杂查询分解为多个简单的子查询：

查询: {query}

要求:
1. 识别查询中的多个意图
2. 每个子查询关注一个主题
3. 保持子查询的独立性

请按照以下格式输出（每行一个子查询）:
1. [第一个子查询]
2. [第二个子查询]
...

输出:"""

        response = self._llm_provider.invoke(prompt)

        # 解析子查询
        subqueries = []
        for line in response.strip().split('\n'):
            line = line.strip()
            if line and (line[0].isdigit() or line.startswith('-')):
                query_text = line.split('.', 1)[-1].strip()
                query_text = query_text.lstrip('-').strip()
                if query_text:
                    subqueries.append(query_text)

        return subqueries if subqueries else [query]

    def rewrite_with_feedback(
        self,
        query: str,
        feedback: str
    ) -> str:
        """
        基于反馈重写查询

        Args:
            query: 原始查询
            feedback: 检索反馈

        Returns:
            改进后的查询
        """
        prompt = f"""基于检索反馈，请改进以下查询：

原始查询: {query}

反馈: {feedback}

要求:
1. 根据反馈调整查询策略
2. 提升检索准确性
3. 保持查询意图

输出改进后的查询:"""

        response = self._llm_provider.invoke(prompt)
        return response.strip()
