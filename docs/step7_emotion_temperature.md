# Step7：从信息释放到情绪温度曲线

Step7 的目标：把“信息释放节奏”转成“观众心跳波形”，建立可量化、可检验的情绪温度结构。
`avoids_emotion_numb_segment` 的核心目的：保全观众对终局峰值的敏感度，避免“持续高压但体感麻木”。

## 输入（必须覆盖前序步骤）

- Step1：`analysis / card / conflict_matrix`
- Step2：`character_matrix / dependency_arrows`
- Step3：`axes / scenes`
- Step4：`causal_cards / hooks / candidate_edges / weak_edges / main_chain / node_table`
- Step5：`intensity_rows / retreat_map / irreversible_nodes / rhythm_plan / amplifier_log / emotion_map`
- Step6：`cognitive_objects / kips / kip_question_map / information_release_table / mislead_overturn_map`

可选输入方式：
- 显式传入 `--step1-trace --step2-trace --step3-trace --step4-trace --step5-trace --step6-trace`
- 仅传 `--step6-trace`（要求包含前序字段）
- 传 `user_input`（自动运行 Step1->2->3->4->5->6->7）
- 仅有 Step5 时，`run_step7.py` 会先自动生成 Step6 再进入 Step7

## 输出

- 情绪温度表（逐场）
- 情绪温度曲线数据（JSON）
- 情绪呼吸结构说明
- 情绪逆转点清单
- 共情峰值与情绪错位地图
- 自检结果与重试报告

## 构建流程（对应代码）

1. `SceneEmotionTemperatureScorer`
- 对每场输出：
  - 情绪温度值（1-5）
  - 情绪方向（恐惧/愤怒/悲伤/荒诞/希望/羞耻/爱）
  - 情绪指向对象
  - 是否逆转、是否缓冲、释放程度
  - 观众期待问题、是否错位

2. `EmotionRhythmDesigner`
- 生成情绪呼吸结构：
  - 开场情绪 / 结尾情绪 / 呼应说明
  - 逆转点
  - 共情峰值
  - 冷爆点
  - 麻木段说明

3. `EmotionTemperatureSelfChecker`
- 五项质量检测：
  - 情绪类型是否多样
  - 是否避免连续高温麻木
  - 是否存在共情峰值
  - 是否至少两次逆转
  - 结尾是否与开头形成呼应
- 判定方式：完全由模型输出（无规则兜底）
- 生成前置约束（已启用）：
  - 限制连续高温同质段（避免“连续3场高温且无缓冲/无释放”）
  - 要求高温连续段至少出现可见释放/转向（缓冲、释放度提升或情绪方向变化）
  - 呼吸结构必须产出可执行“抗麻木动作”（含场景落点）
  - 强制中段出现可见缓冲行（`is_buffer=true` 且 `emotion_temperature<=3` 且 `release_degree>=2`）
  - 要求峰值场晚于缓冲行，形成“缓冲后再升压”
  - 要求峰值前出现“对比证据”（降温/转向/目标切换至少一项），确保高潮有体感对比

## 运行方式

使用最近一次 Step6：

```bash
python scripts/run_step7.py
```

显式指定全部前序产物：

```bash
python scripts/run_step7.py --step1-trace tmp/step1/<timestamp>/04_trace.json --step2-trace tmp/step2/<timestamp>/06_trace.json --step3-trace tmp/step3/<timestamp>/04_trace.json --step4-trace tmp/step4/<timestamp>/09_trace.json --step5-trace tmp/step5/<timestamp>/09_trace.json --step6-trace tmp/step6/<timestamp>/07_trace.json
```

从输入直跑（自动完成前序步骤）：

```bash
python scripts/run_step7.py "你的灵感输入"
```

开启自动重试：

```bash
python scripts/run_step7.py --max-retries 2
```

## 产物目录

默认输出：

`tmp/step7/<timestamp>/`

包含：
- `01_emotion_temperature_table.md`
- `02_emotion_temperature_curve.json`
- `03_emotion_breathing_structure.md`
- `04_emotion_reversal_points.md`
- `05_empathy_misalignment_map.md`
- `06_self_check.json`
- `07_trace.json`
- `08_retry_report.json`
