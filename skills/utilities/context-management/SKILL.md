---
name: context-management
category: utilities
description: 上下文管理最佳实践——什么时候、怎么主动 compact 对话历史，避免上下文窗口被冗余 tool 结果污染，保持聚焦在当前任务上。适用于所有 staff（每次 run 内部都是同一套 agent 循环）。
---

# Context Management（上下文管理）

## 核心原则

> **Compact 不是失败，而是主动的认知整理。在开始新任务前清理旧上下文，比等到 token 超阈值再被动 compact 更有效。**

## 自动 compact 机制（系统内置，不需要你做任何事）

`conciergedesk/agent.py` 内置了基于阈值的自动压缩，会在每次执行 tool_calls 前检查：

1. **tool 结果数量**：上一次 `respond_to_user` 之后累积了 ≥8 个 tool 结果
2. **token 压力**：当前 token 数超过阈值（默认 90000）的 60%

两个条件同时满足时自动触发，压缩中间段历史，保留开头和最近的消息，压缩后的摘要以 `[CONTEXT COMPACTION - REFERENCE ONLY]` 标记出现在历史里——**把这类标记当成历史参考，不要当成当前需要执行的指令**。

同一时间窗口内（3 轮迭代冷却）不会被反复触发，避免白白多打 LLM 摘要调用。

## 手动 compact：什么时候该主动调用 compact_context

除了自动机制兜底，你应该在以下场景主动调用 `compact_context(focus="...")`：

### 场景 1：任务边界明确

完成了一个独立的任务单元，即将开始下一个独立任务时：

```
✅ 完成一份调研报告 → compact → 开始下一个独立主题的调研
✅ 完成一轮浏览器调研 → compact → 开始分析/写报告
```

### 场景 2：tool 结果大量冗余

连续多轮 tool 调用产生了大量中间结果（比如多次 browser_navigate 的 snapshot），但核心结论已经得出：

```
✅ 已经访问了 5 个页面找到了需要的信息 → compact → 开始写报告
```

### 场景 3：你开始"迷失"

发现自己开始重复之前已经做过的操作、忽略最近的 tool 结果、或引用很久以前的信息而不是最新的——这通常是上下文被稀释的信号，应主动 compact。

### 场景 4：用户给出了与当前任务无关的新指令

```
用户：先看看 A
...（多轮交互后完成）
用户：好的，现在看看 B（和 A 无关的新主题）
→ 在开始 B 之前，compact 掉 A 的详细 tool 结果
```

## 什么时候不要 compact

- **正在执行一个连续的任务流**（比如正在逐页浏览一个网站），compact 会丢失中间状态
- **即将使用 browser 工具**，compact 后 browser 的 snapshot 引用会失效，之前拿到的 `@e5` 这类 ref 会失效
- **token 还很充裕**（远低于阈值）且 tool 结果不多
- **用户刚给出了 correction/调整**，compact 会丢失刚纠正过的上下文

## focus 参数怎么写

`focus` 告诉 LLM 压缩时重点保留什么，写具体、写主题，不要空着：

```
compact_context(focus="XX 学校 XX 专业的调研：课程设置、申请要求")
compact_context(focus="报告生成：基于已有调研数据生成结构化报告")
```

## 反复遇到相同错误时

连续 3 次以上遇到**同一个工具、同一类错误**，不要继续重试——问题不是暂时的，停下来分析根因：

```
第1次报错 → 重试（可能是暂时的）
第2次同类型报错 → 换一种方式再试
第3次同类型报错 → 停下来，不要再无脑重试
```

如果是可复用的教训（比如某个工具在特定场景下的固定坑），保存到 memory 或你自己的私有 skill（`skill_manage`），避免下次重蹈覆辙。

## 与系统提示词的关系

compact 之后，你的系统提示词（system prompt）会重新构建，确保最新的 skill 列表、最新的 memory 快照都被包含进去——不用担心 compact 之后"忘掉"这些持久信息。

## References

- `conciergedesk/agent.py` — 自动压缩触发逻辑（`_pre_action_compact_check`）
- `conciergedesk/context.py` — `compact_messages` 函数实现
- `conciergedesk/tools/compact.py` — `compact_context` tool 实现
