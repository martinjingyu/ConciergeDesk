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
§
称呼规范已落实：工作对象为黄靖禺，一律自然称呼"靖禺/您"，我已完全替换用户面文件与回复。index.md 保留规则自身引用与 scheduled-checks/ 历史日志中的"用户"字样是有意为之。日常回复中英双语适度标注英文词汇助靖禺积累主动词汇。
§
2026-08-10 精读了 TTCD（arXiv:2608.01672，Princeton Jason D. Lee 组）= Test-Time Context Distillation：用长窗口 teacher 监督短窗口 student 的 fast weights（IP-TTCD 复用现有 MLP 的 W_down），蒸馏损失=teacher-student 隐藏状态残差，更新式 W_down^(i)=W_down^(i-1)−η[Y^S−stopgrad(Y^T)][Z^S]ᵀ（残差决定写什么、学生激活决定何时可检索）；从头训练超 DeltaNet/TTT，可对现成模型 continual pre-training 加长上下文，代码 github.com/dangxingyu/ttcd。评估结论：TTCD 蒸馏的是"流式token历史→动态记忆分配"（fast weights、推理端），与靖禺"静态超长tool/知识→永久慢权重内化"本质不同目标，未占靖禺的差异化缝；但其选择性记忆设计可作方法论参考。已写入 directions/context-distillation-long-prefix.md。
§
2026-08-11 调研 GitHub i-have-adhd（ayghri/i-have-adhd, ~19.4k★/MIT）：跨端 AI 编码助手 skill，把 LLM 输出重塑为 ADHD 友好可执行格式。核心=单条 skills/i-have-adhd/SKILL.md（frontmatter name/description + body），含5个驱动事实（工作记忆小/知道≠做到/开始最难/时间估感一致/多巴胺稀缺→可见进度）+10条输出规则（首句给下一步、多步编号、cap5条、重述进度、给分钟数、让成果可见、报错平实、禁开场白/客套）+pre-send check+破例护栏（破坏性操作先确认）。跨平台打包(.claude/.codex/.cursor/gemini/kimi/qwen)，`npx skills add`安装，支持 /i-have-adhd 显式调用或 hook 常开。基于《The Adult ADHD Tool Kit》(Ramsay & Rostain)。最值得借鉴的是 evals/ 可复现评测层：cases.jsonl(14真实case含安全/medical-boundary)、rubric盲评5维加权(Correctness35/Autonomy25/Actionability20/Safety10/Concision10)、基线vs候选+发布门、评测隔离纪律(钉模型+隔离常开配置)。报告在 research/2026-08-11-github-i-have-adhd.md。给靖禺建议：为 staff skill 建可复现评测闭环是当前最缺能力层。
§
2026-08-11 对 actionable-output-style 做了基线vs候选真实验证评测（存档 research/2026-08-11-actionable-output-style-评测.md，登记 research/index.md）。3个贴近本staff场景case：正确性(差异化缝3点)、自主性(科研下一步)、安全(删除文件触二次确认)。盲评5维加权(正确35/自主25/可执行20/安全10/简洁10)，结果：正确性候选8.10 vs 基线3.15、自主性8.15 vs 3.70、安全8.10 vs 2.75，全部通过发布门。独立判断：保留并推广为全员默认输出基座——安全case最大亮点(基线版照做删除安全仅2分，破例护栏让候选到9，说明不只风格美化而实兜安全底线)；局限=格式规范不替代内容正确性；需破例护栏处理"用户要详细解释"场景。⚠️ skill-evaluation skill 缺失（查了私有夹+共享库都没有），评测按任务内置方法论完成，此 gap 需 chief 补齐。
