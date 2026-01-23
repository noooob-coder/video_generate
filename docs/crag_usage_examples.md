# CRAG 使用示例

## 1) 构建知识库

```bash
python scripts/build_knowledge_base.py --type concept
python scripts/build_knowledge_base.py --type conceptual
```

## 2) 基础检索

```python
from src.rag import CRAGPipeline

crag = CRAGPipeline(kb_name="concept", enable_query_rewrite=True, enable_web_search=False)
context, meta = crag.retrieve(query="孤独 叙事", top_k=5, verbose=False)
print(meta["retrieval_quality"])
print(context)
```

## 3) 针对“哲学概念库”的检索

```python
from src.rag import ConceptualRetriever

retriever = ConceptualRetriever(kb_name="conceptual_design", use_crag=True)
context, _ = retriever.retrieve("用福柯式权力视角设计一个角色冲突", top_k=5)
print(context)
```

