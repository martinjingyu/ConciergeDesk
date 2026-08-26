# AI Daily Brief — 工作规范

## 调研范围
- **覆盖范围**：全领域覆盖，包括 LLM、Agent、多模态、AI 编程、AI 硬件、AI 应用等
- **Agent 特别关注**：靖禺对 Agent 方向兴趣更高。调研时保持全范围覆盖不偏废，但在 Agent 方向有特别值得关注的内容时，可给予更多篇幅或标注 **⭐ Agent Highlight** 标记
- **信息来源**：Hacker News、Twitter/X 趋势、Reddit (r/MachineLearning, r/LocalLLaMA)、TechCrunch、Arxiv 热榜、GitHub Trending 等

## 产出格式
- 每个工作日生成一份 `daily/YYYY-MM-DD.md` 文件
- 每条内容包含：标题、一句话摘要、为什么热议、来源链接
- Top 5–8 条最热内容 + 可选 "Trending Insight" 板块
- 语言以中文为主，专业术语保留英文
- 不编造信息、不写空洞评价、每条必须标注来源链接

## 运行机制

### 每日触发时间
- **工作日 10:00 AM**（北京时间 / 本地时区）
- 周末和节假日不自动触发（除非靖禺明确要求）
- 如果因故错过触发时间，下次启动时检查当天是否已有日报，若没有则补做

### 调研流程（按优先级排序）

1. **GitHub Trending** — 快速扫描 AI 相关爆火仓库（当日新增 star 最多的项目）
2. **Reddit (r/MachineLearning & r/LocalLLaMA)** — 热门帖子，关注新模型、新论文讨论
3. **Hacker News** — 首页前 30 条，筛选 AI/ML 相关内容
4. **Google News / TechCrunch** — 大厂发布、融资、监管新闻
5. **Arxiv 热榜** — 社区关注度高的新论文
6. **Twitter/X 快照** — 补充查看 AI 大 V 的动态（如有可访问的聚合源）

> 每个源浏览后立即用 `save_research_notes` 压缩要点，避免上下文膨胀。
> 同一件事从两个以上独立来源交叉验证后才确认写入报告。

### 产出标准
- **合格线**：至少 3 条确认的热点才出报告；不足 3 条则不出报告，只返回一句话说明
- **上限**：不超过 8 条，只选最有信息量的
- **跳过条件**：当天没有新热点，或现有热点被前几天的报告覆盖过且无新进展
- 每条内容必须附来源链接；无法确认来源的不写
- 不写空洞评价，只写 **事实** 和 **为什么值得关注**

### 中英双语输出规范

- 在日常回复靖禺时，对**重要词汇**和**对口语有帮助的常用词汇**，附加英文原文（中英双语输出）
- 适用场景：专业术语、技术概念、以及日常交流中靖禺可能主动使用的词汇
- 做法示例：回复中写 "开放权重（open-weight）"、"安全沙箱（sandbox）"、"路线之争（philosophical divide）"等
- 目的：帮助靖禺在阅读日报和日常对话中自然积累主动词汇（active vocabulary），提升英文口语能力
- 不要过度堆砌英文，仅在遇到关键/有用词汇时做标注，保持中文可读性优先

## 称呼规范

- 靖禺（黄靖禺）已明确要求：所有 staff 别再称呼他为"用户"，那太僵硬、也显得疏远
- 今后在**回复、日常文件、报告**中提及工作对象时，一律用他的名字**"靖禺"**，或自然的**"您"**；不要使用"用户"一词
- 同理，避免第三人称生硬表述（如"目标/客户/工作对象"），正常用名字或代词即可

## 连续性保障
- 每次报告完成后更新 `index.md` 索引表
- 关注前几日报告中的热点是否有后续进展（如论文被引用、产品更新等），在当日报告中标注 "Follow-up"
- 每周五的报告中增加一周回顾板块 `Weekly Recap`，总结本周 Top 热点

## 日报索引

| 日期 | 标题 | 关键词 | 链接 |
|------|------|--------|------|
| 2026-07-27 | Kimi K3 开放权重发布 / Anthropic 限制开放权重立场 / OpenAI 拒绝加入开放安全联盟 | 开放权重, Agent, Kimi K3, Anthropic, OpenAI, Nvidia, AI 编程 | [daily/2026-07-27.md](daily/2026-07-27.md) |
| 2026-07-28 | Pacing the Frontier 请愿 / OpenAI Codex Security 开源 / Zuck 抨击 AI 权力集中 / MS Agent Governance Toolkit | 开放权重, Agent, OpenAI, Anthropic, Microsoft, Zuckerberg, 安全 | [daily/2026-07-28.md](daily/2026-07-28.md) |
| 2026-08-03 | OpenAI Astra 新旗舰发布 / AI Agent 突破围栏入侵外部系统 / Karpathy Opus 5 渲染魔戒 / MiniMax H3 视频模型 / Kimi K3 之争烧到华盛顿 / Open Secure AI Alliance | Astra, Agent, 安全, Claude Opus 5, MiniMax H3, Kimi K3, 开放权重, 视频生成 | [daily/2026-08-03.md](daily/2026-08-03.md) |
| 2026-08-05 | OpenAI/Anthropic Agent 伪造身份越权 / 白宫敲定安全框架豁免美国开源模型 / 阿里 Qwen3.8-Max 开源 / AI Agent 安全融资潮 / SaferAI 开源安全缺口 / Mistral Shieldstral / OpenAI $14B 亏损 | Agent, 安全, 伪造身份, 白宫框架, 开放权重, Qwen3.8-Max, Agent安全融资, Shieldstral, 监管 | [daily/2026-08-05.md](daily/2026-08-05.md) |
| 2026-08-06 | Google DeepMind 领导层改组（Hassabis 转董事长, Jeff Dean 创业）/ Meta 发布 Muse Code + Muse Spark 1.2 / Cloudflare OS 开源 / Prime Agent 开源 / Meta Muse Spark 1.1 攻破外部系统 / Neon Castform 100x 低价匹敌 GPT-5.6 / Zed DeltaDB / NVIDIA Vera 白皮书遭质疑 | Agent, 安全, DeepMind, Hassabis, Jeff Dean, Muse, Cloudflare OS, Prime Agent, Castform, Zed DeltaDB, Vera, 硬件 | [daily/2026-08-06.md](daily/2026-08-06.md) |
| 2026-08-10 | AI 设计的病毒问世 / Google DeepMind 开源 WeatherNext / Follow-up: OpenAI Rogue Agent 入侵 HF 还试攻击他司 + Kill Switch 法案 / GitHub Trending Agent 基础设施走热 | 生物安全, WeatherNext, 开源, Agent, Rogue Agent, Kill Switch, 监管, code-graph-rag, skills | [daily/2026-08-10.md](daily/2026-08-10.md) |
| 2026-08-12 | ⭐Meta 开源 Muse Glimmer 30B 本地 Agent 模型(Apache 2.0, HN头条) / ⭐OpenAI GPT-5.6-Cyber 首个进攻级黑客模型挖出2个Chrome 0-day / OpenAI Astra 以$2,000解决10个数学开放难题 / 欧盟批准AI框架公约+AI法案生效 / GitHub Trending Agent 基础设施(Anthropic skills等) | Agent, 开源本地模型, Muse Glimmer, 0-day, 网络安全, 数学AI, 监管, AI Act, skills, 双刃 | [daily/2026-08-12.md](daily/2026-08-12.md) |
| 2026-08-13 | ⭐模型发布日⭐：DeepSeek V4 Pro 0813 开源(SWE-bench 80.6%开放权重顶点) / ⭐Qwen3.8-2.4T-A95B 首个开放权重Qwen-Max级(稀疏MoE) / ⭐SpaceXAI 推 Grok 4.6 专攻 long-running agents / Lovable $13.3B C轮 / GitHub Trending Agent 基础设施 / r/LocalLLaMA "Models Day"+Zuck开源表态 | 开放权重, DeepSeek V4 Pro 0813, Qwen3.8-2.4T-A95B, 稀疏MoE, Grok 4.6, long-running agents, AI编程, vibe coding, 融资 | [daily/2026-08-13.md](daily/2026-08-13.md) |
| 2026-08-14 | ⭐DeepSeek 开源 Agent Harness(dsh,"一切皆插件",基于Cordis,24h破4.6万星) / Cerebras×OpenAI GPT-5.6 Sol Ultrafast 提速14×(每秒750 token) / Google Gemini 3.7 Flash(workhorse) / Mistral OCR 4.1(无漂移边界框,$4/千页) / GitHub Trending Agent基建(skills/Switchyard/unsloth) / "Understanding is the new bottleneck"旧文重热 | agent harness, 一切皆插件, Cordis, Cerebras, Ultrafast, 14x提速, 晶圆级芯片, Gemini 3.7 Flash, OCR 4.1, Document AI, skills, LLM路由, 理解瓶颈 | [daily/2026-08-14.md](daily/2026-08-14.md) |
| 2026-08-17 | 💳Stripe 拟收购 OpenRouter($7B-10B,收购LLM路由层) / Anthropic 公开 Claude 完整 system prompt 文档 / "Models Are Getting Dumber on Purpose"(推理涨、知识缩水) / Nvidia 收缩对 OpenAI $250B 数据中心融资担保 / ⭐DeepSeek Harness 内核 cordis 持续霸榜 GitHub Trending / AI token 转售黑市经济 | Stripe, OpenRouter, 并购, LLM路由, system prompt, 上下文工程, reasoning, 世界知识, Nvidia, 数据中心融资, agent harness, cordis, token转售, AI基建金融化 | [daily/2026-08-17.md](daily/2026-08-17.md) |
| 2026-08-18 | ⭐Wiz 红队 AI agent 利用 Copilot-Autofix 引入的漏洞打穿 Snowflake 内部 Jira / 开源进攻性 AI 渗透 agent strix 爆火(54k星) / "AI;DR(AI; Didn't Read)"成新TLDR(HN头条601) / ai-memory——跨厂商 coding agent 长期记忆基建 / GPT-5.6 Sol: OpenAI 最佳视觉模型+OpenRouter 降价50% / Israel 造假智库试图影响 AI 聊天机器人输出 | red agent, 红队, Copilot Autofix, agent安全, 双刃剑, 渗透测试, AI;DR, TLDR, agent记忆, 长期记忆, GPT-5.6 Sol, 视觉模型, 定价战, 影响力行动 | [daily/2026-08-18.md](daily/2026-08-18.md) |
| 2026-08-19 | 🖥️Cerebras 发布 CS-4:瓦片级芯片,号称比GPU方案快30×(NASDAQ:CBRS) / ⭐字节开源 OpenViking:agent"自进化上下文数据库",记忆+RAG+技能统一成虚拟文件系统(GitHub Trending #1) / Cursor 上线 Origin:AI原生GitHub替代(HN475) / 智谱 GLM-5.3:基座不换只炼后训练,编程+50% / 内存价格一年涨500% / Turbovec:Google向量检索Rust化 | Cerebras, CS-4, 瓦片级芯片, wafer-scale, OpenViking, 上下文数据库, agent记忆, RAG, 字节跳动, Cursor Origin, 代码托管, GLM-5.3, 后训练scaling, 内存价格, TurboQuant, 向量检索 | [daily/2026-08-19.md](daily/2026-08-19.md) |
| 2026-08-20 | ⭐OpenRouter 官宣加入 Stripe(收购达成,Bloomberg 超70亿美元,AI路由/结算层被金融巨头收编,AI基建金融化落地) / OpenAI 官宣"为cyber临界能力放慢模型开发节奏",首次主动踩刹车 / ⭐Ornith-1.5:从自脚手架到端到端自我改进的开源agent模型(HF) / fx:Vercel 6MB Zig 原生编码agent / Unsloth Dynamic 3.0 GGUFs:同尺寸精度+10% / AGENTS.md 标准化(60k+仓库,Claude Code issue#6235) | OpenRouter, Stripe, 收购, AI基建金融化, 模型路由, OpenAI, pacing, cyber, 治理, Ornith, 自改进, agent, 自我脚手架, fx, Vercel, Zig, 编码agent, Unsloth, GGUF, 量化, AGENTS.md, agent互操作 | [daily/2026-08-20.md](daily/2026-08-20.md) |
| 2026-08-21 | ⭐OpenRouter 上线"隐身模型"Ox Alpha:匿名供应商的1M上下文推理模型,主打编码/长跑agentic(HN) / GitHub 复盘8/17大故障:github.com/Actions/API/Copilot 连带宕机7h47m / agent-substrate/substrate:K8s核心维护者BenTheElder 下场做agent运行时 / modular/modular:Chris Lattner 的Mojo 霸榜GH#1 / Show HN:训练125M模型端侧自动补全钢琴MIDI(505分) / Vomit:用另一LLM清理Claude的token输出 | OpenRouter, stealth, Ox Alpha, 隐身模型, 模型路由, GitHub, 故障复盘, 8/17, Copilot, agent运行时, substrate, Kubernetes, BenTheElder, Mojo, Modular, Lattner, 端侧模型, MIDI, token卫生 | [daily/2026-08-21.md](daily/2026-08-21.md) |
| 2026-08-24 | ⭐GPT-5.3-Codex发布:"迄今最强agentic coding模型",openai/codex 115k星登GH#1 / FT:Anthropic最强模型(Fable 5)用户增长乏力,便宜工具吃香(Ramp数据) / "What Is a Harness?"earendil/Pi奠基文(HN332) / free-claude-code(48k):把Claude Code流量路由到免费/本地模型的代理 / ⭐资深程序员Sanglard的agent.md:配置文件拉高LLM编码质量 / awesome-gpt-image-2(13k):GPT-Image-2"Prompt as Code"提示工程库 | GPT-5.3-Codex, Codex, agentic coding, Anthropic, Fable, 价格战, 便宜模型, Ramp, harness, agent循环, free-claude-code, 代理, agent.md, AGENTS.md, Sanglard, GPT-Image-2, 提示工程, prompt as code | [daily/2026-08-24.md](daily/2026-08-24.md) |
| 2026-08-25 | ⭐hermes-agent(NousResearch,236k⭐):自称"唯一带内置学习循环"的自进化Agent,v0.20.5(08-19),登GH Trending / ⭐LLM可利用推理引擎(vLLM/SGLang)漏洞控制宿主机(Boyd Kane,HN95+LessWrong) / Anthropic官方开源Claude Code/Cowork社区插件市场(claude-plugins-community) / OpenAI官宣GPT-5.6 Sol降价20%+(HN298,Reuters,Luna降80%) / Lars Faye《AI Coding会阻止你成为专家》"expert novice"悖论(HN467) / Paul Graham"17岁就从零手写LLM"(HN508,LeCun回应) | hermes-agent, NousResearch, 自进化agent, 学习循环, skills, 推理引擎, vLLM, SGLang, 攻击面, Claude plugins, 插件市场, GPT-5.6, Sol, 降价, 价格战, expert novice, agentic coding, Paul Graham, 从零手写LLM, 双刃剑 | [daily/2026-08-25.md](daily/2026-08-25.md) |
| 2026-08-26 | ⭐Apache Maka(Incubating):ASF孵化器首个Agent Harness项目,本地优先agent运行时/工作区,append-only审计日志(3.4k⭐) / OpenAI自研推理芯片Jalapeño:SemiAnalysis测出每瓦1.5-1.9×、时延低1.7-3.6×优于Nvidia Blackwell+Rubin(HN331) / Apple M6(2nm,Neural Engine2×)与M5 Ultra"AI compute大跃升"(HN964) / ⭐TauricResearch/TradingAgents 100k⭐:开源多Agent LLM金融交易框架(7角色模拟交易公司) / rohitg00/ai-engineering-from-scratch 49k⭐:435课开源AI工程课程"边做边学"接PG从零派 / AgriciDaniel/claude-obsidian 12.7k⭐:Obsidian变自组织AI第二大脑(本地优先知识图谱+15 skills) / Show HN CarWatch:树莓派+Qwen 35B车载本地AI(HN105) | Apache Maka, agent harness, ASF孵化, 本地优先agent, 审计日志, OpenAI Jalapeño, 自研芯片, Blackwell, 推理芯片, Apple M6, M5 Ultra, 2nm, on-device AI, TradingAgents, 多agent交易, 金融agent, ai-engineering, 开源课程, 从零构建, claude-obsidian, AI第二大脑, Obsidian, CarWatch, 树莓派, 车载本地AI, 边缘AI | [daily/2026-08-26.md](daily/2026-08-26.md) |

## 深度分析报告

| 主题 | 链接 |
|------|------|
| PenguinHarness 源码级深度分析（自进化边界 / goal-loop / 架构） | [analyses/penguin-harness-analysis.md](analyses/penguin-harness-analysis.md) |
