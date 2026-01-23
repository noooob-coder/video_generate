# 如何把检索结果接入生成/审核（RAG Integration）

当前仓库的生成器/审核器默认不“自动”调用 RAG。最简单的集成方式是：

1) 先用 `CRAGPipeline` / `RAGRetriever` / `ConceptualRetriever` 检索得到 `context`
2) 把 `context` 拼进你的主题/灵感输入里，再调用生成/审核

## 示例：把检索结果接入剧本生成

```python
from src.rag import CRAGPipeline
from src.script_generator import ScriptGenerator

theme = "孤独与时间"
crag = CRAGPipeline(kb_name="concept", enable_query_rewrite=True, enable_web_search=False)
context, _ = crag.retrieve(query=theme, top_k=5, verbose=False)

script = ScriptGenerator().generate(
    theme=f"{theme}\n\n【参考资料】\n{context}"
)
print(script.content)
```

## 示例：把检索结果接入概念设计（Stage 1）

```python
from src.rag import ConceptualRetriever
from src.script_generator import ConceptualDesigner

inspiration = "我想写一个‘无意义感’逐渐吞噬人的故事。"
retriever = ConceptualRetriever(kb_name="conceptual_design", use_crag=True)
context, _ = retriever.retrieve(inspiration, top_k=5)

design = ConceptualDesigner().design(
    user_input=f"{inspiration}\n\n【哲学参考】\n{context}"
)
```

## Prompt 入口提醒

- `config/prompts.yaml`：你也可以把“参考资料”的格式要求写进 `script_generator` / `conceptual_designer` prompt
- `src/core/prompt_manager.py`：如 `config/prompts.yaml` 缺失，会回退到默认 prompt

