# Step13: 场景构建系统（Scene Environment System）

Step13 的目标是把 Step12 的多场景骨架卡继续落地为可执行场景环境规格，聚焦“可观察细节”和“生产可执行性”。

## 输入

Step13 读取 Step12 trace（默认 `tmp/<tmp_id>/step12/03_trace.json`），并使用其携带的前序产物：

- Step1: `analysis / card / conflict_matrix`
- Step2: `character_matrix`
- Step6: `information_release_table`
- Step7: `emotion_rows`
- Step8: `scene_overview_matrix`
- Step9: `global_expression_rules / scene_expression_sheets`
- Step10: `scene_skeleton_cards`
- Step11: `character_specs`
- Step12: `step12_scene_skeleton_cards`

## 输出

- `00_stage_artifact_map.md`
- `01_scene_environment_specs.md`
- `02_self_check.json`
- `03_trace.json`
- `04_retry_report.json`

## 关键约束

- 仅生成场景环境，不写剧情梗概和对白。
- 每个场景都要输出：
  - 空间形态、色彩系统、季节状态、微气候、周边 200m 环境
  - 前/中/后景设计
  - 搭建配方（实景/置景/数字延展比例 + 材料工艺）
  - 自适应模块（scene-specific）
  - 可观察清单（`observable_inventory`，含状态变化和拍摄取证方式）
- 关键字段必须有 `source_refs`；缺失时显式 `MISSING_SOURCE: stepX.field`。

## 运行方式

直接使用最新 Step12：

```bash
python scripts/run_step13.py
```

指定 Step12 trace：

```bash
python scripts/run_step13.py --step12-trace tmp/<tmp_id>/step12/03_trace.json
```

If Step13 auto-runs Step11 from Step10, you can override Step11 worker concurrency:

```bash
python scripts/run_step13.py --step10-trace tmp/<tmp_id>/step10/04_trace.json --step11-worker-max-concurrency 8
```

```bash
python scripts/run_step13.py --step10-trace tmp/<tmp_id>/step10/04_trace.json --step11-worker-max-concurrency 8 --step11-module-batch-size 8
```

如果 Step13 触发 Step11 自动补跑，并且 Step11 进入 module-batch 模式，则该补跑链路的有效并发仍按“单角色最大分块数”计算，不按总 batch 任务数扩张。

从用户输入直跑（自动补齐至 Step12）：

```bash
python scripts/run_step13.py "你的灵感输入"
```

设置 Step13 重试次数：

```bash
python scripts/run_step13.py --max-retries 2
```

## Recipe 可执行约束（新增）

`set_construction_recipe` 现在要求更强可执行性：

- 三个比例字段需可转浮点（建议 `"0.60" / "0.30" / "0.10"`），总和约等于 `1.00`
- `materials_and_process` 需为场景专属，不可跨场景复用模板
- 每场至少 6 条工序，且每条包含：
- 阶段标签（`[prep]/[build]/[dress]/[weather]/[reset]`）
- 数量与单位
- 目标区域（zone）
- 关联观测点（`supports: Sx-OBS-##`）
- 至少 1 条包含可复位/可复用参数（如复位时长、可复用件数量）
