## Why

当前 MVP 缺少统一的“项目元数据管理”模块，导致项目配置需要手工维护，评审上下文在不同项目间不一致。现在需要先补齐这块能力，为后续自动评审链路提供稳定、可复用的项目基础。

## What Changes

- 新增项目元数据全生命周期能力：新建、编辑、详情只读、软删除。
- 新增项目列表查询：项目名模糊搜索、标签多选 AND 过滤、分页返回。
- 新增项目详情中的 PR 元数据抽屉：分页展示，默认按 `updatedAt desc`。
- 新增项目标签动态创建与复用，落入全局标签字典（`bizType=Project`）。
- 新增项目与全局 Rule 的绑定管理（仅绑定/解绑，不允许在项目内编辑 Rule 内容）。
- 新增项目级问题分类与严重程度 prompt 定制（仅 prompt 可编辑，结构字段只读）。
- 新增新建表单初始化接口：读取全局默认 prompt，保存后固化为项目私有快照。
- 在 Service 层落实业务约束：名称/仓库地址唯一性、ID 有效性、请求内去重、prompt 长度校验与冲突处理。
- 前端基于 Vue 3 + TypeScript + Vue Router + alova 实现页面与接口联动，并遵循模块化/组件化复用约束。

## Capabilities

### New Capabilities
- `project-management`: 提供项目元数据管理完整能力，包括 CRUD、筛选分页、Rule/Tag 绑定、prompt 快照与编辑、项目 PR 元数据查看。

### Modified Capabilities
- None.

## Impact

- 后端：新增/完善 `Project`、`Tag`、`ProjectTagRelation`、`ProjectRule`、`ProjectIssueCategory`、`ProjectSeverityLevel`、`ProjectPR` 等 MVC 能力，补充校验与错误映射，必要时增加 Flask-Migrate 迁移。
- API：实现 `/api/projects` 全套接口、`/api/projects/{projectId}/prs`、`/api/projects/meta/new-form-init`。
- 前端：新增项目管理路由模块，覆盖列表/详情/编辑/PR 抽屉与初始化流程。
- 一致性：由于不依赖数据库唯一索引，冲突检测与约束统一下沉到 Service 层。
