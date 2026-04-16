## Context

当前系统采用 Flask + Flask-SQLAlchemy，遵循 MVC 分层，但尚未实现仓库连接器链路。本变更将首次引入 GitLab 作为仓库源，建立可复用的接入、持久化、任务执行与结果回写模式。技术约束包括：严格 Controller -> Service -> Model 单向流、ORM 使用 Flask-SQLAlchemy、迁移使用 Flask-Migrate，以及 MVP 阶段不引入 AI 评审能力。

## Goals / Non-Goals

**Goals:**
- 实现 GitLab MR Webhook 到评论回写的完整闭环。
- 异步模型保持简单，仅使用数据库轮询。
- 优先避免重复执行与重复可见评论。
- 数据模型采用“公共字段 + connector JSON 扩展”以支持后续多源扩展。

**Non-Goals:**
- AI 评审逻辑、Prompt 组装、模型调用。
- 在本次变更中接入多个仓库源。
- 引入 Redis/RabbitMQ/Kafka 等外部队列。
- 前端页面与看板能力。

## Decisions

### 1) Connector 职责拆分
- 决策：定义 `onPREvent(rawWebhook)` 与 `reportReviewResult(input)` 两个核心接口。
- 原因：将平台协议处理与任务状态管理解耦，降低耦合并提升可测试性。
- 备选方案：单一大类同时处理接入、落库、状态推进（放弃，耦合过高）。

### 2) 数据建模策略
- 决策：公共最小字段进入主表，GitLab 差异字段进入 `connector_payload_json`。
- 原因：避免过早绑定单一仓库源字段，降低未来扩展改表成本。
- 备选方案：完整 GitLab 专属列建模（放弃，未来多源迁移成本高）。

### 3) 异步技术选型
- 决策：仅使用纯数据库轮询；`review_task` 为唯一任务真相源。
- 原因：满足“保持简单”的目标，并具备天然重启恢复能力。
- 备选方案：内存队列 + 补偿、外部消息队列（本期均不采用）。

### 4) 去重优先执行策略
- 决策：任务领取使用原子条件更新（`WAITING -> RUNNING`）。
- 原因：降低竞态导致的重复执行概率，符合“尽量不重复执行”目标。
- 备选方案：先查后更（放弃，竞态风险高）。

### 5) 时延目标拆分
- 决策：5 秒目标仅约束“Webhook 校验 + PR/Task 落库”；评论回写允许异步延后。
- 原因：外部 GitLab API 时延不可控，不应阻塞入口 SLA。

## Risks / Trade-offs

- [数据库轮询在高峰下增加 DB 压力] -> 通过状态索引、批量大小限制、轮询间隔调优缓解。
- [回写重试导致重复可见评论] -> 通过 `task_id` 去重标识与已回写标记控制。
- [JSON 扩展字段版本漂移] -> 增加 `schema_version` 并在 connector 中做版本解析。
- [失败任务积压] -> 采用有限重试与 `FAILED` 终态，并记录错误详情。

## Migration Plan

1. 使用 Flask-Migrate 增加/调整 `pull_request` 与 `review_task` 表结构。
2. 实现 webhook controller 与 connector ingestion service。
3. 实现下游事务落库与幂等建单逻辑。
4. 实现数据库轮询执行器与 Mock 评审执行逻辑。
5. 实现 GitLab 评论回写适配器与重试/失败处理。

回滚策略：
- 通过配置关闭 webhook 路由与轮询调度。
- 回滚应用版本；保持本次迁移向后兼容。

## Open Questions

- `event_id` 优先取 GitLab 头部还是统一使用 payload 哈希？
- 重复评论场景下采用“更新已有评论”还是“检测后跳过新增”？
- 轮询批大小默认值应为 20 还是 50？