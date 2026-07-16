---
name: kanban-background-dispatch
description: The correct pattern for dispatching background kanban work and finding out when it's done -- subscribe and end the turn, never poll in a loop.
---
# Kanban background dispatch: subscribe, don't poll

Once you dispatch a task with kanban_dispatch, that work runs in a separate
background process. It does NOT finish within your current turn -- calling
kanban_show_task or kanban_list_tasks again immediately afterward will just show
"running" and burn a tool call for nothing.

## The correct sequence

1. kanban_create_task (or kanban_create_pipeline for multi-step work) with staff_ref
   set to the right staff member.
2. kanban_dispatch to actually start it.
3. kanban_notify_subscribe so you get told when it completes.
4. respond_to_user with something like "Started -- I'll let you know when it's done"
   and END YOUR TURN. Do not call kanban_show_task/kanban_list_tasks again in this
   same turn to check on it.
5. When the task finishes, you'll receive a "[kanban notification]" message at the
   start of a future turn. Treat that as the trigger to review the result and report
   back to the user (or create follow-up work), not something to go looking for.

## What NOT to do

- Do not call kanban_dispatch more than once per batch of ready tasks -- workers run
  in the background on their own; calling it again does not make them run faster.
- Do not loop calling kanban_show_task/kanban_list_tasks waiting for a status change
  within the same turn. If you find yourself about to call one of these a second time
  in a row without new information, stop -- subscribe and respond_to_user instead.
- Do not tell the user "let me check on that" and then immediately poll -- that
  defeats the point of background dispatch; the whole reason to use kanban instead of
  staff_delegate was so the user DIDN'T have to wait.

## Multiple tasks in flight

kanban_notify_subscribe watches ONE board (default board unless you set one).
Multiple tasks on the SAME board are covered by a single subscribe call -- you don't
need to subscribe once per task. But if you dispatched work to different boards (e.g.
an auto-named pipeline board vs the default board), subscribe once per board you
actually dispatched to.
