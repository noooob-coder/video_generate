# CRAG（Corrective RAG）架构说明

CRAG 在传统 RAG 之上增加“检索质量评估 + 纠错步骤”，目标是减少不相关结果、在必要时重写查询，并将检索上下文融合为更可用的输入。

本仓库的 CRAG 代码位于：`src/rag/crag_pipeline.py`。

## 组件

- `CRAGPipeline`：端到端流程编排
- `QueryRewriter`：查询改写（可开关）
- `RetrievalEvaluator`：检索质量评估（GOOD / AMBIGUOUS / BAD）
- `KnowledgeFusion`：融合/去重/截断上下文
- `WebSearcher`：外部检索 fallback（默认关闭）

## 与当前知识库的关系

- 本项目的知识库检索只基于 `data/knowledge_base/conceptual/`（哲学观点/思想框架）。
- 如需向量库，构建与使用方式见：`docs/rag_user_guide.md`。

## 配置

参考 `config/config.yaml`：

- `rag.*`：chunk、top_k、相似度阈值
- `crag.*`：query_rewrite / evaluation / web_search / fusion

