# 003 GitLab 连接实现（Webhook）

## 0. 术语与目标
- 本文档中的 `PR` 统一指 GitLab 的 `Merge Request（MR）`。
- 本次目标是实现 `GitLab Connector` 的最小可用闭环：接收 MR Webhook -> 标准化事件 -> 下游创建 PR/任务 -> Mock 执行器产出假结果 -> 回写 MR 评论。
- 本次 **MUST NOT** 实现任何 AI 评审逻辑。

## 1. 范围边界（Scope / Out of Scope）

### 1.1 In Scope（必须实现）
1. 实现 GitLab Webhook 接入与验签（共享密钥）。
2. 实现仓库源抽象的两个能力：
   - `onPREvent`：接收并标准化 PR 事件。
   - `reportReviewResult`：将 Markdown 评审结果回写到 MR 评论。
3. 将标准化事件交给下游，下游 **MUST**：
   - 创建 PR 记录。
   - 创建评审任务记录。
   - 将任务状态初始化为 `WAITING`。
4. 实现一个 Mock 任务执行器，按顺序拉取 `WAITING` 任务，写入假评审结果，并调用 `reportReviewResult`。

### 1.2 Out of Scope（本次禁止）
1. AI 模型调用、Prompt 组装、代码分析算法。
2. 多仓库源（GitHub、Gitee 等）适配。
3. 复杂重试编排系统（仅保留最小重试策略，见异常策略）。
4. 前端页面或运营后台。

## 2. 架构抽象与职责归属

### 2.1 仓库源抽象（模块层规则）
每一个仓库源实现必须暴露以下接口：

1. `onPREvent(rawWebhook) -> StandardPREvent`
   - **MUST** 只做接入校验与事件标准化，不负责落库。
2. `reportReviewResult(input) -> ReportResult`
   - **MUST** 只负责将结果回写到源平台（GitLab MR 评论），不负责业务状态机推进。

### 2.2 下游处理（全局层规则）
1. 下游消费 `StandardPREvent` 后 **MUST** 以事务方式创建：
   - `pull_request` 记录
   - `review_task` 记录
2. 下游 **MUST** 保障幂等（同一外部事件不会重复创建任务）。
3. 当多仓库源无法保证统一字段语义时，全局数据模型 **MUST** 采用“基础字段 + JSON 扩展字段”策略：
   - 全局层仅维护跨源稳定的最小公共字段。
   - connector 差异化字段 **MUST** 存入 JSON 扩展列。
   - 各 connector **MUST** 自行负责其 JSON 字段的写入、解析与版本兼容。

## 3. 合同定义（Contract Details）

### 3.1 入站 Webhook 合同（GitLab -> Connector）
1. 接口：`POST /api/connectors/gitlab/webhook`
2. Header 要求：
   - `X-Gitlab-Event`：必须存在，且仅接受 `Merge Request Hook`
   - `X-Gitlab-Token`：必须存在，且与配置值完全一致
3. Body 要求：
   - 使用 GitLab MR Hook JSON
   - 仅处理 `object_kind=merge_request`
4. 动作白名单（`object_attributes.action`）：
   - `open` / `reopen` / `update`
   - 其他动作本次 **MUST** 忽略并返回 200（避免平台重复推送）

### 3.2 标准事件合同（Connector -> 下游）
`StandardPREvent` 字段分为“基础字段 + connector_payload_json”两层：

1. 事件元信息
   - `event_id`：字符串，来源于 webhook 唯一键或哈希
   - `event_time`：ISO8601
   - `source_type`：固定为 `gitlab`
2. 仓库信息
   - `repo_external_id`：GitLab project id
   - `repo_path`：如 `group/project`
   - `repo_http_url`
3. PR（MR）信息
   - `pr_external_id`：MR id（全局）
   - `pr_iid`：MR iid（项目内）
   - `title`
   - `web_url`
   - `author_username`
4. 幂等信息
   - `idempotency_key`：建议 `source_type + repo_external_id + pr_external_id + action + last_commit_sha`
5. connector 扩展信息
   - `connector_payload_json`：JSON 对象，保存非公共字段。
   - GitLab 推荐写入（本次）：
     - `description`
     - `source_branch`
     - `target_branch`
     - `commits[]`（默认最多 100 条，超出时截断并标记）
     - `changed_files[]`（默认最多 500 条，超出时截断并标记）
     - `diff_refs`（base/start/head sha）
   - 解析责任：仅 `gitlab connector` 解析以上字段；其他 connector **MUST NOT** 依赖该内部结构。

### 3.3 结果回写合同（执行器/下游 -> Connector -> GitLab）
`reportReviewResult(input)` 入参：
1. `repo_external_id`（必填）
2. `pr_iid`（必填）
3. `task_id`（必填）
4. `summary_markdown`（必填，Markdown 格式）
5. `issues[]`（可选）

回写行为：
1. **MUST** 调用 GitLab Notes API 在 MR 下创建评论。
2. 评论内容 **MUST** 包含：
   - 任务标识（`task_id`）
   - 评审摘要（`summary_markdown`）
3. 同一 `task_id` 重试时 **MUST** 保证“至多一次可见评论”（通过幂等键或去重策略实现）。

## 4. 数据模型字段（Data Model Fields）

### 4.0 建模策略（全局约束）
1. 全局表结构 **MUST** 仅保留公共最小字段，避免跨源字段强行对齐。
2. 差异化字段 **MUST** 统一进入 JSON 列（推荐命名 `connector_payload_json`）。
3. JSON 内部结构版本由 connector 自治管理，推荐包含 `schema_version`。
4. 全局服务层 **MUST NOT** 直接解析非本 connector 的 JSON 结构。

### 4.1 `pull_request`（下游持久化）
必填字段：
1. `id`（内部主键）
2. `source_type`（`gitlab`）
3. `repo_external_id`
4. `pr_external_id`
5. `pr_iid`
6. `title`
7. `web_url`
8. `author_username`
9. `status`（默认 `OPEN`）
10. `connector_payload_json`（JSON，非公共字段扩展）
11. `created_at` / `updated_at`

唯一约束：
1. `uniq(source_type, repo_external_id, pr_external_id)`

### 4.2 `review_task`
必填字段：
1. `id`
2. `pr_id`（关联 `pull_request.id`）
3. `status`（`WAITING | RUNNING | SUCCESS | FAILED`）
4. `payload_json`（标准化事件快照，允许包含 `connector_payload_json`）
5. `result_markdown`（可空）
6. `error_message`（可空）
7. `created_at` / `updated_at`

默认值：
1. 新任务状态 **MUST** 为 `WAITING`

## 5. 交互与行为约束（UI/Interaction Constraints）
1. 本次无前端 UI，交互面仅为 GitLab MR 评论。
2. 评论格式 **MUST** 为 Markdown。
3. 评论模板 **MUST** 包含固定标题：`Code Review (Mock)`，便于后续过滤与替换。

## 6. 异步模型与技术选型（Async Strategy）
1. 本次异步实现 **ONLY** 使用“纯数据库轮询”，**MUST NOT** 引入内存队列作为业务依赖。
2. `review_task` 表是唯一任务真相源，任务投递语义等价于“创建 `WAITING` 任务记录”。
3. 执行器 **MUST** 通过定时轮询拉取 `WAITING` 任务（建议 1 秒一次）。
4. 处理时效目标：
   - `Webhook -> PR/Task 落库完成`：**MUST** 在 5 秒内完成（正常负载下）。
   - `评论回写完成`：无硬性时限，允许异步延后。
5. 去重优先策略（尽量不重复执行）：
   - 任务由 `WAITING -> RUNNING` 的状态切换 **MUST** 使用原子更新条件，避免并发重复执行。
   - 同一 `task_id` 回写评论时 **MUST** 保证可见结果不重复。
6. 重启与恢复：
   - 允许无内存态保留。
   - 系统重启后 **MUST** 通过数据库轮询继续消费 `WAITING` 任务。

## 7. 异常与容错策略（Error / Exception Strategy）

### 7.1 Webhook 接收阶段
1. 验签失败：返回 `401`，不落库。
2. 非白名单事件：返回 `200`，记录 `ignored` 日志。
3. Payload 缺关键字段：返回 `400`，记录错误详情。

### 7.2 下游落库阶段
1. 幂等冲突（重复事件）：返回成功语义，**MUST NOT** 重复创建任务。
2. 数据库异常：任务创建失败时整体回滚，并记录错误日志。

### 7.3 回写阶段
1. GitLab API 失败：任务置为 `FAILED`，记录 `error_message`。
2. 重试策略：最多 3 次，固定间隔（例如 10 秒）；超过后停止自动重试。

## 8. 验收标准（Acceptance Criteria）

1. 发送合法 MR Webhook 后，系统能成功创建一条 `pull_request` 和一条 `review_task(WAITING)`。
2. Mock 执行器运行后，任务状态变为 `SUCCESS`，并在对应 MR 下产生一条 Markdown 评论。
3. 同一 webhook 重放不会重复创建 `review_task`。
4. 非法 token 请求返回 `401` 且无业务副作用。
5. 非支持动作（如 `merge`）被忽略，系统返回 `200`。
6. 任一失败路径均可在日志和任务记录中定位原因。
7. 差异化字段（如 `description`、`source_branch`、`changed_files`）落在 `connector_payload_json`，且基础字段表结构不新增源专属列。
8. 正常负载下，`Webhook -> review_task(WAITING) 持久化` 全流程在 5 秒内完成。
9. 不依赖内存队列，服务重启后仍可通过数据库轮询继续执行积压任务。

## 9. 风险与待确认项（Risks / Open Items）
1. 待确认：`event_id` 的最终来源（使用 GitLab Header 还是本地哈希）。
2. 待确认：评论去重策略采用“更新已有评论”还是“检测后跳过新增”。
3. 风险：超大 MR 的 `changed_files` 拉取可能触发性能问题，本次通过“上限+截断标记”控制。
4. 风险：纯数据库轮询在高并发下可能增加 DB 压力，后续可评估分片拉取或外部队列升级。

## 10. 实施说明（本次版本约束）
1. 若当前系统已有不同“仓库源抽象”，本次实现 **ONLY** 以本文定义为准。
2. 本次只交付 GitLab Connector + 下游建单链路 + Mock 执行器验证闭环。
