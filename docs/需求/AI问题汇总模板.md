## 🤖 AI Code Review

${badge_list}

> ${total_summary}

本次提交发现问题：xx个

其中：

Bug类问题: xx个，规范类问题：xx个，...

致命问题：xx个，严重问题：xx个，...

## ${similary_issues[0].title}

> ${similary_issue[0].description}

典型代码：
```diff
unified diff
```

同类问题列表：

- ${问题严重性等级} ${问题分类} ${getFileNameAndLineNumber(similary_issues[0].matched_issues[0])}
- ${问题严重性等级} ${问题分类} ${getFileNameAndLineNumber(similary_issues[0].matched_issues[1])}
- ${问题严重性等级} ${问题分类} ${getFileNameAndLineNumber(similary_issues[0].matched_issues[2])}

## ${similary_issues[1].title}

> 省略