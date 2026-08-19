# 超长固定上下文压缩进权重（Context Distillation for Ultra-long Fixed Contexts）

> 来源：靖禺自述想法（2026-08-03 深度讨论）。状态：候选方向，**匹配度已上调为高**（资源/算力非瓶颈，靖禺有 training+research 经验）。

## 靖禺提出的核心直觉
在 Agent 场景中，存在一个**固定且极长的系统前缀（fixed system prefix）**——包括 ground truth knowledge、回答模式、tool 定义等。当这个前缀大到占一半以上 context length、甚至超过 context window 时：
- Agent 的回复与 output 性能和效果都会下降
- 甚至会爆 context window

**关键问题**：如果这个 prefix 是固定的，能否不显式喂给模型，而是把信息"变进模型内部权重"，让模型记住（parameterize context into weights），从而释放 context window、提升性能。

## 概念对应（与该想法的学术映射）
| 靖禺直觉 | 领域已有术语 |
|---|---|
| 固定系统上下文 | fixed prefix / system prompt / meta-instruction / static context |
| 把上下文变进权重 | context distillation / parameterizing context / distilling context into weights |
| 用可学习向量代替文本前缀 | soft prompt / prefix tuning（Lester et al., 2021） |
| 同族的替代方案 | KV cache compression（不改变权重） |

## 为什么是可行的研究方向（已有工作支持）
1. **Soft Prompt / Prefix Tuning**（Lester et al. 2021）：把固定前缀变成可学习向量——最接近直觉的学术范式
2. **LoRA 微调家族**：在固定任务上让模型"记住"一组指令/知识
3. **Context Distillation**（专门把一次性上下文变成权重的研究）
4. **KV Cache 压缩**：解决"context 太大放不下"的同族努力（但不进权重）

## 为什么存在差异化机会（open problem）——真正的创新点在此
| 难点 | 为什么是开放问题 |
|---|---|
| 数据量超大（超过 context window） | 现有 context distillation 大多处理**中等量**指令，不是"超窗口"规模 |
| 压缩后**性能不降**甚至提升 | 压缩=有损（lossy），如何保证 tool 定义、知识不丢失是核心挑战 |
| 保持**可更新性**（知识会变） | 凝固进权重后如何更新？可能需要"权重+KV 混合"方案 |
| 泛化到新任务 | 微调进权重常过拟合特定任务 |

## 文献扫描结论（2026-08-03 完成）
方向**成立且被验证**，但中量级上下文的核心位置**竞争已存在**，差异化必须落在"超长/超窗口"规模。

**已有工作（最接近的竞争者）：**
1. **Learning by Distilling Context**（Snell et al. 2022, arXiv:2209.15189）— context distillation 奠基工作，将 ICL 增益内化进权重
2. **On-Policy Context Distillation / OPCD**（arXiv:2602.12275, 2026-02, 微软 Li Dong/Furu Wei）— **最接近**靖禺的直觉：明确做"system prompt distillation"（把优化过的系统提示/行为编码进权重）+ experiential knowledge distillation；on-policy + 反向 KL；支持跨尺寸蒸馏
3. **When Context Returns: Toward Robust Internalization**（arXiv:2606.11627, 2026-06, Longbo Huang组）— 提出 **context-induced degradation**（重新喂回原上下文反而掉性能）、context removability + 一致性正则——鲁棒性角度竞争已启动
4. **Efficient LLM Context Distillation**（2409.01930）— CD vs ICL vs few-shot FT 对比
5. **Generative Context Distillation**（2411.15927）、**Entropy-Aware On-Policy Distillation**（2603.07079）、**Prompt Distillation**（2026-02）
6. **灾难性遗忘**（2308.08747, 2406.04836）— 持续指令微调时的知识遗忘，与"可更新性"相关

**核心空白点（靖禺的机会）：**
- 现有工作（OPCD 等）处理的都是**中等规模上下文**（system prompt、task hints、少量示例）
- **未见专门攻克"超长固定上下文、超过 context window"规模**的工作——这正是靖禺的精确场景（tool 定义 + ground truth knowledge + 回答模式 > context window）
- 开放问题：**模型到底能内化多少信息？容量极限在哪？在超大规模下如何可靠保留结构化的 tool 定义？** ← 这是真正的 open space

**结论**：想法**合法、差异点在"超长/超窗口规模 + 结构化 tool 保留 + Agent 场景"**；但**中量级核心位置竞争激烈**（微软、Longbo Huang组等已在做），不能按"普通 system prompt 蒸馏"切入。定位建议：**"system prompt 蒸馏在规模维度上的扩展 —— 内化超窗口 tool 定义 + 领域知识"**。

## 与靖禺其他方向/背景的关联
- 与 **Agent Framework Infrastructure** 强契合：这是 Agent 规模化部署（deployment）的痛点
- 与 **Agentic Training** 有关联：压缩=一种训练/适配手段
- 若做成，直接缓解"Agent 系统上下文占用大量 context 预算"的规模化问题

## 赛道竞争态势更新（2026-08-10）
- **OPD/Context-Distillation 子领域生态爆发**：出现多个 curated awesome list（thinkwee/AwesomeOPD ~813★ 按 feedback signal 分类、chrisliu298/awesome-on-policy-distillation、china10s/awesome-opd），GitHub `on-policy-distillation` topic 已聚 28+ 仓库（含清华 thunlp/OPD ~889★、OpenClaw-RL ~5.6k★）。**说明"蒸馏进权重"子领域在高速膨胀，赛道在变挤。**
- **新邻近工作 TTCD（2608.01672, 2026-08-03, Princeton Jason D. Lee 组）**：Test-Time Context Distillation——用长窗口 teacher 监督短窗口 student 的 fast weights（IP-TTCD 复用现有 MLP 参数），解决"长上下文记忆分配"问题，从头训练超过 DeltaNet/Gated DeltaNet/TTT。**同源不同目标**：TTCD 攻长对话/长文档记忆，未碰"结构化 tool 定义蒸馏 + Agent 场景"。仍印证靖禺差异化点（超窗口规模 + 结构化 tool 保留 + Agent 场景）目前未被触碰。
  - **具体做法（精读 2026-08-10）**：基于 TTT（test-time training）框架——把序列相关的"fast weights"当隐藏状态，推理时在线更新。核心创新是把蒸馏从"离线两阶段"变成"在线测试时自监督目标"：
    - 同一套共享冻结 backbone 跑两个滑动窗口 view：teacher（长窗口 wT）和 student（短窗口 wS<wT）。teacher 能看到 student 看不到的更早 token，所以 teacher 的 MLP 输出"多出来"的信息 = 远端历史对当前预测的贡献。
    - **蒸馏损失**（hidden-state / MLP 输出层）：L_CD = ½‖y_student^S − stopgrad(y_teacher^T)‖²，teacher 的 y^T 用 stopgrader（不反向）。teacher 和 student 的隐藏状态差提供密集的自监督信号，指导模型"记忆对未来 token 预测至关重要的上下文"。
    - **IP-TTCD**（In-Place 变体）：直接用模型已有的 SwiGLU MLP 的 down-projection 矩阵 W_down 当 fast weight。损失取负梯度就得到 chunk 级更新 W_down^(i) = W_down^(i-1) − η|C_i|[Y^S−stopgrad(Y^T)][Z^S]ᵀ——更新方向=teacher-student 残差（决定**写什么**），write key=student 自己的 MLP 激活（决定**何时可被检索**）。
    - **并行化**：用 off-policy 近似（所有激活都用基础 W_down⁰ 算，更新因果累加）+ 轻量短因果卷积局部混合 + causal parallel scan，跑超长序列。
    - **理论**（Proposition 1）：证明蒸馏更新把"早先 query 的 teacher-student 残差"存进 fast weights，后续对齐的相关 query 能读出——即上下文离窗后仍可复用。
    - **实验**：从头训练超 DeltaNet/Gated DeltaNet/IP-TTT（760M 时 NIAH/RULER 长上下文吞吐翻倍以上，MAD 综合 82.1）；对现成预训练模型 SmolLM2-360M/1.7B、LLaMA-3.1-8B 做 continual pre-training 也能增加长上下文能力。代码 https://github.com/dangxingyu/ttcd。
  - **与靖禺方向的本质区别**：TTCD 蒸馏的是"token 序列里远端历史的信息量/计算"（在线、随 token 演化、动态 recurrent state），目标是"让短窗口模型在不看全部历史时仍能想起远端事实"——仍属 **推理端/记忆分配** 范畴，跑的是每个序列在线更新的 fast weight；**不是**把"固定、超长、已知的 tool 定义 + 领域知识"离线蒸馏进**慢权重**（permanent weights）以释放 context window。前者的对象是流式进来的文本历史，后者的对象是静态系统知识。所以 TTCD 不占靖禺的"结构化静态 tool 集 + Agent 场景 + 超窗口离线蒸馏"差异化缝，但其"选择性写长期重要信息、可检索复用"的框架可作为靖禺方法设计的参考。
- **行动含义**：把 AwesomeOPD 加入定期复查名单（尤其 Agent/具身 + 超长 context 两个分类），随时反查有无人切进"超窗口规模"的缝。窗口在缩，差异化要尽早锁定落地。

## 进入门槛 / 前置要求
- 需要能跑 LLM 微调（LoRA/DPO 等）——依赖 GPU 算力
- 需要 PyTorch + HuggingFace transformers 等工程基础
- 需要搭 baseline（现成 context distillation 方法）做对比
- **2026-08-03 靖禺更新**：资源和算力不算瓶颈（只要能证明 promising，可找导师/合作者落地）；有 training 经验 + research 经验，工程/学术双取向均可。**因此此前"进入门槛"的限制性顾虑已解除，匹配度上调为高。**

## 下一步（建议）
1. ✅ 系统检索 context distillation 论文（已完成，见上文"文献扫描结论"）——确认真空在"超窗口规模"
2. 精读 OPCD（2602.12275）与 Robust Internalization（2606.11627），确认他们实验的 context 规模上限，找出"规模"维度上确切空白
3. 定义核心贡献：① 超窗口规模的蒸馏方法/理论 ② 结构化 tool 定义的可信保留 ③ 容量与可靠性的表征
4. 最小实验：把一个大 tool 集 + 领域知识蒸馏进权重，测 (a) 不爆窗口后性能是否保持/提升 (b) 保留率 (c) 与显式喂入+KV cache 基线对比
5. 找 UCLA 训练/AI 方向导师或合作者（靖禺已无算力顾虑）

## 赛道竞争态势更新（2026-08-19）——⚠️ 出现最接近的"进权重"竞争者 LatentSkill
- **LatentSkill（2606.06087，2026-06-04 上传，08-15 上线）**：把**文本技能（textual skills）→ 可插拔 LoRA 适配器**（经由预训练 hypernetwork 生成），把技能知识**存进权重空间而非上下文空间**，去掉每步技能 token，同时保持模块化加载、缩放、组合。
  - 结果：ALFWorld seen/unseen 成功率 +21.4/+13.4，平均少 63.9% prefill token；Search-QA EM +3.0，每股少 71.8% token。生成的技能 LoRA 形成结构化语义几何、可用 LoRA 缩放系数连续调制、对齐后可参数空间算术组合（modular + compositional）。
  - **为什么它最值得警惕（与靖禺缝的精确对比）**：这是目前见过的**最接近"把技能/知识变进权重"**的工作——确实把技能存进 weight space、去掉 context 占用，方向直觉与靖禺一致。**但关键差异仍在**：
    1. 它处理的是**较短的可复用任务流程（textual skills）**，经由 hypernetwork 生成**模块化 per-skill LoRA**；靖禺的缝是**超窗口规模的静态 tool 定义 + ground-truth 知识 + 回答模式**（量级远超单条 skill），目标是**单一持久慢权重内化 + 容量/可靠性表征**。
    2. 它**不攻"超过 context window"的规模问题**（skill 本身仍在窗口内能放下的量级），靠去掉每步重复 token 省 context；靖禺攻的是前缀**本身超过窗口**的场景。
    3. 它无**容量上限 / 可靠性（结构化 tool 保留）**的表征——靖禺的③号贡献（capacity & reliability characterization）未被触及。
    4. **风险提示**：若 LatentSkill 团队把"超窗口静态 tool/知识"也搬进这套 hypernetwork-LoRA 框架，缝会被进一步压缩——再次证明**速度关键，最小实验优先**。
- **Skill Blocks（2608.14943，08-14）**：技能**如何在 context 预算内加载**的 Caching-Correct 对比——Full/Skill Block/Reference/Hybrid 四种保内容加载方式，无通用赢家；Hybrid 在 SearchQA/SpreadsheetBench 省 27.4%/39.8% 输入，Skill Block/Hybrid 在大多轮技能上省 52%~73%。说明"技能/上下文的 context 占用"是当下热门工程痛点，也给靖禺的"显式喂入基线 + KV-cache"提供了现成对比方法论与基线。
- **SkillZip（2608.11079，08-11）**：评估免技能压缩（explain once, reference many；typed MDL over skill contract+residual，硬覆盖约束保保留稀有规则）。做上下文侧压缩、**评估免**——它绕开评估，留出"评估/可靠性"的价值缝。
- **SkillCommit（2608.15165，08-15）**：在线技能演化，只在**保住所有成员技能经验证行为**时才提交更高层抽象技能（behavioral validation）。契合靖禺"可靠内化/验证"角度，但做的是经验→技能库、非进权重。
- **技能安全/攻防簇（同日浮现）**：CompoSkill（2608.16246，组合式技能链攻击）、JailbreakSkill（2608.16465，可复用演化技能红队）。进一步印证"技能会招攻击 → 需要可靠/评测/防御"的价值判断——靖禺押的"可靠内化 + 评测"缝方向正确。
- **待办**：把 LatentSkill、SkillZip、SkillCommit 纳入 dir 赛道表维护；把"显式喂入+KV-cache"与"Skill Blocks 的缓存修正加载"对照作为最小实验基线；读 LatentSkill 是否讨论 context 可更新性与容量上限。
