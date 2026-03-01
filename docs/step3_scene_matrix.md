# Step3：从人物矩阵到场景矩阵

Step3 的目标：把“谁带着什么力量在场上”转为“在哪个时刻哪股力量被迫碰撞并发生不可逆变化”。

## 输入

- 用户输入（灵感）
- Step1《哲学命题卡》《冲突与现实切片矩阵》
- Step2《人物矩阵包》

## 输出

- 高张力冲突轴（6-12条）
- 场景矩阵（8-15场）
- 自检结果（时间压力/不可两全/信息重排/权力变化/升级递增）
- 重试报告（未通过时给修改建议并重试）

## 构建流程（对应代码）

1. `SceneConflictAxisExtractor`（Step1-2）
- 提取高张力冲突轴：
  - 直接目标冲突
  - 隐性价值冲突
  - 依赖与对抗交叉
  - 摇摆三角
- 每条冲突轴写成：
  - `A 要 X，B 必须阻止`
  - `如果不在此刻行动，就会失去 Y`

2. `SceneMatrixBuilder`（Step3-9）
- 为每条冲突轴映射场景：
  - 空间（及其权力结构）
  - 场景目标（这场戏必须决定什么）
  - 表层行动
  - 深层选择（不可两全）
  - 代价A/代价B（不同且长期）
  - 逆转点
  - 信息重排
  - 权力变化
  - 升级等级（Level 1-5，整体递增）

3. `SceneMatrixSelfChecker`
- 自检维度：
  - 是否有明确时间压力
  - 是否形成不可两全选择
  - 是否有场后权力变化
  - 是否有新信息重排
  - 升级等级是否整体递增

4. `Stage3SceneMatrixPipeline`
- 串联冲突轴提取、场景矩阵生成与自检
- 支持传入 revision notes 做迭代修复

## 运行方式

使用最近一次 Step2 结果：

```bash
python scripts/run_step3.py
```

指定 Step2 trace：

```bash
python scripts/run_step3.py --step2-trace tmp/step2/<timestamp>/06_trace.json
```

直接从输入启动（会先执行 Step1 + Step2，再执行 Step3）：

```bash
python scripts/run_step3.py "你的灵感输入"
```

开启自动重试：

```bash
python scripts/run_step3.py --max-retries 2
```

## 产物目录

默认输出到：

`tmp/step3/<timestamp>/`

包含：
- `01_conflict_axes.md`
- `02_scene_matrix.md`
- `03_self_check.json`
- `04_trace.json`
- `05_retry_report.json`

