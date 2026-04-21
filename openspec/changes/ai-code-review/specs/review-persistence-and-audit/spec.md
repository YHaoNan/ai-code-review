## ADDED Requirements

### Requirement: PR 记录 MUST 存储分支元数据
系统 MUST 在 `cr_pull_requests` 存储 `head_branch` 与 `base_branch`；若可用也 SHALL 支持 `head_sha` 与 `base_sha`。

#### Scenario: PR 元数据落库
- **WHEN** PR 被创建或刷新用于评审
- **THEN** 源分支与目标分支名称 SHALL 被持久化并可从 `cr_pull_requests` 查询

### Requirement: 评审任务记录 MUST 持久化汇总与失败诊断
系统 MUST 在成功任务中持久化 `summary_markdown`，并 MUST 在失败任务中持久化 `error_message`。

#### Scenario: 成功任务落库
- **WHEN** finalize 无错误完成
- **THEN** 任务记录 SHALL 保存非空 `summary_markdown` 且终态为 `SUCCESS`

#### Scenario: 失败任务落库
- **WHEN** 链路进入终态失败
- **THEN** 任务记录 SHALL 保存 `error_message` 且终态为 `FAILED`

### Requirement: 丢弃与截断原因 MUST 可审计
系统 MUST 在 `dropped_stats_json` 与 `dropped_reasons_json` 持久化丢弃统计与原因，至少包括切片丢弃、文件 issue 溢出和 PR issue 上限触发标记。

#### Scenario: 切片丢弃审计轨迹
- **WHEN** 因 `MAX_FILE_SLICE` 触发切片丢弃
- **THEN** `dropped_reasons_json.file_slice_dropped[]` SHALL 包含被丢弃切片的元数据

#### Scenario: PR issue 上限停止审计轨迹
- **WHEN** 因 `MAX_PR_ISSUE` 触发任务停止后续探索
- **THEN** `dropped_reasons_json.pr_issue_limit_reached` SHALL 为 `true`

### Requirement: 评审问题记录 MUST 包含必填字段
每条落库 issue MUST 包含 `task_id`、`pr_id`、`filename`、`category_id`、`severity_id`、`description`、`suggestion`，并支持可选行号/切片信息。

#### Scenario: issue 记录字段完整
- **WHEN** 模型为某文件产出问题
- **THEN** 持久化 issue 行 SHALL 在任务 finalize 前具备全部必填字段
