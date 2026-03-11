# Step12: 严格阶段锚定的多场景骨架卡

Step12 的目标是把 Step1-Step11 产物收束成可执行的“多场景骨架卡”，并强制每个关键字段给出 `source_refs`，确保不是自由发挥。

## 输入

Step12 读取 Step11 trace（默认 `tmp/<tmp_id>/step11/03_trace.json`）。

关键输入字段（按阶段）：
- Step1：`analysis / card / conflict_matrix`
- Step2：`character_matrix`
- Step3：`scenes`
- Step4：`hooks / main_chain`
- Step5：`intensity_rows / retreat_map`
- Step6：`information_release_table`
- Step7：`emotion_rows`
- Step8：`scene_overview_matrix`
- Step9：`global_expression_rules / scene_expression_sheets`
- Step10：`scene_skeleton_cards`
- Step11：`character_specs`

## 输出

- `00_stage_artifact_map.md`：Step1-Step11 输入分析 + Step12 字段约束映射
- `01_scene_skeleton_cards.md`：Step12 多场景骨架卡
- `02_self_check.json`：Step12 自检结果
- `03_trace.json`：Step12 全量 trace（保留前序字段 + Step12 新字段）
- `04_retry_report.json`：重试记录

## 硬约束（关键）

Step12 每张骨架卡都必须包含并锚定：
- `participants` -> `step3 + step11`
- `entry_point` -> `step4 + step10`
- `target_and_resistance` -> `step1 + step2 + step3`
- `action_probe / action_escalation` -> `step9 + step10`
- `action_commit_or_retreat` -> `step9 + step10 + step11`
- `key_choice` -> `step3 + step5 + step10`
- `result` -> `step4 + step10`
- `hook` -> `step4 + step5 + step10`
- `kip_marker` -> `step6`
- `emotion_marker` -> `step7`
- `theme_marker` -> `step8 + step9`

输入缺失时必须输出 `MISSING_SOURCE: stepX.field`，禁止猜测补设定。

## 运行方式

使用最新 Step11 结果：

```bash
python scripts/run_step12.py
```

指定 Step11 trace：

```bash
python scripts/run_step12.py --step11-trace tmp/<tmp_id>/step11/03_trace.json
```

If Step12 auto-runs Step11 from Step10, you can override Step11 worker concurrency:

```bash
python scripts/run_step12.py --step10-trace tmp/<tmp_id>/step10/04_trace.json --step11-worker-max-concurrency 8
```

```bash
python scripts/run_step12.py --step10-trace tmp/<tmp_id>/step10/04_trace.json --step11-worker-max-concurrency 8 --step11-module-batch-size 8
```

如果 Step12 需要自动补跑 Step11，且 `step11-module-batch-size` 触发了角色内分块，那么补跑时的有效并发同样遵循 Step11 规则：并发数等于单角色最大分块数，而不是总 batch 数。

从用户输入直跑（自动补齐到 Step11）：

```bash
python scripts/run_step12.py "你的灵感输入"
```

开启重试：

```bash
python scripts/run_step12.py --max-retries 2
```

