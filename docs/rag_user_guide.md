# RAG / CRAG 使用手册（剧本构建）

本项目保留 RAG/CRAG 模块，用于“概念设计 / 剧本生成”的参考素材检索与纠错式检索（Corrective RAG）。

## 支持的知识库

| kb_name | 源目录 | 用途 |
|---|---|---|
| `concept` | `data/knowledge_base/concepts/` | 通用创作素材（主题、叙事、表达方式等） |
| `conceptual_design` | `data/knowledge_base/conceptual/` | 哲学/思想方式知识库（用于概念设计与表达） |

## 构建向量库

```bash
python scripts/build_knowledge_base.py --type concept
python scripts/build_knowledge_base.py --type conceptual
python scripts/build_knowledge_base.py --type all
```

构建产物默认落在 `data/vectorstore/<kb_name>/`（该目录默认 gitignore）。

## 使用基础 RAG（RAGRetriever）

```python
from src.rag import RAGRetriever

retriever = RAGRetriever("concept")
context = retriever.retrieve_and_format(query="孤独 叙事", top_k=3, max_length=1200)
print(context)
```

## 使用 CRAG（推荐）

```python
from src.rag import CRAGPipeline

crag = CRAGPipeline(
    kb_name="concept",
    enable_query_rewrite=True,
    enable_web_search=False,
)

context, metadata = crag.retrieve(query="如何用荒诞主义表达孤独？", top_k=5, verbose=False)
print(metadata["retrieval_quality"])
print(context)
```

## 使用“概念知识库”检索（ConceptualRetriever）

```python
from src.rag import ConceptualRetriever

retriever = ConceptualRetriever(kb_name="conceptual_design", use_crag=True)
context, docs = retriever.retrieve("用虚无主义表达‘无意义感’有哪些视觉化策略？", top_k=5)
print(context)
```

