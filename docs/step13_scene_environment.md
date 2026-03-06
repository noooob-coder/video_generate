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

从用户输入直跑（自动补齐至 Step12）：

```bash
python scripts/run_step13.py "你的灵感输入"
```

设置 Step13 重试次数：

```bash
python scripts/run_step13.py --max-retries 2
```
