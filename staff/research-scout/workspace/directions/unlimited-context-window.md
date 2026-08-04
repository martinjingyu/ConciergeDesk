# 无限上下文窗口（Unlimited / Near-infinite Context Window）

> 来源：用户自述问题（2026-08-03）——"如何把现有模型（如 8B）改造成 input unlimited token"。
> 状态：调研中。与 context-distillation-long-prefix 是**两条不同路线**（一个改权重、一个不靠权重扩展能力），需辨析。

## 用户的问题（原始表述）
想研究"如何把现在的模型改成 unlimited context window"——例如把一个 8B 模型改进成能输入无限 token。

## 关键技术辨析（回答价值所在）
"unlimited context" 有两条本质不同的路线，不能混为一谈：

| 路线 | 做法 | 是否改模型权重 | 代表 | "unlimited"的含义 |
|---|---|---|---|---|
| **A. 架构/能力派** | 改进 model 本身，让它能真正注意极长输入 | 改（重训/持续预训练/换注意力） | HiLS-Attention、Infini-attention、线性注意力、状态空间模型(SSM) | 单次前向能吃掉很长序列 |
| **B. 推理/系统派** | 不重训模型，把超长输入当作"外部环境/文件"，递归分包喂给模型 | 不改权重 | **RLM (Recursive Language Models, MIT)** | 模型本身窗口没变，但通过递归处理无限长的"外部"prompt |
| **C. 权重/记忆派** | 把固定长知识压进权重，释放窗口 | 改权重 | context distillation（见另一文件） | 减少需要显式喂入的量 |

**关键结论**：用户问的"把 8B 模型改成无限输入"，大多数成熟工作走的是 **B（RLM 隐含学派）**——是"推理范式"而非"改造模型本体"。RLM 甚至宣称不重训、纯 plug-and-play（github alexzhang13/rlm），已实测 10M+ tokens。

## RLM 核心发现（精读自 arXiv:2512.24601，MIT CSAIL, Alex L. Zhang / Tim Kraska / Omar Khattab, 2025-12）
- **思路**：长 prompt 不直接 feed 进 Transformer，而是放进一个 Python REPL 环境作为变量；模型写代码 peek / 分解 / **递归调用自己**处理 snippet。原理类比 out-of-core 算法（小内存处理大数据集）。
- **能力**：处理超出 context window **两个数量级**的输入；10M+ token 规模依然强；比 context compaction（摘要压缩）、retrieval agent、code agent 在长上下文任务上大幅胜出（多数双位数百分点），cost 相当或更省。
- **模型**：用了 frontier 闭源(GPT-5) + 开源(Qwen3-Coder-480B)。
- **局限**（论文声称但需注意）：
  1. **实际上依赖推理时 compute 和代码执行器**——不是"模型自己记住"，是"模型+外部工具"的外挂式方案
  2. 需要模型有强 tool-use / 代码生成能力（对 8B 小模型效果存疑——paper 用的是 480B 级的 Qwen 和 GPT-5）
  3. 属于 inference-time scaling 路线，贡献在"方法论/系统"，不是"模型内部能力提升"

## 竞争格局（2026-08）
- **Infini-attention**（Google, 2024）: 压缩记忆 + 线性注意力，改架构，实现无限 context
- **HiLS-Attention**（2607.02980, 2026-07）: 层级稀疏注意力，extrapolate 超过训练长度 64×，可轻量持续预训练把现有 full-attention 模型转成 HiLS
- **高线性 attention / SSM（Mamba等）**: 整类改架构研究
- **Recursive Language Models（RLM, MIT）**: 推理范式，10M+ tokens，插拔式
- 趋势（2026 行业判断）：context window 会"平台期"，业界转向 inference-time scaling + context management + 混合方案，而非一味拉长。

## 与用户其他方向的关系
- **强相关**：这是 context-distillation 方向的反面/互补——对象一样（长上下文问题），但蒸馏把知识"变进权重"，RLM 系把 prompt"变进环境"。
- 也可理解成：用户两个想法其实是解决"长上下文预算"这一同一痛点的两条互备路线。

## 初步判断（对用户 8B->unlimited 目标的诚实评估）
- 若用户目标是"**证明 8B 模型能处理无限长输入**"→ **RLM 学派最有希望落地**（不改权重、插拔式、有开源库），但对 8B 小模型是否成立需要验证——这是空白点。
- 若目标是"**把 8B 模型本体改造到窗口本身无限**"→ 这是 HiLS/Infini/线性注意力系的活，工程量大、需要重训或持续预训练的算力。
- **机会识别**：③可能是诚实的空白——**"RLM 式递归外挂 + 8B/开源小模型 + 自托管"** 的组合（论文用了极强模型，小模型+递归范式+tool 保留这一块没被系统研究）。

## 下一步
1. 确认用户对"不限输入"的定义是 A(改本体) 还是 B(推理范式) —— 决定研究路线
2. 若走 RLM 系:验证其对 8B/lower-resource 模型的效果(用 OOLONG/S-NIAH 类基准很小成本试)
3. 精读 RLM 附录 C/D 的 cost 分析与失败尝试，理解小模型的坑

## 需用户自行核实
- RLM 论文细节与最新版（开源 MIT 库 alexzhang13/rlm）——正式引用前以 arXiv 最新版为准
