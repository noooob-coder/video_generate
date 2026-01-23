# 剧本构建工作流（当前仓库）

本仓库当前仅保留“文本剧本构建”能力：概念设计（可选）与剧本生成/审核（默认入口）。

## 入口与数据流

- 默认入口：`main.py`
  - 输入：主题（theme）
  - 输出：剧本文本 `Script.content`
  - 可选：`ScriptReviewer` 审核不通过则按反馈重写（由 `config/config.yaml:review.*` 控制）
- 可选 Stage 1（未接入 `main.py`，可在你自己的编排代码里使用）
  - `ConceptualDesigner`：从灵感/主题生成结构化概念设计（JSON → `ConceptualDesign`）
  - `ConceptualReviewer`：审核概念设计，反馈用于 `ConceptualDesigner.refine`

## 关键代码位置

- CLI：`main.py`
- Prompt 管理：`src/core/prompt_manager.py` + `config/prompts.yaml`
- Stage 1：`src/script_generator/stage1_conceptual/`
- Stage 3：`src/script_generator/stage3_script/`
- 数据模型：`src/models.py`

## 配置说明

`config/config.yaml`：

- `api_sources.*`：不同 API Source 的 base_url 与 env key 名称
- `modules.*`：按模块配置 `source/model/temperature/max_tokens`
  - `conceptual_designer` / `conceptual_reviewer`
  - `script_generator` / `script_reviewer`
- `review.auto_approve`：跳过审核（true 则不调用 reviewer）
- `review.max_retry`：审核不通过最多重试次数

## 示例：在代码里使用 Stage 1（概念设计）

```python
from src.models import ReviewStatus
from src.script_generator import ConceptualDesigner, ConceptualReviewer

designer = ConceptualDesigner()
reviewer = ConceptualReviewer()

design = designer.design("我想写一个关于孤独与时间的短片。")
status, feedback = reviewer.review(design)

if status == ReviewStatus.REJECTED:
    design = designer.refine(design, feedback)
```

## 示例：在代码里使用 Stage 3（剧本生成/审核）

```python
from src.models import ReviewStatus
from src.script_generator import ScriptGenerator, ScriptReviewer

generator = ScriptGenerator()
reviewer = ScriptReviewer()

script = generator.generate("孤独与时间")
status, feedback = reviewer.review(script)

if status == ReviewStatus.REJECTED:
    script = generator.regenerate_with_feedback(script, feedback)
```

