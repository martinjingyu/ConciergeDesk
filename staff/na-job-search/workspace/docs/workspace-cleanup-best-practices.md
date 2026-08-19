# 可复用的 Workspace 整洁规范（B 方案清理总结 → 供 A 方案参考）

> 编写：na-job-search，2026-08-19。源自对其 workspace 的一次"边调试边测试"大扫除（B 方案），总结为全 staff 可复用的清理规范。
> 关键词：正式产出 formal output / 中间产物 intermediate artifacts / 原始抓取 raw scrape / 提炼 extract / 归档 archive

## 一、判断标准：正式产出 vs 临时中间件（如何区分）
把 workspace 文件分成四层，只保留前三层中的"资产"：

| 层级 | 类型 | 说明 | 处置 |
|---|---|---|---|
| **正式产出（保留）** | 索引表 `index.md`、计划 `plan.md`、逐公司详情 `applications/<公司>.md`、每日存档 `scheduled-checks/`、公共发布 `discord-publications/`、个人档案 `profile.md`、准备材料 `prep/` | 人工提炼过的结构化资产，累计提现 | 长期保留，是核心资产 |
| **可再生的抓取件（删）** | `_raw_*.md`、`_*_readme_*.md`、`_*.txt` | 从 GitHub/官网拉取的**原始 README/岗位 dump**，源仍在（如 speedyapply repo 实时更新） | **先提炼后删**，不囤积历史快照 |
| **一次性脚本/残留（删）** | `_*.ps1`、`scale_tmp.html;`、后台日志 `.background_*.log` | 单次分析用 PowerShell 脚本、爬取残留（含脏文件名）、shell 运行日志 | 用完即删，非资产 |
| **处理中间件（删）** | `_ai2.md`、`_swe2.md` | 与 raw 内容重复的中间副本（判断：文件大小与 raw 一致=副本） | 随 raw 一起删 |

**判断口诀：内容能从源头（GitHub repo/官网/上一步）重新抓取出来吗？能 → 是临时件可删；不能（是人工提炼的结果）→ 是资产需保留。**

## 二、临时件该放哪/该删：先提炼后删，绝不囤积
1. **先盘点，不盲删**——逐文件确认性质（raw 抓取 / 脚本 / 残留 / 已提炼资产）。
2. **先提炼后删**——删除前核对 raw dump 里是否还有**未进正式文件**的对口信息（本案例：核对了 AI dump 全部新公司岗位，确认只有 Apple Masters 通用入口值得补档，已补进 `ai-agent-startups-2027.md`）。
3. **删的是"可再生抓取材料"**——源（GitHub）仍在，所以保留历史快照没有价值，只会堆脏。
4. **归档需求很低**——正式 file（scheduled-checks/）已按日记录"关键结论"，原始快照本身无需归档。若真需要某天的原始串，可从 GitHub 重新拉。

## 三、多久清理一次
- **每做一次"完整检查+打包"后就随手清理**（本 staff：周一/三任务生成 Discord JSON 后，顺手删当日 `_*_readme_*.md`）。
- **至少每周一次扫根目录**：把根目录的 `_开头` 文件、`.background_*.log`、带脏字符名的残留清一次。
- 触发点：任何一批 raw 抓取已提炼完 + 对应 scheduled-checks 存档写完 → 立即删 raw。

## 四、这一批的执行记录（2026-08-19 实测）
- 盘点到 **35 个**根目录临时文件/日志。
- **删除**：`_raw_ai/_raw_swe`、`_ai2/_swe2`（raw 副本）、11 个 `_*_readme_*` 快照、5 个 `_*.ps1` 脚本、`scale_tmp.html;`、34 个 `.background_*.log`，共 **37 项**。
- **提炼补充**：把 `_raw_swe.md` 里唯一值得留档的 **Apple SWE Masters Internships（id 200664320, USA, $47/hr）** 补进 `applications/ai-agent-startups-2027.md` 的"记录但暂不优先"区（season 待核），并备注 Plus/XPENG 为方向备选。
- **验证**：根目录清理后剩正式产出（applications/plan/plan.md/prep/profile.md/scheduled-checks/discord-publications）+ 1 个当前运行中的 `.background_*.log`（系统在写，非资产，自动消失）。**无误删正式数据。**
- **结论**：确认这些 `_` 文件没有任何不可再生的独有信息——有价值的对岗位都已提炼进正式文件。

## 五、给 A 方案（全员共享规范）的推荐
建议做成共享 skill `workspace-hygiene`，写入：
1. 四层分类法（上表）+ "可从源头重抓=临时件"口诀。
2. **先提炼后删**纪律：删 raw 前核对未提炼对口信息。
3. 清理节奏：随完整检查顺手清 + 每周一次根扫。
4. 命名习惯预防：临时抓取统一放 `tmp/` 或带日期戳且用完即删；避免根目录散落 `_` 文件。
