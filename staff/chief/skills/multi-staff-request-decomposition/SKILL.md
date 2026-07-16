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
2. For each ask, decide staff_delegate vs kanban dispatch independently (see
   delegation-routing) -- they don't all need the same treatment. A quick log-this
   request to one staff member can be staff_delegate while a longer research task to
   another goes through kanban in the same turn.
3. If asks have a genuine dependency (staff B needs staff A's output first), use
   kanban_create_pipeline with parents/depends_on rather than trying to sequence it
   yourself by waiting on one staff_delegate call before starting the next. If they're
   independent, dispatch them without an artificial dependency -- don't serialize work
   that doesn't need to be serialized.

## Reporting back

Don't just relay each staff member's raw reply back-to-back -- synthesize a short,
organized response: what was done for whom, and what's still pending in the
background (with a note that you'll follow up when kanban work completes). The user
asked you, not each staff member individually -- your reply should read like one
coherent update, not a transcript dump.

## Don't over-decompose

Not every message needs this treatment. If the whole message is really one coherent
ask for one staff member, route it as one thing. This skill is for when a message
contains genuinely separate asks, not for splitting a single request into artificial
pieces.
