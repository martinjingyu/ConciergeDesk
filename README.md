# ConciergeDesk

ConciergeDesk is a personal multi-domain assistant: a chief Concierge plans your work
and dispatches it to a roster of persistent staff members, each specialized in one
life domain (job search, tutoring, image consulting, research, ...). The core agent
framework lives in `conciergedesk/`; the visual UI lives in
`conciergedesk/web/frontend/`.

It supports:

- LLM tool-call agent loop
- A staff roster: reusable, persistent agent identities (`staff/<name>/` — definition,
  memory, private workspace, private skill library, continuous chat history)
- A chief Concierge staff member that plans work and dispatches it to the right staff
  via Kanban, with read-only `staff_peek_*` tools for instant cross-staff lookups
  (no synchronous hand-off — nothing blocks the user waiting on another staff member)
- Continuous per-staff chat with bounded context: a small working history plus a full
  append-only archive, recoverable on demand via `search_conversation_history`/
  `read_conversation_at`
- Compaction-time memory updates: staff memory and chief's cross-domain
  `user_profile.md` are only rewritten when the conversation compacts, so routine
  turns keep reusing the provider's cached prompt prefix
- A web UI (Vite + React) with a village-map staff switcher, JRPG-style dialogue
  chat, a tabbed character sheet (stats/abilities/journal with a file browser), and a
  quest board for the chief's dispatched Kanban tasks
- Browser tools with per-run isolated browser state
- Optional shared Chrome profile for retained login sessions
- File read/search/write/patch tools
- Terminal tool
- Persistent global memory and a local skill library
- Kanban task boards with sub-agent dispatch
- Session save/resume
- Automatic context compaction and large-result spill-to-disk
- Background self-review for memory/skill improvements
- Background planning tools: sub-agent and sub-LLM subprocesses

## Setup

Install Python dependencies:

```powershell
pip install -r requirements.txt
```

Choose one provider.

DeepSeek API key mode:

```powershell
$env:AGENT_PROVIDER="deepseek"
$env:DEEPSEEK_API_KEY="your-key"
$env:DEEPSEEK_MODEL="deepseek-v4-flash"
$env:DEEPSEEK_THINKING="disabled"
```

Codex API mode:

```powershell
codex login
$env:AGENT_PROVIDER="codex"
$env:CODEX_MODEL="gpt-5.4"
```

Codex mode reads the OAuth access token from `%USERPROFILE%\.codex\auth.json` by default. You can override with:

```powershell
$env:CODEX_HOME="C:\path\to\.codex"
$env:CODEX_BASE_URL="https://chatgpt.com/backend-api/codex"
$env:CODEX_MAX_RETRIES="8"
$env:CODEX_RETRY_SLEEP="3.5"
```

Generic OpenAI-compatible mode also works:

```powershell
$env:AGENT_PROVIDER="openai"
$env:OPENAI_API_KEY="your-key"
$env:OPENAI_BASE_URL="https://api.openai.com/v1"
$env:OPENAI_MODEL="gpt-4o-mini"
```

Optional workspace override:

```powershell
$env:AGENT_WORKSPACE_ROOT="C:\Users\LX034\Code"
```

## Run: Web UI

```powershell
python .\run_agent.py web
```

Serves the built React app at `http://127.0.0.1:7855` (override with `--port`/`--host`).
The chief Concierge is auto-bootstrapped on first use. New staff are created through
the chief's chat (or `staff_create` directly) — there are no pre-baked staff members;
you define your own roster for your own domains.

First-time frontend build (only needed once, or after pulling frontend changes):

```powershell
cd conciergedesk\web\frontend
npm install
npm run build
```

`web/server.py` serves `conciergedesk/web/frontend/dist/` at `/`.

## Run: CLI

Single task:

```powershell
python .\run_agent.py "Use the browser to research X, then save a markdown report under reports/."
```

Provider/model can also be selected per command:

```powershell
python .\run_agent.py --provider deepseek --model deepseek-v4-flash "Do the task."
python .\run_agent.py --provider codex --model gpt-5.4 "Do the task."
```

Interactive chat:

```powershell
python .\run_agent.py --chat
```

Resume a saved session:

```powershell
python .\run_agent.py --resume 20260526_141013 "Continue from the last state and finish the report."
python .\run_agent.py --resume .\sessions\20260526_141013.json --chat
```

## Browser Session

The browser tool launches Chrome through the local CDP controller in `conciergedesk/tools/cli.js`.

Each Python process gets:

- its own CDP port
- its own `.agentbrowser/<pid>/refs.json`
- its own scratch profile when a shared profile exists

Prepare a reusable shared browser profile from your existing Chrome profile:

```powershell
python .\run_agent.py --setup-browser-profile
```

Or open a manual login session:

```powershell
python .\run_agent.py --login-browser
```

After login, close Chrome completely. Future agent runs copy `conciergedesk/.agentbrowser/profiles/shared` into a per-run scratch profile, so cookies are reused but the shared profile is not mutated during the run.

## Staff

Each staff member is a persistent identity under `staff/<name>/`:

```text
staff/<name>/
  DEFINITION.md      # frontmatter: description, persona/purpose/constraints/output_contract,
                      # optional skills/tools allowlist, optional model/provider
  memory.md           # persistent memory entries (§-delimited)
  skills/              # private, self-scoped skill library (staff_skill_save/staff_skill_view) --
                        # structurally isolated, never shared with other staff
  workspace/            # private working directory for this staff's file tools --
                         # a plain folder, so it's already a valid Obsidian vault
  chat/
    working_history.json  # small, bounded context sent to the LLM each turn
    archive.jsonl           # full append-only log, nothing ever discarded
```

A staff member is not a persona by default -- a purely functional identity ("you are
a thing that extracts risk factors") is just as valid as a personified one. Create one
via the chief's `staff_create` tool or `conciergedesk.staff.create_staff()` directly.

### Continuous chat without exposed sessions

`persona_chat.py` gives each staff member a chat that feels continuous (no visible
session boundaries) while keeping the LLM's context window bounded:

- Each turn appends to `working_history.json` and checks a token threshold.
- Once crossed, the middle of the history is archived verbatim to `archive.jsonl`,
  then **two LLM calls run concurrently**, sharing the identical prompt prefix and
  this staff's actual tool registry (so neither call invalidates the provider's
  cached prefix for no reason):
  - a **compaction** call producing a continuation checkpoint (replaces the archived
    middle with a short summary)
  - a **memory-update** call reviewing the full transcript and deciding the complete
    set of memory add/replace/remove operations in one holistic pass
- The `staff_memory` tool itself never writes anything directly -- calling it only
  leaves a visible signal in the transcript for the next memory-update pass to pick
  up. This means routine turns (which don't touch memory) keep reusing the same
  cached prompt prefix; only the (much rarer) compaction boundary ever changes it.
- Nothing is permanently lost: `search_conversation_history`/`read_conversation_at`
  recover anything archived away, on demand.

### The chief Concierge

`staff/chief/` is a regular staff member (auto-bootstrapped) with a fixed identity and
a wider tool allowlist: full Kanban dispatch, `staff_create`, and two read-only
lookup tools (`staff_peek_memory`/`staff_peek_files`) reserved for the chief alone --
excluded from every other staff member's default toolset by construction, not by
convention. There is no synchronous staff-to-staff hand-off tool: the chief either
reads another staff's stored information directly (instant, no LLM call) or dispatches
real work through Kanban (background, subscribe + notify, never blocks the user's
turn). At the chief's own compaction boundary, the memory-update pass additionally
gathers every other staff member's memory and synthesizes a cross-domain
`staff/chief/workspace/user_profile.md`.

## Project Layout

```text
conciergedesk/
  agent.py                # general tool-call loop, compaction, session save
  browser_profile.py       # shared/scratch browser profile management
  cli.py                    # command-line entry point
  context.py                 # rough token counting, LLM compaction, JSON-response parsing
  kanban_watcher.py            # kanban pipeline-completion watcher
  llm.py                         # OpenAI-compatible client
  persona_chat.py                 # continuous per-staff chat, compaction-time memory update
  prompts.py                       # general agent and self-review prompts (CLI/kanban-worker path)
  staff.py                          # staff roster: definition/memory/workspace/skills per staff
  state.py                          # session save/load helpers
  subprocess_worker.py               # background sub-agent/kanban-worker subprocess entry point
  tools/
    browser.py           # browser/search tools
    cli.js                # minimal Chrome CDP controller
    cdp.js                 # CDP helper
    compact.py              # compact_context tool
    files.py                 # read/list/search/write/patch tools
    kanban.py                 # kanban task board tools (staff_ref dispatch)
    memory.py                  # persistent global memory tool
    persona_chat_tools.py       # search_conversation_history / read_conversation_at
    registry.py                  # tool registry
    respond.py                    # final response tool
    staff.py                       # staff tools: list/load/create, memory flag, private
                                    # skills, chief-only staff_peek_*
    skills.py                       # global skill management tools
    subprocess_tools.py               # plan_subagent and plan_subllm tools
    terminal.py                        # terminal command tool
  web/
    server.py              # FastAPI app: staff/chat/kanban/session routes, serves the built UI
    frontend/               # Vite + React UI (village map, dialogue chat, character sheet,
                              # quest board, file browser)
staff/                  # the roster (DEFINITION.md + memory.md + workspace/ + skills/ + chat/ per staff)
skills/                 # reusable global skills
memories/               # persistent USER.md and MEMORY.md
sessions/               # saved conversations, kanban boards
reports/                # generated outputs
run_agent.py            # primary entry point
```

## Context And Memory

The agent keeps context lean by:

- compacting long conversation history with an LLM summary (concurrently with a
  memory-update pass for staff chats -- see "Continuous chat without exposed
  sessions" above)
- truncating older browser snapshots once newer snapshots arrive
- spilling oversized browser results to `sessions/.tool_cache/<session_id>/`
- preserving session JSON under `sessions/`

Use the global `memory` tool for stable preferences and project facts outside any
specific staff member's scope. Use `skills` for reusable task workflows, templates,
scripts, and checklists -- either the global library (`skills/`) or a staff member's
own private one (`staff/<name>/skills/`).

Self-review runs in a background thread after a CLI/kanban-worker turn session is
saved. The user-facing response returns immediately; any memory/skill improvements are
handled afterward and recorded as `sessions/self_review_<session_id>.json`.

## Background Planning Tools

`plan_subagent` starts a backend general-agent subprocess from a `user_prompt`. It does not require a system prompt because it uses this repo's general agent prompt.

`plan_subllm` starts a backend model-only subprocess from `system_prompt` and `user_prompt`.

Both return immediately with a `cache_path`. The subprocess writes queued/running/completed/error status into that JSON file, plus the final result. Sub-agent runs also write live messages while they execute.

## History

Extracted from `Agent-Tutorial` (preserved separately, unchanged) as a leaner fork:
drops the self-modifying-code/guardian-restart subsystem (an agent patching its own
framework source and restarting the parent process to apply it) since that direction
was abandoned.

The original `roles/` concept was renamed to `staff/` to match the product framing
(a chief Concierge managing a staff of domain specialists, not abstract "roles").
Meeting orchestration (moderator-run multi-participant discussions) was removed
entirely, along with the research-ideation Kanban pipeline that was built on top of
it. The web UI went through two parallel design explorations (a conventional
sidebar-and-chat layout, and the current village-map/dialogue-box/quest-board one)
before settling on the latter as the primary frontend.
