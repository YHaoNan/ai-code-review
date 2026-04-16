## ADDED Requirements

### Requirement: Publish review result to GitLab MR notes
系统 MUST 将评审结果以 Markdown 评论形式写入目标 GitLab Merge Request。

#### Scenario: Successful mock result report
- **WHEN** 评审任务产出 mock 结果摘要
- **THEN** 系统 SHALL 在目标 MR 下创建包含 `task_id` 与摘要内容的评论

### Requirement: Ensure duplicate-safe visible reporting
系统 MUST 在重试场景下避免同一任务产生重复可见评论。

#### Scenario: Retry same task report
- **WHEN** 同一 `task_id` 的回写动作被重试
- **THEN** 系统 MUST 保证该任务最终最多只有一条可见评论结果

### Requirement: Handle report failures with bounded retries
系统 MUST 对 GitLab 回写失败执行有界重试，并在耗尽后进入失败终态。

#### Scenario: GitLab API transient failure
- **WHEN** 创建评论因瞬时 API 错误失败
- **THEN** 系统 SHALL 按配置间隔最多重试 3 次，超出后将任务标记为 `FAILED`