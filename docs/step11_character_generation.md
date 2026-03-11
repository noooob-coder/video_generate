# Step11：角色生成规格书

Step11 的目标是把 Step1-Step10 的结构产物落到“可执行角色规格书”，输出可直接给选角、妆造、服装、表演、摄影与后期使用的模块化档案。

## 输入

Step11 读取 Step10 trace（默认 `tmp/<tmp_id>/step10/04_trace.json`，其中已包含 Step1-Step10 全量字段）。

关键依赖字段：
- Step2：`character_matrix`
- Step3：`axes / scenes`
- Step4：`main_chain`
- Step5：`intensity_rows / rhythm_plan`
- Step6：`information_release_table`
- Step7：`emotion_rows`
- Step8：`scene_overview_matrix`
- Step9：`global_expression_rules / scene_expression_sheets`
- Step10：`scene_skeleton_cards / pressure_test_report`

## 输出

- `01_character_specs.md`：角色规格书总览
- `02_self_check.json`：Step11 自检结果
- `03_trace.json`：Step11 全量 trace（保留前序字段 + Step11 新字段）
- `04_retry_report.json`：重试记录
- `05_character_packages_index.json`：模块文件索引
- `character_packages/<character_id>/*.md`：按模块拆分的角色规格文件

## profile_mode

Step11 支持两套模块体系：

- `human_12`（人类角色）
  - `01_identity_core`
  - `02_anthropometry`
  - `03_face_topology`
  - `04_skin_makeup_spec`
  - `05_hair_spec`
  - `06_wardrobe_system`
  - `07_prop_system`
  - `08_body_language`
  - `09_voice_speech`
  - `10_psychology_engine`
  - `11_relationship_vectors`
  - `12_arc_visual_map`

- `universal_14`（非人类/抽象实体）
  - `01_entity_type`
  - `02_physical_or_operational_form`
  - `03_scale_and_boundaries`
  - `04_perception_system`
  - `05_action_system`
  - `06_energy_or_resource_model`
  - `07_constraints_and_rules`
  - `08_goal_system`
  - `09_behavior_patterns`
  - `10_expression_language`
  - `11_relationship_vectors`
  - `12_temporal_behavior`
  - `13_failure_modes`
  - `14_arc_transformation`

每个模块都要求：
- `executable_details`
- `observable_visual`
- `observable_audio`
- `observable_interaction`
- `source_refs`（必须锚定前序步骤）

## 运行方式

使用最新 Step10 结果：

```bash
python scripts/run_step11.py
```

指定 Step10 trace：

```bash
python scripts/run_step11.py --step10-trace tmp/<tmp_id>/step10/04_trace.json
```

覆盖 Step11 角色 worker 并发：

```bash
python scripts/run_step11.py --step10-trace tmp/<tmp_id>/step10/04_trace.json --step11-worker-max-concurrency 8
```

?? Step11 ???????

```bash
python scripts/run_step11.py --step10-trace tmp/<tmp_id>/step10/04_trace.json --step11-worker-max-concurrency 8 --step11-module-batch-size 8
```

Defaults: `runtime.step11.worker_max_concurrency=16`, `runtime.step11.module_batch_size=16`. For current Step11 role profiles (12/14 modules), `16` keeps Step11 on the non-batched path.

默认值读取 `config/config.yaml -> runtime.step11.worker_max_concurrency`，当前默认值为 `16`。

Step11 的 module-batch 并发规则：
- 只有当 `module_batch_size > 0` 且角色模块数超过该阈值时，才进入分块路径。
- 分块路径的有效并发 = 单角色最大分块数，而不是总 batch 任务数，也不是 `worker_max_concurrency`。
- 例如 `universal_14` 在 `--step11-module-batch-size 8` 下会拆成 `2` 个 batch，因此有效并发就是 `2`。
- `worker_max_concurrency` 仍用于非分块路径；进入分块路径后，它不会继续把并发抬高到超过分块数。
- 这样做是为了让 Step11 的角色内模块拆分和调度强绑定，避免“分块后总任务全并发”带来的失控放大。

从用户输入直跑（自动补齐 Step8->Step10）：

```bash
python scripts/run_step11.py "你的灵感输入"
```

开启重试：

```bash
python scripts/run_step11.py --max-retries 2
```
