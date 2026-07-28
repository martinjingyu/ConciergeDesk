# Discord Daily Brief Workspace

This workspace stores durable state for the "每日新闻活动要点" channel.

## Files

- `sources.md`: source list and notes.
- `sent-log.md`: sent summaries and deduplication notes.
- `daily/`: generated daily briefs.
- `calendar/`: important UCLA academic calendar dates.

## Rules

- Generate `daily/YYYY-MM-DD.md` on each run.
- Update `sent-log.md` after each sent brief.
- Public Discord content must be Simplified Chinese.
- Do not invent events or deadlines when sources are weak.
