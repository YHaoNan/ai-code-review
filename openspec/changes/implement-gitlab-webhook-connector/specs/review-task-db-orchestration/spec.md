## ADDED Requirements

### Requirement: Create PR and review task records transactionally
系统 MUST 在同一事务内完成 PR 与评审任务创建。

#### Scenario: Persist PR and initial WAITING task
- **WHEN** 下游收到新的标准事件
- **THEN** 系统 SHALL 在同一事务中创建 `pull_request` 与关联 `review_task`，且任务初始状态为 `WAITING`

#### Scenario: Prevent duplicate task creation for replayed event
- **WHEN** 相同幂等事件被重复投递
- **THEN** 系统 MUST NOT 为该事件新增重复的有效评审任务

### Requirement: Execute review tasks through pure database polling
系统 MUST 仅通过数据库轮询与任务状态流转完成评审执行，不依赖内存队列。

#### Scenario: Poll and claim WAITING task
- **WHEN** 定时轮询周期触发并发现 `WAITING` 任务
- **THEN** 执行器 SHALL 先通过原子条件更新将任务转为 `RUNNING` 后再执行

#### Scenario: Recover processing after service restart
- **WHEN** 服务重启且数据库中仍有 `WAITING` 任务
- **THEN** 轮询执行器 MUST 能直接从数据库状态恢复并继续处理

### Requirement: Meet intake responsiveness SLA
系统 MUST 在正常负载下满足入口持久化时延目标。

#### Scenario: Webhook intake completes within target budget
- **WHEN** 收到合法且受支持的 webhook
- **THEN** 系统 SHALL 在 5 秒内完成 PR 与任务持久化