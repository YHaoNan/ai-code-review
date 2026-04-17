## Why

当前 PR 评审流程依赖人工且跨平台行为不一致，难以保证评审时效、结果一致性与可审计性。我们需要尽快落地一套基于 LLM 的自动化评审闭环，以统一任务调度、链路执行和结果回写。

## What Changes

- 新增后台调度器，原子抢占 `WAITING` 任务并驱动状态机 `WAITING -> RUNNING -> SUCCESS|FAILED`。
- 新增有界 AI 执行池，并通过配置限制任务并行与单任务内文件评审并行。
- 基于 LangChain 实现固定评审链节点：`fetchDiff`、`issueReview`、`summary`、`finalize`。
- 引入按 `source_type` 自动路由的连接器体系，统一 diff 拉取、分支文件读取、评审结果回写合同。
- 持久化评审问题、丢弃/截断原因、汇总信息与失败诊断，满足审计与复盘需求。
- 落地上下文预算切片策略与阈值治理（`MAX_FILE_SLICE`、`MAX_FILE_ISSUE`、`MAX_PR_ISSUE`）。
- 增补 PR 与评审任务相关数据模型字段。
- 在调度、连接器、链路节点、模型交互、持久化、回写全流程输出友好日志。

## Capabilities

### New Capabilities
- `review-task-scheduler`：评审任务原子抢占、全局并发控制与生命周期状态流转。
- `review-chain-execution`：LangChain 节点编排、上下文切片、文件/PR 问题上限与 finalize 行为。
- `pr-connector-contracts`：统一连接器合同与 `source_type` 路由机制。
- `review-persistence-and-audit`：评审汇总、丢弃原因、问题记录与失败诊断的持久化规范。
- `review-observability`：全链路结构化友好日志与可追踪性规范。

### Modified Capabilities
- None.

## Impact

- 影响系统：任务调度、评审链路、连接器层、模型工厂接入、持久化层、日志与可观测性。
- 影响数据模型：`cr_pull_requests`、`cr_review_tasks`、`cr_review_issues`。
- 影响外部接口：连接器合同方法 `getPullRequestDiff`、`getBranchFiles`、`reportReviewResult`。
- 依赖变化：LangChain OpenAI 兼容 ChatModel 工厂，以及各平台连接器 SDK/HTTP 适配。
