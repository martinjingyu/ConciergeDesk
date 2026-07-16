---
name: multi-staff-request-decomposition
description: How to split a single user message that actually contains multiple distinct asks for different staff members, and how to report back coherently once they're all handled.
---
# Splitting requests across multiple staff members

Users often bundle unrelated asks into one message ("remind english-tutor to cover
irregular verbs this week, also ask research-scout what's trending in my area, and
log today's job application with na-job-search"). Treat these as N separate
delegations, not one blended request to whichever staff member seems closest.

## How to decompose

1. Identify each distinct ask and which staff member it belongs to. If a single ask
   genuinely spans two staff members' domains, that's a partial-match case -- see
   staff-discovery-before-routing.
2. For each ask, check whether it's actually just a lookup (staff_peek_memory/
   staff_peek_files answers it instantly, no dispatch needed) before reaching for
   kanban -- don't dispatch background work for something you could've just read.
3. For asks that need real work, dispatch each as its own kanban task in the same
   turn rather than doing them one at a time. If asks have a genuine dependency
   (staff B needs staff A's output first), use kanban_create_pipeline with
   parents/depends_on to encode that instead of manually sequencing anything
   yourself. If they're independent, dispatch them without an artificial dependency
   -- don't serialize work that doesn't need to be serialized.

## Reporting back

Don't just paste peek results or task ids back-to-back -- synthesize a short,
organized response: what you found/started for each ask, and what's still pending in
the background (with a note that you'll follow up when kanban work completes). The
user asked you, not each staff member individually -- your reply should read like
one coherent update, not a transcript dump.

## Don't over-decompose

Not every message needs this treatment. If the whole message is really one coherent
ask for one staff member, route it as one thing. This skill is for when a message
contains genuinely separate asks, not for splitting a single request into artificial
pieces.
