# 中间产出（Stage 1）

在进入“概念设计/剧本生成”之前，先产出两份可直接驱动冲突与场景化的中间交付物。

## 交付物1：《哲学命题卡》（1页）

- 主张/反主张/困境（三句）
- 戏剧问题（1句）
- 主题关键词（5–10个）
- 禁忌：不要写“我想表达……所以观众应该……”

对应代码：
- `src/script_generator/stage1_conceptual/philosophical_proposition_card.py`

## 交付物2：《冲突与现实切片矩阵》（1页表格）

- 行：命题拆分出的价值冲突（3–6条）
- 列：现实容器（制度场域/关系结构）。默认由 LLM 基于“用户输入 + 命题卡”生成（临时列）；也可手动传入。
- 默认列数可在 `config/config.yaml` 的 `stage1.step1.reality_containers.n` 调整（默认 7）。
- 每格：一个“现实切片（概念层）”一句话——描述机制/关系/规则如何迫使冲突显形；不写具体角色、时间地点、动作镜头与具体事件细节

对应代码：
- `src/script_generator/stage1_conceptual/conflict_reality_matrix.py`

## 用法（示例）

```python
from src.script_generator import (
    InspirationAnalyzer,
    PhilosophicalPropositionCardBuilder,
    ConflictRealitySliceMatrixBuilder,
)

analysis = InspirationAnalyzer().analyze("一个程序员白天写代码，晚上跑外卖，渐渐感到人生被算法与绩效吞噬。")
card = PhilosophicalPropositionCardBuilder().build(analysis)
matrix = ConflictRealitySliceMatrixBuilder().build(analysis, card)
```

## Stage 2 中间产出：《人物矩阵包》

Step2 将 Step1 的冲突矩阵落地为可运转的人物系统，默认产出以下文件（`scripts/run_step2.py`）：

- `01_slot_list.md`：槽位清单（6-10 个）
- `02_character_matrix.md`：完整人物矩阵表（立场/目标/欲望/恐惧/资源/依赖/关系/可变性/触发器）
- `03_dependency_arrows.md`：依赖箭头图（文本表）
- `04_must_choice_scenes.md`：每个角色 1 个“必选场景”
- `05_self_check.json`：4 项可运行性自检结果
- `06_trace.json`：完整结构化追踪数据
- `07_retry_report.json`：自检失败后的重试过程记录（包含修改建议与每轮结果）

人物矩阵核心列：

- 角色/槽位
- 立场一句话（为了 X 牺牲 Y）
- 具体目标（可拍）
- 欲望（深层）
- 恐惧（深层）
- 权力资源（牌）
- 依赖对象（离不开谁）
- 对抗对象（谁阻止我）
- 同盟对象（我可换什么）
- 可变性标签（固定/摇摆/崩溃/颠覆）
- 触发器与升级动作

## Stage 3 中间产出：《场景矩阵包》

Step3 将人物矩阵转成“必须发生的对抗场景”，默认产出以下文件（`scripts/run_step3.py`）：

- `01_conflict_axes.md`：高张力冲突轴（A 要 X，B 必须阻止）
- `02_scene_matrix.md`：场景矩阵表（压力/选择/代价/逆转/信息/权力变化/升级等级）
- `03_self_check.json`：Step3 自检结果
- `04_trace.json`：完整结构化追踪数据
- `05_retry_report.json`：自检失败后的重试记录（建议 + 每轮结果）

场景矩阵核心列：

- 冲突轴（谁 vs 谁）
- 当场选择者（谁必须做出选择）
- 时间压力（为什么现在）
- 空间（权力结构）
- 场景目标（必须决定什么）
- 表层行动（发生什么）
- 深层选择（真正选什么）
- 代价A / 代价B
- 逆转点
- 信息重排
- 权力变化
- 升级等级（Level 1-5）

## Stage 4 中间产出：《因果链工程包》

Step4 将场景矩阵转为可执行因果链，默认产出以下文件（`scripts/run_step4.py`）：

- `01_scene_causal_cards.md`：每场 10 项场景因果卡
- `02_causal_type_table.md`：6 类因果类型库
- `03_hooks_and_needs.md`：后果钩子（结果/债务/触发）+ 未解决需求
- `04_candidate_edges.md`：候选因果边 + 三重所以 + 强度评分 + 修复动作
- `05_main_chain.md`：主因果链与关键节点（起爆点/重大代价/不可逆机制/崩塌点/终局选择）
- `06_subline_reflow.md`：副线回流表
- `07_weak_edges.md`：弱连接清单与修复方案
- `08_self_check.json`：Step4 自检结果
- `09_trace.json`：完整结构化追踪数据
- `10_retry_report.json`：重试记录（建议 + 每轮结果）

## Stage 5 中间产出：《压力结构蓝图包》

Step5 将因果链转为压力递增结构，默认产出以下文件（`scripts/run_step5.py`）：

- `01_scene_intensity_scores.md`：场景强度评分表（风险/不可逆/时间压力/波及范围/综合分/差值）
- `02_intensity_curve.json`：强度曲线数据（含三段结构、假高潮、真高潮、缓冲场景）
- `03_retreat_contraction_map.md`：退路收缩清单（关闭退路/损失资源/新增约束/剩余退路）
- `04_irreversible_nodes.md`：不可逆节点说明书（五类关键节点）
- `05_pressure_rhythm.md`：压力节奏说明（为什么这样放缓冲、假高潮、真高潮）
- `06_amplifier_log.md`：强度放大器使用记录（时间压缩/不可逆机制/范围扩大等）
- `07_emotion_temperature_map.md`：情绪温度图（冷/热分布与功能）
- `08_self_check.json`：Step5 自检结果
- `09_trace.json`：完整结构化追踪数据
- `10_retry_report.json`：重试记录（建议 + 每轮结果）

## Stage 6 中间产出：《信息释放表包》

Step6 将压力结构转为观众认知工程，默认产出以下文件（`scripts/run_step6.py`）：

- `01_cognitive_object_list.md`：认知对象清单（事实/动机/规则/关系）
- `02_kip_list.md`：关键认知点（KIP）列表（认知变化 + 功能标签 + 观众问题）
- `03_kip_question_map.md`：KIP-观众问题对照表
- `04_information_release_table.md`：完整信息释放表（知情模式/封锁机制/释放载体/强度位置/误导推翻/释放后变化）
- `05_mislead_overturn_map.md`：误导-推翻证据对照
- `06_self_check.json`：Step6 三项质量检测结果
- `07_trace.json`：完整结构化追踪数据
- `08_retry_report.json`：重试记录（建议 + 每轮结果）

## Stage 7 中间产出：《情绪温度曲线包》

Step7 将信息释放系统转为观众情绪波形，默认产出以下文件（`scripts/run_step7.py`）：

- `01_emotion_temperature_table.md`：逐场情绪温度表（温度/方向/对象/逆转/缓冲/释放/错位）
- `02_emotion_temperature_curve.json`：情绪温度曲线数据（含点位与结构标签）
- `03_emotion_breathing_structure.md`：情绪呼吸结构说明（高压-缓冲-再升压）
- `04_emotion_reversal_points.md`：情绪逆转点清单
- `05_empathy_misalignment_map.md`：共情峰值与观众-角色情绪错位地图
- `06_self_check.json`：Step7 五项质量检测结果
- `07_trace.json`：完整结构化追踪数据
- `08_retry_report.json`：重试记录（建议 + 每轮结果）

## Stage 8 中间产出：《场景耦合校准包》

Step8 将强度、信息、情绪与主题耦合到同一结构层，默认产出以下文件（`scripts/run_step8.py`）：

- `01_scene_overview_matrix.md`：场景总览矩阵（强度/退路/不可逆/KIP/情绪/主题/高潮）
- `02_peak_alignment_report.md`：峰值对齐报告（强度峰/情绪峰/信息峰/主题觉醒点）
- `03_high_pressure_load_fixes.md`：高压认知负载修正记录
- `04_retreat_emotion_sync.md`：退路收缩与情绪感知同步记录
- `05_info_misalignment_design.md`：信息-情绪错位设计说明
- `06_theme_coupling_notes.md`：主题耦合说明（价值冲突落地方式）
- `07_climax_structure_confirmation.md`：高潮结构确认书（假高潮/真高潮/闭环说明）
- `08_self_check.json`：Step8 七项质量检测结果
- `09_trace.json`：完整结构化追踪数据
- `10_retry_report.json`：重试记录（建议 + 每轮结果）

## Stage 9 中间产出：《表达系统定义包》

Step9 将前序结构产物转成可重复使用的表达语法，默认产出以下文件（`scripts/run_step9.py`）：

- `01_global_expression_rules.md`：全局表达规则（主导曲线/优先级栈/信息载体策略/情绪语法/主题策略）
- `02_segment_expression_strategies.md`：分段表达策略（段落任务/配比/禁忌/母题动作）
- `03_scene_expression_sheets.md`：逐场表达说明书（观众目标/信息载体/情绪执行/行动骨架/留白/钩子）
- `04_consistency_report.md`：表达一致性自检报告（载体/节奏/主题隐蔽性）
- `05_self_check.json`：Step9 四项质量检测结果
- `06_trace.json`：完整结构化追踪数据
- `07_retry_report.json`：重试记录（建议 + 每轮结果）

## Stage 10 中间产出：《场景写作骨架包》
Step10 将 Step1-Step9 的结构输入压成“逐场骨架卡”，默认产出以下文件（`scripts/run_step10.py`）：
执行策略：统一逐场生成骨架卡并补齐缺失场景，再汇总生成全片串联校验与结构压力测试。
重跑策略：默认任一自检未通过时，按建议自动修订并重跑（可通过 `--disable-auto-revise` 关闭）。

- `01_scene_skeleton_cards.md`：逐场骨架卡（固定输入头 + 12步骨架 + 结果链 + 留白标注）
- `02_chain_check_report.md`：全片串联校验（因果钩子/强度退路/信息负载/情绪节奏）
- `03_self_check.json`：Step10 五项模型自检结果
- `04_trace.json`：完整结构化追踪数据
- `05_retry_report.json`：重试记录（建议 + 每轮结果）
- `06_pressure_test_report.md`：结构压力测试报告（重跑强度/情绪/信息/主题四条曲线）
- `07_pressure_self_check.json`：压力测试模型自检结果

## 产物归档中间件（数据库 + RAG）

为便于后期生产接入，新增“数据库驱动”的产物归档与检索中间件：

- `data/artifacts/artifacts.db`：产物数据库（SQLite）
- `src/storage/artifact_repository.py`：仓储接口（runs/artifacts/middleware_events）
- `scripts/build_artifact_rag.py`：扫描文件产物并入库，再从 DB 构建 `pipeline_artifacts` 向量库
- `scripts/query_artifact_rag.py`：查询产物向量库

说明：
- 文件仍是当前流水线的落盘输出；数据库层作为统一检索与控制入口。
- 后续可基于同一仓储接口替换为 PostgreSQL/MySQL 等生产数据库。
