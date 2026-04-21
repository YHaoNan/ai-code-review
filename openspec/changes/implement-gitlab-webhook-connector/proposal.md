## Why

当前后端尚未具备 GitLab 集成能力，无法接收 Merge Request 事件、创建评审任务并回写评审结果。我们需要先建设一个不依赖 AI 的最小闭环，用于验证端到端流程并为后续智能评审打基础。

## What Changes

- 新增 GitLab Webhook Connector：校验请求并将 MR 事件标准化。
- 新增下游持久化链路：创建 PR 记录与评审任务记录。
- 新增基于数据库轮询的 Mock 执行器：消费 `WAITING` 任务并产出模拟评审结果。
- 新增 GitLab 结果回写能力：将 Markdown 结果写入 MR 评论。
- 新增幂等与去重机制：避免重复建任务与重复可见评论。

## Capabilities

### New Capabilities
- `gitlab-webhook-ingestion`: 接收并校验 GitLab MR Webhook，请求通过后生成标准事件并交给下游。
- `review-task-db-orchestration`: 基于数据库状态机创建与执行评审任务，异步仅使用数据库轮询。
- `gitlab-review-reporting`: 将评审摘要回写至 GitLab MR 评论，支持重试与可见去重。

### Modified Capabilities
- None.

## Impact

- 代码层：新增 connector、webhook controller、任务编排 service、轮询执行器、GitLab 回写适配器。
- 数据层：新增/调整 PR 与评审任务表结构（含 JSON 扩展字段、状态与索引）。
- 接口层：新增 `POST /api/connectors/gitlab/webhook`。
- 运维层：新增任务轮询调度与失败可观测性。