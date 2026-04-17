## Why

当前 review 流程虽然已接入 LLM，但 `issueReview` 与 `summary` 的提示词仍为代码内嵌、上下文信息不足，导致输出稳定性与可解释性不够。用户已提供更高质量的 `analyze_slice.md` 与 `summary.md` 模板，并明确要求将分类/严重性名称注入到汇总阶段，因此需要尽快将提示词与数据注入机制升级为可维护、可配置、可追踪的工作流。

## What Changes

- 将 `backend/src/code_review_platform/modules/review_system/prompts/analyze_slice.md` 与 `summary.md` 纳入评审流水线，替代当前硬编码提示词。
- 在 `issueReview` 节点注入“问题分类 + 严重性评级”上下文变量，并按模板约束输出 JSON。
- 在 `summary` 节点注入完整 issue 语义数据（含分类名称、严重性名称、文件行号、描述、建议），按模板生成中文汇总。
- 明确汇总数据落库策略：在保持现有字段兼容的前提下，评估并实现“多段汇总结构化存储”或“单段 Markdown + 结构化明细分离”方案。
- 增加关键日志与容错：记录提示词装载、变量渲染、模型调用、解析失败与降级路径。

## Capabilities

### New Capabilities
- `review-prompt-template-integration`: 将外部 prompt 模板文件集成到 review 工作流，并支持变量渲染与上下文注入。
- `review-summary-context-enrichment`: 在汇总阶段注入分类/严重性名称等语义信息，生成更可读、可复盘的总结内容。

### Modified Capabilities
- 无

## Impact

- 受影响代码：`review_system/pipeline.py`、`review_system` 新增 prompt 渲染/装载组件、可能涉及 `models.py` 与任务结果持久化逻辑。
- 受影响配置与依赖：可能新增 prompt 目录读取约束与模板变量校验；保持现有 OpenAI 兼容模型配置。
- 受影响数据：`cr_review_tasks.summary_markdown` 及潜在新增结构化汇总字段（若确认落库方案需要）。
- 受影响文档：更新工作流说明，补充 prompt 变量来源、汇总策略与排障路径。
