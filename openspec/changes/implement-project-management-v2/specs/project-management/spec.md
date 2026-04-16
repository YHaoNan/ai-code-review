## ADDED Requirements

### Requirement: Manage Project Metadata Lifecycle
系统必须在 `/api/projects` 下提供项目元数据生命周期接口，包括创建、详情读取、全量更新与软删除；并且详情视图契约必须支持默认只读展示。

#### Scenario: Create a project with metadata relations
- **WHEN** 客户端提交包含名称、仓库地址、标签、规则绑定与 prompt 映射的合法 `POST /api/projects` 请求
- **THEN** 系统创建项目及其关联关系，并返回 `201` 与完整项目详情

#### Scenario: Update project with full replacement semantics
- **WHEN** 客户端提交合法的 `PUT /api/projects/{projectId}` 全量更新请求
- **THEN** 系统以原子方式替换项目可变关系（标签、规则、prompt），并返回 `200` 与更新后详情

#### Scenario: Soft delete project
- **WHEN** 客户端对现存活跃项目调用 `DELETE /api/projects/{projectId}`
- **THEN** 系统仅设置 `deletedAt`，不物理删除数据，并返回 `204`

### Requirement: Query Project List with Name and Tag AND Filters
系统必须提供 `GET /api/projects`，支持分页（`page`、`pageSize`、`total`）、可选项目名模糊过滤、可选标签多选 AND 过滤，且默认按 `updatedAt desc` 排序。

#### Scenario: Query by project name
- **WHEN** 客户端请求 `GET /api/projects?name=<keyword>`
- **THEN** 响应仅返回名称匹配关键词的活跃项目，并按分页返回

#### Scenario: Query by multi-tag AND
- **WHEN** 客户端请求 `GET /api/projects?tagIds=1,2`
- **THEN** 响应仅返回同时绑定标签 1 和标签 2 的活跃项目

#### Scenario: Preserve pagination contract
- **WHEN** 客户端以分页参数请求项目列表
- **THEN** 响应体必须包含 `page`、`pageSize`、`total`、`items`，且分页行为一致

### Requirement: Support Dynamic Project Tags Through Global Tag Dictionary
系统必须在项目创建/更新流程中支持项目标签动态创建与复用，并写入全局标签字典，`bizType=Project`。

#### Scenario: Reuse existing tag
- **WHEN** 创建或更新请求包含在 `bizType=Project` 下已存在的标签名
- **THEN** 系统复用该标签并完成项目绑定

#### Scenario: Create missing tag
- **WHEN** 创建或更新请求包含新的合法项目标签名
- **THEN** 系统在同一请求流程内创建标签并绑定到项目

### Requirement: Bind Global Rules Without Editing Rule Content
系统必须允许项目按 ID 绑定/解绑全局 Rule，且必须禁止在项目管理接口中编辑 Rule 内容。

#### Scenario: Bind valid global rules
- **WHEN** 创建或更新请求包含合法 `ruleIds`
- **THEN** 系统持久化项目规则关系，并在项目详情中返回绑定结果

#### Scenario: Reject invalid rule identifiers
- **WHEN** 创建或更新请求包含不存在的 Rule ID
- **THEN** 系统以 `422` 返回校验错误

### Requirement: Initialize and Persist Project-Private Prompt Snapshots
系统必须提供 `GET /api/projects/meta/new-form-init` 以返回问题分类和严重程度默认 prompt，并在项目创建时将提交内容持久化为项目私有 prompt。

#### Scenario: Initialize new project form
- **WHEN** 客户端请求 `/api/projects/meta/new-form-init`
- **THEN** 响应返回全局问题分类与严重程度结构及默认 prompt，用于表单初始化

#### Scenario: Persist project-private prompts
- **WHEN** 客户端使用初始化数据创建项目
- **THEN** 系统将 prompt 存储到项目级表中，后续编辑不影响全局默认配置

### Requirement: Restrict Prompt Editing to Prompt Field Only
系统必须仅允许编辑项目问题分类和严重程度中的 `prompt` 字段，并将结构标识字段视为不可变。

#### Scenario: Edit prompt successfully
- **WHEN** 客户端以既有分类/严重程度 ID 提交修改后的 prompt
- **THEN** 系统更新 prompt 值并保持结构映射 ID 不变

#### Scenario: Reject invalid prompt payload
- **WHEN** 请求包含重复 ID、未知 ID 或超过 2000 字的 prompt
- **THEN** 系统返回 `422` 校验错误

### Requirement: Expose Project PR Metadata in Paginated Drawer API
系统必须提供 `GET /api/projects/{projectId}/prs`，用于分页读取项目 PR 元数据，默认按 `updatedAt desc` 排序。

#### Scenario: Query project PR metadata page
- **WHEN** 客户端对合法项目请求 PR 元数据分页
- **THEN** 响应返回分页 PR 项，字段包含 id、externalPrId、title、description、status、url、updatedAt

#### Scenario: Handle missing project in PR query
- **WHEN** 客户端查询不存在或已软删除项目的 PR 元数据
- **THEN** 系统返回 `404`

### Requirement: Enforce Project Business Validation and Conflict Handling in Service Layer
系统必须在 Service 层强制执行项目业务约束：活跃范围内名称与仓库地址唯一、请求内去重、关联 ID 合法性校验以及统一错误响应。

#### Scenario: Reject duplicate project name
- **WHEN** 创建或更新会导致活跃项目名称重复
- **THEN** 系统返回 `409`，并提供项目名称冲突错误码

#### Scenario: Reject duplicate repo URL
- **WHEN** 创建或更新会导致活跃项目仓库地址重复
- **THEN** 系统返回 `409`，并提供仓库地址冲突错误码

#### Scenario: Return standardized error envelope
- **WHEN** 项目 API 请求发生参数或业务校验失败
- **THEN** 响应使用统一错误结构，包含 `code`、`message`、`details`

### Requirement: Provide Frontend Project Management Experience with Read-Only Detail Default
前端必须提供项目管理路由与查询/列表/新建/详情/编辑流程；详情页必须默认只读，且必须通过显式操作进入编辑态。

#### Scenario: Enter detail in read-only mode
- **WHEN** 用户从列表进入项目详情
- **THEN** 页面默认以不可编辑方式展示字段，直到用户点击独立“编辑”入口

#### Scenario: Query with persistent filters across pagination
- **WHEN** 用户设置名称/标签筛选后进行翻页
- **THEN** UI 必须保留当前筛选条件并携带到下一页请求

#### Scenario: Open PR drawer from detail
- **WHEN** 用户在项目详情中打开 PR 抽屉
- **THEN** UI 拉取分页 PR 元数据，并支持跳转到外部 PR 链接
