# research-scout 工作空间总览

## 运行机制

### 每日科研动态调研

每天自动扫描以下来源，产出 `daily/YYYY-MM-DD.md` 简报：

| 来源 | 范围 | 用途 |
|---|---|---|
| **Arxiv 热榜** | cs.AI / cs.LG / cs.MA 分类下与 Agent 相关的新论文 | 追踪最新学术工作 |
| **Twitter/X** | Agent 领域大牛（如 @ylaboratory @kratzert @dennybritz 等） | 了解社区讨论和未公开工作 |
| **GitHub Trending** | Agent 框架相关热门项目（LangChain, AutoGPT, CrewAI 等） | 追踪工程趋势 |
| **顶会动态** | NeurIPS 2025/2026, ICML 2025/2026, ICLR 2026, ACL 2025/2026 的投稿/录用/workshop | 把握学术会议节奏 |

### 触发时间
- **每日 20:00 (UTC+8)** 执行调研
- 如果当日无值得关注的内容，跳过不产报（不生成空文件）

### 简报格式约束
- 简洁为主，3-5 条最关键动态
- 每条标注优先级：⭐高 / 📌中 / 👀低
- 链接尽量精简
- 用户第一优先级是求职，科研次之——不要求用户花大量时间阅读

### 目录结构
```
workspace/
├── index.md            ← 本文件（总览 + 运行机制）
├── progress.md         ← 用户科研进度
├── user-profile.md     ← 用户综合档案
├── daily/              ← 每日简报（每日产出）
│   ├── index.md        ← 简报归档索引
│   ├── 2026-07-28.md
│   └── ...
├── directions/         ← 研究方向分析
│   ├── index.md
│   ├── ai-agent.md
│   ├── agentic-training.md
│   └── agent-framework-infrastructure.md
└── opportunities/      ← 机会追踪
    ├── index.md
    └── google-new-grad-2026.md
```

### 相关文件
- [科研进度追踪](progress.md)
- [用户档案](user-profile.md)
- [研究方向扫描](directions/index.md)
- [机会追踪](opportunities/index.md)
- [每日简报归档](daily/index.md)
