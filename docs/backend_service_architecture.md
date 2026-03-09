# 剧本生成服务化后端方案

本文只讨论当前剧本生成服务的后端架构方案，边界明确如下：

- 只基于现有 `user_id` 做鉴权与资源隔离
- 不建设注册、登录、找回密码、用户资料、会话中心等“用户服务”
- 假设上游已经存在身份系统、网关或 BFF，能够为请求附带可信 `user_id`
- 当前服务只负责项目、运行、阶段、产物、阶段级 prompt 调整、重跑编排、用量记录

数据库统一使用 `MongoDB`，缓存、锁、限流、队列、实时事件统一使用 `Redis`。

---

## 1. 目标

服务化后需要满足以下产品能力：

- 用户可以基于 `user_id` 安全访问自己的项目和运行记录
- 用户可以看到 `Step1-Step14` 每一个阶段的产物
- 用户可以在每一个阶段追加“阶段提示词调整”
- 用户可以基于该调整重跑当前阶段，并决定是否级联重跑下游阶段
- 所有阶段产物、trace、自检、重试报告、prompt override、运行事件都进入数据库
- 支持并发任务、失败重试、可追溯日志、限流和用量统计

---

## 2. 核心前提

### 2.1 不建设用户服务

本服务不维护：

- `users` 注册表
- 登录接口
- refresh token 会话表
- 密码哈希
- 用户资料中心

这些都由外部身份系统负责。

### 2.2 本服务只消费可信 user_id

本服务只做两件事：

- 验证传入的 `user_id` 是不是可信来源
- 验证这个 `user_id` 有没有权限访问目标资源

换句话说，本服务里的“鉴权”本质上是：

- `身份可信`
- `资源归属可信`

---

## 3. 推荐的接入方式

推荐采用“外部身份系统 + 网关透传 user_id + 本服务做资源授权”的模式。

### 3.1 推荐模式：Gateway Verified Header

由上游网关完成身份验证，然后向本服务转发以下头：

- `X-User-Id`
- `X-Tenant-Id` 可选
- `X-User-Roles` 可选
- `X-Request-Id`
- `X-Auth-Signature`

本服务不信任裸 header，而是验证 `X-Auth-Signature`。

签名内容建议包含：

- `user_id`
- `tenant_id`
- `timestamp`
- `request_path`
- `nonce`

签名方式建议：

- `HMAC-SHA256`

这样即使客户端伪造 `X-User-Id`，也无法通过签名验证。

### 3.2 备选模式：Direct JWT Verification

如果没有统一网关，则本服务直接验证外部身份系统签发的 JWT。

JWT 至少应包含：

- `sub` 或 `user_id`
- `tenant_id` 可选
- `roles` 可选
- `exp`
- `iat`
- `iss`
- `aud`

本服务只解析其中的 `user_id`，不负责用户生命周期。

### 3.3 不推荐模式

不建议直接接受客户端传入的：

- `user_id` query 参数
- `user_id` request body 字段
- 无签名的 `X-User-Id`

原因很简单：这等于没有鉴权。

---

## 4. user_id 校验方案

### 4.1 基本原则

- `user_id` 由外部系统生成，本服务不生成
- 本服务将 `user_id` 视为外部稳定标识符
- `user_id` 在本服务中只作为资源归属和审计主体使用

### 4.2 服务内校验流程

每个请求进入 API 时执行：

1. 校验外部签名或 JWT
2. 提取 `user_id`
3. 校验 `user_id` 格式是否合法
4. 根据 `project_id / run_id / stage_run_id` 做资源归属校验
5. 若通过，则把 `user_id` 注入请求上下文

### 4.3 user_id 格式约束

由于 `user_id` 来自外部系统，服务内不强制指定具体生成算法，但建议要求：

- 长度：`8-128`
- 字符范围：`A-Z a-z 0-9 _ - :`
- 全局唯一
- 不可重复分配

### 4.4 授权校验规则

最少需要以下规则：

- 查询项目时：`project.owner_user_id == user_id` 或 `project_members` 中存在该用户
- 查询运行时：`run.project_id` 属于该用户有权访问的项目
- 查询阶段时：`stage_run.run_id` 属于该用户有权访问的运行
- 查询产物时：`artifact.stage_run_id` 属于该用户有权访问的阶段
- 提交 prompt override 时：用户必须有 `editor` 或更高权限
- 触发 rerun 时：用户必须有 `editor` 或更高权限

### 4.5 Redis 中与鉴权相关的缓存

本服务虽然不维护登录会话，但仍建议缓存以下数据：

- `perm:project:<project_id>:<user_id>` -> 是否可访问项目
- `perm:run:<run_id>:<user_id>` -> 是否可访问运行
- `ctx:user_projects:<user_id>` -> 用户可见项目列表摘要
- `rate:user:<user_id>:minute` -> 限流计数

---

## 5. 整体服务架构

推荐采用“模块化单体 API + 独立 Worker”的形态，而不是直接拆微服务。

原因：

- 当前核心复杂度在生成链路，不在服务拆分
- 先保证阶段产物、版本化、重跑链路正确，比拆服务更重要
- 模块化单体更容易和现有 LangChain pipeline 对接

### 5.1 组件清单

- `api-server`
- `pipeline-worker`
- `redis`
- `mongodb`
- `nginx` 或 `traefik`

### 5.2 组件职责

#### api-server

负责：

- 校验 `user_id`
- 项目管理
- 运行创建与查询
- 阶段状态查询
- 产物读取
- prompt override 写入
- rerun 请求提交
- SSE 事件推送
- 用量统计写入

#### pipeline-worker

负责：

- 消费异步任务
- 读取上游阶段产物
- 合并当前阶段 prompt
- 调用 LangChain pipeline
- 写回阶段产物、自检、trace、重试记录
- 发送运行事件

#### mongodb

负责：

- 业务主存储
- 阶段元数据
- 产物元数据
- prompt override
- 用量账本
- 审计日志

#### gridfs

负责：

- 大体积 Markdown
- 大体积 JSON
- trace
- retry report
- 长日志

#### redis

负责：

- broker
- result backend
- 限流
- 锁
- 权限缓存
- 实时状态缓存
- SSE 事件广播

---

## 6. 后端模块划分

建议在 `api-server` 内部分成以下模块：

- `auth_guard`
  - 只做外部身份校验和 `user_id` 解析
- `project`
  - 项目与成员权限
- `run`
  - 一次完整生成链路的生命周期
- `stage`
  - 单阶段执行、版本、状态、重跑控制
- `artifact`
  - Markdown / JSON / trace 的读写和下载
- `prompt_override`
  - 阶段级 prompt 调整
- `usage`
  - 按 `user_id` 统计 token、运行次数、存储量
- `audit`
  - 关键操作审计
- `event`
  - 对外推送运行和阶段进度

---

## 7. 用户可见能力设计

### 7.1 运行总览页

一个 `run` 页面应展示：

- 当前运行状态
- 当前执行到哪个 step
- `Step1-Step14` 的状态矩阵
- 每个阶段的最近版本号
- 每个阶段最近更新时间
- 哪些阶段是 `stale`

### 7.2 阶段详情页

每个阶段至少能看到：

- 当前版本号
- 当前状态
- 上游依赖版本
- 当前生效的 prompt override
- 主要产物列表
- 自检结果
- 重试记录
- trace 下载入口

### 7.3 阶段产物展示标准

每个阶段建议统一提供三类内容：

- `summary_md`
- `structured_json`
- `trace_json`

这三类足够支撑：

- 普通用户阅读
- 前端结构化展示
- 高级排查

---

## 8. 阶段 prompt 调整方案

这是服务化的核心产品能力之一。

### 8.1 设计目标

用户不能直接改系统基础 prompt，也不能直接改代码中的硬约束。用户只能在某个阶段追加“解释性约束”。

例如：

- “Step6 减少信息点数量，保留 K4/K5”
- “Step7 增强缓冲场，避免情绪温度连续高压”
- “Step13 场景环境更偏工业感，减少装饰性描述”

### 8.2 Prompt 分层

建议固定为五层：

1. 系统基础 prompt
2. 阶段方法 prompt
3. 固定硬约束 prompt
4. 项目级默认 prompt profile
5. 阶段级用户 override

用户只能影响第 4、5 层。

### 8.3 Prompt Override 数据结构

```json
{
  "prompt_override_id": "pov_xxx",
  "project_id": "prj_xxx",
  "run_id": "run_xxx",
  "stage_code": "step7",
  "scope": "run_stage",
  "mode": "append",
  "user_instruction_md": "增加一个低温高释放的缓冲段，避免连续三场高温。",
  "target_fields": ["emotion_rows", "curve_plan"],
  "base_stage_version": 1,
  "created_by_user_id": "external_user_123",
  "created_at": "2026-03-09T10:00:00Z"
}
```

### 8.4 生效规则

重跑某阶段时，系统合并顺序固定：

1. 系统基础 prompt
2. 阶段方法 prompt
3. 固定硬约束 prompt
4. 项目级默认 prompt profile
5. 当前阶段已启用的 override
6. 本次重跑附加说明

### 8.5 下游影响

当 StepN 被重跑并生成新版本时：

- StepN+1 到 Step14 标记为 `stale`
- 用户可以选择：
  - 仅重跑当前阶段
  - 从当前阶段重跑到指定阶段
  - 重跑当前阶段后的所有下游阶段

---

## 9. 业务对象模型

### 9.1 Project

一部剧本工程。

### 9.2 PipelineRun

一次完整执行链路。可以从 Step1 启动，也可以从任意中间阶段启动。

### 9.3 StageRun

一个 `run` 下某个阶段的一次执行版本。

### 9.4 Artifact

某个阶段生成的一个具体产物，例如：

- `01_scene_skeleton_cards.md`
- `06_pressure_test_report.md`
- `07_trace.json`

### 9.5 PromptOverride

用户对某个阶段追加的提示词说明。

### 9.6 StageEvent

阶段运行中的过程事件，用于前端实时刷新。

### 9.7 UsageLedger

按 `user_id` 记录的用量账本。

---

## 10. MongoDB 数据规划

### 10.1 集合清单

建议集合如下：

- `projects`
- `project_members`
- `pipeline_runs`
- `stage_runs`
- `artifacts`
- `prompt_overrides`
- `stage_events`
- `usage_ledgers`
- `audit_logs`
- `knowledge_chunks`
- `artifact_chunks`

说明：

- 这里刻意不建 `users` 和 `sessions`
- 本服务不承担用户中心职责

### 10.2 projects

字段建议：

- `_id`
- `project_id`
- `owner_user_id`
- `title`
- `description`
- `default_prompt_profile`
- `latest_run_id`
- `created_at`
- `updated_at`

索引建议：

- `project_id` 唯一
- `owner_user_id + updated_at`

### 10.3 project_members

用于多人协作。如果当前只支持个人项目，可以先不启用，但结构上建议保留。

字段建议：

- `_id`
- `project_id`
- `user_id`
- `role`
- `created_at`

索引建议：

- `project_id + user_id` 唯一

### 10.4 pipeline_runs

字段建议：

- `_id`
- `run_id`
- `project_id`
- `initiator_user_id`
- `entry_step`
- `target_step`
- `current_step`
- `status`
- `tmp_id`
- `input_payload`
- `created_at`
- `updated_at`
- `finished_at`

说明：

- `tmp_id` 仍可以保留为 worker 的落盘缓存目录标识
- 但数据库中的主业务 ID 应为 `run_id`

### 10.5 stage_runs

字段建议：

- `_id`
- `stage_run_id`
- `run_id`
- `project_id`
- `stage_code`
- `version_no`
- `status`
- `started_at`
- `finished_at`
- `duration_ms`
- `input_stage_refs`
- `artifact_ids`
- `self_check_snapshot`
- `retry_report_snapshot`
- `prompt_profile_snapshot`
- `override_prompt_ids`
- `is_stale`
- `rerun_from_stage`

索引建议：

- `run_id + stage_code + version_no` 唯一
- `project_id + run_id`
- `status + updated_at`

### 10.6 artifacts

字段建议：

- `_id`
- `artifact_id`
- `project_id`
- `run_id`
- `stage_run_id`
- `stage_code`
- `artifact_type`
- `file_name`
- `content_format`
- `gridfs_file_id`
- `summary_text`
- `version_no`
- `created_at`

建议 `artifact_type` 枚举：

- `summary_md`
- `report_md`
- `structured_json`
- `trace_json`
- `self_check_json`
- `retry_report_json`

### 10.7 prompt_overrides

字段建议：

- `_id`
- `prompt_override_id`
- `project_id`
- `run_id`
- `stage_code`
- `scope`
- `mode`
- `user_instruction_md`
- `target_fields`
- `base_stage_version`
- `is_active`
- `created_by_user_id`
- `created_at`

索引建议：

- `run_id + stage_code + is_active`
- `project_id + stage_code + created_at`

### 10.8 stage_events

字段建议：

- `_id`
- `event_id`
- `project_id`
- `run_id`
- `stage_run_id`
- `stage_code`
- `event_type`
- `payload`
- `created_at`

### 10.9 usage_ledgers

字段建议：

- `_id`
- `ledger_id`
- `user_id`
- `project_id`
- `run_id`
- `stage_code`
- `provider`
- `model`
- `prompt_tokens`
- `completion_tokens`
- `storage_bytes`
- `cost_estimate`
- `created_at`

### 10.10 audit_logs

字段建议：

- `_id`
- `audit_id`
- `actor_user_id`
- `action`
- `resource_type`
- `resource_id`
- `payload_summary`
- `request_id`
- `ip`
- `created_at`

---

## 11. GridFS 规划

不建议把所有阶段内容都直接塞进 `stage_runs` 文档里。

建议：

- `stage_runs` 只存元数据
- 大文本进 `GridFS`
- `artifacts.gridfs_file_id` 指向真实内容

适合进入 GridFS 的内容：

- 大型 Markdown 产物
- `trace.json`
- `retry_report.json`
- `self_check.json`
- 场景环境规格、角色规格等长文档

---

## 12. Redis 规划

### 12.1 Redis 用途

- Celery broker
- Celery result backend
- 限流
- 权限缓存
- 运行锁
- 阶段锁
- 任务去重
- SSE 事件广播
- 临时运行状态缓存

### 12.2 Key 设计建议

- `rate:user:<user_id>:minute`
- `perm:project:<project_id>:<user_id>`
- `perm:run:<run_id>:<user_id>`
- `idempotency:<user_id>:<key>`
- `lock:run:<run_id>`
- `lock:stage:<stage_run_id>`
- `run:<run_id>:status`
- `run:<run_id>:stage:<step>:status`
- `pubsub:run:<run_id>`
- `usage:user:<user_id>:today`

### 12.3 队列拆分建议

- `queue.pipeline.high`
- `queue.pipeline.normal`
- `queue.pipeline.retry`
- `queue.index.rebuild`

### 12.4 锁

防止同一个阶段被并发重跑：

- 提交任务时尝试加 `lock:stage:<stage_run_id>`
- 执行结束释放
- 超时自动失效

---

## 13. 阶段状态机

`stage_runs.status` 建议取值：

- `pending`
- `queued`
- `running`
- `success`
- `failed`
- `retrying`
- `stale`
- `blocked`
- `canceled`

状态语义：

- `stale`
  - 上游变了，当前阶段版本已过时
- `blocked`
  - 当前阶段依赖的上游版本尚未准备好

---

## 14. API 设计建议

### 14.1 项目与运行

- `POST /api/v1/projects`
- `GET /api/v1/projects`
- `GET /api/v1/projects/{project_id}`
- `POST /api/v1/projects/{project_id}/runs`
- `GET /api/v1/projects/{project_id}/runs`
- `GET /api/v1/projects/{project_id}/runs/{run_id}`

### 14.2 阶段查看

- `GET /api/v1/projects/{project_id}/runs/{run_id}/stages`
- `GET /api/v1/projects/{project_id}/runs/{run_id}/stages/{stage_code}`
- `GET /api/v1/projects/{project_id}/runs/{run_id}/stages/{stage_code}/artifacts`
- `GET /api/v1/projects/{project_id}/runs/{run_id}/stages/{stage_code}/trace`
- `GET /api/v1/projects/{project_id}/runs/{run_id}/stages/{stage_code}/versions`

### 14.3 Prompt 调整

- `POST /api/v1/projects/{project_id}/runs/{run_id}/stages/{stage_code}/prompt-overrides`
- `GET /api/v1/projects/{project_id}/runs/{run_id}/stages/{stage_code}/prompt-overrides`
- `PATCH /api/v1/prompt-overrides/{prompt_override_id}`
- `DELETE /api/v1/prompt-overrides/{prompt_override_id}`

### 14.4 重跑

- `POST /api/v1/projects/{project_id}/runs/{run_id}/stages/{stage_code}/rerun`
- `POST /api/v1/projects/{project_id}/runs/{run_id}/rerun-from/{stage_code}`
- `POST /api/v1/projects/{project_id}/runs/{run_id}/cancel`

### 14.5 实时事件

- `GET /api/v1/projects/{project_id}/runs/{run_id}/events`

建议使用 `SSE`，因为：

- 实现简单
- 更适合单向阶段进度推送
- 比 WebSocket 更容易接入网关和权限校验

---

## 15. 阶段级可见性与重跑流程

### 15.1 用户查看阶段产物

1. 用户打开某个 `run`
2. 前端请求阶段列表
3. 后端返回 14 个阶段的状态、版本和摘要
4. 用户点开某个阶段
5. 后端返回：
   - 当前版本产物
   - 自检结果
   - retry report
   - prompt override
   - 下游影响

### 15.2 用户修改某阶段 prompt

1. 用户在 StepN 页面输入 override
2. 后端写入 `prompt_overrides`
3. 用户点击“重跑 StepN”
4. 系统创建新的 `stage_run(version_no + 1)`
5. StepN+1 到 Step14 标记为 `stale`
6. 用户选择只重跑当前阶段，或继续级联下游

### 15.3 Worker 执行

1. 读取上游最新成功版本
2. 合并 prompt
3. 调用对应 `StageN Pipeline`
4. 生成 Markdown / JSON / trace
5. 上传 GridFS
6. 写 `artifacts`
7. 更新 `stage_runs`
8. 推送 `stage_events`

---

## 16. 用量与限流

### 16.1 用量记录维度

按 `user_id` 记录：

- 运行次数
- 阶段重跑次数
- token 用量
- 存储占用

### 16.2 限流建议

- API 提交 run：按 `user_id` 限流
- API 提交 rerun：按 `user_id + project_id` 限流
- 下载 trace：按 `user_id` 限速

Redis 负责快速拦截，Mongo 负责长期账本。

---

## 17. 观测与审计

至少要打通以下链路字段：

- `request_id`
- `user_id`
- `project_id`
- `run_id`
- `stage_code`
- `stage_run_id`

必须有的审计事件：

- 创建项目
- 发起 run
- 查看 trace
- 添加 prompt override
- 重跑阶段
- 取消运行

---

## 18. 推荐实施顺序

### 第一阶段：最小可用版本

- `FastAPI`
- `MongoDB + GridFS`
- `Redis`
- `Celery Worker`
- 项目 / 运行 / 阶段 / 产物 API
- 阶段 prompt override
- 阶段重跑
- 每阶段产物可见

### 第二阶段：可运营版本

- SSE 实时进度
- 用量账本
- 限流
- 审计日志
- 管理视图

### 第三阶段：检索增强

- 产物切片索引
- RAG 服务化
- 相似运行检索
- Prompt 调整建议生成

---

## 19. 最终建议

最稳妥的第一版架构不是“做用户中心”，而是：

- 复用外部身份系统提供的可信 `user_id`
- 本服务只做 `user_id` 校验和资源授权
- 用 `MongoDB` 承载项目、运行、阶段、产物、prompt override、用量、审计
- 用 `Redis` 承载 broker、锁、缓存、限流、事件
- 用 `FastAPI + Worker + LangChain` 跑 `Step1-Step14`

如果这个边界守住，系统复杂度会明显下降，但用户最关心的能力仍然完整：

- 能看到每个阶段的产物
- 能在每个阶段加 prompt 调整
- 能按阶段重跑
- 能看到版本差异和下游影响
