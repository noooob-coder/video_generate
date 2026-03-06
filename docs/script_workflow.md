# 剧本构建工作流（当前仓库）

本仓库当前仅保留“文本剧本构建”：灵感 → 概念冲突 → 人物系统 → 场景矩阵 → 因果链 → 压力结构蓝图 → 信息释放表 → 情绪温度曲线 → 场景耦合校准 → 表达系统定义 → 剧本生成/审核。

`tmp` 输出统一为：`tmp/<tmp_id>/stepN/`。`tmp_id` 为 26 位数字+字母（区分大小写），默认自动生成；如果命令通过 trace 承接上一步，会自动继承该 `tmp_id`。

## Stage 1 Step 1：灵感来源分析（已实现 ✅）

目标：
- 识别灵感来源类型：`个人经历/文学作品/真实事件/新闻/其他`
- 结合当前知识库（`data/knowledge_base/*`）提炼“灵感核心价值”
- 在检索前做“基于知识库的查询改写”，避免凭空引入数据库中不存在的概念/流派

实现：
- `src/script_generator/stage1_conceptual/inspiration_analyzer.py`

用法：

```python
from src.script_generator import InspirationAnalyzer

analysis = InspirationAnalyzer().analyze("我想写一个关于孤独的老人，他在深夜翻到一张旧照片。")
print(analysis.inspiration_type)
print(analysis.core_value)
print(analysis.seed_sources)
print(analysis.retrieved_sources)
```

## Step 1 的规范化中间文档（哲学层面）

Step 1 的目标是把用户提示词“上升到哲学层面”，并在哲学层面提出戏剧性，产出两份规范化中间文档：

- 交付物1：《哲学命题卡》（主张/反主张/困境 + 戏剧问题 + 关键词）
- 交付物2：《冲突与现实切片矩阵》（价值冲突 × 现实容器，每格 1 句现实切片（概念层）；现实容器列默认由 LLM 临时生成）

对应说明：`docs/intermediate_deliverables.md`

注意：故事构建与角色设定属于后续步骤，不属于 Step 1。

## Stage 2：人物矩阵构建（已实现 ✅）

目标：
- 把 Step1 的“二维冲突矩阵”翻译成“多点张力网络”
- 回答：谁承载力量、谁夹在中间、谁推动升级、谁承受后果、谁具备破局能力
- 产出可直接驱动剧情运转的人物矩阵与必选场景

实现：
- `src/script_generator/stage2_character/slot_translator.py`（Step1-3：槽位翻译）
- `src/script_generator/stage2_character/matrix_builder.py`（Step4-10：人物矩阵）
- `src/script_generator/stage2_character/scene_generator.py`（Step11：必选场景）
- `src/script_generator/stage2_character/self_checker.py`（Step12：可运行性自检）
- `src/script_generator/stage2_character/step2_pipeline.py`（整合管线）

固化入口：

```bash
python scripts/run_step2.py
```

可选：若 Step12 自检不通过，按修改建议自动重试：

```bash
python scripts/run_step2.py --max-retries 2
```

如果希望指定 Step1 产物：

```bash
python scripts/run_step2.py --step1-trace tmp/<tmp_id>/step1/04_trace.json
```

对应说明：`docs/step2_character_matrix.md`

## Stage 3：场景矩阵构建（已实现 ✅）

目标：
- 把“人物矩阵”中的对抗关系转成“必须发生的对抗场景”
- 强制每场具备：时间压力、不可两全选择、代价差异、逆转点、信息重排、权力变化
- 让升级等级形成整体递增（Level 1 -> 5）

实现：
- `src/script_generator/stage3_scene_matrix/axis_extractor.py`（Step1-2：高张力冲突轴）
- `src/script_generator/stage3_scene_matrix/matrix_builder.py`（Step3-9：场景矩阵表）
- `src/script_generator/stage3_scene_matrix/self_checker.py`（自检与修改建议）
- `src/script_generator/stage3_scene_matrix/step3_pipeline.py`（整合管线）

固化入口：

```bash
python scripts/run_step3.py
```

可选：若自检不通过，按修改建议自动重试：

```bash
python scripts/run_step3.py --max-retries 2
```

如果希望指定 Step2 产物：

```bash
python scripts/run_step3.py --step2-trace tmp/<tmp_id>/step2/06_trace.json
```

对应说明：`docs/step3_scene_matrix.md`

## Stage 4：因果链构建（已实现 ✅）

目标：
- 把每个场景压缩为 10 项“场景因果卡”
- 构建后果钩子（结果/债务/触发）与未解决需求
- 产出候选因果边、主因果链、副线回流、弱连接修复

实现：
- `src/script_generator/stage4_causality/card_builder.py`（场景因果卡）
- `src/script_generator/stage4_causality/causal_type_library.py`（因果类型表）
- `src/script_generator/stage4_causality/hook_generator.py`（后果钩子与需求池）
- `src/script_generator/stage4_causality/edge_builder.py`（候选因果边与三重所以）
- `src/script_generator/stage4_causality/chain_selector.py`（主链/副线回流/节点表）
- `src/script_generator/stage4_causality/self_checker.py`（弱连接检测与修复建议）
- `src/script_generator/stage4_causality/step4_pipeline.py`（整合管线）

固化入口：

```bash
python scripts/run_step4.py
```

可选：显式输入前序步骤产物

```bash
python scripts/run_step4.py --step1-trace tmp/<tmp_id>/step1/04_trace.json --step2-trace tmp/<tmp_id>/step2/06_trace.json --step3-trace tmp/<tmp_id>/step3/04_trace.json
```

说明：`run_step4.py` 会校验 `step3-trace` 中是否包含 `analysis/card/conflict_matrix/character_matrix/dependency_arrows/axes/scenes`。

可选：自检失败按建议自动重试

```bash
python scripts/run_step4.py --max-retries 2
```

对应说明：`docs/step4_causal_chain.md`

## Stage 5：压力结构蓝图（已实现 ✅）

目标：
- 对主因果链逐场做强度分解（风险/不可逆/时压/波及）
- 产出可量化强度曲线、退路收缩图、不可逆节点说明
- 完成假高潮/真高潮/缓冲场景设计，并输出进阶图谱（放大器、情绪温度）
- 判定策略为模型直判（不使用规则兜底）

实现：
- `src/script_generator/stage5_pressure/intensity_builder.py`（强度评分与曲线基础）
- `src/script_generator/stage5_pressure/intensity_scorer.py`（模型强度评分）
- `src/script_generator/stage5_pressure/retreat_mapper.py`（退路收缩图）
- `src/script_generator/stage5_pressure/retreat_judge.py`（模型退路/损失判定）
- `src/script_generator/stage5_pressure/loss_augmenter.py`（可选模型补充层）
- `src/script_generator/stage5_pressure/node_designer.py`（不可逆节点说明）
- `src/script_generator/stage5_pressure/rhythm_planner.py`（模型节奏规划）
- `src/script_generator/stage5_pressure/rhythm_designer.py`（高潮与缓冲节奏 + 进阶图谱）
- `src/script_generator/stage5_pressure/self_checker.py`（自检与重试建议）
- `src/script_generator/stage5_pressure/step5_pipeline.py`（整合管线）

固化入口：

```bash
python scripts/run_step5.py
```

可选：显式输入前序步骤产物

```bash
python scripts/run_step5.py --step1-trace tmp/<tmp_id>/step1/04_trace.json --step2-trace tmp/<tmp_id>/step2/06_trace.json --step3-trace tmp/<tmp_id>/step3/04_trace.json --step4-trace tmp/<tmp_id>/step4/09_trace.json
```

说明：`run_step5.py` 会校验 `step4-trace` 中是否包含 `analysis/card/conflict_matrix/character_matrix/dependency_arrows/axes/scenes/causal_cards/hooks/candidate_edges/main_chain/node_table`。

可选：自检失败按建议自动重试

```bash
python scripts/run_step5.py --max-retries 2
```

对应说明：`docs/step5_pressure_blueprint.md`

## Stage 6：信息释放表构建（已实现 ✅）

目标：
- 从“场景因果 + 压力结构”转向“观众认知工程”
- 提取认知对象（事实/动机/规则/关系）与关键认知点（KIP）
- 生成完整信息释放表（知情模式/封锁机制/释放载体/误导推翻/释放后结构变化）
- 用三项观众视角自检保证“问题链连续、载体不口述堆叠、释放后改变结构”
- 前置对齐 Step10：提前收敛“高压信息超载/重复揭示”风险，降低后段返工

实现：
- `src/script_generator/stage6_information_release/kip_extractor.py`（认知对象 + KIP 提取）
- `src/script_generator/stage6_information_release/info_table_builder.py`（信息释放表构建）
- `src/script_generator/stage6_information_release/self_checker.py`（质量检测 + Step10 对齐前置门槛）
- `src/script_generator/stage6_information_release/step6_pipeline.py`（整合管线）

固化入口：

```bash
python scripts/run_step6.py
```

可选：显式输入前序步骤产物

```bash
python scripts/run_step6.py --step1-trace tmp/<tmp_id>/step1/04_trace.json --step2-trace tmp/<tmp_id>/step2/06_trace.json --step3-trace tmp/<tmp_id>/step3/04_trace.json --step4-trace tmp/<tmp_id>/step4/09_trace.json --step5-trace tmp/<tmp_id>/step5/09_trace.json
```

说明：`run_step6.py` 会校验 `step5-trace` 中是否包含 `analysis/card/conflict_matrix/character_matrix/dependency_arrows/axes/scenes/causal_cards/hooks/candidate_edges/main_chain/node_table/intensity_rows/retreat_map/irreversible_nodes/rhythm_plan/amplifier_log/emotion_map`。

可选：自检失败按建议自动重试

```bash
python scripts/run_step6.py --max-retries 2
```

对应说明：`docs/step6_information_release.md`

## Stage 7：情绪温度曲线构建（已实现 ✅）

目标：
- 从“事件严重度”转为“观众心理压强轨迹”
- 对每场输出：情绪温度值、情绪方向、情绪指向对象、逆转/缓冲/释放、期待问题、错位标记
- 设计情绪呼吸结构（高压-缓冲-再升压）、共情峰值、冷爆点、开结尾呼应
- 使用模型直判的五项质量检测（无规则兜底）避免情绪麻木和单一温度带

实现：
- `src/script_generator/stage7_emotion_temperature/temperature_scorer.py`（逐场情绪温度判定）
- `src/script_generator/stage7_emotion_temperature/rhythm_designer.py`（情绪呼吸结构设计）
- `src/script_generator/stage7_emotion_temperature/self_checker.py`（五项观众视角检测）
- `src/script_generator/stage7_emotion_temperature/step7_pipeline.py`（整合管线）

固化入口：

```bash
python scripts/run_step7.py
```

可选：显式输入前序步骤产物

```bash
python scripts/run_step7.py --step1-trace tmp/<tmp_id>/step1/04_trace.json --step2-trace tmp/<tmp_id>/step2/06_trace.json --step3-trace tmp/<tmp_id>/step3/04_trace.json --step4-trace tmp/<tmp_id>/step4/09_trace.json --step5-trace tmp/<tmp_id>/step5/09_trace.json --step6-trace tmp/<tmp_id>/step6/07_trace.json
```

说明：`run_step7.py` 默认优先使用 `step6-trace`；若只有 `step5-trace`，会先自动补跑 Step6 再进入 Step7。

可选：自检失败按建议自动重试

```bash
python scripts/run_step7.py --max-retries 2
```

对应说明：`docs/step7_emotion_temperature.md`

## Stage 8：场景总览矩阵与耦合校准（已实现 ✅）

目标：
- 将强度曲线、信息释放与情绪温度耦合到同一场景总表
- 完成十轮校准中的关键产物：峰值对齐、高压负载修正、退路-情绪同步、信息错位、主题耦合、高潮结构确认
- 为后续剧本生成提供可执行的“结构稳定性证据”

实现：
- `src/script_generator/stage8_coupling_calibration/calibration_builder.py`（模型构建七项产物）
- `src/script_generator/stage8_coupling_calibration/self_checker.py`（模型自检）
- `src/script_generator/stage8_coupling_calibration/step8_pipeline.py`（整合管线）

固化入口：

```bash
python scripts/run_step8.py
```

可选：显式输入前序步骤产物

```bash
python scripts/run_step8.py --step1-trace tmp/<tmp_id>/step1/04_trace.json --step2-trace tmp/<tmp_id>/step2/06_trace.json --step3-trace tmp/<tmp_id>/step3/04_trace.json --step4-trace tmp/<tmp_id>/step4/09_trace.json --step5-trace tmp/<tmp_id>/step5/09_trace.json --step6-trace tmp/<tmp_id>/step6/07_trace.json --step7-trace tmp/<tmp_id>/step7/07_trace.json
```

说明：`run_step8.py` 默认优先使用 `step7-trace`；若仅有 `step5/step6`，会自动补跑到 Step7 再进入 Step8。

可选：自检失败按建议自动重试

```bash
python scripts/run_step8.py --max-retries 2
```

对应说明：`docs/step8_coupling_calibration.md`

## Stage 9：表达系统定义（已实现 ✅）

目标：
- 将“结构层”翻译为可执行的表达语法系统（全局规则/分段策略/逐场说明）
- 明确观众如何通过行动、空间、留白与有限对白接收信息与情绪
- 形成表达一致性自检闭环，避免口述解释和主题说教
- Step9 自检采用“本体评审”：只评审 Step9 四项产物，不跨步骤判定 Step6/Step10 风险

实现：
- `src/script_generator/stage9_expression_system/expression_builder.py`（模型构建四项产物）
- `src/script_generator/stage9_expression_system/self_checker.py`（Step9 本体模型自检）
- `src/script_generator/stage9_expression_system/step9_pipeline.py`（整合管线）

固化入口：

```bash
python scripts/run_step9.py
```

可选：显式输入前序步骤产物

```bash
python scripts/run_step9.py --step1-trace tmp/<tmp_id>/step1/04_trace.json --step2-trace tmp/<tmp_id>/step2/06_trace.json --step3-trace tmp/<tmp_id>/step3/04_trace.json --step4-trace tmp/<tmp_id>/step4/09_trace.json --step5-trace tmp/<tmp_id>/step5/09_trace.json --step6-trace tmp/<tmp_id>/step6/07_trace.json --step7-trace tmp/<tmp_id>/step7/07_trace.json --step8-trace tmp/<tmp_id>/step8/09_trace.json
```

说明：`run_step9.py` 默认优先使用 `step8-trace`；若仅有 `step5/step6/step7`，会自动补跑到 Step8 再进入 Step9。

可选：自检失败按建议自动重试

```bash
python scripts/run_step9.py --max-retries 2
```

对应说明：`docs/step9_expression_system.md`

## Stage 1：概念设计（已实现 ✅）

- `ConceptualDesigner`：输出 `ConceptualDesign`
- `ConceptualReviewer`：审核与反馈闭环

## Stage 11：剧本生成与审核（已实现 ✅，默认入口）

默认入口：`main.py`

流程：
- `ScriptGenerator.generate(theme)` 生成剧本
- 若 `config/config.yaml:review.auto_approve=true` 则直接通过
- 否则 `ScriptReviewer.review(script)`：
  - `APPROVED`：结束
  - `REJECTED`：`ScriptGenerator.regenerate_with_feedback(script, feedback)`，最多重试 `review.max_retry`

## Prompt 入口

- `config/prompts.yaml`
- `src/core/prompt_manager.py`（默认值 + 合并覆盖）
- 从 Step1 开始，关键构建类 prompt 会自动注入“Step10前置对齐约束”，统一前置控制信息超载/重复揭示/说教风险。

## Stage 10：场景写作骨架（已实现 ✅）

目标：
- 在进入正文剧本前，先把每场压成结构稳定的“骨架卡”。
- 每场都必须具备：承接压力、三步行动、两难选择、结果代价、下一场钩子。
- 骨架完成后重跑结构压力测试：强度/情绪/信息/主题四条曲线。

实现：
- `src/script_generator/stage10_scene_writing/skeleton_builder.py`（模型构建逐场骨架卡 + 串联校验）
- `src/script_generator/stage10_scene_writing/self_checker.py`（模型自检）
- `src/script_generator/stage10_scene_writing/pressure_tester.py`（结构压力测试）
- `src/script_generator/stage10_scene_writing/pressure_self_checker.py`（压力测试自检）
- `src/script_generator/stage10_scene_writing/remediation_agent.py`（Step5~Step9 Skill 注册与 Agent 调度重试）
- `src/script_generator/stage10_scene_writing/step10_pipeline.py`（整合管线）
- 运行策略：统一逐场生成并补齐缺失场景，再单独生成链路校验，降低大上下文调用失败概率

固定入口：
```bash
python scripts/run_step10.py
```

可选：显式输入 Step9 trace
```bash
python scripts/run_step10.py --step9-trace tmp/<tmp_id>/step9/06_trace.json
```

说明：`run_step10.py` 默认优先使用 `step9-trace`；若仅有 `step8-trace` 或 `user_input`，会先补跑 Step9 再进入 Step10。
重试判定：骨架自检与压力测试自检均通过才结束本轮。
零容忍硬门槛：`has_high_pressure_info_overload` / `has_duplicate_revelations` / `has_preachy_dialogue` 任一为 `true` 时，压力层会被程序强制判失败并触发修复重跑。
默认会在任一自检未通过时，先生成步骤级修改建议（明确“在哪一步改、改什么”），再定向重跑 Step5~Step9（必要时按依赖级联），最后重跑 Step10；若某轮上游修复仍未通过，会继续下一轮修复与重评（直到通过或达到 `--max-retries`）。可用 `--disable-auto-revise` 关闭自动修订，仅执行一轮。

对应说明：`docs/step10_scene_writing.md`

## 产物归档与检索（Artifact RAG，数据库驱动）

目标：
- 把 Step1-Step10 的中间产物从“纯文件检索”升级为“数据库归档 + 向量检索”。
- 支持后续生产环境下的中间件控制、可追踪事件和快速检索。

实现：
- `src/storage/artifact_repository.py`：SQLite 产物仓储（runs/artifacts/middleware_events）
- `scripts/build_artifact_rag.py`：扫描产物并入库，再从数据库构建向量索引
- `scripts/query_artifact_rag.py`：按 query 检索产物向量库

用法：
```bash
python scripts/build_artifact_rag.py --db-path data/artifacts/artifacts.db --kb-name pipeline_artifacts
python scripts/query_artifact_rag.py "step10 压力测试 中段塌陷" --kb-name pipeline_artifacts --top-k 5
```

## Stage 11：角色生成规格书（新增）

实现位置：
- `src/script_generator/stage11_character_generation/character_builder.py`
- `src/script_generator/stage11_character_generation/self_checker.py`
- `src/script_generator/stage11_character_generation/step11_pipeline.py`
- `scripts/run_step11.py`

输入：Step10 trace（含 Step1-Step10 全量字段）

输出：
- `tmp/<tmp_id>/step11/01_character_specs.md`
- `tmp/<tmp_id>/step11/02_self_check.json`
- `tmp/<tmp_id>/step11/03_trace.json`
- `tmp/<tmp_id>/step11/04_retry_report.json`
- `tmp/<tmp_id>/step11/05_character_packages_index.json`
- `tmp/<tmp_id>/step11/character_packages/<character_id>/*.md`

## Stage 12：严格阶段锚定的多场景骨架卡（新增）

目标：
- 在 Step1-Step11 产物上生成多场景骨架卡
- 每个关键字段必须给出 `source_refs`，明确引用阶段性产物
- 禁止无依据补设定；证据不足时输出 `MISSING_SOURCE: stepX.field`

实现：
- `src/script_generator/stage12_scene_skeleton/builder.py`
- `src/script_generator/stage12_scene_skeleton/self_checker.py`
- `src/script_generator/stage12_scene_skeleton/step12_pipeline.py`
- `scripts/run_step12.py`

运行：
```bash
python scripts/run_step12.py
```

可选：
```bash
python scripts/run_step12.py --step11-trace tmp/<tmp_id>/step11/03_trace.json
python scripts/run_step12.py --max-retries 2
```

对应说明：`docs/step12_scene_skeleton.md`

## Stage 13：场景构建系统（新增）

目标：
- 将 Step12 多场景骨架进一步落地为“场景环境规格书”
- 输出可观察、可拍摄、可执行的环境层信息
- 保持跨阶段可追溯（`source_refs`）

实现：
- `src/script_generator/stage13_scene_environment/builder.py`
- `src/script_generator/stage13_scene_environment/self_checker.py`
- `src/script_generator/stage13_scene_environment/step13_pipeline.py`
- `scripts/run_step13.py`

输入：Step12 trace（含 Step1-Step12 全量字段）

输出：
- `tmp/<tmp_id>/step13/00_stage_artifact_map.md`
- `tmp/<tmp_id>/step13/01_scene_environment_specs.md`
- `tmp/<tmp_id>/step13/02_self_check.json`
- `tmp/<tmp_id>/step13/03_trace.json`
- `tmp/<tmp_id>/step13/04_retry_report.json`

运行：
```bash
python scripts/run_step13.py
```

可选：
```bash
python scripts/run_step13.py --step12-trace tmp/<tmp_id>/step12/03_trace.json
python scripts/run_step13.py --max-retries 2
```

对应说明：`docs/step13_scene_environment.md`
