# 管理视图（平台总览）设计稿

## 1. 背景与目标

本设计面向管理层视角，提供平台级问题态势总览。

本期范围聚焦 MVP：
- 仅做平台总览，不做项目下钻
- 实时统计与 AI 总结分离
- 实时统计看最新数据
- AI 仅做日总结，按小时批处理物化

目标是以最小成本提供稳定可用的管理看板，并为后续扩展项目级视图预留空间。

## 2. 范围定义

### 2.1 In Scope

- 管理视图页面（平台级）
- 卡片化信息架构
- 实时统计卡片（直接查询 issue 数据）
- AI 日总结卡片（读取物化结果）
- 日总结调度任务（单线程）

### 2.2 Out of Scope

- 项目维度下钻
- 周/月总结
- 实时 AI 总结
- 多实例并发控制、分布式锁、复杂重试编排

## 3. 关键约束

- 时区：Asia/Shanghai
- 日总结时间口径：自然日（00:00-23:59）
- 调度时间窗：工作日（周一到周五）10:00-18:00
- 调度频率：每小时一次
- 增量策略：无新增 issue 不触发 LLM
- 写入策略：同一自然日仅保留一条总结记录，覆盖更新

## 4. 总体架构

管理视图由两条数据链路组成：

1. 实时统计链路
- 前端请求实时统计 API
- 后端直接基于 issues 做聚合查询
- 返回最新统计结果

2. AI 日总结链路
- 定时任务 `DailySummaryJob` 在时间窗内每小时触发
- 读取当天上一版总结和增量 issues
- 调用 LLM 生成新总结
- 覆盖更新当天物化记录
- 前端通过日总结 API 读取

这两条链路相互独立：即使 AI 总结无数据或失败，实时统计也不受影响。

## 5. 页面信息架构与交互

页面采用卡片网格布局，每个统计板块一个卡片。

### 5.1 首屏布局

- 顶部左侧：今日问题总数卡片
- 顶部中间：按严重性分布卡片
- 顶部右侧：AI 日总结卡片（固定在顶部右侧）

### 5.2 后续卡片

- 按类型分布卡片
- 其他扩展卡位（预留）

### 5.3 AI 日总结卡片展示规则

- 显示总结正文（默认摘要，可展开）
- 显示最近生成时间
- 当天无数据时显示“今日暂无总结”

## 6. 数据模型设计

新增物化表：`management_daily_summary`

建议字段：
- `id`
- `summary_date`（date）
- `scope_type`（varchar，当前固定为 `platform`）
- `summary_markdown`（text）
- `source_issue_count`（int，累计覆盖问题数）
- `last_issue_cursor_created_at`（datetime）
- `last_issue_cursor_id`（bigint）
- `last_generated_at`（datetime）
- `status`（varchar：`ready` / `skipped` / `failed`）
- `error_message`（text，可空）
- `created_at`
- `updated_at`

约束建议：
- 唯一键：`(summary_date, scope_type)`

说明：虽然本期仅平台级，`scope_type` 保留用于后续项目级扩展。

## 7. API 设计

### 7.1 实时统计 API

`GET /api/admin/overview/metrics?date=YYYY-MM-DD`

返回示例字段：
- `date`
- `totalIssuesToday`
- `bySeverity`（数组）
- `byCategory`（数组）
- `lastEventAt`

说明：该接口实时聚合，不依赖 AI 任务状态。

### 7.2 日总结 API

`GET /api/admin/overview/daily-summary?date=YYYY-MM-DD`

返回示例字段：
- `date`
- `summaryMarkdown`
- `sourceIssueCount`
- `lastGeneratedAt`
- `status`

状态展示建议：
- `ready`：正常展示总结
- 无记录或空内容：前端显示“今日暂无总结”

## 8. DailySummaryJob 处理流程（简化版）

输入：当前时间 `now`

流程：
1. 判断是否为周一到周五，且 `10:00 <= now < 18:00`
2. 读取 `summary_date=today` 且 `scope_type=platform` 的记录（不存在则初始化）
3. 根据记录中的 cursor 拉取增量 issues
4. 若增量为空：结束（不调用 LLM）
5. 若增量非空：
   - 以上一次 `summary_markdown` + 本批增量 issues 作为输入调用 LLM
   - 将返回结果覆盖写入 `summary_markdown`
   - 更新 `source_issue_count`、`last_generated_at`
   - 推进 cursor 到本批最大 `(created_at, id)`
   - 更新 `status=ready`
6. 若调用失败：记录日志，`status=failed`，不推进 cursor

## 9. 错误处理与降级

- AI 总结失败不影响管理视图其它卡片
- 前端对 AI 卡片做空态兜底
- 失败时可显示“今日暂无总结”或“总结暂不可用”

## 10. 验收标准

1. 管理视图以卡片方式展示，并满足“AI 日总结卡片在顶部右侧”
2. 实时统计卡片能反映最新 issue 数据
3. 工作日 10:00-18:00 每小时触发日总结任务
4. 无增量 issue 时不调用 LLM
5. 同一自然日只保留一条总结记录，后续触发覆盖更新
6. AI 无数据时页面可正常展示且有明确空态

## 11. 里程碑建议

- M1：落表 + Job 骨架 + 手动触发验证
- M2：实时统计 API + 日总结 API
- M3：管理视图卡片化页面接入
- M4：联调与验收

---

设计结论：
本期采用“实时统计 + AI 物化日总结”的混合架构，以最小复杂度满足管理视图核心诉求，并为后续项目级视图和周期扩展保留演进空间。
