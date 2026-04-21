## ADDED Requirements

### Requirement: 评审链 MUST 按固定节点顺序执行
系统 MUST 对每个任务按 `fetchDiff`、`issueReview`、`summary`、`finalize` 顺序执行评审链。

#### Scenario: 全链路顺序执行
- **WHEN** 任务进入执行阶段
- **THEN** 各节点 SHALL 按固定顺序执行，并最终产出持久化结果或终态失败

### Requirement: issueReview MUST 跳过不支持文件类型
`issueReview` 节点 MUST 跳过已删除文件与二进制/raw 文件，仅评审支持的 diff 文件。

#### Scenario: 混合文件集合评审
- **WHEN** diff 输入同时包含修改文件、删除文件与二进制文件
- **THEN** 仅支持评审的文件 SHALL 进入模型评审，跳过数量 SHALL 被记录日志

### Requirement: 上下文超限 MUST 触发确定性切片与丢弃
当文件 diff 超出可用上下文时，系统 MUST 按行切片并保留 5 行重叠，执行 `MAX_FILE_SLICE` 上限并记录丢弃切片。

#### Scenario: 超大 diff 触发切片
- **WHEN** `unified_diff_tokens` 超过可用上下文预算
- **THEN** 文件 SHALL 被切分为有限切片并保留重叠上下文，超出上限的切片 SHALL 被丢弃并记录原因

### Requirement: issue 上限 MUST 执行截断与停止策略
系统 MUST 在单文件达到 `MAX_FILE_ISSUE` 后停止接收该文件新增 issue，并在 PR 总数达到 `MAX_PR_ISSUE` 后停止后续文件探索并记录原因。

#### Scenario: 单文件问题上限触发
- **WHEN** 某文件 issue 数达到 `MAX_FILE_ISSUE`
- **THEN** 后续 issue SHALL 被忽略并记录到 dropped reasons

#### Scenario: PR 总问题上限触发
- **WHEN** 累计 issue 数达到 `MAX_PR_ISSUE`
- **THEN** 剩余文件 SHALL 不再评审，并记录 PR 级上限触发状态

### Requirement: 文件级评审并发 MUST 有界
单任务内文件评审执行 MUST 遵守 `MAX_CONCURRENT_REVIEW`，且 MUST NOT 使用无界并发。

#### Scenario: 文件数超过并发上限
- **WHEN** 任务中的可评审文件数超过 `MAX_CONCURRENT_REVIEW`
- **THEN** 系统 SHALL 采用有界并发执行并排队剩余文件
