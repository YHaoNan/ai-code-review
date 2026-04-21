# Pipeline节点添加：克隆仓库

## 背景

MVP版本已实现三个简单节点（FetchDiff → IssueReview → Summary），基于单文件diff进行代码评审。现需添加仓库克隆能力，支持AST解析等需要完整代码上下文的功能。

## 目标

实现 `CloneRepositoryStep`，在Pipeline执行时将目标仓库克隆到本地，供后续节点使用。

---

## 功能需求

### 1. 启动时Git环境检查

**要求**：应用启动时检查git命令是否可用，不可用则启动失败。

**检查项**：
- git命令是否存在于PATH中
- git --version 是否正常执行

**实现要点**：
- 在应用初始化阶段执行检查
- 检查失败时输出明确错误信息并退出
- 不限制git版本（浅克隆功能在git 1.7.0+已支持）

### 2. 克隆存储策略：PR独立目录

**策略说明**：
- 每个PR评审任务独立克隆到一个单独目录
- 任务完成后立即清理目录

**目录结构**：
```
${REPO_STORAGE_PATH}/
├── pr_123_task_456/     # PR 123 任务 456 的克隆目录
├── pr_124_task_457/     # PR 124 任务 457 的克隆目录
└── ...
```

**命名规则**：`pr_{pr_id}_task_{task_id}`

**优势**：
- 实现简单，无并发竞争问题
- 各任务独立，互不影响
- 清理逻辑简单直接

### 3. 克隆参数：浅克隆

**命令参数**：
```bash
git clone \
  --depth 1 \           # 只克隆最近一次提交
  --single-branch \     # 单分支
  --no-tags \           # 不克隆标签
  --no-hardlinks \      # 不使用硬链接
  --progress \          # 显示进度
  <clone_url> \
  <target_path>
```

**参数说明**：
- `--depth 1`：显著减少克隆时间和磁盘占用
- `--single-branch`：只克隆目标分支，减少数据量
- `--no-tags`：标签对代码评审无意义
- `--no-hardlinks`：跨文件系统时更可靠
- `--progress`：便于日志追踪

### 4. 克隆认证：HTTPS + Token

**认证方式**：使用HTTPS协议克隆，通过各仓库源提供的认证信息注入。

**SourceConnector接口扩展**：
```python
class SourceConnector(Protocol):
    # ... 现有方法 ...
    
    def build_clone_url(self, pr_id: int) -> str:
        """构建带认证信息的克隆URL"""
        ...
```

**GitLab实现**：
- 使用 `oauth2:{access_token}@` 格式注入认证
- 示例：`https://oauth2:glpat-xxx@gitlab.com/group/project.git`

**优势**：
- 复用现有access_token配置，无需额外SSH Key配置
- 认证信息由各仓库源自行管理
- 支持不同仓库源的不同认证方式

### 5. 克隆流程

**Pipeline步骤执行流程**：

```
CloneRepositoryStep.run():
  1. 从context获取pr_id和task_id
  2. 查询PullRequest获取基本信息
  3. 构建克隆路径: {REPO_STORAGE_PATH}/pr_{pr_id}_task_{task_id}
  4. 调用connector.build_clone_url(pr_id)获取带认证的URL
  5. 执行git clone（浅克隆参数）
  6. 将克隆路径写入context["repo_path"]
  7. 任务完成后（无论成功失败）清理目录
```

### 6. 清理策略

**触发时机**：Pipeline执行完成后（无论成功或失败）

**清理方式**：
- 直接删除整个克隆目录
- 使用 `shutil.rmtree` 递归删除

**异常处理**：
- 清理失败时记录日志，不阻塞任务结果

### 7. 错误处理

**失败场景及处理**：

| 场景 | 处理方式 |
|------|----------|
| git命令不存在 | 启动时检查失败，应用无法启动 |
| 仓库不存在/已删除 | 任务失败，记录错误信息 |
| 认证失败（token无效/无权限） | 任务失败，记录错误信息 |
| 网络超时 | 任务失败，记录错误信息 |
| 磁盘空间不足 | 任务失败，记录错误信息 |

**错误记录**：
- 抛出 `CloneError` 异常
- 在ReviewTask的 `error_message` 字段记录详细错误
- 日志中记录完整堆栈信息

### 8. 配置项

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| REPO_STORAGE_PATH | /tmp/code-review-repos | 仓库存储根目录 |
| REPO_CLONE_TIMEOUT_SECONDS | 300 | 克隆超时时间 |

---

## 潜在风险与注意事项

### 1. 磁盘空间

**问题**：多个任务并发克隆可能占用较多磁盘。

**缓解措施**：
- 任务完成后立即清理
- 监控磁盘使用率
- 设置合理的REPO_STORAGE_PATH清理策略

### 2. 克隆耗时

**问题**：大型仓库即使浅克隆也可能耗时。

**缓解措施**：
- 浅克隆（--depth 1）已大幅减少时间
- 合理设置超时时间
- 日志记录克隆耗时便于监控

### 3. 认证安全

**问题**：Token出现在URL中。

**缓解措施**：
- URL仅用于git命令，不在日志中输出完整URL
- 使用现有access_token，无需额外凭证管理

---

## 实现文件

```
backend/src/code_review_platform/
├── modules/review_system/
│   ├── contracts.py           # SourceConnector添加build_clone_url方法
│   ├── errors.py              # CloneError异常类
│   ├── git_utils.py           # git操作工具函数
│   └── pipeline_steps/
│       └── clone_repository_step.py  # CloneRepositoryStep实现
│
└── modules/gitlab_connector/
    └── service.py             # GitLabConnector.build_clone_url实现
```

---

## 后续扩展点

1. **克隆缓存**：对相同仓库的重复任务可考虑缓存
2. **并发限制**：限制同时克隆的任务数
3. **克隆预热**：项目创建时预先克隆
4. **监控告警**：克隆耗时、失败率监控
