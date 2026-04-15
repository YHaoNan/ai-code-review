## Why

当前平台缺少可视化的全局配置管理能力，问题分类、严重程度与 Rules 无法被统一维护，导致评审策略难以标准化和复用。需要尽快提供配置管理模块，为后续代码评审能力稳定迭代提供统一配置入口。

## What Changes

- 在前端全局配置模块下新增“配置管理”页面，采用 Tab 区分问题分类、严重程度、Rules 管理与其它配置。
- 提供问题分类的卡片化增删改查，支持分类名、颜色与 prompts（最多 2000 字）维护。
- 提供严重程度的卡片化增删改查，支持分类名、颜色与 prompts（最多 2000 字）维护。
- 提供 Rules 的卡片化增删改查，支持名称、简介、标签、文件排除规则列表、内容（最多 2000 字），并支持按名称/简介/标签检索与引用次数展示。
- 提供其它配置管理能力，至少覆盖 `ignorefiles` 配置项。
- 后端按 MVC 分层提供对应 REST API，使用 Flask-SQLAlchemy 持久化配置数据并约束已被引用的 Rules 不可删除。

## Capabilities

### New Capabilities
- `configuration-management`: 提供问题分类、严重程度、Rules 与其它配置的统一配置管理能力及对应后端接口。

### Modified Capabilities
无

## Impact

- 前端：新增配置管理模块页面、路由、卡片组件与检索交互（Vue3 + Vite + Ant Design）。
- 后端：新增配置管理相关 Model/Service/Controller 与校验逻辑（Flask + Flask-SQLAlchemy）。
- 数据库：新增问题分类、严重程度、Rules、Rules 标签与引用关系等数据结构。
- API：新增配置管理 CRUD、检索与引用约束相关接口。
