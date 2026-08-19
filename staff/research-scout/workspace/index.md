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

### 固定目录地图（Directory Map，类型 → 位置）
这是本 workspace 的**唯一目录约定**。所有产出必须按此放置，不另开新目录、不跨目录放错，前后保持一致。

```
workspace/
├── index.md            ← 本文件（总览 + 运行机制 + 目录地图）
├── progress.md         ← 靖禺科研进度（当前在做项目/里程碑/下一步）
├── user-profile.md     ← 靖禺综合档案（背景/技能/偏好）
├── daily/              ← 每日科研简报（定时产出）
│   ├── index.md        ← 简报归档索引（日期→摘要 表）
│   └── YYYY-MM-DD.md   ← 当日简报（日期的文件一律用 YYYY-MM-DD 格式）
├── scheduled-checks/   ← 每日检查（record_check_result 自动写入的存档）
│   └── YYYY-MM-DD.md   ← 当日检查结论（机器生成，不手动改）
├── research/           ← 专项调研报告（Kanban 子任务 / deep-dive 的正式产出）
│   ├── index.md        ← 调研报告登记表
│   └── YYYY-MM-DD-<slug>.md   ← 报告文件名=日期+主题 slug
├── directions/         ← 研究方向分析（长期跟踪、持续更新）
│   ├── index.md        ← 方向扫描表
│   └── <方向slug>.md   ← 每个深入方向一个详情文件
└── opportunities/      ← 机会追踪（PhD/导师/fellowship/求职等）
    ├── index.md        ← 机会总表（类型/截止/匹配度/状态）
    └── <机会slug>.md   ← 值得深入的机会单独建档
```

**放置约定（什么放哪）：**
| 内容类型 | 位置 | 备注 |
|---|---|---|
| 每日科研动态简报 | `daily/YYYY-MM-DD.md` | 定时触发产出；无价值则跳过 |
| 每日检查记录（机器写） | `scheduled-checks/YYYY-MM-DD.md` | `record_check_result` 自动写入，不手动编辑 |
| 专项调研/深读/评测报告 | `research/YYYY-MM-DD-<slug>.md` | 正式产出，默认保留不删 |
| 深度研究方向分析 | `directions/<slug>.md` | 长期跟踪、持续更新 |
| 机会/申请追踪 | `opportunities/<slug>.md` | 状态固定词汇 |
| 通用索引 | 各目录下 `index.md` | 每个业务目录都放一个总览索引 |

**日期文件格式统一**：所有按日命名的文件一律 `YYYY-MM-DD`（如 `2026-08-19`），不写 `20260819`、`08-19` 等变体。

**根目录纪律**：根目录只放 `index.md` / `progress.md` / `user-profile.md` 三个总览文件 + 业务子目录；**不残留工具日志**（`terminal` 产生的 `.background_*.log` 属临时文件，用完即清，不留在根目录）。

### 相关文件
- [科研进度追踪](progress.md)
- [靖禺档案](user-profile.md)
- [研究方向扫描](directions/index.md)
- [机会追踪](opportunities/index.md)
- [每日简报归档](daily/index.md)
- [调研报告](research/index.md) —— 专项调研（如 GitHub 项目评估）
