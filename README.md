# AI 剧本生成系统（仅文本剧本）

本项目专注于“文本剧本构建”（灵感 → 概念 → 剧本），使用 LangChain 统一调度 LLM。

已移除：关键帧、运镜、视频生成/审核等所有非剧本模块。

## 当前流程（已实现部分）

- Stage 1 Step 1：灵感来源分析（已实现）
  - `InspirationAnalyzer`：结合本地知识库，识别灵感来源类型，并提炼“灵感核心价值”
  - 交付物1：《哲学命题卡》（哲学层面命题与戏剧问题）
  - 交付物2：《冲突与现实切片矩阵》（价值冲突 × 现实容器）
- Stage 1：概念设计（已实现）
  - `ConceptualDesigner` / `ConceptualReviewer`
- Stage 2：人物矩阵构建（已实现）
  - `Stage2CharacterPipeline`：冲突矩阵 -> 槽位清单 -> 人物矩阵 -> 必选场景 -> 自检
- Stage 3：场景矩阵构建（已实现）
  - `Stage3SceneMatrixPipeline`：人物矩阵 -> 冲突轴 -> 场景矩阵 -> 自检
- Stage 4：因果链构建（已实现）
  - `Stage4CausalityPipeline`：场景矩阵 -> 场景因果卡 -> 因果边 -> 主链/副线回流 -> 自检
- Stage 5：压力结构蓝图（已实现）
  - `Stage5PressurePipeline`：因果链 -> 强度评分 -> 退路收缩 -> 不可逆节点 -> 高潮/缓冲节奏 -> 自检
- Stage 6：信息释放表构建（已实现）
  - `Stage6InformationReleasePipeline`：压力结构蓝图 -> 认知对象 -> KIP -> 信息释放表 -> 自检
- Stage 7：情绪温度曲线构建（已实现）
  - `Stage7EmotionTemperaturePipeline`：信息释放表 -> 情绪温度表 -> 呼吸结构 -> 逆转/共情/错位 -> 自检
- Stage 8：场景总览矩阵与耦合校准（已实现）
  - `Stage8CouplingCalibrationPipeline`：场景总览矩阵 -> 峰值对齐 -> 负载修正 -> 退路/情绪同步 -> 信息错位 -> 主题耦合 -> 高潮确认 -> 自检
- Stage 9：表达系统定义（已实现）
  - `Stage9ExpressionSystemPipeline`：全局规则 -> 分段策略 -> 逐场说明书 -> 一致性自检
- Stage 10：剧本生成与审核（已实现，默认入口 `main.py`）
  - `ScriptGenerator` / `ScriptReviewer`

## 快速开始

推荐 conda 环境：`video_generate`

```bash
conda create -n video_generate python=3.10
conda activate video_generate
pip install -r requirements.txt
```

配置 `.env`（复制 `.env.example`）并填入 API Key，然后运行：

```bash
python main.py
```

## 运行 Step 1（固化入口）

Step 1 会生成两份规范化中间文档（命题卡/冲突矩阵），并写入 `tmp/`（默认不提交）。

`tmp` 目录采用统一结构：`tmp/<tmp_id>/stepN/`。
- `tmp_id` 为 26 位数字+字母（区分大小写）的随机 ID。
- 未显式指定时，脚本会自动生成；若读取前序 trace，会自动继承该 trace 的 `tmp_id`。
- 可通过 `--tmp-id <26位ID>` 显式指定，让多次命令写入同一条链路目录。

```bash
python scripts/run_step1.py "一个程序员为了生活去跑外卖，逐渐失去自我价值感。"
```

输出目录示例：`tmp/<tmp_id>/step1/`

## 运行 Step 2（人物矩阵）

Step 2 会把 Step 1 的冲突矩阵转为可持续运转的人物系统，产出槽位表、人物矩阵表、依赖箭头、必选场景与自检结果，写入 `tmp/`（默认不提交）。

基于最新 Step1 结果直接运行：

```bash
python scripts/run_step2.py
```

或者显式指定 Step1 trace：

```bash
python scripts/run_step2.py --step1-trace tmp/<tmp_id>/step1/04_trace.json
```

如需启用“未通过自检自动重试”（根据修改建议重试），可设置重试次数：

```bash
python scripts/run_step2.py --max-retries 2
```

输出目录示例：`tmp/<tmp_id>/step2/`

## 运行 Step 3（场景矩阵）

Step 3 把人物冲突转为“必须发生的对抗场景”，输出高张力冲突轴与场景矩阵表，并附带自检与重试报告，写入 `tmp/`（默认不提交）。

基于最新 Step2 结果直接运行：

```bash
python scripts/run_step3.py
```

或者显式指定 Step2 trace：

```bash
python scripts/run_step3.py --step2-trace tmp/<tmp_id>/step2/06_trace.json
```

如需启用“未通过自检自动重试”（根据修改建议重试），可设置重试次数：

```bash
python scripts/run_step3.py --max-retries 2
```

输出目录示例：`tmp/<tmp_id>/step3/`

## 运行 Step 4（因果链）

Step 4 把场景矩阵转为可执行的因果工程链路，输出场景因果卡、因果类型表、后果钩子、候选因果边、主因果链、副线回流、弱连接修复与自检报告。
Step4 提示词已增量强化“后段高潮-余震分工”约束：后段必须形成“高潮决断场 -> 余震后果场”的强连接，避免主链退化为“终局即高潮、无余震”。
Step4 本轮新增“桥接证据锚点”约束：跨场强边（跨度>=2）必须同时包含规则词、对象锚与时间锚；`hook_used` 与 `target_need` 需共享至少一个锚点词，否则强制降级为弱连接并给出修复动作。
Step4 本轮新增“触发钩子格式”约束：`trigger_hook` 统一为“触发条件=...；证据锚=...”，并要求倒数第2场与最终场在 unresolved_need 上保持同一后果对象连续性，减少主链跳接断档。

Step 4 输入应包含前序步骤产物（Step1/Step2/Step3）：
- 可显式传入：`--step1-trace --step2-trace --step3-trace`
- 也可仅传 `--step3-trace`（要求其中已包含前序字段）
- 运行时会校验 `step3-trace` 至少包含：`analysis/card/conflict_matrix/character_matrix/dependency_arrows/axes/scenes`

直接使用最近一次 Step3 结果：

```bash
python scripts/run_step4.py
```

显式传入前序产物：

```bash
python scripts/run_step4.py --step1-trace tmp/<tmp_id>/step1/04_trace.json --step2-trace tmp/<tmp_id>/step2/06_trace.json --step3-trace tmp/<tmp_id>/step3/04_trace.json
```

如需启用“未通过自检自动重试”：

```bash
python scripts/run_step4.py --max-retries 2
```

输出目录示例：`tmp/<tmp_id>/step4/`

## 运行 Step 5（压力结构蓝图）

Step 5 在因果链基础上构建“压力结构蓝图”，包含：
- 核心产物：强度评分表、强度曲线、退路收缩清单、不可逆节点说明、压力节奏说明
- 进阶产物：强度放大器使用记录、情绪温度图
- 节奏硬约束：真高潮后必须有“余震后果”落地（制度执行/关系断裂/资源追偿至少一类，或在终局同场给出外部回声证据）
- 新增约束：当主链场景数较长时，优先“倒数第二场为真高潮、最后一场为余震后果场”，避免终局即高潮
- 新增约束：当场景数>=6且最后一场承担余震，最后一场综合强度不得高于前一场；若给到最高分，必须给出“当场崩塌”证据
- 判定方式：强度/退路/节奏均由模型直接判断，不使用规则兜底

Step 5 输入应包含前序步骤产物（Step1~Step4）：
- 可显式传入：`--step1-trace --step2-trace --step3-trace --step4-trace`
- 也可仅传 `--step4-trace`（要求其中已包含前序字段）
- 运行时会校验 `step4-trace` 至少包含：`analysis/card/conflict_matrix/character_matrix/dependency_arrows/axes/scenes/causal_cards/hooks/candidate_edges/main_chain/node_table`

直接使用最近一次 Step4 结果：

```bash
python scripts/run_step5.py
```

显式传入前序产物：

```bash
python scripts/run_step5.py --step1-trace tmp/<tmp_id>/step1/04_trace.json --step2-trace tmp/<tmp_id>/step2/06_trace.json --step3-trace tmp/<tmp_id>/step3/04_trace.json --step4-trace tmp/<tmp_id>/step4/09_trace.json
```

如需启用“未通过自检自动重试”：

```bash
python scripts/run_step5.py --max-retries 2
```

输出目录示例：`tmp/<tmp_id>/step5/`

## 运行 Step 6（信息释放表）

Step 6 把 Step5 的压力结构转成“观众认知工程”，输出认知对象清单、KIP 列表、KIP-观众问题映射、信息释放表与误导-推翻对照表。
Step6 自检已前置对齐 Step10 标准：提前拦截“高压信息超载/重复揭示”风险，避免问题后置到 Step10 才暴露。
Step6 提示词已增量强化：强度5行默认执行“单行单结论+禁口述主承载”，并强制 `post_release_change` 使用“结构关键词：从X到Y”格式，提升首轮通过率。
本轮继续强化：KIP 总量随场景数收敛（避免无效扩容），强度5行总量与结构关键词去重受限，减少 `has_high_pressure_info_overload` / `has_duplicate_revelations`。
本轮继续强化：若存在两条强度5信息行，强制“触发事件 -> 执行后果”分工；后一条必须给出“外部对象+状态词”，避免终局同义重复揭示。
本轮继续强化：强度5行禁止把“决断动作（发送/公开）+制度宣判（结案/固化）”并列为同一主结论；若容量不足，优先保留“执行后果”为主结论。

Step 6 输入应包含前序步骤产物（Step1~Step5）：
- 可显式传入：`--step1-trace --step2-trace --step3-trace --step4-trace --step5-trace`
- 也可仅传 `--step5-trace`（要求其中已包含前序字段）
- 运行时会校验 `step5-trace` 至少包含：`analysis/card/conflict_matrix/character_matrix/dependency_arrows/axes/scenes/causal_cards/hooks/candidate_edges/main_chain/node_table/intensity_rows/retreat_map/irreversible_nodes/rhythm_plan/amplifier_log/emotion_map`

直接使用最近一次 Step5 结果：

```bash
python scripts/run_step6.py
```

显式传入前序产物：

```bash
python scripts/run_step6.py --step1-trace tmp/<tmp_id>/step1/04_trace.json --step2-trace tmp/<tmp_id>/step2/06_trace.json --step3-trace tmp/<tmp_id>/step3/04_trace.json --step4-trace tmp/<tmp_id>/step4/09_trace.json --step5-trace tmp/<tmp_id>/step5/09_trace.json
```

如需启用“未通过自检自动重试”：

```bash
python scripts/run_step6.py --max-retries 2
```

输出目录示例：`tmp/<tmp_id>/step6/`

## 运行 Step 7（情绪温度曲线）

Step 7 从“信息释放”切到“观众心理压强轨迹”，输出逐场情绪温度、呼吸结构、逆转点与共情/错位地图。
Step 7 自检为模型直判（无规则兜底）。
Step7 提示词已增量强化“抗麻木”约束：生成阶段默认限制连续高温同质段，并强制给出可执行的缓冲/转向动作，降低 `avoids_emotion_numb_segment=false` 概率。
Step7 进一步要求中段必须出现可见缓冲行（`is_buffer=true` 且低温高释放），并要求峰值晚于缓冲点，避免后段连续高压同质化。
Step7 当前采用“目的导向”优化：`avoids_emotion_numb_segment` 的目标是保全观众敏感度并为终局峰值蓄能，因此提示词会强制峰值前出现对比证据（降温/转向/目标切换）而非只堆强度。

Step 7 输入应包含前序步骤产物（Step1~Step6）：
- 可显式传入：`--step1-trace --step2-trace --step3-trace --step4-trace --step5-trace --step6-trace`
- 也可仅传 `--step6-trace`（要求其中已包含前序字段）
- 若仅有 Step5 产物，`run_step7.py` 会先自动生成 Step6 再进入 Step7

直接使用最近一次 Step6 结果：

```bash
python scripts/run_step7.py
```

显式传入前序产物：

```bash
python scripts/run_step7.py --step1-trace tmp/<tmp_id>/step1/04_trace.json --step2-trace tmp/<tmp_id>/step2/06_trace.json --step3-trace tmp/<tmp_id>/step3/04_trace.json --step4-trace tmp/<tmp_id>/step4/09_trace.json --step5-trace tmp/<tmp_id>/step5/09_trace.json --step6-trace tmp/<tmp_id>/step6/07_trace.json
```

如需启用“未通过自检自动重试”：

```bash
python scripts/run_step7.py --max-retries 2
```

输出目录示例：`tmp/<tmp_id>/step7/`

## 运行 Step 8（场景总览矩阵与耦合校准）

Step 8 把强度曲线、信息释放和情绪温度耦合到一张总表，输出峰值对齐报告、高压负载修正、退路-情绪同步、信息错位、主题耦合与高潮结构确认书。  
Step 8 自检为模型直判（无规则兜底）。

Step 8 输入应包含前序步骤产物（Step1~Step7）：
- 可显式传入：`--step1-trace --step2-trace --step3-trace --step4-trace --step5-trace --step6-trace --step7-trace`
- 也可仅传 `--step7-trace`（要求其中已包含前序字段）
- 若仅有 Step5 或 Step6，`run_step8.py` 会自动补跑到 Step7 再进入 Step8

直接使用最近一次 Step7 结果：

```bash
python scripts/run_step8.py
```

显式传入前序产物：

```bash
python scripts/run_step8.py --step1-trace tmp/<tmp_id>/step1/04_trace.json --step2-trace tmp/<tmp_id>/step2/06_trace.json --step3-trace tmp/<tmp_id>/step3/04_trace.json --step4-trace tmp/<tmp_id>/step4/09_trace.json --step5-trace tmp/<tmp_id>/step5/09_trace.json --step6-trace tmp/<tmp_id>/step6/07_trace.json --step7-trace tmp/<tmp_id>/step7/07_trace.json
```

如需启用“未通过自检自动重试”：

```bash
python scripts/run_step8.py --max-retries 2
```

输出目录示例：`tmp/<tmp_id>/step8/`

## 运行 Step 9（表达系统定义）

Step 9 将 Step3~Step8 的结构产物翻译成可重复的“表达语法”，输出：
- 全局表达规则（主导曲线/优先级栈/信息载体策略/情绪语法/主题呈现策略）
- 分段表达策略（每段目的/配比/禁忌/母题动作）
- 逐场表达说明书（观众目标/信息载体/情绪执行/权力语法/行动骨架/留白/钩子）
- 表达一致性自检报告
Step9 自检为“Step9 本体评审”：仅判定四项产物完整性与可用性，不跨步骤判定 Step6/Step10 风险。
Step9 的 `dialogue_rule` 仅是“对白功能规则”（施压/交换/伪装边界），不生成具体对白台词。
Step9 提示词新增硬约束：高压场单主载体单主结论、终局外部回声证据落地、`dialogue_rule` 固定“允许/禁止/替代”格式并显式禁说教。
Step9 进一步强化：最终场 `scene_end_hook` 必须是“状态词+外部对象+时间锚（时间戳/编号）”，且不得与不可回头动作同义复述。
Step9 继续强化：终局必须“场型二选一”（决断场或宣判场），禁止同场双核；若有“双重锁定”，默认拆为“前场决断 + 终场宣判”。
Step9 新增终局词汇禁令：宣判场不得再出现发送/群发/公开等新决断动词，结果项只允许“核验宣判已成立”。
Step9 新增终局去重复约束：宣判词根在终局同场只允许一次；`result` 改写为处境变化，`scene_end_hook` 只保留“状态词+编号/对象+时间锚”证据串。
Step9 新增通话场压缩约束：对白仅“1句触发+1句确认”，其余推进必须由界面证据与动作承载。
Step9 新增强度4-5场“三字段增量”约束：信息定义、不可回头动作、结尾证据锚点必须分工，不得同义复述。

Step 9 输入应包含前序步骤产物（Step1~Step8）：
- 可显式传入：`--step1-trace --step2-trace --step3-trace --step4-trace --step5-trace --step6-trace --step7-trace --step8-trace`
- 也可仅传 `--step8-trace`（要求其中已包含前序字段）
- 若仅有 Step5/Step6/Step7，`run_step9.py` 会自动补跑到 Step8 再进入 Step9

直接使用最近一次 Step8 结果：

```bash
python scripts/run_step9.py
```

显式传入前序产物：

```bash
python scripts/run_step9.py --step1-trace tmp/<tmp_id>/step1/04_trace.json --step2-trace tmp/<tmp_id>/step2/06_trace.json --step3-trace tmp/<tmp_id>/step3/04_trace.json --step4-trace tmp/<tmp_id>/step4/09_trace.json --step5-trace tmp/<tmp_id>/step5/09_trace.json --step6-trace tmp/<tmp_id>/step6/07_trace.json --step7-trace tmp/<tmp_id>/step7/07_trace.json --step8-trace tmp/<tmp_id>/step8/09_trace.json
```

如需启用“未通过自检自动重试”：

```bash
python scripts/run_step9.py --max-retries 2
```

输出目录示例：`tmp/<tmp_id>/step9/`

## 提示词入口（Prompt Entry）

提示词统一由 `src/core/prompt_manager.py` 管理，并会覆盖合并 `config/prompts.yaml`。
从 Step1 开始，`PromptManager` 会对 Step1~Step10 关键构建类 prompt 自动注入“Step10前置对齐约束”（信息超载/重复揭示/说教风险），用于源头降重试。

当前关键 prompt（`config/prompts.yaml`）：
- `inspiration_analyzer`：灵感来源分析（必须基于用户输入 + 检索结果）
- `philosophical_proposition_card`：交付物1《哲学命题卡》
- `reality_container_generator`：现实容器生成（基于用户输入 + 命题卡，输出临时列）
- `conflict_reality_matrix`：交付物2《冲突与现实切片矩阵》（概念层，不写具体场景）
- `character_slot_translator`：Step2 槽位翻译（冲突矩阵 -> 槽位）
- `character_matrix_builder`：Step2 人物矩阵构建（欲望/恐惧/资源/依赖/关系线/触发器）
- `character_scene_generator`：Step2 每角色必选场景生成
- `scene_conflict_axis_extractor`：Step3 冲突轴提取（A要X，B必须阻止）
- `scene_matrix_builder`：Step3 场景矩阵构建（压力/选择/代价/逆转/信息/权力变化/升级等级）
- `causal_hook_generator`：Step4 后果钩子与需求池生成
- `causal_edge_builder`：Step4 候选因果边构建与三重所以（含跨场强边与“高潮->余震”终局约束）
- `pressure_intensity_scorer`：Step5 强度四维评分（模型优先）
- `pressure_retreat_judge`：Step5 退路收缩/损失判定（模型优先）
- `pressure_rhythm_planner`：Step5 节奏规划（假高潮/真高潮/缓冲 + 进阶图谱）
- `pressure_loss_inferencer`：Step5 可选补充层（补充未命中的损失/约束）
- `information_kip_extractor`：Step6 认知对象与 KIP 提取（观众认知变化）
- `information_release_builder`：Step6 信息释放表构建（知情模式/封锁机制/释放载体/误导推翻/结构变化）
- `emotion_temperature_scorer`：Step7 逐场情绪温度判定（温度/方向/对象/逆转/缓冲/错位）
- `emotion_rhythm_designer`：Step7 情绪呼吸结构设计（逆转点/共情峰值/冷爆点/开结尾呼应）
- `emotion_self_checker`：Step7 模型自检（五项判定与修改建议，无码规则）
- `coupling_calibration_builder`：Step8 耦合校准构建（总览矩阵/峰值对齐/错位设计/主题耦合/高潮确认）
- `coupling_self_checker`：Step8 模型自检（七项判定与修改建议，无码规则）
- `expression_system_builder`：Step9 表达系统定义构建（全局规则/分段策略/逐场说明/一致性报告）
- `expression_system_self_checker`：Step9 模型自检（四项判定与修改建议，无码规则）
- `conceptual_designer` / `conceptual_reviewer`
- `script_generator` / `script_reviewer`

## 知识库（Knowledge Base）

本项目的“检索与分析”默认使用 `src/rag` 的 CRAGPipeline（向量库检索 + 改写 + 评估 + 融合），首次运行需先构建 vectorstore：

- `data/knowledge_base/conceptual/`：哲学/思想方式知识库（按流派目录组织）

结构说明：`docs/knowledge_base.md`

如需构建向量库：

```bash
python scripts/build_knowledge_base.py --type conceptual
```

## 产物知识库（Artifact RAG，数据库驱动）

为后续生产部署新增“数据库驱动”的产物归档与检索：

- 存储层：`src/storage/artifact_repository.py`（SQLite，含 `artifact_runs / artifacts / middleware_events`）
- 构建脚本：`scripts/build_artifact_rag.py`
- 查询脚本：`scripts/query_artifact_rag.py`

构建流程：
- 扫描 `tmp/`、`docs/`、`config/`、`README.md`
- 先写入 `data/artifacts/artifacts.db`
- 再从数据库读取产物构建向量索引（默认 `pipeline_artifacts`）

默认配置（`config/config.yaml`）：
- `paths.artifact_db_path`: `data/artifacts/artifacts.db`
- `paths.artifact_kb_name`: `pipeline_artifacts`

构建产物 RAG：

```bash
python scripts/build_artifact_rag.py --db-path data/artifacts/artifacts.db --kb-name pipeline_artifacts
```

快速查询：

```bash
python scripts/query_artifact_rag.py "step10 压力测试 中段塌陷" --kb-name pipeline_artifacts --top-k 5
```

## 示例：仅做“灵感来源分析”（第一步）

```python
from src.script_generator import InspirationAnalyzer

analyzer = InspirationAnalyzer()
analysis = analyzer.analyze("我想写一个关于孤独的老人，他在深夜翻到一张旧照片。")

print(analysis.inspiration_type)
print(analysis.core_value)
print(analysis.rewritten_queries)
print(analysis.seed_sources)
print(analysis.retrieved_sources)
```

更多流程说明见：`docs/script_workflow.md`。
中间产出说明见：`docs/intermediate_deliverables.md`。
Step2 细化说明见：`docs/step2_character_matrix.md`。
Step3 细化说明见：`docs/step3_scene_matrix.md`。
Step4 细化说明见：`docs/step4_causal_chain.md`。
Step5 细化说明见：`docs/step5_pressure_blueprint.md`。
Step6 细化说明见：`docs/step6_information_release.md`。
Step7 细化说明见：`docs/step7_emotion_temperature.md`。
Step8 细化说明见：`docs/step8_coupling_calibration.md`。
Step9 细化说明见：`docs/step9_expression_system.md`。
现实容器列数默认 7，可在 `config/config.yaml` 的 `stage1.step1.reality_containers.n` 调整。

## 运行 Step 10（场景写作骨架 + 结构压力测试）

Step 10 将 Step1~Step9 的结构输入压成“逐场骨架卡”，并生成全片串联校验。
随后会执行结构压力测试（重跑强度/情绪/信息/主题四条曲线），确保文本表达没有破坏结构。
Step10 统一按逐场生成骨架并自动补齐缺失场景，再汇总生成校验与压力测试结果，降低大上下文请求失败风险。
另外有三项零容忍硬门槛：`has_high_pressure_info_overload` / `has_duplicate_revelations` / `has_preachy_dialogue` 任一为 `true`，Step10 一律判失败并进入自动修复重跑。

直接使用最新 Step9 结果：
```bash
python scripts/run_step10.py
```

显式指定 Step9 trace：
```bash
python scripts/run_step10.py --step9-trace tmp/<tmp_id>/step9/06_trace.json
```

从用户输入直跑（自动补齐前序步骤到 Step9）：
```bash
python scripts/run_step10.py "你的灵感输入"
```

可选重试：
```bash
python scripts/run_step10.py --max-retries 2
```

Step10 默认会在任一自检未通过时执行“分步修复闭环”：
- 先生成按步骤归因的修改建议（明确“在哪一步改、改什么”）
- 再按建议定向重跑 Step5~Step9（必要时按依赖链顺序级联重跑）
- 最后基于更新后的上游产物重跑 Step10

即使某一轮上游重跑仍未通过，也会继续进入下一轮“修复 -> 重评”，直到双自检通过或达到 `--max-retries`。
该过程按 `skill + agent` 模式执行：Step5~Step9 作为可重试 Skill，由 Step10 Remediation Agent 统一调度。
如需只跑一轮并关闭自动修订：

```bash
python scripts/run_step10.py --disable-auto-revise
```

输出目录示例：`tmp/<tmp_id>/step10/`

主要产物：
- `01_scene_skeleton_cards.md`
- `02_chain_check_report.md`
- `03_self_check.json`
- `04_trace.json`
- `05_retry_report.json`
- `06_pressure_test_report.md`
- `07_pressure_self_check.json`
- `08_remediation_plan.json`（未通过时的“修复建议 -> 对应 step 重跑记录”）

Step10 压力评审提示词已改为“证据驱动判真”：
- 风险布尔项必须有输入证据才可判 true（避免“如果发生就算失败”的假设判定）
- `has_post_climax_no_aftershock` 需同时满足“无承接场 + 无同场外部回声证据”才判 true
- `has_preachy_dialogue` 仅在出现明确价值宣讲语句时判 true
- `has_duplicate_revelations` 新增同场判定与口径一致性：任一场 `duplicate_reveal=true` 时汇总项必须为 true，避免逐行与汇总冲突
- `has_high_pressure_info_overload` 仅以 `information_presentation/result/ending_hook` 三字段判定；并要求终局强度5场执行“单主结论词根”自检与回改
- Step10 压测解析层新增“硬门槛稳定器”：对 `duplicate_reveal / high_pressure_overload / preachy_dialogue_risk` 做代码级结构复核后再聚合，降低模型偶发误判导致的首轮波动
- Step10 生成端新增终局硬门槛：最终场 `result/option_a/option_b/action_no_return_or_retreat` 禁止“发送/群发/公开/曝光”等决断词，必须前移到上一场
- Step10 继续强化：终局 `information_presentation/result/ending_hook` 禁止同义复述；通话场若有2项以上UI证据且复述不超过1次，不应判为对白冲淡
- Step10 再强化：所有强度4-5场执行“同场三字段增量”自检（结论定义→状态变化→证据锚点），否则回改后再输出
- Step10 本轮新增“跨场承接锚点”约束：若 `chain_position` 为非相邻主链承接（如 S4->S8），`previous_consequence` 必须显式给来源场景ID并复用上游锚点（编号/对象/时间）或给出映射语句
- Step10 本轮新增“编号映射帧”约束：出现 `上游编号A -> 终局编号B`（如 `TS-**** -> TK-****`）时，优先在跨场承接场（通常 S8）的 `information_presentation` 或 `ending_hook` 放一帧同屏映射证据，S9 保持宣判单结论
- Step10 本轮新增“全场去重”约束：不限强度等级，`information_presentation/result/ending_hook` 必须三段增量；`ending_hook` 若无新增对象/编号/时间锚，视为重复揭示并强制重写
- Step10 压力自检 `passed` 采用固定硬门槛：四类复测齐全且 `has_high_pressure_info_overload/has_duplicate_revelations/has_preachy_dialogue` 全为 `false` 才可通过；其余改进建议写入 notes 不影响通过判定

Step10 细化说明见：`docs/step10_scene_writing.md`

> 阶段顺位补充：
> - Stage 10：场景写作骨架
> - Stage 11：剧本生成与审核

## 运行 Step 11（角色规格书）

Step11 用于把 Step1-Step10 的结构产物转成可执行角色规格书（支持 `human_12` 与 `universal_14` 两种模块模式）。

默认读取最新 Step10 trace：

```bash
python scripts/run_step11.py
```

显式指定 Step10 trace：

```bash
python scripts/run_step11.py --step10-trace tmp/<tmp_id>/step10/04_trace.json
```

Step11 输出目录：`tmp/<tmp_id>/step11/`
- `01_character_specs.md`
- `02_self_check.json`
- `03_trace.json`
- `04_retry_report.json`
- `05_character_packages_index.json`
- `character_packages/<character_id>/*.md`

详细说明见：`docs/step11_character_generation.md`

## 运行 Step 12（严格阶段锚定的多场景骨架卡）

Step12 会在 Step1-Step11 全量产物上生成“多场景骨架卡”，并强制关键字段附带 `source_refs`（阶段证据路径）。

默认读取最新 Step11 trace：

```bash
python scripts/run_step12.py
```

显式指定 Step11 trace：

```bash
python scripts/run_step12.py --step11-trace tmp/<tmp_id>/step11/03_trace.json
```

Step12 输出目录示例：`tmp/<tmp_id>/step12/`
- `00_stage_artifact_map.md`
- `01_scene_skeleton_cards.md`
- `02_self_check.json`
- `03_trace.json`
- `04_retry_report.json`

详细说明见：`docs/step12_scene_skeleton.md`

## 运行 Step 13（场景构建系统）

Step13 在 Step12 的多场景骨架基础上，输出可执行场景环境规格：
- 空间形态与周边环境（含 200m 范围）
- 微气候与季节状态
- 多感官层（视觉/听觉/触觉/气味）
- 搭建配方（实景/置景/数字延展）
- 自适应模块（scene-specific）
- 可观察清单（observable inventory，含状态变化与取证方式）

默认读取最新 Step12 trace：

```bash
python scripts/run_step13.py
```

显式指定 Step12 trace：

```bash
python scripts/run_step13.py --step12-trace tmp/<tmp_id>/step12/03_trace.json
```

Step13 输出目录示例：`tmp/<tmp_id>/step13/`
- `00_stage_artifact_map.md`
- `01_scene_environment_specs.md`
- `02_self_check.json`
- `03_trace.json`
- `04_retry_report.json`

详细说明见：`docs/step13_scene_environment.md`

## 生产部署模式（禁用真实重试）

为满足生产稳定性要求，所有 `scripts/run_step*.py` 入口已统一接入运行时策略：

- 当 `VG_PRODUCTION=1`（或 `true/yes/on`）时：
- 强制将 `max_retries` 与 `*_max_retries` 设为 `0`（仅执行首轮，不进行真实重试）
- 若脚本包含 `disable_auto_revise` 参数（如 Step10），会被强制设为 `True`

示例（Windows PowerShell）：

```powershell
$env:VG_PRODUCTION='1'
conda run --no-capture-output -n video_generate python scripts/run_step10.py --max-retries 3
```

即使命令行显式传入重试参数，生产模式也会被运行时策略覆盖为“单次执行”。

## 运行 Step 14（逐场景对白编排与台词落地）

Step14 将 Step1-Step13 的结构产物转为逐场对白执行稿，并内置 Step10 四项硬门槛预检：
- `has_post_climax_no_aftershock`
- `has_high_pressure_info_overload`
- `has_duplicate_revelations`
- `has_preachy_dialogue`

默认读取最新 Step13 trace：

```bash
python scripts/run_step14.py
```

显式指定 Step13 trace：

```bash
python scripts/run_step14.py --step13-trace tmp/<tmp_id>/step13/03_trace.json
```

若仅提供更早阶段产物，`run_step14.py` 会按依赖链自动补跑到 Step13（Step8 -> Step9 -> Step10 -> Step11 -> Step12 -> Step13 -> Step14）。

Step14 输出目录示例：`tmp/<tmp_id>/step14/`
- `00_stage_artifact_map.md`
- `01_dialogue_plan_matrix.md`
- `02_scene_dialogue_cards.md`
- `03_line_source_map.md`
- `04_step10_gate_report.json`
- `05_targeted_rewrite_actions.json`
- `06_self_check.json`
- `07_trace.json`
- `08_retry_report.json`

Step14 提示词入口：
- `step14_dialogue_builder`
- `step14_dialogue_self_checker`

详细说明见：`docs/step14_dialogue_orchestration.md`
