"""
Stage 1 - Step 1: 灵感来源分析（仅哲学层）。

目标：
- 识别灵感来源类型（个人经历/文学作品/真实事件/新闻/其他）
- 基于本地知识库 `data/knowledge_base/conceptual/` 的检索结果，提炼“灵感核心价值”

约束：
- 检索与检索改写必须立足于现有知识库（不凭空发明新流派/术语）
- 检索只允许使用 conceptual 知识库（CRAGPipeline 的 kb_name = conceptual_design）
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

from langchain_core.messages import HumanMessage, SystemMessage

from ...core import LangChainLLMProvider, PromptManager
from ...interfaces import ILLMProvider
from ...models import InspirationAnalysis
from ...rag.crag_pipeline import CRAGPipeline


class InspirationAnalyzer:
    _INSPIRATION_TYPES: Sequence[str] = ("个人经历", "文学作品", "真实事件", "新闻", "其他")

    def __init__(
        self,
        *,
        analyzer_llm: Optional[ILLMProvider] = None,
        kb_name: str = "conceptual_design",
        kb_root: Optional[Path] = None,
    ):
        self._prompt_manager = PromptManager()
        self._analyzer_llm = analyzer_llm or LangChainLLMProvider("inspiration_analyzer")

        self._pipeline = CRAGPipeline(
            kb_name=kb_name,
            enable_query_rewrite=True,
            enable_web_search=False,
        )

        project_root = Path(__file__).resolve().parents[3]
        self._kb_root = kb_root or (project_root / "data" / "knowledge_base")

    def analyze(
        self,
        user_input: str,
        *,
        seed_top_files: int = 6,
        retrieve_top_files: int = 10,
        max_context_chars: int = 5000,
    ) -> InspirationAnalysis:
        user_input = (user_input or "").strip()
        if not user_input:
            raise ValueError("user_input cannot be empty")

        retrieved_context, meta = self._pipeline.retrieve(
            query=user_input,
            top_k=retrieve_top_files,
            verbose=False,
        )

        bootstrap_infos = list(meta.get("bootstrap_document_infos") or [])
        final_infos = list(meta.get("document_infos") or [])

        seed_sources = self._sources_from_infos(bootstrap_infos)[:seed_top_files]
        retrieved_sources = self._sources_from_infos(final_infos)[:retrieve_top_files]

        rewritten_queries = [str(q).strip() for q in (meta.get("rewritten_queries") or []) if str(q).strip()]

        retrieved_context = (retrieved_context or "").strip()
        if len(retrieved_context) > max_context_chars:
            retrieved_context = retrieved_context[:max_context_chars]

        analysis_data = self._run_llm_analysis(
            user_input=user_input,
            retrieved_context=retrieved_context,
            seed_sources=seed_sources,
            retrieved_sources=retrieved_sources,
        )

        inspiration_type = str(analysis_data.get("inspiration_type") or "").strip()
        if inspiration_type not in self._INSPIRATION_TYPES:
            inspiration_type = self._infer_inspiration_type(user_input)

        key_themes = [str(x).strip() for x in (analysis_data.get("key_themes") or []) if str(x).strip()]
        key_themes = self._unique_preserve_order(key_themes)[:12]

        core_value = str(analysis_data.get("core_value") or "").strip()
        if not core_value:
            core_value = "在现实压力与自我价值之间，个体如何不被系统性规则吞噬。"

        inspiration_source = str(analysis_data.get("inspiration_source") or "").strip() or user_input

        return InspirationAnalysis(
            seed_sources=seed_sources,
            retrieved_sources=retrieved_sources,
            inspiration_source=inspiration_source,
            inspiration_type=inspiration_type,
            core_value=core_value,
            key_themes=key_themes,
            rewritten_queries=rewritten_queries,
            retrieved_context=retrieved_context,
        )

    def _run_llm_analysis(
        self,
        *,
        user_input: str,
        retrieved_context: str,
        seed_sources: List[str],
        retrieved_sources: List[str],
    ) -> Dict[str, Any]:
        system_prompt = self._prompt_manager.get("inspiration_analyzer")
        user_prompt = (
            f"用户灵感：\n{user_input}\n\n"
            f"seed_sources={seed_sources}\n"
            f"retrieved_sources={retrieved_sources}\n\n"
            f"检索片段（仅允许基于此进行抽象，不要编造未命中的框架）：\n{retrieved_context}\n"
        )

        try:
            response = self._analyzer_llm.invoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
        except Exception:
            return {
                "inspiration_source": user_input,
                "inspiration_type": self._infer_inspiration_type(user_input),
                "core_value": "在现实压力与自我价值之间，个体如何不被系统性规则吞噬。",
                "key_themes": ["劳动", "算法", "绩效", "尊严", "贫穷", "自我叙事"],
            }

        if not isinstance(response, str):
            response = str(response)

        try:
            data = json.loads(response)
        except Exception:
            data = {}

        if not isinstance(data, dict):
            data = {}

        return data

    def _infer_inspiration_type(self, user_input: str) -> str:
        text = user_input
        if any(k in text for k in ("我", "自己", "亲身", "经历")):
            return "个人经历"
        if any(k in text for k in ("小说", "诗", "电影", "书", "文学")):
            return "文学作品"
        if any(k in text for k in ("新闻", "报道", "热搜")):
            return "新闻"
        if any(k in text for k in ("真实", "案件", "事故", "事件")):
            return "真实事件"
        return "其他"

    def _sources_from_infos(self, infos: Iterable[Dict[str, Any]]) -> List[str]:
        sources: List[str] = []
        for info in infos:
            src = str((info or {}).get("source") or "").strip()
            if not src:
                continue
            sources.append(self._safe_relpath(src))
        return self._unique_preserve_order(sources)

    def _safe_relpath(self, path_str: str) -> str:
        try:
            path = Path(path_str)
        except Exception:
            return path_str

        try:
            rel = path.resolve().relative_to(self._kb_root.resolve())
            return str(rel).replace("\\", "/")
        except Exception:
            return str(path_str).replace("\\", "/")

    @staticmethod
    def _unique_preserve_order(items: Iterable[str]) -> List[str]:
        seen = set()
        out: List[str] = []
        for item in items:
            if item in seen:
                continue
            seen.add(item)
            out.append(item)
        return out

