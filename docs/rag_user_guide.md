# RAG / CRAG 使用手册（可选）

当前项目的知识库检索以 `data/knowledge_base/conceptual/` 的哲学观点为唯一来源；默认实现不依赖向量库。

如需构建向量库（用于 RAG/CRAG），只支持 `conceptual_design`：

| kb_name | 源目录 | 用途 |
|---|---|---|
| `conceptual_design` | `data/knowledge_base/conceptual/` | 哲学/思想方式知识库检索 |

## 构建向量库

```bash
python scripts/build_knowledge_base.py --type conceptual
```

向量库默认落在 `data/vectorstore/<kb_name>/`（该目录默认 gitignore）。

## 使用基础 RAG（RAGRetriever）

```python
from src.rag import RAGRetriever

retriever = RAGRetriever("conceptual_design")
context = retriever.retrieve_and_format(query="规训 评分系统 主体性", top_k=3, max_length=1200)
print(context)
```

## 使用 CRAG（推荐）

```python
from src.rag import CRAGPipeline

crag = CRAGPipeline(
    kb_name="conceptual_design",
    enable_query_rewrite=True,
    enable_web_search=False,
)

context, metadata = crag.retrieve(query="算法治理如何塑造主体性？", top_k=5, verbose=False)
print(metadata["retrieval_quality"])
print(context)
```

## 使用“概念知识库”检索（ConceptualRetriever）

```python
from src.rag import ConceptualRetriever

retriever = ConceptualRetriever(kb_name="conceptual_design", use_crag=True)
context, docs = retriever.retrieve("用虚无主义表达“无意义感”有哪些可视化策略？", top_k=5)
print(context)
```

