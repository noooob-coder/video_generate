# Step9：表达系统定义

Step9 的目标：把前序结构产物（因果、强度、信息、情绪、主题）转成“观众可感知的表达语法系统”，让后续剧本写作不再依赖临场发挥。

## 输入（必须覆盖前序步骤）

- Step1：`analysis / card / conflict_matrix`
- Step2：`character_matrix / dependency_arrows`
- Step3：`axes / scenes`
- Step4：`causal_cards / hooks / candidate_edges / weak_edges / main_chain / node_table`
- Step5：`intensity_rows / retreat_map / irreversible_nodes / rhythm_plan / amplifier_log / emotion_map`
- Step6：`cognitive_objects / kips / kip_question_map / information_release_table / mislead_overturn_map`
- Step7：`emotion_rows / curve_plan`
- Step8：`scene_overview_matrix / peak_alignment_report / high_pressure_load_fixes / retreat_emotion_sync_records / info_misalignment_design / theme_coupling_notes / climax_structure_confirmation`

可选输入方式：
- 显式传入 `--step1-trace ... --step8-trace`
- 仅传 `--step8-trace`（要求包含前序字段）
- 传 `user_input`（自动运行 Step1->...->Step9）
- 仅有 Step5/Step6/Step7 时，`run_step9.py` 会自动补跑到 Step8 再进入 Step9

## 输出

- 全局表达规则
- 分段表达策略
- 逐场表达说明书
- 表达一致性自检报告
- 自检结果与重试报告

## 构建流程（对应代码）

1. `ExpressionSystemBuilder`
- 生成四项核心产物：
  - `global_expression_rules`
  - `segment_expression_strategies`
  - `scene_expression_sheets`
  - `consistency_report`

2. `ExpressionSystemSelfChecker`
- 模型直判四项质量检测：
  - has_global_rules
  - has_segment_strategies
  - has_scene_expression_sheets
  - has_consistency_report
- 输出 `passed / notes / retry_suggestions`
- Step10 对齐前置门槛（程序级）：
  - 高压信息超载风险（高压场仍用解释型承载）
  - 重复揭示风险（同 KIP/同结论重复宣告）
  - 说教风险（对白规则或主题说明转为观点宣讲）

3. `Stage9ExpressionSystemPipeline`
- 串联 builder + self-check
- 保留并透传 Step1~Step8 全量字段，形成 Step9 trace

## 运行方式

使用最近一次 Step8：

```bash
python scripts/run_step9.py
```

显式指定全部前序产物：

```bash
python scripts/run_step9.py --step1-trace tmp/step1/<timestamp>/04_trace.json --step2-trace tmp/step2/<timestamp>/06_trace.json --step3-trace tmp/step3/<timestamp>/04_trace.json --step4-trace tmp/step4/<timestamp>/09_trace.json --step5-trace tmp/step5/<timestamp>/09_trace.json --step6-trace tmp/step6/<timestamp>/07_trace.json --step7-trace tmp/step7/<timestamp>/07_trace.json --step8-trace tmp/step8/<timestamp>/09_trace.json
```

从输入直跑（自动完成前序步骤）：

```bash
python scripts/run_step9.py "你的灵感输入"
```

开启自动重试：

```bash
python scripts/run_step9.py --max-retries 2
```

## 产物目录

默认输出：

`tmp/step9/<timestamp>/`

包含：
- `01_global_expression_rules.md`
- `02_segment_expression_strategies.md`
- `03_scene_expression_sheets.md`
- `04_consistency_report.md`
- `05_self_check.json`
- `06_trace.json`
- `07_retry_report.json`

