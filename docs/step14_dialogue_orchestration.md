# Step14: 逐场景对白编排与台词落地

Step14 的目标不是“写漂亮对白”，而是把 Step1-Step13 的结构产物转成可拍、可演、可审的对白执行稿。

## 输入依赖

- `step12.step12_scene_skeleton_cards`：场景目标、阻力、关键选择、结果、钩子
- `step13.scene_environment_specs`：空间权力、可观察细节、环境证据、道具与观察点
- `step11.character_specs`：角色声线、行为触发器、关系向量、对白画像
- `step9.scene_expression_sheets`：表达优先级、对白规则、留白与钩子策略
- `step6.information_release_table`：KIP 释放顺序与信息载体
- `step7.emotion_rows`：情绪温度、方向、指向对象
- `step10.scene_skeleton_cards`：结构对齐锚点与四项风险门槛

硬约束：

- 所有对白决策都必须参考阶段性产物
- 最终产物不允许透传 `MISSING_SOURCE:*`
- worker 输出如果出现 placeholder、脏 `source_refs`、缺锚点行，不进入最终产物，直接回退到 fallback dialogue card

## 当前实现结构

- 逐场并行 worker：每个 `scene_id` 独立生成一个 `scene_dialogue_bundle`
- 合并净化层：过滤 `pending / placeholder / shared_context.* / 非规范 step 前缀`
- fallback 层：scene 级结果不可靠时整场回退
- gate 稳定层：`04_step10_gate_report.json` 四项布尔值基于最终合并后的对白卡重算
- 自检锚定层：`06_self_check.json` 使用 `structural_binding_summary` 显式证明 Step6/7/9/10/11/12/13 已被 line 级引用覆盖

## 核心产物

- `dialogue_plan_matrix`：逐场对白计划矩阵
- `scene_dialogue_cards`：逐场对白卡
- `line_source_map`：逐句扁平化来源映射
- `cross_stage_binding_report`：scene 覆盖率与行级锚定覆盖率
- `step10_gate_report`：四项 Step10 风险门槛报告
- `targeted_rewrite_actions`：未通过项的定向改写动作

## 运行方式

默认读取最新 Step13 trace：

```bash
python scripts/run_step14.py
```

从用户输入直接调起完整工作流（Step1 -> Step14）：

```bash
python scripts/run_step14.py "你的灵感输入"
```

显式指定 Step13 trace：

```bash
python scripts/run_step14.py --step13-trace tmp/<tmp_id>/step13/03_trace.json
```

If Step14 auto-runs Step11 from Step10, you can override Step11 worker concurrency:

```bash
python scripts/run_step14.py --step10-trace tmp/<tmp_id>/step10/04_trace.json --step11-worker-max-concurrency 8
```

```bash
python scripts/run_step14.py --step10-trace tmp/<tmp_id>/step10/04_trace.json --step11-worker-max-concurrency 8 --step11-module-batch-size 8
```

如果 Step14 在依赖补跑时拉起 Step11 且 Step11 进入 module-batch 模式，那么该补跑链路的有效并发仍等于单角色最大分块数；`worker_max_concurrency` 不会把分块路径抬高到超过分块数。

如果只有更早 trace，入口会按依赖链自动补跑到 Step13：

- Step8 -> Step9 -> Step10 -> Step11 -> Step12 -> Step13 -> Step14

生产模式禁用真实重试：

```powershell
$env:VG_PRODUCTION='1'
conda run --no-capture-output -n video_generate python scripts/run_step14.py --max-retries 3
```

在 `VG_PRODUCTION=1` 下，运行时策略会强制 `max_retries=0` 与 `*_max_retries=0`。

## 输出目录

Step14 输出目录：`tmp/<tmp_id>/step14/`

- `00_stage_artifact_map.md`：输入阶段映射与引用规则
- `01_dialogue_plan_matrix.md`：逐场对白计划矩阵
- `02_scene_dialogue_cards.md`：逐场对白卡与行级动作绑定
- `03_line_source_map.md`：逐句来源映射
- `04_step10_gate_report.json`：四项硬门槛的 scene 级与 overall 结果
- `05_targeted_rewrite_actions.json`：定向改写动作
- `06_self_check.json`：Step14 自检结果
- `07_trace.json`：Step14 完整 trace
- `08_retry_report.json`：重试记录

## Step10 前置门槛

以下四项必须在 Step14 生成阶段即控制：

- `has_post_climax_no_aftershock = false`
- `has_high_pressure_info_overload = false`
- `has_duplicate_revelations = false`
- `has_preachy_dialogue = false`

当前代码口径：

- reviewer 可以输出 scene 级证据与建议
- 但最终 `overall` 布尔值由 builder 根据合并后的真实对白卡重算
- self-checker 直接读取 `step10_gate_report.overall` 作为硬门槛，不再自行翻案

高强度场（4-5）仍要求“单主信息承载”：一句台词只承担一个主信息功能。

## 行级字段

- `line_id`
- `beat_id`
- `speaker`
- `utterance`
- `intent`
- `tactic`
- `target`
- `subtext`
- `action_bind`
- `info_function`
- `emotion_delta`
- `risk_flags`
- `source_refs`

## 自检通过条件

`passed=true` 仅当：

1. 多场景覆盖完整
2. 逐句 `source_refs` 完整
3. 跨阶段锚定完整且 `scene_id` 一致
4. 无脱链台词、无跨阶段冲突
5. 四项 Step10 风险全为 `false`

补充说明：

- 第 3 项中的“跨阶段锚定完整”由 `structural_binding_summary.upstream_steps_anchored` 显式证明
- 若某场 worker 输出出现 `pending / placeholder / shared_context.* / 非规范 step 前缀`，该场不会直接进入最终产物
