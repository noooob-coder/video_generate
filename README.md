# AI 剧本生成系统

本项目专注于“文本剧本构建”（概念设计 → 剧本生成/审核）。

已移除：关键帧、运镜选择、视频生成/视频审核等所有非剧本模块。

## 当前能力

- Stage 1（可选）：概念设计 `ConceptualDesigner` / `ConceptualReviewer`
- Stage 3（默认入口）：剧本生成 `ScriptGenerator` / 剧本审核 `ScriptReviewer`
- RAG / CRAG（可选）：为概念设计与剧本生成提供检索增强（`concept` / `conceptual_design`）

## 目录结构

```text
video_generate/
  main.py
  config/
    config.yaml         # 模块模型配置、RAG/CRAG、review 参数
    prompts.yaml        # 提示词入口（可覆盖默认 prompt）
  src/
    core/               # ConfigManager / PromptManager / LLMProvider
    rag/                # KnowledgeBase / RAGRetriever / CRAGPipeline / Conceptual*
    script_generator/   # stage1_conceptual + stage3_script
    models.py
  data/
    knowledge_base/
      concepts/         # 通用创作素材（RAG）
      conceptual/       # 哲学/思想方式知识库（ConceptualKnowledgeLoader）
    vectorstore/        # 向量库（本地生成，默认 gitignore）
  scripts/
    build_knowledge_base.py
  docs/
    script_workflow.md
    director_workflow.md
    rag_user_guide.md
    rag_integration.md
    crag_architecture.md
    crag_usage_examples.md
    agent_workflow_design.md
  outputs/              # 输出目录（默认 gitignore，保留 .gitkeep）
```

## 快速开始

### 1) 安装依赖

```bash
pip install -r requirements.txt
```

### 2) 配置环境变量

复制 `.env.example` 为 `.env`，填写你的 API Key：

```bash
OPENAI_API_KEY=your_openai_api_key_here
DEEPSEEK_API_KEY=your_deepseek_api_key_here
LOCAL_API_KEY=ollama
HUGGINGFACE_TOKEN=
```

### 3) 运行

```bash
python main.py
```

审核行为由 `config/config.yaml` 的 `review.auto_approve` / `review.max_retry` 控制。

## 提示词入口（你问的“prompt 入口”）

- `config/prompts.yaml`：模块级提示词（key = 模块名）
  - `conceptual_designer`
  - `conceptual_reviewer`
  - `script_generator`
  - `script_reviewer`
- `src/core/prompt_manager.py`：内置默认提示词；启动时会读取并合并 `config/prompts.yaml`

各模块通过 `PromptManager().get("<key>")` 取 prompt，然后交给对应的 LLMProvider 生成/审核。

## 知识库（RAG / CRAG）

### 源文档

- `data/knowledge_base/concepts/`：通用创作素材
- `data/knowledge_base/conceptual/`：哲学/思想方式知识库（按流派目录组织）

### 构建向量库

```bash
# concepts -> data/vectorstore/concept
python scripts/build_knowledge_base.py --type concept

# conceptual -> data/vectorstore/conceptual_design
python scripts/build_knowledge_base.py --type conceptual

# 全部构建
python scripts/build_knowledge_base.py --type all
```

### 使用检索

```python
from src.rag import CRAGPipeline

crag = CRAGPipeline(kb_name="concept")
context, metadata = crag.retrieve(query="孤独与老年", top_k=5, verbose=False)
print(context)
```

更多用法见 `docs/rag_user_guide.md`。

## 文档

- `docs/script_workflow.md`：剧本生成流程（当前入口/可选 Stage 1）
- `docs/director_workflow.md`：从灵感到剧本的创作工作流（方法论）
- `docs/rag_user_guide.md`：RAG/CRAG 使用手册
- `docs/rag_integration.md`：如何把检索结果接入生成/审核 prompt
- `docs/crag_architecture.md`：CRAG 架构与配置
- `docs/crag_usage_examples.md`：CRAG 示例
- `docs/agent_workflow_design.md`：脚本构建的 Agent 拆分（仅剧本域）

