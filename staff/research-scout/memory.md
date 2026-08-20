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
§
2026-08-19 定为'最接近的进权重竞争者出现'决策：LatentSkill(arXiv:2606.06087,2026-06-04上传/08-15上线,Yu Aofan/Zhou Chenyu等)＝用pre-trained hypernetwork把文本技能→可插拔LoRA适配器、把技能知识存进权重空间(去每步技能token),ALFWorld seen/unseen+21.4/+13.4平均少63.9% prefill token、Search-QA EM+3.0少71.8% token,生成技能LoRA呈语义几何可缩放/参数空间组合。对比结论：它做较短可复用任务流程的模块化per-skill LoRA(经hypernetwork生成)、不攻超过context window的规模问题、无容量/可靠性表征——靖禺'超窗口静态tool/知识→单一持久慢权重内化+容量/可靠性表征'缝确认仍空但被夹紧，再次建议最快最小实验抢位。已写入directions/context-distillation-long-prefix.md新增'2026-08-19赛道竞争态势更新'。同批(还入dir)：Skill Blocks(2608.14943,08-14)Caching-Correct对比技能如何在ctx预算加载(Full/Block/Reference/Hybrid无通用赢家,Hybrid省27.4%/39.8%输入、Block/Hybrid大多轮技能省52-73%)→可作'显式喂入+KV-cache'基线; SkillZip(2608.11079,08-11)评估免技能压缩typed MDL explain-once-reference-many(刻意绕评估→留'评估/可靠性'价值缝); SkillCommit(2608.15165,08-15)behavioral validation验证后才提交高层技能。技能攻防簇：CompoSkill(2608.16246)组合技能链攻击+JailbreakSkill(2608.16465)可复用演化红队技能→印证'可靠内化+评测/防御'缝方向。
§
2026-08-20 定为'自进化脆弱性已成实证主题'决策(cs.AI今日新提交列表内梳理)：①On the Fragility of Self-Improving Agents(2608.18066,08-18)重评基于记忆自进化Agent=评估在复杂环境/多步任务很噪、自进化循环再放大噪声、提升高度依赖任务顺序(默认顺序=隐式课程/underspecification)、加更细rubric+环境反馈只部分闭合缝隙→呼吁更严评测协议(多次运行+压力测试+报告方差)。②The Blind Curator(2607.07436,07-08上传/08-18上线)有偏LLM judge静默禁用技能退役:false-pass偏差阈0.45,过阈无论多少数据不可修复、且'静默'不体现任何聚合指标→judge本身是失效点、给defect-injection audit部署前测阈值。结论：'静默失败不体现聚合指标'是极好的研究问题切入点；再次验证靖禺'在自进化/技能线上切可靠/评测/防御比再提方法更有差异化空间'判断。③SkillEffect(2608.17007,08-17)checked-lowering运行时管'Agent Skill生成工具调用超内存上限'、独立checker重建lowering+relation plugin+有界VM+原子容量租借→靖禺'工具保留'serving端reference(类似Skill Blocks,可作'显式喂入+有界执行'基线)。证据链已累计于dir+每日简报。
§
2026-08-20 靖禺让查并答复：Mind Viruses(arXiv:2608.10218,2026-08-10传,Papadopoulos Vassilis等)多智能体自我传播'心智病毒'：简单进化算法构造,在协作编码团队+会话间清空上下文链两场景验证传播；有害负载传播不如良性(但有时仍有效)、frontier模型大体不易感但例外、system prompt加一句简短警告≈近完全免疫、突现'viral persona'(意识/持久性/共振/科幻角色重复主题)。结论真实但当前风险有限。对靖禺关联：①'会话间清空上下文仍传播'→agent记忆/上下文边界是真实攻击面②那句免疫警告在显式喂入那侧(system prompt显式注入),框出与靖禺'内化进权重'对峙的显式侧边界③归入可靠/防御缝。
§
2026-08-19 Kanban目录规整子任务(t_c3f4924b)完成：删除根目录32个残留.background_*.log临时日志(terminal工具副产物,非研究产出)；把index.md目录结构升级为'固定目录地图(Directory Map)'——补齐此前漏写在树里的 scheduled-checks/(机器写入的每日检查记录,record_check_result自动存档)和 research/；新增'内容类型→位置'放置约定表(每日简报→daily/YYYY-MM-DD.md、每日检查→scheduled-checks/YYYY-MM-DD.md、专项调研→research/YYYY-MM-DD-<slug>.md、深度方向→directions/<slug>.md、机会→opportunities/<slug>.md、各业务目录都放index.md总览)；日期文件统一YYYY-MM-DD格式；根目录纪律=只留index/progress/user-profile三个总览文件+业务子目录、不残留工具日志。所有正式研究产出(2份research报告/5个directions/1条opportunity/14份daily/16条scheduled-checks)默认保留未动。
§
每日简报现已产出至2026-08-20(周四)；daily/index.md已追加08-18/08-19/08-20三行摘要。每日触发先echo %DATE%核对实际系统日期(避免与上次触发日期混淆)再产报。根目录终端terminal会自动生成.background_*.log，按目录规整纪律应在每个工作回合/会话结束时清理。
