## ADDED Requirements

### Requirement: 调度器 MUST 原子抢占待评审任务
系统 MUST 通过从 `WAITING` 到 `RUNNING` 的条件原子更新抢占 `cr_review_tasks` 任务，确保同一任务不会被重复消费。

#### Scenario: 并发抢占同一任务
- **WHEN** 两个调度工作线程同时尝试抢占同一个 `WAITING` 任务
- **THEN** 恰好一个线程 SHALL 抢占成功，任务状态 SHALL 变为 `RUNNING`

### Requirement: 调度器 MUST 执行任务状态机约束
系统 MUST 按 `WAITING -> RUNNING -> SUCCESS|FAILED` 驱动任务状态流转，并 MUST 拒绝非法回退或跨级跳转。

#### Scenario: 成功状态流转
- **WHEN** 被抢占任务完成全部链路步骤且回写成功
- **THEN** 任务 SHALL 从 `RUNNING` 进入 `SUCCESS`

#### Scenario: 失败状态流转
- **WHEN** 任务出现终态错误
- **THEN** 任务 SHALL 从 `RUNNING` 进入 `FAILED` 并持久化错误摘要

### Requirement: 调度器 MUST 遵守全局并发上限
系统 MUST 将同时运行的评审任务数限制在 `MAX_CONCURRENT_JOB`。

#### Scenario: 达到并发上限
- **WHEN** 当前运行任务数等于 `MAX_CONCURRENT_JOB`
- **THEN** 调度器 SHALL 延后处理新增任务，直到已有运行任务完成
