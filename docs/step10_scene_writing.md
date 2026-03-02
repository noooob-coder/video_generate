# Step10：场景写作骨架

Step10 的目标：
在进入正文剧本写作前，先把每一场压成“骨架卡”，确保场景具备可执行结构，而不是只靠灵感扩写。

## 核心原则

- 输出不是剧情梗概，而是可拍结构。
- 每场都必须承接上一场后果。
- 每场都必须有可见行动推进与两难选择。
- 每场都必须产生下一场“必须处理”的钩子。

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

## 生成策略（稳定性）

- 小规模场景（<=4）：优先尝试一次全量生成（卡片 + 串联校验）。
- 常规规模场景（>4）：默认逐场生成骨架卡，自动补齐缺失场景，再单独生成串联校验。
- 所有调用均带模型重试；若返回非 JSON，会自动触发严格 JSON 重试提示。

## 自检机制

Step10 使用模型直判（无规则兜底），检查：

- has_scene_cards
- has_input_headers
- has_three_step_actions
- has_hard_choices
- has_chain_report

并输出 passed / notes / retry_suggestions。

## 运行方式

使用最新 Step9 结果：

```bash
python scripts/run_step10.py
```

指定 Step9 trace：

```bash
python scripts/run_step10.py --step9-trace tmp/step9/<timestamp>/06_trace.json
```

从用户输入直跑（自动补齐至 Step9 后进入 Step10）：

```bash
python scripts/run_step10.py "你的灵感输入"
```

开启重试：

```bash
python scripts/run_step10.py --max-retries 2
```

## 产物目录

默认输出：`tmp/step10/<timestamp>/`

- `01_scene_skeleton_cards.md`
- `02_chain_check_report.md`
- `03_self_check.json`
- `04_trace.json`
- `05_retry_report.json`
