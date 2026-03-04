# Step6：从压力结构到信息释放表

Step6 的目标：把“因果与压力”转换成“观众认知工程”，明确每个阶段观众的认知状态、期待方向、情绪张力与判断立场。

## 输入（必须覆盖前序步骤）

- Step1：`analysis / card / conflict_matrix`
- Step2：`character_matrix / dependency_arrows`
- Step3：`axes / scenes`
- Step4：`causal_cards / hooks / candidate_edges / weak_edges / main_chain / node_table`
- Step5：`intensity_rows / retreat_map / irreversible_nodes / rhythm_plan / amplifier_log / emotion_map`

可选输入方式：
- 显式传入 `--step1-trace --step2-trace --step3-trace --step4-trace --step5-trace`
- 仅传 `--step5-trace`（要求包含前序字段）
- 传 `user_input`（自动运行 Step1->2->3->4->5->6）

## 输出

- 认知对象清单（事实/动机/规则/关系）
- KIP 列表（关键认知点）
- KIP-观众问题对照表
- 信息释放表（最终主表）
- 误导-推翻对照表
- 自检结果与重试报告

## 构建流程（对应代码）

1. `InformationKIPExtractor`
- 基于 Step1~Step5 产物提取认知对象与 KIP
- 每个 KIP 必须落在“观众认知变化”上，并绑定功能标签与观众问题

2. `InformationReleaseTableBuilder`
- 把 KIP 扩展为完整信息释放行
- 核心列：
  - 知情模式（全知/半知/错知/先知/后知/分裂知情）
  - 封锁机制（为何不能更早释放）
  - 释放载体（行动证据/代价落地/第三方宣判/对抗揭露/旁证拼图/口述说明）
  - 放置位置与目的（强度1-2/3-4/5，寒意/爆炸/重估）
  - 误导依据与推翻依据
  - 释放后结构变化（选择空间/风险/关系/权力）

3. `InformationReleaseSelfChecker`
- 三项质量检测：
  - 观众问题链是否连续
  - 是否避免连续口述说明
  - 释放后是否发生结构变化
- Step10 对齐前置检测：
  - 是否规避高压信息超载（强度5信息点不使用口述、单行单主结论）
  - 是否规避重复揭示（同一认知结论不重复宣告）
  - 生成阶段即强制：`post_release_change` 采用“结构关键词：从X到Y”格式，确保结构变化可见且可检验

## 运行方式

使用最近一次 Step5：

```bash
python scripts/run_step6.py
```

显式指定全部前序产物：

```bash
python scripts/run_step6.py --step1-trace tmp/step1/<timestamp>/04_trace.json --step2-trace tmp/step2/<timestamp>/06_trace.json --step3-trace tmp/step3/<timestamp>/04_trace.json --step4-trace tmp/step4/<timestamp>/09_trace.json --step5-trace tmp/step5/<timestamp>/09_trace.json
```

从输入直跑（自动完成前序步骤）：

```bash
python scripts/run_step6.py "你的灵感输入"
```

开启自动重试：

```bash
python scripts/run_step6.py --max-retries 2
```

## 产物目录

默认输出：

`tmp/step6/<timestamp>/`

包含：
- `01_cognitive_object_list.md`
- `02_kip_list.md`
- `03_kip_question_map.md`
- `04_information_release_table.md`
- `05_mislead_overturn_map.md`
- `06_self_check.json`
- `07_trace.json`
- `08_retry_report.json`
