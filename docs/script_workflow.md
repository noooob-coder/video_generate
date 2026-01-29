# 剧本构建工作流（当前仓库）

本仓库当前仅保留“文本剧本构建”：灵感 →（概念）→ 剧本生成/审核。

## Stage 1 Step 1：灵感来源分析（已实现 ✅）

目标：
- 识别灵感来源类型：`个人经历/文学作品/真实事件/新闻/其他`
- 结合当前知识库（`data/knowledge_base/*`）提炼“灵感核心价值”
- 在检索前做“基于知识库的查询改写”，避免凭空引入数据库中不存在的概念/流派

实现：
- `src/script_generator/stage1_conceptual/inspiration_analyzer.py`

用法：

```python
from src.script_generator import InspirationAnalyzer

analysis = InspirationAnalyzer().analyze("我想写一个关于孤独的老人，他在深夜翻到一张旧照片。")
print(analysis.inspiration_type)
print(analysis.core_value)
print(analysis.seed_sources)
print(analysis.retrieved_sources)
```

## Stage 1：概念设计（已实现 ✅）

- `ConceptualDesigner`：输出 `ConceptualDesign`
- `ConceptualReviewer`：审核与反馈闭环

## Stage 3：剧本生成与审核（已实现 ✅，默认入口）

默认入口：`main.py`

流程：
- `ScriptGenerator.generate(theme)` 生成剧本
- 若 `config/config.yaml:review.auto_approve=true` 则直接通过
- 否则 `ScriptReviewer.review(script)`：
  - `APPROVED`：结束
  - `REJECTED`：`ScriptGenerator.regenerate_with_feedback(script, feedback)`，最多重试 `review.max_retry`

## Prompt 入口

- `config/prompts.yaml`
- `src/core/prompt_manager.py`（默认值 + 合并覆盖）
