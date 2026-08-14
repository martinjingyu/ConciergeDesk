# Discord publication JSON contract

每次定时调研生成一个新的、不可变的 JSON 文件。Bot 只读取本目录顶层的 `*.json`，README 不会被发布。

```json
{
  "schema_version": 1,
  "publication_id": "academic-advisor:2026-08-17T0800:campus_news",
  "producer": "academic-advisor",
  "target": "campus_news",
  "status": "ready",
  "generated_at": "2026-08-17T08:00:00+08:00",
  "title": "本期标题",
  "items": [
    {
      "id": "稳定且在本文件内唯一的短标识",
      "title": "条目标题",
      "summary_zh": "1-3 句、适合公开 Discord 的简体中文摘要",
      "url": "https://官方来源链接",
      "source_name": "来源机构或公司",
      "date_text": "活动时间、发布日期或申请截止日期；未知可省略",
      "location": "地点或 Remote；未知可省略",
      "audiences": ["undergraduate", "masters"],
      "importance": "normal"
    }
  ]
}
```

规则：

- 必填：顶层全部字段，以及每个 item 的 `id/title/summary_zh/url/source_name/audiences/importance`。
- `target` 只能是本 Staff 指定的 `campus_news`；`importance` 只能是 `normal` 或 `high`。
- `audiences` 只能包含 `undergraduate`、`masters`、`all`。校园学术信息通常使用 all；仅在确有适用范围时细分。
- `publication_id` 必须全局唯一。一次新调研或追加发布必须建立新文件，不覆盖旧文件。
- 只能写纯 JSON，不要添加 Markdown code fence、注释、尾逗号或 JSON 前后的解释文字。
- 没有合格内容时保留完整顶层字段并写 `"items": []`。
- JSON 只包含公共信息；个人资料、私人计划、聊天内容和内部判断不得写入。

