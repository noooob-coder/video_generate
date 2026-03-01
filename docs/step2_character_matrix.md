# Step2：从冲突矩阵到人物矩阵

Step2 的目标：把 Step1 的“二维对抗”翻译成“多点张力网络”，让冲突可以持续运转并可直接推情节。

## 输入

- 用户输入（灵感）
- Step1《哲学命题卡》
- Step1《冲突与现实切片矩阵》

## 输出

- 槽位清单（6-10个）
- 人物矩阵表（完整列）
- 依赖箭头图
- 每角色 1 个必选场景
- 4 项自检结果（能否跑起来）

## 构建流程（对应代码）

1. `RoleSlotTranslator`（Step1-3）
- 从冲突矩阵抽取 6-10 个结构槽位（只写功能，不写人名）
- 每个槽位生成：
  - 立场句：`Ta 认为：为了 X，必须牺牲 Y。`
  - 可拍目标：必须可被镜头看到

2. `CharacterMatrixBuilder`（Step4-10）
- 每个槽位补齐：
  - 欲望 / 恐惧
  - 权力资源（1-3 个）
  - 依赖对象（至少 1 个）
  - 三类关系线（对抗/同盟/绑架）
  - 可变性标签（固定/摇摆/崩溃/颠覆）
  - 触发器与升级动作

3. `CharacterChoiceSceneGenerator`（Step11）
- 为每个角色生成 1 个必选场景，句式固定：
  - 在【具体地点/场合】，Ta 为了【目标】必须当场做出选择：A 或 B；无论选哪一个都会付出【代价】。

4. `CharacterMatrixSelfChecker`（Step12）
- 四项自检：
  - 是否存在目标互相阻碍
  - 是否存在依赖关系
  - 是否每人手里有牌
  - 是否至少有 1 个摇摆/颠覆角色

## 运行方式

使用最近一次 Step1 结果：

```bash
python scripts/run_step2.py
```

指定 Step1 trace：

```bash
python scripts/run_step2.py --step1-trace tmp/step1/<timestamp>/04_trace.json
```

直接从输入启动（会先执行 Step1 再执行 Step2）：

```bash
python scripts/run_step2.py "你的灵感输入"
```

## 产物目录

默认输出到：

`tmp/step2/<timestamp>/`

包含：
- `01_slot_list.md`
- `02_character_matrix.md`
- `03_dependency_arrows.md`
- `04_must_choice_scenes.md`
- `05_self_check.json`
- `06_trace.json`
- `07_retry_report.json`

## 自检失败后的处理

`scripts/run_step2.py` 支持自动重试：

```bash
python scripts/run_step2.py --max-retries 2
```

行为：
- 若 `05_self_check.json` 的 `passed=false`，系统会先给出 `retry_suggestions`
- 下一轮会把这些修改建议注入 Step2 生成提示词中重建人物矩阵
- 最终重试过程会写入 `07_retry_report.json`（每轮是否通过、建议内容）
