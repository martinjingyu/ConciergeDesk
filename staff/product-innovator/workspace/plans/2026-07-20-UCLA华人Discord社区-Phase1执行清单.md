# 🚀 Phase 1 极速执行清单：UCLA 华人 Discord 社区

> **基于用户确认信息**
> - LLM：DeepSeek V4（推荐 Flash，$0.14/M tokens，FAQ场景月费 < $1）
> - 知识库方案：先走 Browser Tool 在线检索（需真实电脑部署），后续再 build 本地知识库
> - 部署：CF Workers 免费额度（但注意限制）
> - Coder：Python
> - Server 名称：待定
> - 推广渠道：已有微信群
> - Nitro：不需要（Bot 免费，个人账号不必充）

**创建日期**：2026-07-20

---

## ⚠️ 关键技术决策：CF Workers 与 discord.py 的兼容问题

经过调研，**Cloudflare Workers 不支持 discord.py**。原因是：

| 因素 | 说明 |
|------|------|
| discord.py 依赖 WebSocket Gateway | 与 Discord 保持长连接，实时接收事件（如消息、成员加入等） |
| CF Workers 是无状态 serverless | 不支持长连接 WebSocket，函数执行完后环境销毁 |
| 官方替代方案 | Discord 提供 Interactions Webhook API，但需用 JS/TS 实现 |
| Python Workers 限制 | 2026 年虽然 CF Workers 支持 Python，但底层仍是短期执行的 Pyodide 环境 |

### ✅ 推荐方案：混合部署架构

```
┌─────────────────────────────────────────────────┐
│            🖥️ 低成本 VPS / 家庭电脑              │
│                                                  │
│   discord.py (Gateway 长连接)                    │
│      ↓ 收到用户消息                              │
│   Python 逻辑层 → 调用 DeepSeek API              │
│      ↓ 回复 Discord                              │
│                                                  │
│   🌐 Browser Tool（真实的Chrome浏览器实例）       │
│      用于在线搜索 UCLA 相关信息                   │
└─────────────────────────────────────────────────┘
        ↑ 可选：CF Workers 做前端API代理
```

**方案 A（推荐）：低价 VPS 部署 — $5-6/月**

| 服务商 | 最低配置 | 价格 | 适合？ |
|--------|----------|------|--------|
| Vultr | 1 vCPU, 1GB RAM | $6/mo | ✅ 完美，装 Chrome headless 也够 |
| Linode | 1 vCPU, 1GB RAM | $5/mo | ✅ |
| DigitalOcean | 1 vCPU, 1GB RAM | $6/mo | ✅ |
| **Oracle Cloud 免费层** | 4 vCPU, 24GB RAM | **$0/mo** | ⭐ 最佳！但注册较麻烦 |

> **如果自己有电脑能 24h 开机**：初期完全可以用自己的电脑跑 Bot，$0 成本。

**方案 B：CF Workers 做 API 中转 + 轻量 Bot**
- 如果将来想用 CF Workers 免费额度：把 Bot 写成无状态 API（用 Discord Interactions Webhook）
- 但需要 JS/TS 编写（discord-interactions 库）
- Python coder 不适合这个路线

**结论：用 $5-6/mo VPS 或个人电脑跑 discord.py，对 Python coder 最省事。**

---

## 📋 Phase 1：逐日执行清单（Day 0 → Day 3）

### Day 0（今天）：基础设施搭建（~3 小时）

| 序号 | 任务 | 负责人 | 预估时间 | 详细说明 |
|------|------|--------|----------|----------|
| 1 | 创建 Discord Server | 用户 | 20min | 选一个名字，创建后频道结构可随时改 |
| 2 | 搭建频道结构 | 用户 | 30min | 参照建议频道列表，先开核心 7 个频道 |
| 3 | 设置身份组 | 用户 | 15min | 创建 Undergraduate/Master/PhD/Alumni 等身份组 |
| 4 | 编写并发布社区规则 | 用户 | 20min | 使用计划中提供的规则模板，稍作修改 |
| 5 | 创建 Discord Bot 应用 | Coder | 30min | dev portal 创建应用 → 获取 Token → 邀请进服务器 |
| 6 | 租 VPS 并初始化环境 | Coder | 1h | Vultr/Linode $5-6 机器，装 Python 3.11+、Git、Chrome（用于 browser tool） |

### Day 1：Bot 框架搭建（~5 小时）

| 序号 | 任务 | 负责人 | 预估时间 | 详细说明 |
|------|------|--------|----------|----------|
| 7 | 初始化 discord.py 项目结构 | Coder | 1h | `git init`，安装 discord.py、httpx、openai（兼容 DeepSeek） |
| 8 | 实现 Bot 基础框架 | Coder | 1h | `on_ready`、`ping` 命令、基本错误处理 |
| 9 | 连接 DeepSeek V4 API | Coder | 1h | 用 OpenAI 兼容接口调用 DeepSeek，测试通 |
| 10 | 实现 `/role` 身份组选择指令 | Coder | 1h | `/role undergrad/master/phd/alumni` |
| 11 | 实现新人欢迎私信 | Coder | 30min | `on_member_join` → 发送私信 |
| 12 | 部署 Bot 到 VPS | Coder | 30min | Git push → VPS pull → systemd 服务保活 |
| 13 | 准备 FAQ 核心问答（15 条） | 用户 | 2h | 见下方【FAQ 核心问答模板】 |

### Day 2：FAQ Agent + 知识库方案决策（~5 小时）

| 序号 | 任务 | 负责人 | 预估时间 | 详细说明 |
|------|------|--------|----------|----------|
| 14 | 实现 FAQ 自动问答 | Coder | 2h | 在 `#❓-faq` 频道监听问题 → 调 DeepSeek 回答 |
| 15 | 调试 Prompt 工程 | 用户+Coder | 1h | 写 system prompt 限定 Agent 角色为 UCLA 学长/学姐 |
| 16 | 配置 Browser Tool（方案A） | Coder | 2h | VPS 装 Chromium headless + selenium/playwright，Agent 可上网搜索实时信息 |
| 17 | 初始种子用户邀请 | 用户 | 1h | 从微信群邀请 10-20 人 |
| 18 | Bot 稳定性测试 | Coder | 1h | 跑 24h 看有无掉线/API 报错 |

### Day 3：打磨与上线（~3 小时）

| 序号 | 任务 | 负责人 | 预估时间 | 详细说明 |
|------|------|--------|----------|----------|
| 19 | 根据种子用户反馈修复 Bug | Coder | 1h | 修复高频报错 |
| 20 | 优化 FAQ 回答质量 | 用户 | 1h | 修正不准确的回答，补充遗漏问题 |
| 21 | 发布公告：社区正式开放 | 用户 | 30min | 在微信群、一亩三分地、小红书发帖 |
| 22 | 设置 Moderator（可选） | 用户 | 30min | 从活跃用户中选 1-2 人 |
| 23 | **标记 Phase 1 完成 ✅** | — | — | 社区已上线运营 |

---

## 🤖 Agent 第一版技术架构

```python
# 伪代码架构示意
# 文件结构：
project/
├── main.py              # Bot 入口
├── cogs/
│   ├── faq.py           # FAQ 问答模块
│   ├── roles.py         # 身份组管理
│   └── welcome.py       # 新人欢迎
├── agent/
│   ├── deepseek_client.py  # DeepSeek API 封装
│   ├── browser_tool.py     # 网页搜索工具（方案A）
│   └── knowledge_base.py   # 本地知识库（方案B，后续）
├── data/
│   └── faq_entries.json    # FAQ 问答库
└── config.py            # 配置（Token, API Key 等）
```

### DeepSeek V4 调用示例（兼容 OpenAI SDK）

```python
from openai import OpenAI

client = OpenAI(
    api_key="你的DeepSeek_API_KEY",
    base_url="https://api.deepseek.com/v1"  # DeepSeek 兼容 OpenAI 接口
)

# FAQ 回答
response = client.chat.completions.create(
    model="deepseek-chat",  # V4 Flash 型号
    messages=[
        {"role": "system", "content": "你是 UCLA 华人学长/学姐助手，亲切耐心地回答问题。"},
        {"role": "user", "content": "UCLA 新生什么时候选课？"}
    ],
    temperature=0.3  # FAQ 场景用低温度，回答更稳定
)
```

### 成本估算（每月）

| 项目 | 费用 | 备注 |
|------|------|------|
| DeepSeek V4 Flash API | ~$0.5-2 | 1000-5000 次对话/月 |
| VPS（Vultr/Linode） | $5-6 | 含 Chrome headless 运行环境 |
| 域名（可选） | $0 | 不需要 |
| Discord Nitro | **$0** | Bot 免费，个人无需充值 |
| **总计** | **~$5.5-8/月** | 比一杯奶茶还便宜 |

---

## 📝 FAQ 核心问答模板（Day 1 用户需要准备的 15 条）

> 建议用户直接用这 15 条作为第一版知识库，后续再扩充。

```
1. Q: UCLA 新生什么时候选课？
   A: 新生通常在 8 月初到 9 月初的 New Student Orientation 期间选课，具体时间看院系通知。

2. Q: I-20 和签证怎么办？
   A: 录取后学校会发 I-20，拿到后预约美国使馆面签。签证类型 F-1。

3. Q: 校内住宿还是校外租房？
   A: 校内宿舍方便但贵（~$1800-2500/月），校外合租可以到 $800-1500/月。推荐区域：Westwood、Palms、Culver City。

4. Q: 到 LA 后需要办哪些事？
   A: 优先级：① 办美国手机号 ② 开银行账户 ③ 激活 SEVIS ④ 办加州 ID/驾照 ⑤ 熟悉校园交通。

5. Q: CPT 和 OPT 是什么？
   A: CPT 是读书期间的实习许可，OPT 是毕业后的工作许可。都需要学校国际生办公室（Dashew Center）批准。

6. Q: 推荐什么手机运营商？
   A: 价格从低到高：Mint Mobile > T-Mobile > AT&T > Verizon。中国电信北美版（CTExcel）也有不少华人用。

7. Q: 怎么去 UCLA 从 LAX 机场？
   A: 打车/Uber ~$30-40，也可以坐 FlyAway Bus 到 Union Station 再转 Metro。

8. Q: 需要买车吗？
   A: 住在 Westwood 的话不需要，校园周边步行+公交够用。但 LA 没车确实不方便。

9. Q: 医疗保险怎么弄？
   A: UCLA 强制要求买 UC SHIP（~$3000/年），可以 waive 掉如果自己有同等保险。

10. Q: 学校有哪些华人学生组织？
    A: CSSA-UCLA（中国学生学者联谊会）、各院系华人学生会等。

11. Q: 作业多吗？考试难不难？
    A: 看专业。UCLA quarter 制节奏快，10 周一学期，建议提前预习。

12. Q: 在哪里买课本便宜？
    A: 先上 LibGen 搜 PDF，再考虑 Amazon 二手、Ackerman 书店、或学长学姐转让。

13. Q: 校园周边好吃的中餐推荐？
    A: Westwood 有鼎泰丰、Sichuan Impression、Muse Café 等。Sawtelle 日式拉面也很多。

14. Q: 课余有什么好玩的？
    A: Santa Monica 海滩、Getty Center 博物馆、Griffith 天文台、 hiking（Runyon Canyon）。

15. Q: 哪里找实习？
    A: Handshake、LinkedIn、院内 career fair。CS 方向还可以刷 LeetCode 准备面试。
```

> 💡 **高效方法**：把这 15 条写进 `faq_entries.json`，Agent 先用关键词匹配，匹配不到再调 DeepSeek 在线回答，可以省 API 费用。

---

## 🎯 拉新方案（基于已有微信群）

### Day 2-3：种子用户期
1. **在你的 UCLA 微信群里发 Discord 邀请链接**（注意群规）
   - 文案示例："我建了个 UCLA 华人 Discord 社区，里面有 AI 助手可以回答各种新生问题，感兴趣的同学来玩~"
2. **私信邀请**：给关系好的同学发私信邀请

### Day 3-7：正式推广期
1. **小红书**：发笔记 "UCLA 新生必关注的 Discord 社区，AI 助手帮你解答所有问题"
2. **一亩三分地**：在 UCLA 板块发帖
3. **Reddit r/ucla**：发英文帖 "New Discord server for Chinese students at UCLA"
4. **口碑传播**：让种子用户邀请自己的朋友

### 关键数据目标
| 阶段 | 目标人数 | 时间 |
|------|----------|------|
| 种子用户 | 10-20 人 | Day 2-3 |
| 冷启动 | 50-100 人 | Day 7 |
| 稳定运营 | 200+ 人 | Month 1 |

---

## 📌 需要用户确认的 3 个问题

1. **Server 名称**：想好叫什么了吗？建议几个选项：
   - "UCLA 华人Hub"
   - "UCLA Chinese Community"
   - "Bruin 华人社区"
   - 或者你有自己的想法？

2. **Browser Tool 方案**：你说 Agent 有 browser tool 可以直接上网。这个 browser tool 是你自己写的还是用的某个框架（比如 LangChain 的 Tool、或 Playwright/Selenium 封装）？这影响 VPS 环境的配置方式。

3. **VPS vs 个人电脑**：你手边是否有可以 24h 开机的电脑？如果有的话，初期 $0 成本先跑起来；没有的话我建议直接上 Vultr $5-6/mo 的机器。

---

## 🧭 这几天你的时间投入估算

| 天数 | 你的任务 | 预估时间 |
|------|----------|----------|
| Day 0 | 创建 Server + 设置频道/身份组 + 规则 | ~1h |
| Day 1 | 准备 15 条 FAQ | ~2h |
| Day 2 | 调试 Prompt + 邀请种子用户 | ~1.5h |
| Day 3 | 反馈+优化+拉新 | ~1.5h |
| **总计** | **Phase 1 投入** | **~6h（分散在 3 天）** |

> ✅ 完全不影响你的求职/PhD 申请进度

---

## 如何协作

```
你（用户）                            Coder
   │                                    │
   ├── 创建 Discord Server ──────────►  │
   │                                    ├── 写 Bot 代码
   ├── 提供 FAQ 内容 ───────────────►   │
   │                                    ├── 部署到 VPS
   ├── 邀请种子用户 ◄───────────────   │
   │                                    │
   └── 反馈 Agent 回答质量 ◄────────    │
