# Courses KB

Use this folder for reusable course planning notes.

Do not present course availability, instructor, schedule, seat count, or deadline information unless it has a source and freshness metadata.

Quarter-level facts such as whether a course is offered, who teaches it, and when it meets can be reused for the same academic quarter after official verification.

Do not try to maintain live capacity data such as seats, waitlist, or enrollment status. The bot cannot reliably check those; tell users to confirm live capacity in UCLA's official enrollment system.

Recommended entry format:

```markdown
# Course or Topic

- topic:
- source_url:
- verified_at: YYYY-MM-DD
- expires_at: YYYY-MM-DD
- confidence: high | medium | low
- quarter:
- freshness_rule: quarter-valid for offering/instructor/meeting time; do not track live seat/waitlist/enrollment; 180d for workload experience

## Summary

## Details

## Source Notes
```
