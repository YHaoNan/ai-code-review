## 1. 后端数据模型与迁移准备

- [x] 1.1 对齐 `Project`、`ProjectTagRelation`、`ProjectRule`、`ProjectIssueCategory`、`ProjectSeverityLevel`、`ProjectPR` 模型字段与软删除语义。
- [x] 1.2 若当前库结构未对齐，补充或更新 Flask-Migrate 迁移脚本。
- [x] 1.3 确保本模块相关查询默认排除软删除项目。

## 2. 后端 Service 业务实现

- [x] 2.1 实现项目创建服务：请求内去重、关联 ID 合法性校验、标签动态创建/复用（`bizType=Project`）与关系事务写入。
- [x] 2.2 实现项目更新服务：在单事务内执行标签/规则/prompt 关系全量替换。
- [x] 2.3 实现项目详情服务：返回基础信息、标签、规则绑定与项目私有 prompt 配置。
- [x] 2.4 实现项目软删除服务：仅设置 `deletedAt`，保留全部关联历史数据。
- [x] 2.5 实现项目列表服务：名称模糊筛选、标签 AND 筛选、分页（`page/pageSize/total`）与 `updatedAt desc` 排序。
- [x] 2.6 实现 `/api/projects/{projectId}/prs` PR 元数据分页查询服务。
- [x] 2.7 实现新建初始化服务：返回全局问题分类与严重程度默认 prompt。

## 3. 后端校验、冲突与错误映射

- [x] 3.1 在活跃项目范围内校验 `name` 唯一性，冲突返回 `409`（`PROJECT_NAME_CONFLICT`）。
- [x] 3.2 在活跃项目范围内校验 `repoUrl` 唯一性，冲突返回 `409`（仓库地址冲突码）。
- [x] 3.3 校验 prompt 长度（`<= 2000`），并对重复 ID、无效 ID 等非法请求返回 `422`。
- [x] 3.4 对接全局统一错误响应（`code/message/details`），不引入模块私有异常体系。

## 4. 后端 Controller 与 API 契约接入

- [x] 4.1 实现 `GET/POST /api/projects`、`GET/PUT/DELETE /api/projects/{projectId}`、`GET /api/projects/{projectId}/prs`、`GET /api/projects/meta/new-form-init`。
- [x] 4.2 按约定校验并返回请求/响应字段，保持统一分页结构。
- [x] 4.3 保持 MVC 调用方向（Controller -> Service -> Model），避免业务逻辑泄漏到 Controller。

## 5. 前端项目管理模块（Vue 3 + TS）

- [x] 5.1 创建项目管理路由模块，使用 Vue 3 Composition API 与 `<script setup lang="ts">`，并保持类型化 props/emits。
- [x] 5.2 使用 alova 在单一接口文件中集中封装项目管理相关 API。
- [x] 5.3 构建可复用查询/列表组件：名称筛选、标签多选 AND、分页与操作列。
- [x] 5.4 构建项目详情页：默认只读，并通过独立入口切换到编辑态。
- [x] 5.5 构建新建/编辑表单：名称、标签、描述、repoUrl、规则绑定、分类与严重程度 prompt 编辑（仅 prompt 可编辑）。
- [x] 5.6 接入新建初始化流程：加载全局默认 prompt，提交后保存为项目私有快照。
- [x] 5.7 实现 PR 右侧抽屉：分页列表、状态与描述展示、外链跳转。
- [x] 5.8 落实前端布局约束：左侧菜单抽屉上下文、卡片最大宽高与溢出处理。

## 6. 验证与验收

- [x] 6.1 为后端核心接口补充测试：创建/更新/删除/列表/详情/初始化/PR 查询及冲突与校验分支。
- [x] 6.2 为前端关键交互补充验证：详情默认只读、编辑切换、筛选跨页保持、PR 抽屉分页。
- [ ] 6.3 按 `docs/需求/002_项目管理.md` 的 10 条 DoD 执行端到端验收。
- [x] 6.4 执行项目 lint/type/test 并修复回归问题后再进入实现完成态。

