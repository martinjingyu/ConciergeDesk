# 研究方向扫描表

| 方向名称 | 热度/趋势 | 与用户背景匹配度 | 代表性工作/团队 | 初步判断 |
|---|---|---|---|---|
| AI Agent（人工智能智能体） | 🔥 极高热（2024-2026 顶会 Agent 相关论文爆发式增长，LLM-based Agent 是当前 AI 最活跃方向之一） | 待评估（需要了解用户已有技能后判断） | OpenAI (Codex/Function Calling)、Anthropic (Claude tool-use)、AutoGPT、CrewAI、LangChain | 方向前景好，学术+工业界需求大，值得深入 |
| Agentic Training（智能体训练） | 🔥 高趋势（RLHF/RLAIF、基于环境反馈的训练、synthetic data generation for agents 是热门子方向） | 待评估（与 RL、NLP 背景相关性高） | Anthropic (Constitutional AI)、OpenAI (RLHF for agents)、DeepMind (Sparrow/Gemini agent training)、UC Berkeley (RL-based agent training) | 较新的细分方向，竞争者相对少，有早期进入优势 |
| Agent Framework Infrastructure（智能体框架基础设施） | 🔥 高趋势（Agent 框架标准化的需求激增，但学术论文相对少于工业项目） | 待评估（与系统/工程背景相关性高） | LangChain、LlamaIndex、AutoGPT、Microsoft (Semantic Kernel)、Google (Project Mariner / Agent framework) | 偏工程/系统，适合有工程背景的人；PhD 角度可在系统+AI交叉发力 |
| 超长固定上下文压缩进权重 / Context Distillation | 🔥 中-高趋势（context distillation、soft prompt、KV cache 压缩是热点；但"超窗口规模"的鲁棒压缩仍是相对空白） | ✅ 高匹配（用户有 training 经验 + research 经验；资源/算力非瓶颈；学术/工程双取向均可） | Soft Prompt (Lester 2021)、LoRA 微调、context-distillation 相关论文、KV cache 压缩 | 命中 Agent 规模化部署痛点，与 Agent Framework 强契合；差异化点"超长固定上下文的可靠压缩"相对空白；用户能力完全能支撑，建议推进文献调研+最小实验 |
| 无限上下文窗口 / Unlimited Context Window | 🔥 高趋势（Infini-attention、线性注意力/SSM、HiLS-Attention (2607.02980)、Recursive Language Models (MIT, 2512.24601) 都在做"长/无限 context"） | 中匹配（需要用户明确是"改模型本体"还是"推理范式"；RLM 派不重训、对训练/算力要求低，更易落地） | RLM (MIT, 10M+ tokens 不重训)、Infini-attention (Google)、HiLS-Attention (2026-07)、Mamba/SSM | 与 context distillation 是同一"长上下文痛点"的正反面；RLM 学派对 8B/开源小模型的效果是空白点；但客观说"无限 input"主赛道竞争激烈，落地更偏系统/推理范式 |

## 备注
- 以上三个方向之间有强关联性：Agent 框架为智能体提供基础设施 → 智能体应用提供数据与场景 → Agentic Training 改进智能体能力。用户可以从任一角度切入。
- 匹配度评估需要更多用户背景信息（专业、技能栈、已有研究经历）。
