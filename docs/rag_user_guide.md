# RAG / CRAG 使用手册（可选）

当前项目的知识库检索以 `data/knowledge_base/conceptual/` 的哲学观点为唯一来源；Stage 1 Step 1 默认使用向量库（CRAGPipeline：检索 + 改写 + 评估 + 融合）。

如需构建向量库（用于 RAG/CRAG），只支持 `conceptual_design`：

| kb_name | 源目录 | 用途 |
|---|---|---|
| `conceptual_design` | `data/knowledge_base/conceptual/` | 哲学/思想方式知识库检索 |

## 构建向量库

```bash
python scripts/build_knowledge_base.py --type conceptual
```

向量库默认落在 `data/vectorstore/<kb_name>/`（该目录默认 gitignore）。

## 嵌入模型（Embeddings）

嵌入模型通过 `config/config.yaml` 控制：

- `rag.embedding_model`: `local` / `openai` / `huggingface`
  - `local`：默认启用，无外部依赖的哈希 n-gram 向量（适合离线/无 Embeddings API 场景）
  - `openai`：使用 `api_sources` 中配置的 OpenAI 兼容 embeddings 接口
  - `huggingface`：需要额外安装 `sentence-transformers`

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

## 构建“产物知识库”（Artifact RAG，数据库驱动）

当你需要检索 Step1-Step10 的中间产物与中间件事件时，使用数据库驱动的产物 RAG：

```bash
python scripts/build_artifact_rag.py --db-path data/artifacts/artifacts.db --kb-name pipeline_artifacts
```

该命令会：
- 扫描 `tmp/`、`docs/`、`config/`、`README.md`
- 写入 `data/artifacts/artifacts.db`
- 从数据库读取并构建向量索引 `data/vectorstore/pipeline_artifacts/`

快速查询：

```bash
python scripts/query_artifact_rag.py "step10 压力测试 中段塌陷" --kb-name pipeline_artifacts --top-k 5
```
