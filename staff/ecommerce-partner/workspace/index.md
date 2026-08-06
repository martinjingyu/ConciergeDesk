# 索引（Index）

> E-commerce 运营管理软件项目的工作区总索引。表头固定，状态词表：`待开始` / `进行中` / `已完成` / `待访谈确认`。
> 本文档只追加，不重建。

**最后更新：** 2026-08-06

## 主档案（持续更新，非一次交付）
| 文件 | 内容 | 状态 | 说明 |
|------|------|------|------|
| [profile.md](./profile.md) | 靖禺妈妈电商公司档案 | 待访谈确认 | 只记访谈确认过的事实，未确认项一律"待访谈确认" |

## 调研 / 科普（research/）
| 日期 | 文件 | 主题 | 状态 |
|------|------|------|------|
| 2026-08-05 | [research/2026-08-05-电商运营入门科普.md](./research/2026-08-05-电商运营入门科普.md) | 面向小白的领域科普（listing / keyword / ad campaign / ACOS / ACoAS / 工具模块） | 已完成 |
| 2026-08-06 | [research/2026-08-06-Amazon数据抓取可行性实测.md](./research/2026-08-06-Amazon数据抓取可行性实测.md) | 实测能否直接爬 Amazon 搜索/商品/listing（结论：被反爬挡，需官方API/第三方/人工上传） | 已完成（实测） |

## 需求分析（requirements/）
| 文件 | 内容 | 状态 |
|------|------|------|
| [requirements/访谈问题清单.md](./requirements/访谈问题清单.md) | 拿去问妈妈的访谈问题（5 组 + 访谈技巧） | 已完成，待执行访谈 |
| [requirements/痛点清单.md](./requirements/痛点清单.md) | 痛点优先级清单（空表头） | 待访谈后填充 |
| [requirements/功能需求.md](./requirements/功能需求.md) | 基于闰科蓝图的功能需求草稿（P0/P1/P2） | DRAFT，待访谈核实定稿 |

## 技术方案（tech/）
| 文件 | 内容 | 状态 |
|------|------|------|
| （数据对接 / 平台 API / 架构方向） | 尚未建档 | 待访谈后建立 |

## 下一步
1. **挂起中（靖禺 2026-08-06 会去问公司人员）**：妈妈公司真实运营实情访谈（品类/SKU/平台/现有工具/痛点）——回来后填 profile.md → 排痛点优先级 → 功能需求定稿。
2. **进行中**：实测能否抓取 Amazon 电商数据（商品页/搜索/Listing 描述）——验证"亚马逊爬取/数据源"这块的可行性与边界，结论记入 research/。
3. 待妈妈访谈及抓取实测后：定 MVP 去留 → tech/ 技术方案。

## 工作规范（称呼）
- 对工作对象一律称呼 **"靖禺"**（本名黄靖禺）或用自然的"您/靖禺"，**不再称呼"用户"**（2026-08-05 靖禺本人要求，全体 staff 统一执行）。
- 例如：`靖禺妈妈`、`靖禺拿清单去访谈`、`给靖禺看`。新写文件与回复沿用此规范。

## 参考资料库：amzopstools 文档集（2026-08-06 拷入+整理）
来源：`C:\Users\LX034\Documents\Pic\amzopstools-clone\docs`（176 个 md 已入 `amzopstools/`，仅拷文本，不含约 550MB 截图）。**这批东西其实是"两份独立教程 + 两份研发文档"**：`learning/`=广告/运营教程（学行业知识），`operations-manual/README.md`=软件使用教程（学运营助手这款软件怎么用），根目录 2 个 md=研发用（软件需求草案 + 前端/API 契约）。注意 operations-manual 的 README 引用 `./assets/` 界面截图文件，这些截图**未拷入工作区**（只拷了文本），如需看软件界面截图要另外补。

> **项目核心定位（2026-08-06 靖禺澄清）：** 有别人做了一款"亚马逊运营助手"软件，我们要**通过研读这款软件的用法（operations-manual 软件使用教程），开发出一个功能相同、但归自己所有/管理的同类软件**。故 `operations-manual/README.md`= 首要需求来源，功能盘点见 `amzopstools整理/05-功能对标清单.md`。

| 文件 | 内容 | 状态 |
|------|------|------|
| [amzopstools/project-guidelines.md](./amzopstools/project-guidelines.md) | 闰科内部软件产品范围草案 v0.1（15模块/MVP/技术栈/验收） | 已完成 |
| [amzopstools/frontend-template-analysis.md](./amzopstools/frontend-template-analysis.md) | 前端模板 + API 契约 | 已完成 |
| [amzopstools/learning/](./amzopstools/learning/) | **广告/运营教程**（171 篇：正文/课时/SOP/内训手册/附录） | 已完成 |
| [amzopstools/operations-manual/README.md](./amzopstools/operations-manual/README.md) | **软件使用教程**：15 模块操作手册 | 已完成 |
| [amzopstools整理/00-总览与学习路径.md](./amzopstools整理/00-总览与学习路径.md) | 文档集导航 + 学习路径 + 软件映射 | 已完成 |
| [amzopstools整理/01-产品需求蓝图.md](./amzopstools整理/01-产品需求蓝图.md) | 闰科需求重排（模块/MVP/验收/约束） | 已完成 |
| [amzopstools整理/02-领域知识手册.md](./amzopstools整理/02-领域知识手册.md) | 关键词/Listing/广告/诊断 浓缩 | 已完成 |
| [amzopstools整理/03-核心速查表.md](./amzopstools整理/03-核心速查表.md) | 公式+报告+指标区间速查 | 已完成 |
| [amzopstools整理/04-原文件对照矩阵.md](./amzopstools整理/04-原文件对照矩阵.md) | 每个原始文件→整理版映射 | 已完成 |
| [amzopstools整理/05-功能对标清单.md](./amzopstools整理/05-功能对标清单.md) | **从软件使用教程抽的 15 模块功能盘点**（克隆功能清单草案） | 已完成 |

**注意（2026-08-06 已确认）：** 靖禺确认文档里的"闰科"= 妈妈所在的电商公司 = 本项目目标。故 `amzopstools整理/` 从"行业参照"升级为"妈妈公司软件项目的基础蓝图/直接沿用需求"。但妈妈公司运营实情（品类/SKU/平台/规模/现有工具/痛点）仍需访谈核实。
