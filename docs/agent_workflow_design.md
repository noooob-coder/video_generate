# Agent 工作流设计（仅剧本域）

本文件是“脚本构建”范围内的 Agent 拆分草案，不包含关键帧/运镜/视频生成等模块（这些能力已从仓库移除）。

## 目标

把“灵感/主题”逐步收敛为“可拍摄的文本剧本”，并通过可选审核闭环提升一致性。

## Agent 拆分（当前代码已具备的部分）

| # | Agent | 对应实现 | 输出 |
|---|---|---|---|
| 1 | ConceptualDesigner | `src/script_generator/stage1_conceptual/designer.py` | `ConceptualDesign` |
| 2 | ConceptualReviewer | `src/script_generator/stage1_conceptual/reviewer.py` | 审核状态 + 反馈 |
| 3 | ScriptGenerator | `src/script_generator/stage3_script/generator.py` | `Script` |
| 4 | ScriptReviewer | `src/script_generator/stage3_script/reviewer.py` | 审核状态 + 反馈 |

## 数据流（建议编排）

```text
inspiration/theme
  -> ConceptualDesigner -> (ConceptualReviewer -> refine loop)
  -> ScriptGenerator    -> (ScriptReviewer -> regenerate loop)
  -> final script
```

## Prompt 入口

所有 Agent 的提示词入口统一在：

- `config/prompts.yaml`
- `src/core/prompt_manager.py`（默认值）

