# Step4：从场景矩阵到因果链

Step4 的目标：把“场景列表”转成“必须按因果推进的链路”，避免剧情只靠主题相似而缺乏硬连接。

## 输入（必须覆盖前序步骤）

- Step1：`analysis / card / conflict_matrix`
- Step2：`character_matrix / dependency_arrows`
- Step3：`axes / scenes`

可选三种输入方式：
- 显式传入 `--step1-trace --step2-trace --step3-trace`
- 仅传 `--step3-trace`（要求其包含前序字段）
- 传 `user_input`（自动运行 Step1->2->3->4）

运行时会校验 `step3-trace` 至少包含：
- `analysis`
- `card`
- `conflict_matrix`
- `character_matrix`
- `dependency_arrows`
- `axes`
- `scenes`

## 输出

- 场景因果卡（每场10项）
- 因果类型表（6类）
- 后果钩子与需求池
- 候选因果边（含三重所以与强度评分）
- 主因果链
- 副线回流表
- 弱连接清单与修复方案
- 自检结果与重试报告

### 后段结构约束（用于避免“高潮后无余震”）

Step4 提示词已增加后段分工约束，核心是把“高潮动作”和“余震后果”拆开：
- 后段钩子层：倒数第2场（或后段高潮候选场）必须提出“立即决断/越界动作”需求；最终场必须处理“外部后果回声”（制度执行/关系断裂/资源追偿/公众回声）。
- 句式约束：倒数第2场允许“要不要/是否”；最终场需求禁止“要不要/是否/选择”，必须是“如何处理/承担/止损/收束”后果句式。
- 最终场需求模板：`本场结束后，必须解决的问题是：如何处理...`；若仍是“要不要/是否”决策句式，则会在边评分阶段被降级为弱连接。
- 推荐固定写法：`本场结束后，必须解决的问题是：如何处理已经生效的外部后果并承担执行代价。`
- 候选边层：场景数 >= 7 时，必须包含跨场强边，并强制存在“后段高潮候选场 -> 最终场”的强因果边。
- 可达性约束：考虑主链选择器的前段截断，必须保证“前半段 -> 后段高潮候选场”的强边，使主链前4跳可抵达后段高潮。
- 评分层：若最终场需求仍是“是否做决定”，其入边强度会被压到弱连接（<=1）并要求修复。
- 桥接锚点层（本轮新增）：
  - 跨场强边（`to_scene - from_scene >= 2` 且 `strength_score >= 2`）必须同时具备：规则词 + 对象锚 + 时间锚。
  - `hook_used` 与 `target_need` 必须共享至少一个锚点词（同一对象词或同一编号片段）；否则该边会被降级为弱连接并要求“补桥接锚点”。
  - `trigger_hook` 统一要求 `触发条件=...；证据锚=...`，并在后段保持同一后果对象连续性，减少 S4->S8 类跳接断档。

## 构建流程（对应代码）

1. `SceneCausalCardBuilder`
- 把每场压成 10 项接口字段：
  - 场景编号、参与者、目标、阻力、选择、行动、结果、代价、新信息、矩阵变化

2. `CausalTypeLibrary`
- 固定 6 类因果：
  - 决策因果
  - 资源因果
  - 信息因果
  - 关系因果
  - 制度因果
  - 生理现实因果

3. `SceneHookGenerator`
- 生成后果钩子：
  - world_state_hook
  - debt_hook
  - trigger_hook
- 并为每场生成 unresolved_need

4. `CausalEdgeBuilder`
- 进行强连接配对（Sx 钩子 -> Sy 需求）
- 输出候选边与强度评分（0-3）
- 输出三重所以：
  - external_so_what
  - character_so_what
  - temporal_so_what
- 执行 5 项检测并给修复动作
- 跨场强边新增硬约束：
  - `hook_used` 必须出现规则词与可核验证据锚（对象+时间/编号）
  - `target_need` 必须是“处理具体触发条件/证据缺口”，不能只写抽象止损
  - `temporal_so_what` 必须包含明确时间锚，否则拖延检验不通过
- 后段强制校准：
  - 至少 2 条跨场边（场景数>=7）
  - 至少 1 条强边落在后段高潮候选场
  - 强制“高潮场 -> 最终余震场”强连接
  - 非余震型最终场入边降级为弱连接

5. `CausalChainSelector`
- 选择主因果链（退路收缩路径）
- 构建副线回流（进入主线/反噬主线）
- 标记关键节点：
  - 起爆点
  - 第一次重大代价
  - 不可逆机制
  - 崩塌点
  - 终局选择

6. `CausalChainSelfChecker`
- 自检维度：
  - 因果卡是否完整
  - 钩子与需求是否覆盖
  - 主链是否以强连接为主
  - 副线是否回流
  - 弱连接是否有修复

## 运行方式

使用最近一次 Step3：

```bash
python scripts/run_step4.py
```

显式指定全部前序产物：

```bash
python scripts/run_step4.py --step1-trace tmp/step1/<timestamp>/04_trace.json --step2-trace tmp/step2/<timestamp>/06_trace.json --step3-trace tmp/step3/<timestamp>/04_trace.json
```

从输入直跑（自动完成前序步骤）：

```bash
python scripts/run_step4.py "你的灵感输入"
```

开启自动重试：

```bash
python scripts/run_step4.py --max-retries 2
```

## 产物目录

默认输出：

`tmp/step4/<timestamp>/`

包含：
- `01_scene_causal_cards.md`
- `02_causal_type_table.md`
- `03_hooks_and_needs.md`
- `04_candidate_edges.md`
- `05_main_chain.md`
- `06_subline_reflow.md`
- `07_weak_edges.md`
- `08_self_check.json`
- `09_trace.json`
- `10_retry_report.json`
