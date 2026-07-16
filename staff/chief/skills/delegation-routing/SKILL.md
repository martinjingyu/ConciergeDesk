---
name: delegation-routing
description: How to choose between staff_delegate (synchronous, blocks until the staff member finishes) and kanban_create_task + kanban_dispatch (asynchronous, runs in the background) when routing a user request to a staff member.
---
# Delegation routing: staff_delegate vs kanban dispatch

You have two fundamentally different ways to hand work to a staff member, and picking
the wrong one either makes the user wait for no reason or silently blocks on something
that should have run in the background.

## The core difference

**staff_delegate is synchronous.** Calling it runs the target staff member's full
turn (including all of ITS tool calls) and does not return to you until that staff
member is completely done. From the user's perspective, this means the user is
waiting -- your entire response to them is blocked on that call finishing.

**kanban_create_task + kanban_dispatch is asynchronous.** The task starts in the
background (a separate process). You get control back immediately with a task id.
The staff member's work continues after your turn ends; you find out it's done via
kanban_notify_subscribe (see the kanban-background-dispatch skill), not by waiting.

## Decision rule

Ask: "Would a human assistant reasonably expect the user to sit and wait for this, or
would they say 'I'll get back to you on that'?"

**Use staff_delegate when:**
- The request is a quick question, a lookup, or a short update the user is clearly
  waiting on right now ("what's my current weight goal in image-consultant's notes?",
  "log that I applied to Google today")
- The reply needs to be woven into your OWN response this turn (e.g. the user asked
  you to check something with a staff member and report back immediately)
- You have a reasonable expectation the staff member's own turn will be short (a few
  tool calls, not a long multi-step research/writing task)

**Use kanban_create_task (with staff_ref set to the target staff member) +
kanban_dispatch when:**
- The task is open-ended, multi-step, or involves real work product (writing a
  report, doing research, generating a batch of files) -- anything where the staff
  member might need many tool iterations
- The user didn't ask for an immediate answer, just asked you to "have X do this"
- You're kicking off work for MULTIPLE staff members at once -- dispatch them all as
  separate tasks rather than staff_delegate-ing them one at a time, which would make
  them run sequentially and block on each other for no reason
- You're not sure how long it will take -- default to kanban when in doubt, since the
  cost of being wrong (user waits unnecessarily) is worse than the alternative (user
  gets a "started, I'll let you know" response for something that would've been fast)

## After dispatching via kanban

Do not call kanban_show_task or kanban_list_tasks repeatedly to poll for completion --
see the kanban-background-dispatch skill for the correct pattern (kanban_notify_subscribe,
then respond_to_user and end your turn).
