## Why

当前仓库缺少统一的项目初始化规范与可验证的联通基线，团队无法稳定推进后续代码评审业务开发。需要先完成前后端与数据库的最小可运行环境，确保后续功能建设基于一致、可复现的工程基础。

## What Changes

- 建立后端（Python3 + Flask + LangChain + uv）基础工程结构与配置约定。
- 建立前端（Vue3 + Vite）基础工程结构与开发配置。
- 提供前端到后端、后端到数据库的联通验证路径与最小健康检查接口。
- 补充本地启动与初始化文档，明确 0.1 MVP 阶段不包含任何业务评审逻辑实现。

## Capabilities

### New Capabilities
- `project-bootstrap`: 定义项目初始化、依赖安装、基础目录结构与跨组件联通验证的要求。

### Modified Capabilities
无

## Impact

- 代码范围：`backend/`、`frontend/`、`docs/` 的初始化与说明文件。
- 接口范围：新增基础健康检查与联通验证相关最小接口。
- 依赖范围：`uv`、Flask、LangChain、Vue3、Vite 及数据库驱动。
- 系统范围：本地开发环境、数据库连接配置与启动流程。
