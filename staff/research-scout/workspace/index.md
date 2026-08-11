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

### 称呼规范（Addressing Norm）
- 对工作对象（黄靖禺）一律用自然的称呼：**直接称呼"靖禺"，或客气地用"您/靖禺"**，不要再用生硬的"用户"当人名用
- 在文件与回复中都沿用：progress.md 里的"靖禺"、user-profile.md 的"靖禺档案"、daily 简报里提及靖禺时也用自然称呼
- 除非确需区分"某个平台/工具的用户"这一抽象概念，否则统一用"靖禺"或"您"

### 中英双语输出规范（English-Chinese Bilingual Output）
- 靖禺正在提升英语口语（初中词汇水平起步），所有日常回复中遇到重要/常用词汇时，中英双语标注
- 做法：第一次出现的关键术语、高频学术词汇、常见的日常表达，在旁边用英文标注或直接写成中英双语
- 例如：不要说"研究方向扫描"，而是说"研究方向扫描（research direction scouting）"
- 不要过度标注——只标注那些能帮助靖禺积累主动词汇（active vocabulary）的核心词，避免每词都标
- 目标：靖禺在阅读回复时自然积累词汇，无需刻意背单词

### 简报格式约束
- 简洁为主，3-5 条最关键动态
- 每条标注优先级：⭐高 / 📌中 / 👀低
- 链接尽量精简
- 靖禺第一优先级是求职，科研次之——不要求靖禺花大量时间阅读

### 目录结构
```
workspace/
├── index.md            ← 本文件（总览 + 运行机制）
├── progress.md         ← 靖禺科研进度
├── user-profile.md     ← 靖禺综合档案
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
- [靖禺档案](user-profile.md)
- [研究方向扫描](directions/index.md)
- [机会追踪](opportunities/index.md)
- [每日简报归档](daily/index.md)
- [调研报告](research/index.md) —— 临时专题调研（如 GitHub 项目评估）
