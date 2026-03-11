# Step10：场景写作骨架 + 结构压力测试

Step10 的目标：
在进入正文剧本写作前，先把每一场压成“骨架卡”，再做一轮“结构压力测试（重跑全部曲线）”，确保文本化后结构没有被写散。

## 核心原则

- 输出不是剧情梗概，而是可拍结构。
- 每场都必须承接上一场后果。
- 每场都必须有可见行动推进与两难选择。
- 每场都必须产生下一场“必须处理”的钩子。
- 必须显式处理高潮后余震：高潮后需落地外部后果；若高潮在终局，需在同场给出外部回声证据。
- 若存在非相邻主链承接（如 `S4 -> S8`），本场必须写出来源场景ID与上游证据锚（对象/编号/时间）或明确映射关系，避免因果链“可拍证据断档”。
- 若出现编号前缀切换（如 `TS-**** -> TK-****`），优先在跨场承接场（通常 S8）补“编号映射帧”（同屏字段：来源受理号 -> 当前工单号 + 时间锚）；S9 继续保持宣判单结论。
- 全场信息表达均执行“三段增量”：`information_presentation -> result -> ending_hook` 必须逐段新增信息；`ending_hook` 无新增对象/编号/时间锚视为重复揭示。

## 输入（必须承接 Step1-Step9）

Step10 的输入来自 Step9 trace（已包含 Step1-Step9 全量产物），关键字段包括：

- 因果链：main_chain / hooks
- 强度与退路：intensity_rows / retreat_map / scene_overview_matrix
- 信息释放：information_release_table
- 情绪温度：emotion_rows
- 主题与表达：global_expression_rules / segment_expression_strategies / scene_expression_sheets

## 单场骨架卡字段（细粒度）

每场强制输出以下结构：

- 固定输入头：chain_position / previous_consequence / required_need / intensity_level / emotion_temperature / emotion_direction / emotion_target / kip_reference / information_carrier / theme_function / expression_priority
- 观众任务：audience_task
- 结构任务：structure_task
- 进场状态：entry_state
- 空间权力：space_power
- A目标与不可替代性：a_goal_irreplaceability
- B目标：b_goal
- 冲突触发器：trigger
- 三步行动：action_probe / action_escalation / action_no_return_or_retreat
- 关键选择：key_choice + option_a/option_b + cost_a/cost_b
- 信息呈现：information_presentation
- 结果链：result / cost / ending_hook / next_scene_mandatory_need
- 升级标记：intensity_up / retreat_down
- 留白：blank_point / blank_function（增压/增疑/增痛/增荒诞）
- 标注：marker_info / marker_emotion / marker_theme

## 全片串联校验

除逐场卡片外，Step10 还输出一份链路校验报告：

- A 因果钩子检查：本场钩子是否成为下场进场压力
- B 强度/退路同步检查：退路收缩是否被观众感知
- C 信息负载检查：高压场是否避免解释性堆砌
- D 情绪节奏检查：高温-缓冲-再升压是否成立
- B 项需明确回答“高潮后余震是否成立（成立/不成立 + 对应 scene_id）”
- 对主链较短（选择器截断）场景，`causal_hook_check` 还需点名非主链场景如何“支线回流 -> 主链场景”，并给对象锚与时间锚。

## 结构压力测试（高细粒度）

Step10 在骨架之后，强制重跑四条曲线：

- Step1 强度曲线重跑：逐场重标强度/不可逆/退路收缩，并判断中段塌陷、提前高潮、高潮后无余震。
- Step2 情绪温度曲线重跑：逐场检查对白冲淡、连续高温麻木、共情峰值是否“停得住”。
- Step3 信息释放表重跑：逐场检查解释段、高压信息超载、重复揭露。
- Step4 主题映射重跑：逐场检查主题是否通过行动表达、是否出现说教对白、结尾是否重写开头。
  - 其中“说教风险”按规则层表达倾向判定（是否转为价值宣讲），不是对白文采评分。

## 生成策略（稳定性）

- 所有场景规模统一按逐场生成骨架卡，自动补齐缺失场景，再单独生成串联校验与压力测试报告。
- 所有调用均带模型重试；若返回非 JSON，会自动触发严格 JSON 重试提示。
- 自动修复采用 `skill + agent` 模式：Step5~Step9 各自作为可重试 Skill，由 Step10 Remediation Agent 统一按依赖顺序调度。
- 压测硬门槛稳定器：`pressure_tester` 在解析模型报告后，会对 `duplicate_reveal / high_pressure_overload / preachy_dialogue_risk` 做代码级结构复核并重算聚合布尔值，减少模型偶发误报造成的不稳定。

## 自检机制

Step10 自检包含两层模型判定 + 一层硬门槛拦截：

骨架层自检：

- has_scene_cards
- has_input_headers
- has_three_step_actions
- has_hard_choices
- has_chain_report

压力层自检：

- has_intensity_retest
- has_emotion_retest
- has_information_retest
- has_theme_retest

生产模式说明：

- 当 `runtime.disable_all_checkers: true` 或 `VG_PRODUCTION=1` 时，Step10 会旁路 `SceneSkeletonSelfChecker` 与 `ScenePressureSelfChecker`，写出 synthetic passed 的 `03_self_check.json` / `07_pressure_self_check.json`。
- 当 `runtime.disable_step10_pressure_test: true` 或 `VG_PRODUCTION=1` 时，Step10 仍会执行骨架生成，但跳过 `pressure_tester` 本身。
- 此时 `06_pressure_test_report.md` 会明确写成“生产模式已跳过 Step10 结构压力复测”。

两层都输出 passed / notes / retry_suggestions，且在运行脚本中按“双通过”判定本轮成功。
另外，压力层存在三项零容忍硬门槛（程序级强制）：

- has_high_pressure_info_overload 必须为 false
- has_duplicate_revelations 必须为 false
- has_preachy_dialogue 必须为 false

任一为 true 即强制将压力层 passed 置为 false，并追加定向修复建议（优先回到 Step6/Step9 收敛）。
默认行为是：任一层未通过时，先生成“步骤级修复计划”（明确在哪一步改、怎么改），再自动重跑对应上游步骤（Step5~Step9，必要时按依赖链级联重跑），最后回到 Step10 重跑；即使某轮上游修复未通过，也会继续下一轮，直到双通过或达到 `--max-retries`。

## 运行方式

使用最新 Step9 结果：

```bash
python scripts/run_step10.py
```

指定 Step9 trace：

```bash
python scripts/run_step10.py --step9-trace tmp/<tmp_id>/step9/06_trace.json
```

从用户输入直跑（自动补齐至 Step9 后进入 Step10）：

```bash
python scripts/run_step10.py "你的灵感输入"
```

开启重试：

```bash
python scripts/run_step10.py --max-retries 2
```

关闭自动修订（仅执行当前轮次，不按建议重跑）：

```bash
python scripts/run_step10.py --disable-auto-revise
```

## 产物目录

默认输出：`tmp/<tmp_id>/step10/`

说明：`tmp_id` 为 26 位数字+字母（区分大小写）；未显式指定时自动生成，若从 Step9 trace 承接则会自动继承。

- `01_scene_skeleton_cards.md`
- `02_chain_check_report.md`
- `03_self_check.json`
- `04_trace.json`
- `05_retry_report.json`
- `06_pressure_test_report.md`
- `07_pressure_self_check.json`
- `08_remediation_plan.json`（每轮未通过项的步骤级修改建议与重跑执行记录）

注：

- 生产模式下，`03_self_check.json` 与 `07_pressure_self_check.json` 为运行时旁路产物，不代表模型实际执行了 checker。
- 若同时启用 `disable_step10_pressure_test`，则 `06_pressure_test_report.md` 也是跳过提示，不包含真实压测数据。
