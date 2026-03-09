# Step14: 逐场景对白编排与台词落地

Step14 的目标不是“写漂亮对白”，而是把 Step1-Step13 的结构产物转成可拍、可演、可审的对白执行稿。

## 输入依赖（硬约束）

- `step12.step12_scene_skeleton_cards`：场景目标、阻力、选择、结果、钩子
- `step13.scene_environment_specs`：空间权力、可观察细节、道具与环境证据
- `step11.character_specs`：角色声线、心理触发、关系向量
- `step9.scene_expression_sheets`：表达优先级与对白规则
- `step6.information_release_table`：KIP 信息释放顺序
- `step7.emotion_rows`：情绪温度与方向
- `step10.scene_skeleton_cards`：风险门槛与结构对齐锚点

硬约束：所有对白决策必须参考阶段性产物，缺失证据使用 `MISSING_SOURCE: stepX.field`。

## 核心产物

- `dialogue_plan_matrix`：逐场对白任务矩阵
- `scene_dialogue_cards`：逐场对白卡（行级字段+动作绑定+潜台词）
- `line_source_map`：逐句来源映射
- `cross_stage_binding_report`：跨阶段锚定覆盖报告
- `step10_gate_report`：四项 Step10 风险门槛报告
- `targeted_rewrite_actions`：未通过项的定向改写记录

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

仅有更早 trace 时，入口会按链路自动补跑：

- Step8 -> Step9 -> Step10 -> Step11 -> Step12 -> Step13 -> Step14

生产模式禁用真实重试：

```powershell
$env:VG_PRODUCTION='1'
conda run --no-capture-output -n video_generate python scripts/run_step14.py --max-retries 3
```

在 `VG_PRODUCTION=1` 下，运行时策略会强制 `max_retries=0` 与 `*_max_retries=0`。

## 文件产物

Step14 输出目录：`tmp/<tmp_id>/step14/`

- `00_stage_artifact_map.md`：输入阶段映射与 Step14 引用规则
- `01_dialogue_plan_matrix.md`：逐场对白任务矩阵（结构任务/观众任务/KIP）
- `02_scene_dialogue_cards.md`：逐场对白卡与行级动作绑定
- `03_line_source_map.md`：逐句来源映射（扁平 source refs）
- `04_step10_gate_report.json`：四项硬门槛逐场+总览布尔结果
- `05_targeted_rewrite_actions.json`：未通过门槛时的定向改写动作
- `06_self_check.json`：Step14 自检结果
- `07_trace.json`：Step14 完整结构化 trace
- `08_retry_report.json`：重试过程记录

## Step10 前置门槛（必须内建）

以下四项必须在 Step14 生成阶段即控制：

- `has_post_climax_no_aftershock = false`
- `has_high_pressure_info_overload = false`
- `has_duplicate_revelations = false`
- `has_preachy_dialogue = false`

高强度场（4-5）要求“单主信息承载”：一句台词只承担一个主信息功能。

## 行级字段建议

- `line_id`
- `beat_id`（probe/escalation/commit）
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
2. 逐句 source_refs 完整  
3. 跨阶段锚定完整且 scene_id 一致  
4. 无脱链台词、无跨阶段冲突  
5. 四项 Step10 风险全为 `false`
