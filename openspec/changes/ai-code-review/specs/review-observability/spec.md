## ADDED Requirements

### Requirement: 流水线 MUST 输出结构化生命周期日志
系统 MUST 在调度抢占、任务分发、链路节点开始/结束、持久化、外部回写和终态流转阶段输出友好的结构化日志。

#### Scenario: 任务生命周期可追踪
- **WHEN** 一个评审任务从抢占执行到终态结束
- **THEN** 日志 SHALL 提供按 `task_id` 与 `pr_id` 关联的完整有序追踪链路

### Requirement: 模型交互 MUST 记录安全元数据
系统 MUST 记录模型调用元数据（模型名、上下文预算决策、切片数量、耗时、成功/失败），并 MUST 避免泄露密钥等敏感信息。

#### Scenario: 超大文件切片日志
- **WHEN** 文件因上下文预算限制被切片
- **THEN** 日志 SHALL 记录预算计算摘要、切片数量与丢弃切片标识

### Requirement: 阈值触发的丢弃 MUST 产出明确审计日志
当 issue/文件阈值触发截断或停止时，系统 MUST 输出与持久化 dropped 原因类别一致的明确日志。

#### Scenario: 单文件 issue 溢出日志
- **WHEN** 文件达到 `MAX_FILE_ISSUE` 后继续产生新 issue
- **THEN** 系统 SHALL 记录溢出事件详情，并递增对应 dropped 统计

### Requirement: 失败路径 MUST 记录可行动诊断信息
终态失败与文件级失败 MUST 记录阶段、连接器/模型上下文与修复提示，并遵守部分数据持久化规则。

#### Scenario: 获取 diff 失败
- **WHEN** `fetchDiff` 节点执行失败
- **THEN** 日志 SHALL 记录失败阶段与连接器上下文，且任务 SHALL 被标记为 `FAILED`
