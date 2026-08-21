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

## 与靖禺背景的契合点
- 方向新且开放，竞争格局未定，适合早期进入
- 与靖禺另外两个方向（Agentic Training、Agent Framework）形成完整链路
- UCLA 有相关方向的活跃研究（如 Richard Socher、Yizhou Sun 及邻近方向的教授）
- **待进一步评估**：需要靖禺补充本硕专业和技能栈

## 进入门槛
- 需要 LLM/NLP 基础（transformer、prompt engineering、RLHF）
- 需要工程能力（Python、API 调用、现有框架如 LangChain）
- 需要较强的实验设计能力（Agent 评估是难点）

## 【2026-08-21 更新】OpenAI 全面开源 Codex Harness——Agent Framework 层的一次强信号

来源：新智元公众号文章（分享链接，非学术论文）。OpenAI 把驱动 Codex 的底层核心框架 **Harness** 作为平台全面开源（Apache-2.0，GitHub `openai/codex`）。**需自行核实**（公众号转述，未逐一核对官方博客原文 developers.openai.com/blog/codex-as-a-platform 与 Greg Brockman 的 X 帖子）。

### 文章核心论据
- 核心观点：**"好模型 + 好 prompt ≠ 好 agent"**。真正能跑起来的 agent 需要一整套底层执行系统——理解任务、长对话记忆、检查信息、熟练调用工具、对外展示进度、处理崩溃/失败、关键时刻停下请求人类审批、最后返回有用结果。这整套就叫 Harness。
- **佐证数据**（文章自报，需核实）：在 ARC-AGI-3 基准上，仅对 Harness 做两项关键调整（**保留推理 + 上下文压缩**），同一 GPT-5.6 Sol 模型得分从 13.3% 飙到 38.3%，且输出 token 数**减少六倍**。
- **三大开源组件**：①CLI `codex exec`（跑有边界的自动化流水线/CI 任务，返回结构化结果）；②官方 Codex SDK（TypeScript/Python，编程式启停/恢复/流式传输任务）；③Codex app-server（核心引擎，JSON-RPC 协议——保持持久对话状态/流式事件/中途打断/暴露自有 MCP 工具/人类审批 Human-in-the-loop）。
- **落地案例**：Thrive Holdings + Crete 用 Harness 做税务申报，试点成功处理约 7,000 份申报表、时间缩短约三分之一（需核实）；Cisco 用 Codex SDK 建 App Builder。
- **产品哲学**：不做"万能聊天框干翻所有专业界面"（conversational kill-zone），而是**给专业界面装上聪明大脑**——前端业务规则/仪表盘/数据归属开发者，底层 Agent 循环（记忆、工具交互、实时反馈、人类审批）归平台。"原生 AI 应用"（agentic-native app / AI 作为组成部分而非聊天框）是落地方向。

### 对靖禺的意义
- **Agent Framework Infrastructure 方向再获大厂背书**：OpenAI 亲自下场把"Agent 底层执行系统"（上下文管理、记忆、工具编排、崩溃恢复、人类审批边界）产品化开源——这正是靖禺已确认的方向之一。
- **"保留推理 + 上下文压缩 → 6x token 节省 + 3x 得分"是一个很具体的证据**：在 agent 执行层，上下文预算/压缩与推理质量直接强相关，侧面支撑靖禺对（超窗口静态上下文内化、上下文预算分配）这些"可靠性/预算"判断的行业相关性。
- 值得作为 `context-distillation-long-prefix` 对照视角：Codex 用"显式喂入 + 上下文压缩"做 agent 上下文管理，靖禺差异点在"内化进权重"，两者可互为基线。
- 落地故事（税务/物流 Relay 演示）提醒：**agent 嵌入现有专业工具（而非独立聊天框）+ 人类审批兜底 = 当前企业级落地的范式**，做框架/评估时值得把"human-in-the-loop 边界"纳入设计考量。
