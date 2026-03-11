# Step8：场景总览矩阵与耦合校准

Step8 的目标：把“因果-强度-信息-情绪-主题”压到同一张结构总表，完成峰值对齐与节奏耦合，得到可直接进入剧本生成的稳定蓝图。

## 输入（必须覆盖前序步骤）

- Step1：`analysis / card / conflict_matrix`
- Step2：`character_matrix / dependency_arrows`
- Step3：`axes / scenes`
- Step4：`causal_cards / hooks / candidate_edges / weak_edges / main_chain / node_table`
- Step5：`intensity_rows / retreat_map / irreversible_nodes / rhythm_plan / amplifier_log / emotion_map`
- Step6：`cognitive_objects / kips / kip_question_map / information_release_table / mislead_overturn_map`
- Step7：`emotion_rows / curve_plan`

可选输入方式：
- 显式传入 `--step1-trace --step2-trace --step3-trace --step4-trace --step5-trace --step6-trace --step7-trace`
- 仅传 `--step7-trace`（要求包含前序字段）
- 传 `user_input`（自动运行 Step1->2->3->4->5->6->7->8）
- 仅有 Step5/Step6 时，`run_step8.py` 会自动补跑到 Step7 再进入 Step8

## 输出

- 场景总览矩阵
- 峰值对齐报告
- 高压负载修正记录
- 退路-情绪同步记录
- 信息错位设计说明
- 主题耦合说明
- 高潮结构确认书
- 自检结果与重试报告

## 构建流程（对应代码）

1. `CouplingCalibrationBuilder`
- 基于 Step3-Step7 数据，生成：
  - `scene_overview_matrix`
  - `peak_alignment_report`
  - `high_pressure_load_fixes`
  - `retreat_emotion_sync_records`
  - `info_misalignment_design`
  - `theme_coupling_notes`
  - `climax_structure_confirmation`
- 模型输入说明：
  - 代码不会把原始 trace 整包交给模型，而是先组装一份 Step8 专用 JSON payload
  - 该 payload 中的 `information_release_table` 是 Step6 信息释放数据的结构化片段
  - 该 payload 中的 `emotion_rows` 是 Step7 情绪温度数据的结构化片段
  - 模型只消费这份 JSON，不参与字段选择，也不会自己去 trace 中“取字段”

2. `CouplingCalibrationSelfChecker`
- 模型直判七项质量检测：
  - has_overview_matrix
  - has_peak_alignment
  - has_high_pressure_fixes
  - has_retreat_emotion_sync
  - has_info_misalignment_design
  - has_theme_coupling
  - has_climax_confirmation
- 输出 `passed / notes / retry_suggestions`

3. `Stage8CouplingCalibrationPipeline`
- 串联 builder + self-check
- 保留并透传 Step1~Step7 全量字段，形成 Step8 trace

## 运行方式

使用最近一次 Step7：

```bash
python scripts/run_step8.py
```

显式指定全部前序产物：

```bash
python scripts/run_step8.py --step1-trace tmp/step1/<timestamp>/04_trace.json --step2-trace tmp/step2/<timestamp>/06_trace.json --step3-trace tmp/step3/<timestamp>/04_trace.json --step4-trace tmp/step4/<timestamp>/09_trace.json --step5-trace tmp/step5/<timestamp>/09_trace.json --step6-trace tmp/step6/<timestamp>/07_trace.json --step7-trace tmp/step7/<timestamp>/07_trace.json
```

从输入直跑（自动完成前序步骤）：

```bash
python scripts/run_step8.py "你的灵感输入"
```

开启自动重试：

```bash
python scripts/run_step8.py --max-retries 2
```

## 产物目录

默认输出：

`tmp/step8/<timestamp>/`

包含：
- `01_scene_overview_matrix.md`
- `02_peak_alignment_report.md`
- `03_high_pressure_load_fixes.md`
- `04_retreat_emotion_sync.md`
- `05_info_misalignment_design.md`
- `06_theme_coupling_notes.md`
- `07_climax_structure_confirmation.md`
- `08_self_check.json`
- `09_trace.json`
- `10_retry_report.json`

