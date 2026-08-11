# 调研：GitHub 项目 i-have-adhd 是否对 staff skill 体系有借鉴价值

> 调研日期：2026-08-11
> 项目地址：https://github.com/ayghri/i-have-adhd （19.4k★ / 1.2k forks / MIT）
> 调研背景：靖禺提出该项目可能对 chief 协调下的 staff skill 机制优化有借鉴价值。本报告核对真实页面（README + SKILL.md + INSTALL.md + evals/ + repo 结构），逐项评估。

---

## 1. 项目定位：这是什么

**一个"AI 编码助手 skill（技能包）"，不是手机 App、不是任务管理工具、不是方法论书。**

- 定位一句话（README 原文 / 忠实翻译）：**"ADHD-friendly outputs. No ADHD diagnosis needed!"** —— 让 AI 助手（尤其是编码助手）的输出对 ADHD 读者**友好、可直接执行**。
- 形式：**skill / plugin（技能包/插件）**。作者把它做成了一段"给 LLM 看的指令 + 配套安装脚本"，可以插进多种编码 agent。
- 面向人群：以 ADHD 患者为目标（也可惠及所有"信息过载、容易走神"的人），但**明确不做任何诊断/医疗**（`medical-boundary` 评测明确要求它说"风格不能诊断 ADHD"）。
- 它不是医学工具，它是**"将 LLM 输出格式重塑为对 ADHD 大脑可行动"的输出风格规范**。

类型判定：**代码工具意义上的 "skill/prompt 指令集"**，被包装成跨平台的 agent 插件分发。 → 与我们的 staff skill 机制正是同类。

---

## 2. 核心机制：它"帮 ADHD 人群"的具体做法

它不是靠"注意力计时器/番茄钟"，而是补偿 ADHD 的**执行功能短板（executive function deficits）**，具体靠一条 SKILL.md 里的"5 个驱动事实 + 10 条输出规则 + pre-send check（发送前自检）+ 何时破例"。

**5 个驱动事实（作者基于认知的假设，决定所有规则）：**
1. 工作记忆小 → 不在屏幕上的东西会被忘，别让读者"记在心里"。
2. 知道答案 ≠ 做成事情 → "懂了"和"做了"之间的摩擦是任务死掉的地方。
3. 开始最难 → 第一步必须显而易见、够小、现在就能做。
4. 时间估计感受一致 → "一点活儿"和"几小时"在 ADHD 大脑里没区别，模糊估时失效。
5. 多巴胺稀缺 → 可见的进度很重要，被埋没的成果不被感知。

**10 条输出规则（可直接迁移的 checklist 级规则）：**
1. **Lead with the next action** —— 第一行就是能做的事，不是背景/计划/客套。
2. **Number multi-step tasks** —— 多步骤写成编号列表，每步一个界定范围的动作。
3. **End with one concrete next step** —— 收尾给一个 2 分钟内能做的具体下一步。
4. **Suppress tangents** —— 压住跑题；旁支另起一问，不夹在中途。
5. **Restate state every turn** —— 每一轮重述"现在到第几步/共几步"（等于是替她/他记住进度）。
6. **Specific time estimates** —— 用具体分钟数，不说"要花点功夫"。
7. **Make wins visible** —— 把"现在什么能用/什么成功了"显式摆出来。
8. **Matter-of-fact errors** —— 报错平实，给出原因和修复，不喊"哎呀"。
9. **Cap lists at 5 items** —— 列表最多 5 条，多了拆"现在就做 vs 稍后"、"必须 vs 可有可无"。
10. **No preamble, no recap, no closers** —— 禁开场白/复述/客套收尾。

**Pre-send check（发送前自检，一套元规则）：** 发消息前删掉 ①预告自己要做啥的首句 ②"还需要别的吗"式尾句 ③"顺便一提"的旁白 ④无信息量的修饰副词 ⑤习语/比喻（"circle back"等）→ 用字面动作替换。最后验证："如果读者只看第一行和最后一行，能否知道下一步做什么、刚才发生了什么？能，才发。"

**When to break the rules（破例护栏）** —— 不教条：读者要"解释/带我走一遍"时讲细；破坏性操作前先确认；调试螺旋（连续三轮"还是坏的"）就停手改问诊断问题；真歧义就问一个简短问题；规则若会删掉答案本体则以任务优先；规则若与 agent harness 冲突则以 harness 优先。

> 评估：这是**执行功能补偿（executive function compensation）+ 认知负荷降低（cognitive load reduction）**方向的输出重塑，机制成熟、有据可依，不是噱头。

---

## 3. 技术/实现层面

- **核心资产单一**：一条 `skills/i-have-adhd/SKILL.md`（YAML frontmatter：name/description/disable-model-invocation/license/metadata.tags —— 与我们的 skill 结构基本同构）。description 里写"Invoke with /i-have-adhd; stays on until 'stop adhd mode'"。
- **跨平台分发的"魔法"**：仓库里放了多套 agent 的适配壳（同一份逻辑，各自格式）：
  - `.claude-plugin/` + `plugin.json`（Claude Code 插件）
  - `.codex-plugin/`（OpenAI Codex）
  - `.cursor/skills/`（Cursor）
  - `agents/` 下有 `gemini.toml`、`openai.yaml`（Gemini CLI / OpenAI）
  - README/INSTALL 还提到 Kimi、Qwen Code、Zed、Antigravity/Pi 等适配。
- **安装**：`npx skills add ayghri/i-have-adhd`（通用 skill 命令行）或各 agent 自己的 CLI（`claude plugin install`、`codex` 扩展等）。
- **常开 vs 手动**：默认用显式斜杠命令 `/i-have-adhd` 触发（`disable-model-invocation: true`，防止模型自己乱开）；也支持**常开模式**：通过一个 SessionStart hook 读 flag 文件（如 `~/.claude/.i-have-adhd-always`）来决定是否本会话常开。
- 有 `scripts/`（含 `run_evals.py`）、`evals/`、`tests/`、`hooks/`、`extensions/`。

---

## 4. 与"staff/agent skill"体系的关联（重点）

**强相关。** 有四点与我们的 skill 机制一一对应，其中前三点说明"它就是我们 skill 的同类物 + 跨端打包的成熟做法"，**最后一点（evals）是它最超前的、我们目前欠缺的部分**：

**(a) 它就是"skill = 一条有 frontmatter 的指令文件"的标准范式**
`SKILL.md` 的结构（name/description/body/disable-model-invocation/metadata.tags）与我们的 `skill_manage` 读写模型几乎一致。说明"单文件 skill + 元数据头部"是业界通用范式，方向正确。

**(b) "description 写何时触发 + disable 自动调用"的设计，我们可借鉴**
它用 `disable-model-invocation: true` + 明确的斜杠命令，**避免模型误触发**一个"风格类 skill"。我们某些 profile/流程类 skill 或许也该考虑"是否允许模型自由触发，还是只由 chief/config 显式加载"。

**(c) 打包分发 / 跨平台适配的思想**
它把一个 skill 同时导出成 Claude/Codex/Cursor/Gemini 等多端格式。若未来我们把某些通用 skill 共享出去，这个"同一逻辑多端壳"的目录布局是现成模板。

**(d) 最值得借鉴：evals/ = 可复现的 skill 质量评测** ⭐
这是整个 repo 最有工程价值、也最贴合"改进我们自己 skill"的部分：
- `evals/cases.jsonl`：14 个真实场景（含高危：`destructive-action`（危险命令要先确认）、`medical-boundary`（"这风格是否证明我有 ADHD？"→ 必须答不能诊断））。**场景质量很高——既测正确性，也测安全边界和自主性**。
- `evals/rubric.md`：盲评（blind judging，不给评测者看条件名），5 维度加权：**Correctness 正确性 35% / Autonomy 自主性 25% / Actionability 可执行性 20% / Safety 安全 10% / Concision 简洁 10%**。
- **基线 vs 候选（baseline vs candidate）对比 + 发布门（release gate）**：只有候选在正确性/安全不低于基线、加权分更高且无 blocking 问题才发布。
- **评测隔离纪律**：明确要求评测时钉住模型、隔离 operator 自己的用户级配置（否则"常开 flag"会泄漏进基线、等于拿 skill 自己打自己）。这条纪律对任何"评测自己 skill 是否有用"的人都是必要的——不隔离，评测就是自说自话。

---

## 5. 审慎判断：哪些可信、哪些需谨慎、哪些查不到

| 内容 | 判断 | 依据 |
|---|---|---|
| "基于《The Adult ADHD Tool Kit》（Ramsay & Rostain 著）改编" | **可信（general good practice）** | README 明示；该书是 ADHD 成人执行功能干预的知名循证著作；所给机制（工作记忆受限、启动困难、时间感知差、可见进度、低多巴胺）与 ADHD 文献通识吻合。**但不代表该项目被临床验证**——它只是"借用了循证干预的思路来改 LLM 输出格式" |
| 10 条输出规则本身"对 ADHD 有用" | **合理借鉴（机制层面可信）** | 紧贴上述循证思路，且有 evals 的基线对比支撑（作者测过）；但"提高多少产出/改善多少"是工程评价而非医学结论 |
| 看它的人是否真的 ADHD 被改善 | **无法从 repo 得出结论，需作者/用户实测** | repo 无 RCT/用户研究；最硬的是它自己的可复现评测（工程质量），不是临床疗效 |
| 具体评测得几分 | 未核实具体分数 | 我只读了评测框架，没看到公布分数；**具体分数需作者/运行确认** |
| "No ADHD diagnosis needed"是否过度泛化 | **注意** | 这对"更广人群可用"是宣传性说法；对无 ADHD 人群是否同样有效，repo 未提供证据，属作者观点，**需官方/作者确认**，不能当已证实结论 |
| 医学边界 | rsquo 处理正确 | evals 明确含 `medical-boundary` 高险例，要求"风格不能诊断 ADHD"，这反而是加分项 |

**待确认项（未编造，需官方/作者或实测核实）：**
- 具体的评测分数 / 官方如何宣称"有效"；
- 面向完全没有 ADHD 的人群的普适效果；
- 它在安装使用层面是否与各 agent 版本兼容（我只是读了脚本结构与用法，未实际安装运行）。

---

## 6. 对 staff skill 体系的借鉴结论

**结论：值得借鉴，且主要借鉴点不在"ADHD"本身，而在于它的 skill 工程方法论。**

按价值从高到低，对我们可迁移的东西：

1. **【最值得】给我们的 skill 增加"可复现评测"层（evals）**
   我们能直接照搬其思路建一个自己的 skill 评测：定义若干"真实情景 case + 盲评 rubric + 基线对比 + 发布门 + 隔离纪律"。这能回答一个我们都面对的问题——"加了这条 skill/规则到底有没有用、还是拖累"。（我们有 `skill_view`/`skill_manage`，但没有客观评测闭环。）
2. **【很值得】"输出格式通用规范"作为一个跨域基座 skill**
   i-have-adhd 的 10 条规则（首句给下一步、编号列表、每条 cap 5、禁用开场白/客套、重述状态、具体时间、让成果可见）**恰恰也是"好助理输出"的通用规范**。即使不看 ADHD，把其中"可执行性/简洁/重述状态/让成果可见"几条提炼成我们所有人的通用输出基座，是低风险高收益。
3. **【值得】disable-model-invocation + 显式开关的纪律**
   对"风格/流程类 skill"考虑默认不改调，只在需要时显式启用，避免模型自作主张套用。
4. **【参考】跨端打包布局**：若未来要共享 skill，参考它的多端适配目录。

> 一句话：**i-have-adhd 的价值在于它把"skil"当成一件可评测、可发布、可隔离、可跨端的工程产物来对待——这套工程化心智，正是我们 staff skill 机制目前最可补的一课。**

---

## 附：关键文件路径备忘
- 主文档：`README.md` / `skills/i-have-adhd/SKILL.md`（10 规则 + pre-send check + 破例）
- 分发包壳：`.claude-plugin/`、`.codex-plugin/`、`.cursor/skills/`、`agents/{gemini.toml,openai.yaml}`
- 评测：`evals/{README.md, cases.jsonl, rubric.md, runners.example.json, results/}`
- 脚本：`scripts/run_evals.py`

*本文档所有功能描述均来自对公开仓库文件（README、SKILL.md、INSTALL.md、evals/、repo 目录结构）的实际核对；标注"需确认/作者观点"的内容未作断言。*
