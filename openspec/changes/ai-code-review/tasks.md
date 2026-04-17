## 1. 基础准备（Schema 与配置）

- [x] 1.1 为 `cr_pull_requests` 增加并校验字段：`head_branch`、`base_branch`（如缺失可补充 `head_sha`、`base_sha`）
- [x] 1.2 为 `cr_review_tasks` 增加并校验审计字段：`dropped_stats_json`、`dropped_reasons_json`、`summary_markdown`、`error_message`
- [x] 1.3 为 `cr_review_issues` 增加并校验必填字段与索引（`task_id`、`pr_id`、`filename`）
- [x] 1.4 接入并校验运行时配置：`MAX_FILE_ISSUE`、`MAX_PR_ISSUE`、`MAX_FILE_SLICE`、`MODEL_CONTEXT_SAFE_RATIO`、`MAX_CONCURRENT_JOB`、`MAX_CONCURRENT_REVIEW`

## 2. 连接器合同与路由

- [x] 2.1 定义统一连接器接口：`getPullRequestDiff`、`getBranchFiles`、`reportReviewResult`
- [x] 2.2 实现基于 `source_type` 的连接器注册表/工厂，移除调用方手工选择实现
- [x] 2.3 适配现有平台连接器，使 diff/files/report 返回统一结构
- [x] 2.4 增加连接器合同测试，覆盖标准化映射与错误处理

## 3. 调度器与执行池

- [x] 3.1 实现调度循环：原子抢占 `WAITING` 任务并置为 `RUNNING`
- [x] 3.2 实现有界任务执行池，严格遵守 `MAX_CONCURRENT_JOB`
- [x] 3.3 实现状态机约束与终态持久化（`SUCCESS` / `FAILED`）
- [x] 3.4 增加并发场景测试，验证同一任务仅被单消费者抢占

## 4. 评审链核心实现（LangChain）

- [x] 4.1 定义共享上下文结构，承载 files、issues、dropped 统计、summary 与执行元数据
- [x] 4.2 实现 `fetchDiff` 节点：拉取 diff 并初始化上下文
- [x] 4.3 实现上下文预算计算与按行切片工具（5 行重叠 + `MAX_FILE_SLICE`）
- [x] 4.4 实现 `issueReview` 节点：跳过删除/二进制文件，按 `MAX_CONCURRENT_REVIEW` 有界并发执行
- [x] 4.5 实现 issue 阈值治理：`MAX_FILE_ISSUE` 截断、`MAX_PR_ISSUE` 停止探索，并记录 dropped reasons
- [x] 4.6 实现 `summary` 节点：基于 issues 生成 Markdown 汇总

## 5. 终结节点与持久化

- [x] 5.1 实现 `finalize` 节点：落库 issues、dropped 信息与 summary
- [x] 5.2 实现外部回写：调用 `reportReviewResult` 并保存回写元数据
- [x] 5.3 落实失败语义：`fetchDiff` 失败、文件失败比例 > 50%、回写失败等场景
- [x] 5.4 校验部分数据持久化规则（例如 `fetchDiff` 硬失败时不得写入部分 issue）

## 6. 可观测性与日志

- [x] 6.1 定义全链路日志事件：抢占、分发、节点开始/结束、模型调用、切片/丢弃、落库、回写、状态变更
- [x] 6.2 按既有日志方案输出结构化字段：`task_id`、`pr_id`、阶段、计数、耗时、模型元数据
- [x] 6.3 增加日志安全治理：避免敏感信息泄露与超大 payload 打印
- [x] 6.4 为阈值触发的截断/停止场景补齐显式审计日志，并与 dropped 分类一致

## 7. 验证与发布

- [x] 7.1 增加端到端集成测试，覆盖 `fetchDiff -> issueReview -> summary -> finalize`
- [ ] 7.2 增加调度器与执行池并发压力测试
- [x] 7.3 增加失败路径测试：连接器失败、模型失败、回写失败、状态终结正确性
- [ ] 7.4 在预发环境验证迁移与回滚策略，并校准默认并发参数
