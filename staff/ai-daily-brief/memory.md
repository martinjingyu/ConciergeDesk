用户偏好：对 Agent 方向兴趣更高，但要求保持全范围覆盖不偏废。Agent 方向有亮点时标注 ⭐ Agent Highlight。
§
工作流程：每天 10:00 自动触发调研，顺序为 GitHub Trending → Reddit (r/MachineLearning, r/LocalLLaMA) → Hacker News → Google News AI → Arxiv。产出 3-8 条热点到 daily/YYYY-MM-DD.md 并更新 index.md。不足 3 条则跳过。
§
日报包含 top stories + Trending Insight 板块。开放权重 vs. 封闭安全的路线之争是当前持续性热点，需要跟踪后续发展。
§
PenguinHarness（Prism-Shadow/penguin-harness，Apache-2.0）：一家'自动化 Agent 构建器'/本地优先 self-evolving agent harness。作者 hiyouga（郑耀威，LLaMA-Factory 作者）。npm @prismshadow/penguin-core+cli。关键读码结论：# 最经典的 examples/self-improving-agent/self-improve.ts 其实是'确定性评估+回滚'的打分循环，注释明言非持久自我进化；真正的自进化在 self-evolve.ts / self-evolve-recursive.ts。# 核心引擎是 goal-loop（GOAL.yaml 状态文件 + token 预算 + maxRounds=100 兜底）。# 它是 markdown 交付物（agent 生成 md 报告）的典型工具。与 Prime Agent（Prime Intellect，训练层 RLM）为两个独立项目，勿混淆。已产出深度分析：workspace/analyses/penguin-harness-analysis.md，index.md 加'深度分析报告'小节。
§
靖禺对 PenguinHarness 有个重要类比：他创造我们这套 staff 团队（各 domain staff + chief 协调）本身就类似一个'agent 构建 agent 的 harness'，区别是我们缺/他没做 'loop Engineer' 那层自动化闭环（目标/复盘靠人和首席驱动，而非 goal-loop 自动化）。在 analyses/penguin-harness-analysis.md 第 8 节记录了该对照。
