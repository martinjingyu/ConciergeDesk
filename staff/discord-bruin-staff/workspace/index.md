# UCLA Bruin 客栈 Community Workspace

这个 workspace 用来放 Discord 社区可复用的信息，不放单个用户的私密对话历史。

## Knowledge Base Workflow

每次回答问题时，小二应该优先使用本地知识库：

1. 先查 `kb/index.md` 和相关 `kb/` 文件。
2. 判断条目的 `verified_at` / `expires_at` 是否仍然有效。
3. 本地没有、过期、不完整或来源不够可靠时，再用 web/search/PDF 工具查证。
4. 查到可靠信息后，更新或新建对应 KB 文件。
5. 最终回复里简短说明：使用了本地 KB、刚查证过外部来源，还是需要进一步核实。

## Files

- `kb/index.md`: KB 总索引，按主题链接到具体文件。
- `kb/courses/`: 课程、教授、workload、选课信息。
- `kb/deadlines/`: academic calendar、缴费、选课、drop deadline 等时效信息。
- `kb/community/`: 社区规则、验证流程、频道用途。
- `kb/life/`: 租房、交通、吃喝、生活经验。
- `kb/jobs/`: 实习、全职、内推、面经、求职资源。
- `post-index.md`: Discord forum 里值得复用的帖子链接索引。
- `reports/`: 较长整理或报告草稿。
- `admin-notes.md`: 管理员确认过的社区规则、频道用途、验证政策。

## KB Entry Format

每个可复用条目建议使用这个结构：

```markdown
# Title

- topic:
- source_url:
- verified_at: YYYY-MM-DD
- expires_at: YYYY-MM-DD
- confidence: high | medium | low
- freshness_rule:

## Summary

## Details

## Notes / Open Questions
```

## Freshness Rules

- Academic calendar、deadline、缴费、政策、校园活动：默认 7 天过期，除非来源本身是未来固定日期。
- 课程是否开课、授课老师、上课时间、quarter-level schedule：从 UCLA Schedule of Classes 等官方来源核实后，默认本 quarter 内有效。
- seat、waitlist、enrollment status 等实时容量信息：bot 不负责查询；直接说明查不了实时容量，请用户以 UCLA 官方选课系统为准。
- 课程 workload / 教授体验：180 天内可参考，但必须标注“经验信息”。
- 社区规则和验证流程：以 `admin-notes.md` 为准，直到掌柜更新。

## Operating Notes

- 公开频道可见内容可以沉淀为 FAQ 或索引。
- 入学证明、证件、邮箱验证码、申请材料等敏感信息不应写入这里。
- UCLA 政策、课程、截止日期等信息需要标注来源和核实日期。
