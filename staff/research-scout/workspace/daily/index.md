# 每日简报归档

## 归档说明
每日科研动态简报，按日期归档。简报在每天 20:00 (UTC+8) 生成。

简报关注范围：
- Arxiv 新论文（AI Agent / Agentic Training / Agent Framework Infrastructure）
- Twitter/X 社区动态
- GitHub 热门 Agent 项目
- 顶会投稿/录用动态

格式：
- 每条标注优先级：⭐高 / 📌中 / 👀低
- 3-5 条最值得关注的内容
- 无值得关注内容则跳过当日

| 日期 | 摘要 |
|---|---|
| 2026-07-28 | 启动日简报：LangChain Agent 工程报告、Prosus Agent 自主性报告、arXiv cs.MA 最新论文、Agent 商业影响调研数据 |
| 2026-07-29 | GitHub Agent 基础设施项目爆发（codebase-memory-mcp 等）、LangChain openwiki 新项目、AI 求职 Agent 走红、arXiv 多智能体论文活跃 |
| 2026-08-03 | arXiv "Can Agents Generalize to the Open World?" 等、AAAI 2026 收录 33 篇 LLM Agent 论文、TEN-Agent 语音 Agent 走红、Agent 工程落地趋势、AgentHPOBench（LLM-Agent 作序列式超参优化器）、Frontis-MA1 递归自改进 |
| 2026-08-05 | 自进化 Agent 热点集群（AutoFOAM 2608.00003 驱动自然科学仿真、Autogenesis AGP、Q-Evolve）、AgentHPOBench、记忆架构影响语言涌现（2607.00233）、token 压缩资源库 |
| 2026-08-06 | 自进化 Agent "验真 benchmark" ContinualSkillBench（2608.03874）、Agent 故障实时检测修复（2608.02464、框架可靠性）、Coverage-guided RL 训练搜索增强 Agent（2608.00969）、混合 LLM 增强 RL Agent（2608.03502）、记忆/上下文管理（2608.00007 / 2608.01285） |
| 2026-08-07 | 自进化 Agent "冷静评估"加码：AgentStream（2608.00155，中科院+微软）流式场景评测—收益受模型能力门控、非单调、无单一大法；Agent 记忆伪造推理攻击与防御（2607.05029）；EXIF 面向自进化 agent 的训练方法（OpenReview） |
| 2026-08-10 | 赛道变挤信号：OPD/Context-Distillation 生态爆发（thinkwee/AwesomeOPD ~813★ + chrisliu298/china10s 多个 awesome list、GitHub topic 28+ 仓库含清华 thunlp/OPD、OpenClaw-RL 5.6k★）；TTCD 测试时 Context Distillation（2608.01672，Princeton Jason D. Lee 组，长上下文记忆分配路线）；GitHub Trending 自主编码 Agent+记忆系统持续霸榜 |
| 2026-08-11 | PrimeIntellect 开源 self-improving RLM agent（prime-agent，~13k★，自改进 RLM 编码 Agent，交汇 Agentic Training + RLM/无限上下文路线）；Agent "skills/结构化工具"基础设施成为标准形态（addyosmani/agent-skills ~85k★ 等，印证 Agent Framework Infra + context distillation 结构化 tool 场景）；arXiv 综述 Self-Improvements in Modern Agentic Systems（2607.13104）——自进化 Agent 加速产品化 || 2026-08-12 | GitHub 第34周热榜聚焦"Agent 基础设施化"主线：技能路由(skill routing)+记忆基础设施(memory infra)，深化 08-11 prime-agent/agent-skills 趋势；Agent 记忆"测试时自适应"成当前论文热点（AdaMEM/ICML2026，training-free→测试时自适应记忆），印证 reliability/评测差异化缝价值；📌 测试时计算(2608.04001)+递归语言模型(Chained RLM)持续出论文。均与 Agent Framework Infra + Agentic Training + context distillation 相关 |
| 2026-08-13 | ⭐ 出现贴合方向论文簇"Agent 自蒸馏实现技能/引导内化"：BCSD(2608.09555，上传08-10，Alibaba系，外部NL技能+自蒸馏+RL，augmented+reduced双向上下文视角rescale RL advantage，ALFWorld/WebShop SOTA)+Skill-SD(2604.10674，4月，轨迹→teacher特权技能、student蒸馏内化引导，AppWorld/Sokoban 相对GRPO+14%/+10.9%)。均触及"技能/引导内化"但非靖禺"超窗口静态tool→永久慢权重内化"差异化缝，方向确认变挤但缝仍在；📌 GitHub 8月热榜延续"Agent基础设施+本地优先"，周榜"记忆中枢/推理瘦身/代码图谱"霸榜 || 2026-08-14 | ⭐ Echo Gap/奖励膨胀论文(Memory Reward Inflation in Self-Improving LLM Agents, 2608.00017, 6月底上传今日cs.AI列表重点出现)：自改进agent内存打分=LLM自我评估→"Echo Gap"失败(复用最有信心错误、错误经记忆复合)；证明必要修复条件=误差独立性假设(EIA)，修复算法LUCID(BIRD 56.9% vs Memento 54.0%)。直接给靖禺"可靠自改进+评测"缝可证明落点——LUCID只做非参数记忆去膨胀，"权重内化+EIA"是空白。📌 arXiv 08-13 digest: Agent记忆从被动向量检索进化为主动推理整合层(记忆推理层)，延续08-07主题，与BCSD/Skill-SD同叙事两翼 |

| 2026-08-17 | ⭐ Agent Skills Can Be Harmful(2608.11888, 上传08-12, Dong Gen等)：差分分析把失败/回归归因到具体技能，SkillsBench+SWE-Skills-Bench共307技能诱发失败(125功能+182效率回归)，工具SkillTriage。3发现：①功能失败少源于"明显无关"技能、看似相关技能反致漏做/错做必需部分 ②效率回归非仅提示长度 ③"过度流程"最大来源=过度验证(67)+重实现流水线(30)，技能把验证清单/构建配方变强制流程。直接挑战"技能/工具内化是好的"前提(冲击context-distillation+BCSD/Skill-SD线)，强化"可靠内化+评测"差异化缝——显式注入vs内化进权重、技能何时有害的归因工具是缺口。📌 刘道玉周度综述(08-10~16)：Policy-as-logic规则推理鲁棒化、Claim-Level Reliability for Test-Time Reasoning、ExRole、记忆推理层延续 |

| 2026-08-18 | ⭐ 竞争格局确凿化："技能内化进模型"已是命名方法林立的赛道——SKILL0(in-context agentic RL,4月)+SKILLC(2605.27899,5月27日,CSCA对比式信用分配,配对标注入/去掉技能双rollout+双流advantage,ALFWorld/WebShop无运行时技能访问仍+5.5%/+4.4%略超最强技能内化RL基线)+Skill-SD(4月)+BCSD(08-10)。全内化动态任务技能、无人做"超窗口静态tool/知识→永久慢权重内化+容量/可靠性表征"——缝确认仍空但被围，建议排最小对比实验(LoRA/蒸馏 vs 显式喂入+KV-cache)抢位。📌 GitHub第35周主题"Agent/记忆/端侧AI"，记忆基础设施+skills取代MCP延续 |

| 2026-08-19 | ⭐ 出现目前最接近缝的"进权重"竞争者 **LatentSkill**(2606.06087,06-04上传/08-15上线)：hypernetwork把文本技能→可插拔LoRA存进权重空间，ALFWorld+21.4/+13.4、少63.9% prefill token，Search-QA+3.0、少71.8% token。对比：做较短可复用任务流程的模块化per-skill LoRA、不攻"超窗口"规模、无容量/可靠性表征——靖禺缝"超窗口静态tool/知识→单一持久慢权重+容量/可靠性表征"仍空但被夹紧，建议最小实验抢位。📌 Skill Blocks(2608.14943,08-14)技能ctx预算加载Caching-Correct对比(Full/Block/Reference/Hybrid,无通用赢家,Hybrid省27-40%、Block/Hybrid大技能省52-73%)→可作"显式喂入+KV-cache"基线; SkillZip(2608.11079,08-11)评估兔技能压缩(留"评估/可靠性"缝); SkillCommit(2608.15165,08-15)behavioral validation提交; 技能攻防簇CompoSkill(2608.16246)+JailbreakSkill(2608.16465)印证"可靠内化+评测"缝 |

| 2026-08-20 | ⭐"自进化Agent脆弱性"已成实证主题(验证靖禺"可靠/评测/防御"定位)：①On the Fragility of Self-Improving Agents(2608.18066,08-18)记忆自进化Agent重评=评估很噪+自进化循环再放大、提升高度依赖任务顺序(默认顺序=隐式课程/underspecification)、调用更严评测协议(多次运行+压力测试+报告方差);②The Blind Curator(2607.07436,07-08上传/08-18上线)有偏LLM judge静默禁用技能退役:false-pass偏差达0.45后无法修复、且"静默"不体现于任何聚合指标→judge本身能成失效点,给defect-injection audit。⭐ SkillEffect(2608.17007,08-17)checked-lowering运行时管"Agent Skill生成工具调用超出内存上限"、独立checker重建lowering+relation plugin/有界VM/原子容量租借,6算子族降峰值内存→靖禺"工具保留"serving端reference。📌 靖禺让查的Mind Viruses(2608.10218,08-10)多智能体自我传播"心智病毒":有害负载传播不如良性、frontier大体不易感、system prompt一句警告≈完全免疫、"viral persona"突现;真实但风险有限;免疫警告=显式喂入那侧边界。👀 Agent Lightning v1.0(2608.17528)+LEGO-RL(2608.17393)agentic RL harness |

| 2026-08-21 | ⭐ OPD家族+工具自蒸馏三连今日堆积(均08-19提交,不碰超窗口规模空白,缝仍空被夹更紧;赛道从"怎么做蒸馏"转向"可靠性/校准/预算分配",证实靖禺"可靠内化+评测"定位)：①GC-OPD(2608.19181)长上下文OPD教师-验证器分歧视随长度增大、group归一残差+RACA校准,Qwen3-4B/8B五基准29.08/35.12→40.47/44.65(vs vanilla OPD 39.31/43.56)→长上下文蒸馏可靠性关键在验证器校准;②Open-MOPD(2608.19098)多教师OPD基准只捕获35.6%headroom、失败=token预算错配非梯度冲突→多源内化预算分配是切入点;③DART-SD(2608.18524)多轮工具调用自蒸馏抗轨迹拓扑塌缩、CTB局部监督保护有效前缀→agentic-training+工具保留线。📌 AI自主post-training执行级vs策略级能力(2608.19072,策略开头即锁定);📌 潜伏多智能体通信隐秘协同检测(2608.19161,VLA监测潜在层,补Mind Viruses看显式层) |

| 2026-08-24 | ⭐ AUSO(2608.21292,08-21)技能生命周期统一优化=从\"可学习→能力形成→按需调用\"完整建模\"内化vs利用\"，正面印证靖禺\"静态内容→流动使用\"闭环框架；但处理动作级技能、不攻超窗口规模，**差异化缝仍空**→可作\"何时该生效/可靠性\"参照。📌 Agent记忆投毒(2608.21230)持久记忆使假信息耐久、污染1.2%语料准0.850→0.300、筛查管线对间接注入recall仅0.832→补\"可靠/评测/防御\"证据链(接Mind Viruses/Blind Curator)。📌 自精炼非对称容量分配(2608.21345)三阶段认知负荷不同、接Open-MOPD预算错配主题；📌 E2-TTT(2608.21308)测试时训练表达力/效率，补TTCD方法论边界。视角：赛道继续往\"可靠内化+预算/容量+防御\"聚集，建议最小实验抢位不变 |

| 2026-08-26 | ⭐ Prime Agent(2608.23552)自改进RLM harness论文正式版(PrimeIntellect,jaghouar; 08-11已track项目本体,今日arXiv版)→Agentic Training+harness双线; ⭐ SecOPD(2608.21500)用OPD防御自适应prompt注入(David Wagner/Sizhe Chen)→把context-distillation缝合到安全/防御缝,补OPD家族盘点; ⭐ SRPO(2608.23493)长程推理自反思策略优化→agentic-training长程RL集群(同日Hints-Critics-Teachers/CDEG/Agent-G2); 📌 Forgotten in Weights, Recovered by Tools(2608.21544)权重卸载vs工具恢复→"权重⇄工具"光谱反向题,正反验差异化缝; 📌 Compaction Cliff(2608.22752)长跑agent记忆压缩悬崖→unlimited-context/记忆失效边界(同日MemGuard/CONTRAMEM/InjecMEM/MegaMem)。视角:方法侧向长程agentic-RL拥挤、内化/工具光谱两侧被挤压,超窗口规模缝本批无人正面占→最小实验抢位判断不变。诚信标注:Tue 25 Aug批次含周末投稿,数字需精读核实 |
