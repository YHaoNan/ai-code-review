## ADDED Requirements

### Requirement: Review工作流必须加载并渲染外部Prompt模板
系统 MUST 从 `review_system/prompts/` 目录加载 `analyze_slice.md` 与 `summary.md` 模板，并在执行节点前完成变量渲染。模板加载或渲染失败时 MUST 记录明确错误日志，并进入可追踪的失败路径。

#### Scenario: issueReview节点使用analyze_slice模板
- **WHEN** 任务进入 `issueReview` 节点并处理某个 diff 切片
- **THEN** 系统 MUST 使用 `analyze_slice.md` 渲染后文本作为模型输入
- **THEN** 渲染上下文 MUST 包含 `问题分类` 与 `严重性评级` 变量

#### Scenario: summary节点使用summary模板
- **WHEN** 任务进入 `summary` 节点生成汇总
- **THEN** 系统 MUST 使用 `summary.md` 渲染后文本作为模型输入
- **THEN** 渲染上下文 MUST 包含 `问题列表` 变量

#### Scenario: 模板缺失或渲染失败
- **WHEN** 指定模板文件不存在、不可读或变量缺失
- **THEN** 系统 MUST 记录包含节点名称与模板路径的错误日志
- **THEN** 当前文件评审或任务流程 MUST 进入既有失败处理链路并可在任务记录中复盘

### Requirement: 模型调用日志必须覆盖模板接入关键路径
系统 MUST 在模板接入后的模型调用路径中输出可观测日志，至少覆盖“模板装载开始/完成、变量渲染开始/完成、模型调用开始/完成、解析失败”。

#### Scenario: 正常调用日志闭环
- **WHEN** 任一 `issueReview` 或 `summary` 调用成功
- **THEN** 日志中 MUST 可看到该调用的开始与完成记录，并包含任务ID与节点名称

#### Scenario: 解析失败日志
- **WHEN** 模型返回内容无法解析为约定结构
- **THEN** 日志 MUST 记录节点名称、任务ID、文件/切片上下文与失败原因
