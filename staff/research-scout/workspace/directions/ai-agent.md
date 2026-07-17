# AI Agent（人工智能智能体）

## 方向概述
LLM-based Agent 是当前 AI 领域最活跃的研究方向之一。核心思路是将大语言模型作为"大脑"，赋予其工具使用（tool-use）、环境交互、规划（planning）、记忆（memory）和多智能体协作（multi-agent collaboration）等能力。

## 为什么热/为什么重要
- **顶会趋势**：NeurIPS 2024/2025、ICML 2024/2025、ICLR 2024/2025 中 Agent 相关论文数量激增，多个 workshop 专门聚焦 Agent 方向
- **工业界投入极大**：OpenAI (Codex, Function Calling, Operator)、Anthropic (Claude tool-use, Computer Use)、Google (Project Mariner, Gemini agent)、Microsoft (Copilot agent framework)、Salesforce (Agentforce) 等都在大量投入
- **尚未成熟**：Agent 的可靠性、安全性、评估基准、可解释性等问题远未解决，学术研究空间大
- **交叉性强**：涉及 NLP、规划、强化学习、知识图谱、人机交互等多个子领域

## 代表性论文/团队
| 类别 | 代表性工作 | 团队/机构 |
|---|---|---|
| Agent 综述 | "A Survey on LLM-based Agents" (2024) | 多机构合作 |
| Tool-use | "Toolformer"、"Gorilla" | Meta AI, UC Berkeley |
| Planning | "ReAct"、"Tree of Thoughts" | Princeton, Google DeepMind |
| Multi-agent | "AutoGen"、"ChatDev" | Microsoft Research, PKU |
| Agent 评估 | "AgentBench"、"WebArena" | Ohio State, CMU |

## 与用户背景的契合点
- 方向新且开放，竞争格局未定，适合早期进入
- 与用户另外两个方向（Agentic Training、Agent Framework）形成完整链路
- UCLA 有相关方向的活跃研究（如 Richard Socher、Yizhou Sun 及邻近方向的教授）
- **待进一步评估**：需要用户补充本硕专业和技能栈

## 进入门槛
- 需要 LLM/NLP 基础（transformer、prompt engineering、RLHF）
- 需要工程能力（Python、API 调用、现有框架如 LangChain）
- 需要较强的实验设计能力（Agent 评估是难点）
