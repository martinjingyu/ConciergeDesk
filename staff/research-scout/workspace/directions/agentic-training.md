# Agentic Training（智能体训练）

## 方向概述
Agentic Training 关注如何训练 LLM 使其在 Agent 场景中更有效，包括：通过环境反馈进行强化学习（RL-based agent training）、RLHF/RLAIF 在 Agent 场景的适配、synthetic data generation for agent tasks、针对 tool-use/planning 能力的监督微调等。

## 为什么热/为什么重要
- 当前 Agent 领域最核心的瓶颈之一：基础模型在"单轮对话"上表现好，但在多步推理、工具调用、纠错等 Agent 场景下仍有很大提升空间
- 独立于基础模型预训练的子方向，可以在已有开源模型（LLaMA、Mistral 等）基础上进行，学术门槛相对低
- 与 RL/NLP 交叉，有扎实的理论基础
- 工业需求大：所有做 Agent 的公司（Google、OpenAI、Anthropic、Microsoft）都需要专门的训练方法

## 代表性论文/团队
| 类别 | 代表性工作 | 团队/机构 |
|---|---|---|
| RL for Agents | "RL4F"、"ReMax" (2024) | Google DeepMind, UCLA? |
| RLAIF / 反馈训练 | "Constitutional AI"、"Self-Rewarding Language Models" | Anthropic, Meta AI |
| Agent 数据生成 | "AgentInstruct"、"Auto-formalization" (2024) | Microsoft Research |
| Tool-use 微调 | "Toolformer" 的训练方法扩展 | Meta AI |
| Agent 对齐 | 在 tool-use / agent 场景下的 RLHF 适配 | 多个团队 |

## 与靖禺兴趣的契合点
- 与 AI Agent 方向天然互补：研究 Agent 应用 → 发现问题 → 用 Agentic Training 改进 → 验证后反馈到应用
- 是一个较细分的子方向，能形成差异化，避免和研究社区过度重合
- **待评估**：需要了解靖禺 RL 和 NLP 背景

## 进入门槛
- 需要 RL（强化学习）基础，了解 PPO、DPO 等训练算法
- 需要 LLM 训练实践经验（微调、RLHF pipeline）
- 需要一定的计算资源（但比预训练少很多）
- 实验周期通常比纯 NLP 任务长（需要和环境交互）

## 注意事项
- 这个方向的论文更偏向方法贡献，需要较强的算法设计能力
- 与 UCSD、UC Berkeley、Stanford 等西海岸学校的团队关系密切，UCLA 入学后合作机会多
