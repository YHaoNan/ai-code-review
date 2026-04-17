## ADDED Requirements

### Requirement: 汇总输入必须包含分类与严重性名称语义
系统在 `summary` 节点构建 `问题列表` 时 MUST 将每条 issue 的 `category_id` 与 `severity_id` 映射为可读名称，并与文件路径、行号、描述、建议一起提供给模型。

#### Scenario: issue映射后进入summary
- **WHEN** `summary` 节点开始执行
- **THEN** 每条 issue MUST 包含 `category_name` 与 `severity_name`（或等价可读字段）
- **THEN** 若映射缺失，系统 MUST 使用可追踪兜底值并记录告警日志

### Requirement: 汇总输出必须支持兼容存储并保留演进空间
系统 MUST 继续写入 `summary_markdown` 以保持兼容，同时 MUST 支持结构化汇总结果的保留能力（可落库字段或任务扩展结构），以便后续按列表展示与检索。

#### Scenario: 兼容写入summary_markdown
- **WHEN** 汇总生成成功
- **THEN** 系统 MUST 将可读汇总写入 `summary_markdown`

#### Scenario: 结构化汇总可追踪
- **WHEN** 汇总生成包含多段分类结果
- **THEN** 系统 MUST 保留结构化摘要信息，且该信息 MUST 与任务ID关联可追溯

### Requirement: 文档类文件默认不进入问题检测
系统在 `issueReview` 节点 MUST 默认跳过文档类变更（至少包含 `.md`），以符合提示词约束“优先检查代码和配置”。

#### Scenario: Markdown文件被跳过
- **WHEN** 变更文件扩展名为 `.md`
- **THEN** 系统 MUST 不对该文件发起切片评审模型调用
- **THEN** 日志 MUST 记录该文件被跳过及原因
