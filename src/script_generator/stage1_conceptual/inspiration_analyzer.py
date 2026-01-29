"""
Stage 1 - Inspiration source analysis.

Goal:
- Identify inspiration type (个人经历/文学作品/真实事件/新闻/其他)
- Derive a "core value" grounded in the current knowledge base

Important constraint:
All retrieval queries and query rewrites must be grounded in the existing KB:
- `data/knowledge_base/conceptual/`
- `data/knowledge_base/concepts/`
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Set, Tuple

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import InspirationAnalysis


@dataclass(frozen=True)
class _MatchedFile:
    path: Path
    score: float
    matched_terms: Tuple[str, ...]


class InspirationAnalyzer:
    """
    Analyze user's inspiration with KB-grounded retrieval and query rewriting.

    This class does NOT require vectorstore to exist; it searches directly on source KB markdown files
    and only uses terms that can be found in those files (plus the user's own input).
    """

    _INSPIRATION_TYPES = ("个人经历", "文学作品", "真实事件", "新闻", "其他")
    _GENERIC_ALLOWED_TOKENS: Set[str] = {
        "主题",
        "冲突",
        "情绪",
        "价值",
        "核心价值",
        "表达",
        "叙事",
        "影视化应用",
        "具象化表达",
        "核心概念",
        "概述",
        "对比",
        "批评",
        "标签",
        "角色",
    }

    _BANNED_SUBSTRINGS: Tuple[str, ...] = (
        "一个",
        "关于",
        "我想",
        "想写",
        "如何",
        "什么",
        "为何",
        "为什么",
        "请",
        "需要",
        "可以",
    )

    def __init__(
        self,
        query_rewrite_llm: Optional[ILLMProvider] = None,
        analyzer_llm: Optional[ILLMProvider] = None,
        kb_root: Optional[Path] = None,
    ):
        self._prompt_manager = PromptManager()

        self._query_rewrite_llm = query_rewrite_llm or LangChainLLMProvider("inspiration_query_rewriter")
        self._analyzer_llm = analyzer_llm or LangChainLLMProvider("inspiration_analyzer")

        project_root = Path(__file__).resolve().parents[3]
        self._kb_root = kb_root or (project_root / "data" / "knowledge_base")

        self._kb_conceptual = self._kb_root / "conceptual"
        self._kb_concepts = self._kb_root / "concepts"

    def analyze(
        self,
        user_input: str,
        *,
        rewrite_count: int = 3,
        seed_top_files: int = 6,
        retrieve_top_files: int = 10,
        max_context_chars: int = 5000,
    ) -> InspirationAnalysis:
        """
        Run inspiration analysis for Stage 1 step 1.
        """
        user_input = (user_input or "").strip()
        if not user_input:
            raise ValueError("user_input cannot be empty")

        seed_matches = self._search_kb_files(
            query=user_input,
            top_n=seed_top_files,
        )
        seed_sources = [self._safe_relpath(m.path) for m in seed_matches]
        seed_context = self._build_context(seed_matches, query=user_input, max_chars=2000)

        allowed_terms, kb_terms = self._build_allowed_terms(user_input, seed_matches)

        rewritten_queries = self._rewrite_queries_grounded(
            user_input=user_input,
            seed_context=seed_context,
            allowed_terms=allowed_terms,
            kb_terms=kb_terms,
            rewrite_count=rewrite_count,
        )

        # Retrieval grounded on KB (source markdown), driven by rewritten queries.
        retrieved_matches = self._retrieve_with_queries(rewritten_queries, top_n=retrieve_top_files)
        retrieved_sources = [self._safe_relpath(m.path) for m in retrieved_matches]
        retrieved_context = self._build_context(retrieved_matches, query=user_input, max_chars=max_context_chars)

        analysis = self._llm_analyze(user_input, retrieved_context)

        return InspirationAnalysis(
            inspiration_source=user_input,
            inspiration_type=analysis.get("inspiration_type", "其他"),
            core_value=analysis.get("core_value", "").strip() or "待补充：请提供更具体的灵感背景与冲突。",
            key_themes=analysis.get("key_themes", []),
            rewritten_queries=rewritten_queries,
            seed_sources=seed_sources,
            retrieved_sources=retrieved_sources,
            retrieved_context=retrieved_context,
        )

    # ----------------------------
    # Grounded query rewriting
    # ----------------------------

    def _rewrite_queries_grounded(
        self,
        *,
        user_input: str,
        seed_context: str,
        allowed_terms: Set[str],
        kb_terms: Set[str],
        rewrite_count: int,
    ) -> List[str]:
        rewrite_count = max(1, min(5, int(rewrite_count)))

        allowed_terms_preview = "\n".join(sorted(list(allowed_terms))[:120])

        system_prompt = self._prompt_manager.get("inspiration_query_rewriter")
        user_prompt = (
            f"用户灵感/想法：\n{user_input}\n\n"
            f"知识库相关片段（仅供使用其中的词汇）：\n{seed_context}\n\n"
            "允许使用的关键词（只能使用这些词 + 用户原词；不要新增未出现的哲学流派/概念名）：\n"
            f"{allowed_terms_preview}\n\n"
            f"请输出 {rewrite_count} 条检索查询，每行 1 条，不要编号。"
        )

        try:
            response = self._query_rewrite_llm.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
        except Exception:
            return self._deterministic_rewrites(user_input, allowed_terms, kb_terms, rewrite_count)

        if not isinstance(response, str):
            response = str(response)

        candidates = [line.strip() for line in response.splitlines() if line.strip()]
        candidates = candidates[:rewrite_count]

        validated = [q for q in candidates if self._is_query_grounded(q, allowed_terms)]
        if len(validated) >= rewrite_count:
            return validated[:rewrite_count]

        # Fallback: deterministic rewrites built only from existing KB + user input.
        return self._deterministic_rewrites(user_input, allowed_terms, kb_terms, rewrite_count)

    def _is_query_grounded(self, query: str, allowed_terms: Set[str]) -> bool:
        tokens = self._extract_terms(query, max_terms=120, min_token_len=2, prefer_short=True)
        for token in tokens:
            if token in allowed_terms:
                continue
            if token in self._GENERIC_ALLOWED_TOKENS:
                continue
            # If the model introduces an unseen term, reject.
            return False
        return True

    def _deterministic_rewrites(
        self,
        user_input: str,
        allowed_terms: Set[str],
        kb_terms: Set[str],
        rewrite_count: int,
    ) -> List[str]:
        def contains_cjk(token: str) -> bool:
            return any("\u4e00" <= ch <= "\u9fff" for ch in token)

        user_terms = self._extract_terms(user_input, max_terms=40, min_token_len=2, prefer_short=True)
        kb_terms_ordered = [t for t in sorted(kb_terms, key=lambda x: (-len(x), x)) if len(t) >= 2]
        kb_terms_cjk = [t for t in kb_terms_ordered if contains_cjk(t)]
        kb_terms_latin = [t for t in kb_terms_ordered if not contains_cjk(t)]
        kb_terms_compact_cjk = [t for t in kb_terms_cjk if 2 <= len(t) <= 6]

        overlap_terms = [t for t in kb_terms_compact_cjk if t in user_input]
        overlap_terms = sorted(list(dict.fromkeys(overlap_terms)), key=lambda x: (-len(x), x))

        user_terms_kb_hit = [t for t in user_terms if t in kb_terms]
        user_terms_rest = [t for t in user_terms if t not in user_terms_kb_hit]

        # Prefer user's own terms, then add KB terms that were actually matched.
        merged: List[str] = []
        for term in overlap_terms + user_terms_kb_hit + kb_terms_compact_cjk + user_terms_rest + kb_terms_latin:
            if term not in merged and term not in self._GENERIC_ALLOWED_TOKENS:
                merged.append(term)
            if len(merged) >= 10:
                break

        core = " ".join(merged[:6]).strip() or user_input

        variants = [
            core,
            f"{core} 影视化应用 叙事 冲突",
            f"{core} 具象化表达 情绪 主题",
            f"{core} 核心概念 对比",
            f"{core} 标签 批评",
        ]
        return variants[:rewrite_count]

    # ----------------------------
    # KB search (source markdown)
    # ----------------------------

    def _retrieve_with_queries(self, queries: Sequence[str], top_n: int) -> List[_MatchedFile]:
        all_matches: List[_MatchedFile] = []
        seen: Set[Path] = set()

        for q in queries:
            matches = self._search_kb_files(query=q, top_n=top_n)
            for m in matches:
                if m.path in seen:
                    continue
                seen.add(m.path)
                all_matches.append(m)

        all_matches.sort(key=lambda m: (-m.score, str(m.path)))
        return all_matches[:top_n]

    def _search_kb_files(self, *, query: str, top_n: int) -> List[_MatchedFile]:
        terms = self._extract_terms(query, max_terms=220, min_token_len=2, prefer_short=True)
        if not terms:
            terms = [query]

        candidates = list(self._iter_kb_markdown_files())
        scored: List[_MatchedFile] = []

        for path in candidates:
            try:
                content = path.read_text(encoding="utf-8")
            except Exception:
                continue

            matched = [t for t in terms if t and t in content]
            if not matched:
                continue

            score = float(sum(len(t) ** 2 for t in matched))
            scored.append(_MatchedFile(path=path, score=score, matched_terms=tuple(matched[:10])))

        scored.sort(key=lambda m: (-m.score, str(m.path)))
        return scored[: max(1, int(top_n))]

    def _iter_kb_markdown_files(self) -> Iterable[Path]:
        for base in (self._kb_conceptual, self._kb_concepts):
            if not base.exists():
                continue
            for path in base.rglob("*.md"):
                try:
                    rel_parts = path.relative_to(base).parts
                except Exception:
                    rel_parts = path.parts
                if any(part.startswith("_") for part in rel_parts):
                    continue
                yield path

    def _build_allowed_terms(self, user_input: str, seed_matches: Sequence[_MatchedFile]) -> Tuple[Set[str], Set[str]]:
        allowed: Set[str] = set(self._extract_terms(user_input, max_terms=220, min_token_len=2, prefer_short=True))
        kb_terms: Set[str] = set()

        for match in seed_matches:
            try:
                content = match.path.read_text(encoding="utf-8")
            except Exception:
                continue

            # Extract headings and tags for grounding.
            headings = [line.strip("# ").strip() for line in content.splitlines() if line.startswith("#")]
            for h in headings[:25]:
                for term in self._extract_terms(h, max_terms=80, min_token_len=2, prefer_short=True):
                    kb_terms.add(term)

            # Also include the matched terms themselves.
            for term in match.matched_terms:
                kb_terms.add(term)

        # Keep generics.
        allowed.update(kb_terms)
        allowed.update(self._GENERIC_ALLOWED_TOKENS)

        allowed = {t for t in allowed if not self._is_banned_term(t)}
        kb_terms = {t for t in kb_terms if not self._is_banned_term(t)}

        return allowed, kb_terms

    def _build_context(self, matches: Sequence[_MatchedFile], *, query: str, max_chars: int) -> str:
        parts: List[str] = []
        budget = max(500, int(max_chars))

        for m in matches:
            try:
                content = m.path.read_text(encoding="utf-8")
            except Exception:
                continue

            rel = self._safe_relpath(m.path)
            snippet = self._extract_snippet(content, list(m.matched_terms), max_chars=800)

            block = f"## {rel}\n{snippet}\n"
            if sum(len(p) for p in parts) + len(block) > budget:
                break
            parts.append(block)

        if not parts:
            return f"（知识库中未匹配到与“{query}”直接相关的片段）"
        return "\n".join(parts).strip()

    def _extract_snippet(self, content: str, terms: Sequence[str], max_chars: int) -> str:
        lines = content.splitlines()
        headings = [line for line in lines if line.startswith("#")][:12]

        matched_lines: List[str] = []
        if terms:
            for line in lines:
                if any(t in line for t in terms):
                    matched_lines.append(line)
                if len("\n".join(matched_lines)) > max_chars:
                    break

        snippet = "\n".join(headings + [""] + matched_lines).strip()
        return snippet[:max_chars]

    def _safe_relpath(self, path: Path) -> str:
        try:
            return str(path.relative_to(self._kb_root.parent))
        except Exception:
            return str(path)

    # ----------------------------
    # LLM analysis
    # ----------------------------

    def _llm_analyze(self, user_input: str, retrieved_context: str) -> dict:
        system_prompt = self._prompt_manager.get("inspiration_analyzer")
        user_prompt = (
            f"用户灵感：\n{user_input}\n\n"
            f"知识库检索结果（仅供参考，不要编造未出现的信息）：\n{retrieved_context}\n\n"
            "请输出 JSON："
        )

        try:
            response = self._analyzer_llm.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
        except Exception:
            return {
                "inspiration_type": "其他",
                "core_value": "",
                "key_themes": [],
            }

        if not isinstance(response, str):
            response = str(response)

        try:
            data = json.loads(response)
        except Exception:
            return {
                "inspiration_type": "其他",
                "core_value": "",
                "key_themes": [],
            }

        inspiration_type = str(data.get("inspiration_type", "其他")).strip()
        if inspiration_type not in self._INSPIRATION_TYPES:
            inspiration_type = "其他"

        core_value = str(data.get("core_value", "")).strip()
        key_themes = data.get("key_themes", [])
        if not isinstance(key_themes, list):
            key_themes = []
        key_themes = [str(x).strip() for x in key_themes if str(x).strip()]
        key_themes = key_themes[:12]

        return {
            "inspiration_type": inspiration_type,
            "core_value": core_value,
            "key_themes": key_themes,
        }

    # ----------------------------
    # Tokenization helpers
    # ----------------------------

    def _extract_terms(
        self,
        text: str,
        *,
        max_terms: int,
        min_token_len: int,
        prefer_short: bool = False,
    ) -> List[str]:
        text = (text or "").strip()
        if not text:
            return []

        chinese_seqs = re.findall(r"[\u4e00-\u9fff]{%d,}" % min_token_len, text)
        latin_seqs = re.findall(r"[A-Za-z0-9]{%d,}" % min_token_len, text)

        terms: Set[str] = set()

        for seq in chinese_seqs:
            seq = seq.strip()
            if not seq:
                continue
            # Add n-grams (2-4) to improve matching without external tokenizers.
            for n in (4, 3, 2):
                if len(seq) < n:
                    continue
                for i in range(0, len(seq) - n + 1):
                    terms.add(seq[i : i + n])
            if len(seq) <= 8:
                terms.add(seq)

        for seq in latin_seqs:
            terms.add(seq.lower())

        if prefer_short:
            def sort_key(token: str) -> tuple:
                length = len(token)
                if 2 <= length <= 4:
                    bucket = 0
                elif 5 <= length <= 8:
                    bucket = 1
                else:
                    bucket = 2
                return (bucket, -length, token)

            ordered = sorted(list(terms), key=sort_key)
        else:
            ordered = sorted(list(terms), key=lambda x: (-len(x), x))
        filtered = [t for t in ordered if not self._is_banned_term(t)]
        return filtered[:max_terms]

    def _is_banned_term(self, term: str) -> bool:
        term = (term or "").strip()
        if not term:
            return True
        for bad in self._BANNED_SUBSTRINGS:
            if bad and bad in term:
                return True
        return False
