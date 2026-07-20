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
- One `memory` tool and one `skill_list`/`skill_view`/`skill_manage` tool set shared
  by chief and every staff member — each call is scoped to the caller's own memory
  and own private skills, plus read-only access to a shared, hand-curated skill
  library everyone can read but nobody can write to
- A web UI (Vite + React) with a village-map staff switcher, JRPG-style dialogue
  chat, a tabbed character sheet (stats/abilities/journal with a file browser), and a
  quest board for the chief's dispatched Kanban tasks
- Browser tools with per-run isolated browser state
- Optional shared Chrome profile for retained login sessions
- File read/search/write/patch tools
- Terminal tool
- Kanban task boards — every task runs inside a staff member's own persistent chat
  (`staff_ref` is required)
- Automatic context compaction and large-result spill-to-disk

## Setup: from a fresh machine

Prerequisites (Windows):

```powershell
winget install Python.Python.3.12 OpenJS.NodeJS.LTS Git.Git
```

Clone the repo, then run the bootstrap script from the repo root:

```powershell
git clone https://github.com/martinjingyu/ConciergeDesk
cd ConciergeDesk
powershell -ExecutionPolicy Bypass -File setup.ps1
```

`setup.ps1` installs Python dependencies (`requirements.txt`), copies `.env.example`
to `.env` if you don't have one yet, and builds the web frontend
(`npm install` + `npm run build` under `conciergedesk/web/frontend/`).

Then edit `.env` and set your API key. `.env` is loaded automatically
(`conciergedesk/env.py`) — no need to export shell variables. The default provider is
DeepSeek; only `DEEPSEEK_API_KEY` is required to get started:

```text
AGENT_PROVIDER=deepseek
DEEPSEEK_API_KEY=your-key
```

Codex mode reads the OAuth access token from `%USERPROFILE%\.codex\auth.json` after
`codex login` — set `AGENT_PROVIDER=codex` in `.env` instead, no key needed. Generic
OpenAI-compatible mode (`AGENT_PROVIDER=openai`) also works; see `.env.example` for
every field, including the optional `AGENT_WORKSPACE_ROOT` override.

All runtime data (`.env`, `staff/`, `sessions/`, `skills/`, `.agentbrowser/`) lives
next to the code by default (or next to the `.exe`, in a packaged build —
`conciergedesk/paths.py` detects `sys.frozen`). To point it somewhere else entirely
(e.g. a synced folder), set `AGENT_DATA_ROOT` as a real environment variable before
launching — not in `.env`, since `.env`'s own location is derived from this value:

```powershell
$env:AGENT_DATA_ROOT="D:\ConciergeDeskData"
python .\run_agent.py
```

Browser tools (`browser_navigate`, `google_search`, ...) need the `agent_browser`
package, not on PyPI — install it from source:

```powershell
git clone https://github.com/martinjingyu/AgentBrowser ..\AgentBrowser
pip install -e ..\AgentBrowser
```

It's entirely optional — without it, every other tool still works, browser tools just
don't get registered.

## Run: Web UI

```powershell
python .\run_agent.py
```

Serves the built React app at `http://127.0.0.1:7855` (override with `--port`/`--host`).
The chief Concierge is auto-bootstrapped on first use. New staff are created through
the chief's chat (or `staff_create` directly) — there are no pre-baked staff members;
you define your own roster for your own domains.

`setup.ps1` already builds the frontend once; rebuild manually after pulling frontend
changes:

```powershell
cd conciergedesk\web\frontend
npm install
npm run build
```

`web/server.py` serves `conciergedesk/web/frontend/dist/` at `/`.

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

After login, close Chrome completely. Future agent runs copy `.agentbrowser/profiles/shared` into a per-run scratch profile, so cookies are reused but the shared profile is not mutated during the run.

## Staff

Each staff member is a persistent identity under `staff/<name>/`:

```text
staff/<name>/
  DEFINITION.md      # frontmatter: description, persona/purpose/constraints/output_contract,
                      # optional skills/tools allowlist, optional model/provider
  memory.md           # persistent memory entries (§-delimited)
  skills/              # private, self-scoped skills (read/written via skill_manage/skill_view) --
                        # structurally isolated, never shared with other staff. Chief and every
                        # staff member also get read-only access to a shared skill library
                        # (skills/ at the project root, hand-curated, not writable through any tool)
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
- The `memory` tool itself never writes anything directly -- calling it only
  leaves a visible signal in the transcript for the next memory-update pass to pick
  up. This means routine turns (which don't touch memory) keep reusing the same
  cached prompt prefix; only the (much rarer) compaction boundary ever changes it.
- Nothing is permanently lost: `search_conversation_history`/`read_conversation_at`
  recover anything archived away, on demand.

### The chief Concierge

`staff/chief/` is a regular staff member (auto-bootstrapped) with a fixed identity and
a wider tool allowlist: full Kanban dispatch, `staff_load`/`staff_create`, and two
read-only lookup tools (`staff_peek_memory`/`staff_peek_files`) reserved for the chief
alone -- excluded from every other staff member's default toolset by construction, not
by convention. `memory` and `skill_list`/`skill_view`/`skill_manage` are not
chief-exclusive -- every staff member gets them, each scoped to their own memory and
own private skills. There is no synchronous staff-to-staff hand-off tool: the chief
either reads another staff's stored information directly (instant, no LLM call) or
dispatches real work through Kanban (background, subscribe + notify, never blocks the
user's turn). At the chief's own compaction boundary, the memory-update pass
additionally gathers every other staff member's memory and synthesizes a cross-domain
`staff/chief/workspace/user_profile.md`.

## Project Layout

```text
conciergedesk/
  agent.py                # general tool-call loop, compaction, session save
  bootstrap_data/           # chief's private skills, seeded into staff/chief/skills/ the
                            # first time chief is created (staff/ itself is untracked/
                            # regenerated on main, see .gitattributes) -- persona_chat's
                            # ensure_chief_staff()
  browser_profile.py       # shared/scratch browser profile management
  context.py                 # rough token counting, LLM compaction, JSON-response parsing
  llm.py                       # OpenAI-compatible client
  persona_chat.py                # continuous per-staff chat, compaction-time memory update
  prompts.py                       # system prompt for the legacy non-staff /api/chat path
  staff.py                          # staff roster: definition/memory/workspace/skills per staff
  state.py                          # session save/load helpers
  subprocess_worker.py               # kanban task subprocess entry point (staff_ref only)
  tools/
    browser.py           # browser/search tools
    cli.js                # minimal Chrome CDP controller
    cdp.js                 # CDP helper
    compact.py              # compact_context tool
    files.py                 # read/list/search/write/patch tools
    kanban.py                 # kanban task board tools (staff_ref required)
    persona_chat_tools.py       # search_conversation_history / read_conversation_at
    registry.py                  # tool registry
    respond.py                    # final response tool
    staff.py                       # staff tools: list/load/create, memory (no-op flag),
                                    # skill_list/skill_view/skill_manage (private + shared
                                    # read-only), chief-only staff_peek_*
    terminal.py                        # terminal command tool
  web/
    server.py              # FastAPI app: staff/chat/kanban/session routes, serves the built UI
    frontend/               # Vite + React UI (village map, dialogue chat, character sheet,
                              # quest board, file browser)
staff/                  # the roster (DEFINITION.md + memory.md + workspace/ + skills/ + chat/ per staff)
skills/                 # shared, hand-curated skill library -- read-only through any tool.
                        # Tracked here directly (this IS the canonical copy); also the
                        # seed a fresh PROJECT_ROOT (AGENT_DATA_ROOT override, or a
                        # packaged build) copies from on first run, see paths.py
sessions/               # saved conversations, kanban boards
reports/                # generated outputs
run_agent.py            # entry point: web UI + browser profile setup
```

## Context And Memory

The agent keeps context lean by:

- compacting long conversation history with an LLM summary (concurrently with a
  memory-update pass for staff chats -- see "Continuous chat without exposed
  sessions" above)
- truncating older browser snapshots once newer snapshots arrive
- spilling oversized browser results to `sessions/.tool_cache/<session_id>/`
- preserving session JSON under `sessions/`

Use `memory` for durable facts scoped to whoever is calling it (chief or a domain
staff member -- there is no separate global memory store). Use `skill_list`/
`skill_view`/`skill_manage` for reusable task workflows, templates, and checklists --
each call is scoped to the caller's own private skills plus the shared, read-only
library at `skills/`.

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

Once the staff system covered every real use case, the CLI (`cli.py`), interactive
`ChatSession`, background self-review, and the generic non-staff Kanban/`tool_subagent`
worker path were all removed -- every task now runs inside a staff member's own
persistent chat (`staff_ref` is required on every Kanban task), and `memory`/
`skill_list`/`skill_view`/`skill_manage` are single tool sets shared by chief and
every staff member instead of separate global and per-staff versions.
