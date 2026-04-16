## ADDED Requirements

### Requirement: Validate and filter GitLab MR webhook events
系统 MUST 提供 GitLab Webhook 接口，并且仅接受具备合法共享密钥的 Merge Request Hook 事件。

#### Scenario: Accept supported MR event with valid token
- **WHEN** 请求发送到 `POST /api/connectors/gitlab/webhook`，且包含 `X-Gitlab-Event=Merge Request Hook`、合法 `X-Gitlab-Token`，并且 `object_kind=merge_request` 且 action 属于 `open|reopen|update`
- **THEN** 系统 SHALL 继续处理并持久化标准化 PR 事件用于下游建单

#### Scenario: Reject invalid token
- **WHEN** webhook 请求缺失或携带非法 `X-Gitlab-Token`
- **THEN** 系统 MUST 返回 `401`，并且 MUST NOT 创建 PR 或任务记录

### Requirement: Normalize MR webhook payload into connector contract
系统 MUST 将通过校验的 GitLab 负载转换为标准事件合同，包含公共字段与 connector 扩展 JSON。

#### Scenario: Build normalized event with common and extension fields
- **WHEN** 收到合法且受支持的 MR webhook
- **THEN** 标准事件 SHALL 包含 `event_id`、`event_time`、`source_type`、仓库字段、PR 字段、`idempotency_key` 及 `connector_payload_json`

#### Scenario: Ignore unsupported MR actions without side effects
- **WHEN** 合法 Merge Request webhook 的 action 不在支持列表（如 `merge` 或 `close`）
- **THEN** 系统 MUST 返回 `200` 的忽略语义，且 MUST NOT 创建新的评审任务