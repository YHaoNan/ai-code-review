## ADDED Requirements

### Requirement: 连接器选择 MUST 按 source_type 路由
系统 MUST 根据 `source_type` 解析并选择连接器实现，调用方 MUST NOT 手工指定具体连接器类。

#### Scenario: 按来源类型路由连接器
- **WHEN** 某评审任务关联的 PR 来源类型为 `gitlab`
- **THEN** 连接器注册表 SHALL 返回 GitLab 连接器用于该任务的全部连接器操作

### Requirement: 连接器 MUST 提供 PR Diff 合同
每个连接器 MUST 实现 `getPullRequestDiff(pr_id)`，并返回符合规范的 `DiffFile[]` 结构。

#### Scenario: 统一 diff 响应
- **WHEN** 连接器获取到平台特有的 diff 数据
- **THEN** 连接器 SHALL 映射为统一字段 `filename`、`status`、`additions`、`deletions`、`unified_diff`、`is_raw`

### Requirement: 连接器 MUST 提供分支文件读取合同
每个连接器 MUST 实现 `getBranchFiles(pr_id, branch_role, filenames[])`，并按统一结构返回 files、missing_files、truncated_files。

#### Scenario: 批量读取包含缺失文件
- **WHEN** 请求的文件列表中包含平台侧不存在的路径
- **THEN** 可读文件 SHALL 出现在 `files[]`，缺失路径 SHALL 出现在 `missing_files[]`

### Requirement: 连接器 MUST 提供评审结果回写合同
每个连接器 MUST 实现 `reportReviewResult(pr_id, task_id, summary_markdown, issues[])`，并返回 `external_comment_id` 与 `reported_at`。

#### Scenario: 成功回写评审结果
- **WHEN** finalize 节点提交汇总与问题列表
- **THEN** 连接器 SHALL 向外部平台发布评论，并返回非空 `external_comment_id` 与 ISO8601 格式 `reported_at`
