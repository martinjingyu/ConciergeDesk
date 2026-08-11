# 调研报告登记

临时专题调研报告按日期和主题归档于此。

| 日期 | 主题 | 文件 | 结论摘要 |
|---|---|---|---|
| 2026-08-11 | GitHub i-have-adhd 项目（对 staff skill 机制的借鉴） | [2026-08-11-github-i-have-adhd.md](2026-08-11-github-i-have-adhd.md) | 该项目是跨端 AI coding-agent skill（ADHD 友好输出）。价值在"skill 工程化"：①含可复现评测（evals：盲评+基线对比+5维加权rubric+隔离纪律），这是我们 staff skill 最缺的能力层；②10 条输出规则可提炼成通用输出基座；③disable-model-invocation+显式开关、跨端打包可参考。 |
| 2026-08-11 | actionable-output-style 基线vs候选评测 | [2026-08-11-actionable-output-style-评测.md](2026-08-11-actionable-output-style-评测.md) | 3真实场景盲评通过发布门：候选加权分(≥8.10)为基线(<3.70)2倍以上；最大亮点=安全case（破坏性操作先确认）让基线2→候选9。结论：保留作全员默认输出基座；局限=格式规范不替代内容正确性，且为单一模型人工盲评需正式钉模型复测。 |
