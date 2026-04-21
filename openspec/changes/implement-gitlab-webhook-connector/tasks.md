## 1. 数据模型与迁移

- [x] 1.1 在 SQLAlchemy 模型中新增/调整 `pull_request` 与 `review_task` 字段（含 JSON 扩展字段、状态字段、幂等字段与索引）。
- [x] 1.2 使用 Flask-Migrate 生成并验证迁移脚本（upgrade/downgrade）。
- [x] 1.3 实现幂等建单与原子抢占任务的 Model/Repository 方法。

## 2. GitLab Webhook 接入

- [x] 2.1 实现 `POST /api/connectors/gitlab/webhook`，完成 Header 校验、动作过滤与错误返回。
- [x] 2.2 实现 GitLab Webhook 标准化逻辑，输出公共字段与 `connector_payload_json`。
- [x] 2.3 实现下游事务落库：创建 PR 与初始 `WAITING` 任务，并保证重放幂等。

## 3. 纯数据库轮询执行与回写

- [x] 3.1 实现定时轮询执行器（按间隔扫描 `WAITING` 任务并原子转 `RUNNING`）。
- [x] 3.2 实现 Mock 评审执行逻辑，生成固定 Markdown 结果并更新任务状态。
- [x] 3.3 实现 GitLab 回写适配器 `reportReviewResult`，写入 MR 评论并带任务标识。
- [x] 3.4 实现回写失败重试与终态失败处理（最多 3 次，失败写入错误详情）。

## 4. 测试与可观测性

- [x] 4.1 增加 Webhook 路径测试（合法事件、非法 token、无效 payload、忽略动作）。
- [x] 4.2 增加幂等与去重测试（重复 webhook 不重复建任务、原子抢占防重复执行）。
- [x] 4.3 增加回写测试（成功回写、重试路径、可见评论去重）。
- [x] 4.4 增加日志/指标校验，验证正常负载下 `webhook -> WAITING` 落库在 5 秒内完成。
