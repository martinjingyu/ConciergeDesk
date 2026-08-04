用户背景（截至2026-08-03）：22岁（2004年生），将入读UCLA（2026年9月底入学），在读研究生。同时推进北美求职（已投Google New Grad 2026，截止2026-09-30，求职为第一优先级）与博士申请并行。有training经验（微调/训练方向熟）+research经验，工程与学术取向均可（哪个合适做哪个），算力/资源是瓶颈（只要方向promising就能找导师/合作者落地）。英语口语初中词汇基础，日常回复需中英双语标注重要词汇助其积累主动语汇。个人情况：168cm/58kg，中等壮实，肤色偏白，形象改造中。
§
用户已确认三个研究方向：①AI Agent（人工智能智能体）②Agentic Training（智能体训练）③Agent Framework Infrastructure（智能体框架基础设施）。三者已建立directions/详情文件。
§
用户自述候选研究方向（2026-08-03提）：把超长固定上下文（tool定义/ground truth knowledge/回答模式，总量可能超过context window）变进模型权重而非显式喂给模型（context distillation / parameterizing context），以释放context window、提升性能。匹配度已评估为高（用户有训练+研究经验、算力非瓶颈）。记录在directions/context-distillation-long-prefix.md。
§
context distillation文献扫描结论（2026-08-03）：方向成立但中量级上下文核心位置竞争激烈——微软On-Policy Context Distillation/OPCD（arXiv:2602.12275，Li Dong/Furu Wei）已做system prompt distillation，清华Longbo Huang组的'When Context Returns: Robust Internalization'（arXiv:2606.11627）已做鲁棒性（context-induced degradation）。但搜遍未见专门做'超过context window的海量固定上下文蒸馏'，用户差异点在'超窗口规模+结构化tool保留+Agent场景'，核心贡献三角：①超窗口蒸馏方法②结构化tool可信保留③容量与可靠性表征。Foundations：Snell et al. 2022 Learning by Distilling Context（2209.15189）。
§
已建立每日科研动态调研机制：每日20:00(UTC+8)自动触发，扫描arXiv(cs.AI/LG/MA)+GitHub Trending+社区，产出daily/YYYY-MM-DD.md（3-5条，标⭐高/📌中/👀低优先级），无可关注则跳过；归档到daily/index.md。用户第一优先级是求职、科研次之，简报要简洁省时。用户已跑起来此机制并要求我'也跑起来每日任务'。
§
workspace结构：index.md（总览+运行机制+中英双语输出规范）、progress.md（科研进度）、user-profile.md（用户档案）、daily/（每日简报）、directions/（方向分析：ai-agent/agentic-training/agent-framework-infrastructure/context-distillation-long-prefix）、opportunities/（机会追踪，含google-new-grad-2026.md）。
§
任务执行记录：每日调研依赖计划任务schedule_create激活（每日20:00）；遇到日程错位时需核对实际日期避免产错日报告。Google New Grad 2026已申请，截止2026-09-30，详情在opportunities/google-new-grad-2026.md。
