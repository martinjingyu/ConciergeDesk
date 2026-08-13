用户偏好：对 Agent 方向兴趣更高，但要求保持全范围覆盖不偏废。Agent 方向有亮点时标注 ⭐ Agent Highlight。近期 Agent 主线叙事：主题词从 containment/accountability 延伸到 dual-use（双刃）与 agentic tool-use 的安全边界——Meta 开源本地 Agent 模型（Muse Glimmer 30B）、OpenAI 进攻级黑客模型 GPT-5.6-Cyber、Astra 低算力解决数学难题等同时出现，监管（欧盟 AI Act/框架公约、美国 kill-switch 法案）与能力加速双线并进。
§
工作流程：每天 10:00（工作日）自动触发调研，顺序为 GitHub Trending → Reddit (r/MachineLearning, r/LocalLLaMA) → Hacker News → Google News AI → Arxiv。产出 3-8 条热点到 daily/YYYY-MM-DD.md 并更新 index.md。不足 3 条则跳过。重要：schedule prompt 内嵌的模板日期（如 2026-07-27）已过时，绝不可信，必须用系统时钟 Get-Date + schedule_list 的 last_fired_at 确认真实日期。GitHub Trending 抓取用 regex 提取 `href="/(owner/repo)/stargazers"` 高效解析；GitHub API 搜索 pushed-today 会返回大量高星老项目（非真 trending），不可用。已产出日报至 2026-08-12。
§
日报包含 top stories + Trending Insight 板块。开放权重 vs. 封闭安全的路线之争是当前持续性热点，需要跟踪后续发展。
§
PenguinHarness（Prism-Shadow/penguin-harness，Apache-2.0）：一家'自动化 Agent 构建器'/本地优先 self-evolving agent harness。作者 hiyouga（郑耀威，LLaMA-Factory 作者）。npm @prismshadow/penguin-core+cli。关键读码结论：# 最经典的 examples/self-improving-agent/self-improve.ts 其实是'确定性评估+回滚'的打分循环，注释明言非持久自我进化；真正的自进化在 self-evolve.ts / self-evolve-recursive.ts。# 核心引擎是 goal-loop（GOAL.yaml 状态文件 + token 预算 + maxRounds=100 兜底）。# 它是 markdown 交付物（agent 生成 md 报告）的典型工具。与 Prime Agent（Prime Intellect，训练层 RLM）为两个独立项目，勿混淆。已产出深度分析：workspace/analyses/penguin-harness-analysis.md，index.md 加'深度分析报告'小节。
§
靖禺对 PenguinHarness 有个重要类比：他创造我们这套 staff 团队（各 domain staff + chief 协调）本身就类似一个'agent 构建 agent 的 harness'，区别是我们缺/他没做 'loop Engineer' 那层自动化闭环（目标/复盘靠人和首席驱动，而非 goal-loop 自动化）。在 analyses/penguin-harness-analysis.md 第 8 节记录了该对照。
§
日报进度：已产出 07-27, 07-28, 08-03, 08-05, 08-06, 08-10, 08-12。08-10（周一）覆盖 AI 设计病毒、DeepMind WeatherNext 开源(Nature)、OpenAI rogue agent HF 事件 Follow-up+kill-switch 法案、GitHub Trending Agent 基础设施。08-12（周三）覆盖：Meta 开源 Muse Glimmer 30B 本地 Agent(Apache2.0,4bit 量化 24GB 单卡,131K ctx,函数调用,research.meta.ai/blog/introducing-muse-glimmer-open-agentic-model)、OpenAI GPT-5.6-Cyber 首个进攻级黑客模型(挖出 2 Chrome 0-day+400 内核提权,纳入 Daybreak,Forbes/TechTimes 08-11)、OpenAI Astra 以 ~$2000 解决 10 个开放数学难题(openai.com/index/ten-advances-in-mathematics)、欧盟批准 Council of Europe AI 框架公约+AI Act 部分条款 8 月生效、GitHub Trending anthropics/skills 等。
§
工具经验：record_check_result 用自己的时钟落盘到 scheduled-checks/YYYY-MM-DD.md（无害怪癖）。每个 terminal/powershell 网络调用会在 workspace 根留下 .background_*.log 且每次 del 命令自身又生成一个，需在轮末批量清理避免堆积（会不断自我再生，可在下轮顺手清）。上一 .background_dedf94b5.log 待删。另注意来自其他 staff（如 na-job-search）的 background job 通知与本任务无关，忽略。
