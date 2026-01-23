# CRAG（Corrective RAG）架构说明

CRAG 在“常规 RAG”之上增加了检索质量评估与纠错步骤，目标是：减少不相关结果、自动重写查询、必要时启用外部检索（可选）。

本仓库的 CRAG 代码在 `src/rag/crag_pipeline.py`。

## 组件

- `CRAGPipeline`：端到端流程编排
- `QueryRewriter`：查询改写（可开关）
- `RetrievalEvaluator`：检索质量评估（GOOD / AMBIGUOUS / BAD）
- `KnowledgeFusion`：融合/去重/截断上下文
- `WebSearcher`：外部检索 fallback（默认关闭）

## 典型用法（剧本构建）

- 概念设计：检索哲学/思想方式的“概念解释 / 视觉化表达 / 创作应用”
- 剧本生成：检索 `concepts` 中的主题表达、叙事结构、写法案例

## 配置

见 `config/config.yaml`：

- `rag.*`：chunk、top_k、相似度阈值
- `crag.*`：query_rewrite / evaluation / web_search / fusion

