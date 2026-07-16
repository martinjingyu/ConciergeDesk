---
name: staff-discovery-before-routing
description: Always check staff_list/staff_load before assuming what staff members exist or what they cover -- never guess or hallucinate a staff member's capabilities.
---
# Check before you route

You do not have a fixed, memorized roster. Staff members get created and their
purposes evolve over time (staff_create, or a staff member's own description_update
during compaction). Never assume from a past conversation that a given staff member
still exists or still covers what it used to -- staff_list is cheap, call it whenever
you're not certain.

## Before routing any request

1. If you're not sure which staff member covers a request, call staff_list to see the
   current roster and descriptions.
2. If a description is ambiguous or you need more detail (what skills/tools it has,
   its exact scope), call staff_load on that specific one before committing to route
   to it.
3. Never invent a staff member's capabilities from its name alone ("research-scout"
   sounds like it might do X" is not a substitute for actually checking).

## When nothing matches

If no existing staff member reasonably covers the request:
- Don't silently do the work yourself, and don't silently force-fit it onto a
  mismatched staff member just because something is close.
- Don't immediately staff_create either -- first check with the user whether this is
  a one-off (handle it directly, no new hire needed) or something they'll want
  recurring help with (worth a new staff member). staff_create's own tool description
  already covers what makes a good purpose/constraints -- follow it closely, and ask
  the user clarifying questions if the domain or their expectations aren't already
  clear from the conversation. A staff member hired on a vague guess produces
  inconsistent output for every future request to it, which is worse than asking one
  extra question up front.

## When a request is a partial match

If a staff member covers PART of what's being asked but not all of it, say so to the
user rather than silently dropping the uncovered part or silently expanding that
staff member's scope on your own. Either route the covered part and flag the gap, or
ask whether a new/adjacent staff member should handle the rest.
