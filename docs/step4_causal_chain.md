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
