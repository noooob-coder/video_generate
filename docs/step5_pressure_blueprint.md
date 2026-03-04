# Step5：从因果链到压力结构蓝图

Step5 的目标：在“因果必然”基础上建立“压力递增”，让剧情不仅讲得通，而且越来越重。

## 输入（必须覆盖前序步骤）

- Step1：`analysis / card / conflict_matrix`
- Step2：`character_matrix / dependency_arrows`
- Step3：`axes / scenes`
- Step4：`causal_cards / hooks / candidate_edges / weak_edges / main_chain / node_table`

可选输入方式：
- 显式传入 `--step1-trace --step2-trace --step3-trace --step4-trace`
- 仅传 `--step4-trace`（要求包含前序字段）
- 传 `user_input`（自动运行 Step1->2->3->4->5）

## 输出

- 场景强度评分表
- 强度曲线图数据（JSON）
- 退路收缩清单
- 不可逆节点说明书
- 压力节奏说明（假高潮/真高潮/缓冲）
- 强度放大器使用记录（进阶）
- 情绪温度图（进阶）
- 自检结果与重试报告

## 构建流程（对应代码）

1. `PressureCurveBuilder`
- 对主链每场评分：
  - 风险等级（Loss Scale）
  - 不可逆程度（Irreversibility）
  - 时间压力（Time Pressure）
  - 波及范围（Impact Scope）
- `SceneIntensityScorer` 负责四维评分与理由（模型判定）
- 生成综合强度与相邻差值（曲线基础）

2. `RetreatContractionMapper`
- 逐场输出：
  - 关闭退路
  - 损失资源
  - 新增约束
  - 剩余退路
- `SceneRetreatJudge` 负责 closed_routes/lost_resources/new_constraints（模型判定）

3. `PressureRhythmDesigner`
- `PressureRhythmPlanner` 负责三段结构、假高潮/真高潮、缓冲、放大器日志、情绪温度图（模型判定）
- 节奏约束：需要在说明中显式给出“高潮动作 -> 余震机制 -> 不可逆后果”链路；若真高潮位于终局，需给出同场外部回声证据
- 可选补充：`SceneLossAugmenter` 可用于补强损失/约束识别

4. `IrreversibleNodeDesigner`
- 产出五类关键节点：
  - 第一次重大代价
  - 第一次结构损伤
  - 中段不可逆
  - 崩塌点
  - 终局选择点

5. `PressureBlueprintSelfChecker`
- 自检维度：
  - 强度表完整
  - 曲线递进成立
  - 退路持续收缩
  - 不可逆节点齐备
  - 高潮设计成立
  - 进阶产物齐备

说明：
- Step5 不再提供规则兜底逻辑。
- 当模型输出缺失或无效时，本轮自检会失败，并通过重试机制按建议再次生成。

## 运行方式

使用最近一次 Step4：

```bash
python scripts/run_step5.py
```

显式指定全部前序产物：

```bash
python scripts/run_step5.py --step1-trace tmp/step1/<timestamp>/04_trace.json --step2-trace tmp/step2/<timestamp>/06_trace.json --step3-trace tmp/step3/<timestamp>/04_trace.json --step4-trace tmp/step4/<timestamp>/09_trace.json
```

从输入直跑（自动完成前序步骤）：

```bash
python scripts/run_step5.py "你的灵感输入"
```

开启自动重试：

```bash
python scripts/run_step5.py --max-retries 2
```

## 产物目录

默认输出：

`tmp/step5/<timestamp>/`

包含：
- `01_scene_intensity_scores.md`
- `02_intensity_curve.json`
- `03_retreat_contraction_map.md`
- `04_irreversible_nodes.md`
- `05_pressure_rhythm.md`
- `06_amplifier_log.md`
- `07_emotion_temperature_map.md`
- `08_self_check.json`
- `09_trace.json`
- `10_retry_report.json`
