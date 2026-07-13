# ConciergeDesk

This repo is a compact general-purpose tool-use agent framework. The core code lives in `conciergedesk/`.

It supports:

- LLM tool-call agent loop
- Browser tools with per-run isolated browser state
- Optional shared Chrome profile for retained login sessions
- File read/search/write/patch tools
- Terminal tool
- Persistent memory
- Local skill library
- Reusable role identities (definition + persistent memory + private workspace, `roles/<name>/`)
- Kanban task boards with sub-agent dispatch
- Meeting orchestration tools for moderator agents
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

## Run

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

## Project Layout

```text
conciergedesk/
  agent.py              # general tool-call loop, compaction, session save
  browser_profile.py    # shared/scratch browser profile management
  cli.py                # command-line entry point
  context.py            # rough token counting and LLM compaction
  kanban_watcher.py      # kanban pipeline-completion watcher
  llm.py                 # OpenAI-compatible client
  prompts.py             # general agent and self-review prompts
  roles.py                # role management (definition/memory/workspace per role)
  state.py                # session save/load helpers
  subprocess_worker.py    # background sub-agent/kanban-worker subprocess entry point
  tools/
    browser.py           # browser/search tools
    cli.js                # minimal Chrome CDP controller
    cdp.js                 # CDP helper
    compact.py             # compact_context tool
    files.py                # read/list/search/write/patch tools
    kanban.py               # kanban task board tools
    memory.py                # persistent memory tool
    meeting.py                # meeting orchestration tools for moderator agents
    registry.py                # tool registry
    respond.py                  # final response tool
    roles.py                     # role management tools (opt-in)
    skills.py                     # skill management tools
    subprocess_tools.py            # plan_subagent and plan_subllm tools
    terminal.py                     # terminal command tool
roles/                  # reusable role identities (DEFINITION.md + memory.md + workspace/)
skills/                 # reusable local skills
memories/               # persistent USER.md and MEMORY.md
sessions/               # saved conversations
reports/                # generated outputs
run_agent.py            # primary entry point
```

## Context And Memory

The agent keeps context lean by:

- compacting long conversation history with an LLM summary
- truncating older browser snapshots once newer snapshots arrive
- spilling oversized browser results to `sessions/.tool_cache/<session_id>/`
- preserving session JSON under `sessions/`

Use `memory` for stable preferences and project facts. Use `skills` for reusable task workflows, templates, scripts, and checklists.

Self-review runs in a background thread after the turn session is saved. The user-facing response returns immediately; any memory/skill improvements are handled afterward and recorded as `sessions/self_review_<session_id>.json`.

## Background Planning Tools

`plan_subagent` starts a backend general-agent subprocess from a `user_prompt`. It does not require a system prompt because it uses this repo's general agent prompt.

`plan_subllm` starts a backend model-only subprocess from `system_prompt` and `user_prompt`.

Both return immediately with a `cache_path`. The subprocess writes queued/running/completed/error status into that JSON file, plus the final result. Sub-agent runs also write live messages while they execute.

## History

Extracted from `Agent-Tutorial` (preserved separately, unchanged) as a leaner fork:
drops the self-modifying-code/guardian-restart subsystem (an agent patching its own
framework source and restarting the parent process to apply it) since that direction
was abandoned. Everything else -- kanban, meeting orchestration, roles, self-review --
carries over.
