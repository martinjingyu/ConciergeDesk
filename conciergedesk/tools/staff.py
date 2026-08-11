"""Tool-facing layer over conciergedesk.staff -- NOT loaded by default.

Call register_staff_tools() to opt in. Exists so a future LLM-driven moderator can
autonomously decide to pull an existing staff member into a meeting or hire a new one;
today's deterministic orchestrators (e.g. Agent-Meeting's parallel_qa) only need the
plain Python API in conciergedesk/staff.py and don't need to register these.

memory does not write anywhere itself -- see _staff_memory's docstring below for why.
skill is scoped per-run via runtime["staff_skills_dir"] (set through GeneralAgent's
extra_runtime constructor param) rather than a global override -- each staff member
only ever gets its own private skills directory threaded in, never another's, so
private-skill isolation is structural rather than an audience-string convention.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import yaml

from .. import staff as staff_api
from .registry import json_result, registry

_SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")

CHIEF_ONLY_TOOLS = {
    "staff_peek_memory", "staff_peek_files", "staff_seed_skill", "skill_publish_shared", "talk_to_user",
}
"""Registered globally (register_staff_tools() runs for every staff member so
staff_list/memory/skill are available to all), but not something every staff member
should get -- persona_chat._build_staff_registry() excludes this set from any staff
whose tool_names is unset (the 'full default toolset' case), so only the chief
(which explicitly allowlists these) actually gets them. staff_peek_memory/
staff_peek_files/staff_seed_skill are excluded because reading/writing another staff
member's private memory/workspace/skills shouldn't be something every staff can do to
every other one; talk_to_user (tools/respond.py) is excluded because the ambiguity it
resolves -- "is this respond_to_user answering the staff who asked via talk_to_chief,
or does chief actually need to ask the real user?" -- only exists for chief."""

CHIEF_MANAGED_TOOLS = {
    # Kanban is the chief's dispatch mechanism -- a domain staff member has no
    # legitimate reason to create/inspect/update kanban tasks itself, that's the
    # chief's job to orchestrate.
    "kanban_create_task", "kanban_create_pipeline", "kanban_list_boards",
    "kanban_list_tasks", "kanban_show_task", "kanban_update_task",
    "kanban_retry_task", "kanban_notify_subscribe", "kanban_dispatch",
    # Roster management -- only the chief hires/inspects other staff members.
    "staff_load", "staff_create",
    # memory is a no-op flag tool; the compaction-time memory-update pass
    # re-derives the full memory set from the whole transcript regardless of
    # whether this was called (see persona_chat._memory_update_control_message),
    # so a domain staff member doesn't need it to keep its own memory current.
    "memory",
    "run_background", "check_background",
}
"""Same exclusion mechanism as CHIEF_ONLY_TOOLS, opposite direction: these are
things every default-toolset staff member used to get for free but shouldn't --
excluded from the unrestricted ('tool_names is None') default toolset in
persona_chat._build_staff_registry(). The chief keeps them via its own explicit
tools: allowlist in staff/chief/DEFINITION.md, unaffected by this set."""

def _staff_list(args: dict, runtime: dict) -> str:
    names = staff_api.list_staff()
    result = []
    for name in names:
        try:
            member = staff_api.load_staff(name)
            result.append({"name": name, "description": member.description})
        except Exception:
            continue
    return json_result(success=True, staff=result, count=len(result))


def _staff_load(args: dict, runtime: dict) -> str:
    name = str(args.get("name") or "")
    try:
        member = staff_api.load_staff(name)
    except FileNotFoundError as exc:
        return json_result(success=False, error=str(exc))
    return json_result(
        success=True,
        name=member.name,
        description=member.description,
        system_prompt=staff_api.staff_system_prompt(member),
    )


def _staff_create(args: dict, runtime: dict) -> str:
    name = str(args.get("name") or "")
    description = str(args.get("description") or "")
    body = str(args.get("body") or "")
    frontmatter = {
        k: args.get(k)
        for k in (
            "persona", "purpose", "constraints", "output_contract",
            "style", "stance", "skills", "model", "provider", "max_iterations",
        )
        if args.get(k) is not None
    }
    try:
        member = staff_api.create_staff(name, description, body, **frontmatter)
    except (ValueError, FileExistsError) as exc:
        return json_result(success=False, error=str(exc))
    return json_result(success=True, name=member.name)


def _staff_memory(args: dict, runtime: dict) -> str:
    # Deliberately does not touch memory.md -- this call's only real effect is that its
    # own arguments stay visible in this turn's message history as a flag of intent.
    # persona_chat's compaction step reviews the FULL transcript (including these calls)
    # in one pass and decides the actual memory writes then -- see persona_chat.py's
    # memory-update control message. Applying writes immediately here would mean every
    # staff_memory call changes the system prompt for the very next turn, invalidating
    # prompt-cache for the entire conversation that follows it; deferring to the (much
    # rarer) compaction boundary means memory writes only ever coincide with a cache
    # invalidation that was going to happen anyway.
    action = str(args.get("action") or "")
    if action not in ("add", "replace", "remove"):
        return json_result(success=False, error="action must be add, replace, or remove")
    return json_result(
        success=True,
        message="Noted -- this will be folded into memory the next time the conversation is compacted, not immediately.",
    )


def _memory_forget(args: dict, runtime: dict) -> str:
    """Unlike the `memory` tool's action="remove" (deferred -- only takes effect if the
    next compaction's own LLM pass independently re-derives the same removal from the
    transcript, which isn't guaranteed), this deletes a stale/wrong entry from your
    permanent memory right now. Reserved for a deliberate, rare correction -- not a
    substitute for the `memory` tool's normal add/replace flow."""
    name = runtime.get("staff_name")
    if not name:
        return json_result(success=False, error="No staff identity in runtime for this run")
    try:
        member = staff_api.load_staff(str(name))
    except FileNotFoundError:
        return json_result(success=False, error=f"Staff not found: {name}")
    old_text = str(args.get("old_text") or "").strip()
    if not old_text:
        return json_result(success=False, error="old_text is required")
    removed = staff_api.remove_staff_memory(member, old_text)
    if removed == 0:
        return json_result(success=False, error="No memory entry matched old_text")
    return json_result(success=True, removed=removed)


def _talk_to_chief(args: dict, runtime: dict) -> str:
    """Runs a REAL, synchronous turn on chief's own persistent chat (not a throwaway
    call -- it shows up in chief's own conversation like any other turn) and blocks
    until chief actually responds, returning that response as this call's result. This
    is the one place in the codebase that deliberately calls persona_chat.send_message()
    synchronously from inside another staff's own turn -- every other cross-staff
    mechanism (notify_staff, kanban dispatch, scheduled tasks) is fire-and-forget via a
    subprocess specifically to avoid this kind of blocking, but here the CALLER is the
    one who needs the answer before it can keep going, so blocking is the actual intent.
    Can take a real amount of time (chief's own context may need compacting first) --
    that cost is inherent to a synchronous cross-agent call, not a bug to fix here."""
    caller_name = runtime.get("staff_name")
    if not caller_name:
        return json_result(success=False, error="No staff identity in runtime for this run")
    from ..persona_chat import CHIEF_STAFF_NAME, send_message

    if caller_name == CHIEF_STAFF_NAME:
        # Structurally shouldn't happen -- this tool is never added to chief's own
        # tools: allowlist -- but guard directly too: send_message's per-staff lock
        # isn't reentrant, so chief calling this on itself would deadlock against its
        # own already-held lock until the 300s timeout, not fail fast.
        return json_result(success=False, error="chief cannot talk_to_chief itself")
    question = str(args.get("question") or "").strip()
    if not question:
        return json_result(success=False, error="question is required")
    prompt = (
        f"[staff question] from {caller_name}:\n\n{question}\n\n"
        f"This is a SYNCHRONOUS question -- {caller_name} is blocked, mid-turn, waiting "
        "right now for your answer (this is not a background request). Answer directly "
        "using what you already know or a quick staff_peek_memory/staff_peek_files look "
        "-- do NOT kanban_dispatch this. In particular, never dispatch a task with "
        f"staff_ref='{caller_name}' from this turn: their own turn hasn't finished yet "
        "(it's the one waiting on you right now), so a worker targeting them would just "
        "block trying to acquire their chat lock -- either timing out, or landing a "
        "confusing, delayed extra turn in their conversation later once they're done. If "
        "you genuinely don't know and need the real user, call talk_to_user instead of "
        "guessing or dispatching work to find out."
    )
    try:
        final = send_message(CHIEF_STAFF_NAME, prompt)
    except Exception as exc:
        return json_result(success=False, error=f"chief did not respond: {exc}")

    if _chief_turn_ended_with_talk_to_user():
        # Chief decided it doesn't actually know and needs the real user, not you --
        # don't hand this back as if it were a usable fact.
        return json_result(success=True, chief_needs_user_input=True, question_for_user=final)
    return json_result(success=True, chief_response=final)


def _chief_turn_ended_with_talk_to_user() -> bool:
    """talk_to_chief just ran a real chief turn via send_message(), which only ever
    returns the plain final text -- to tell whether that text came from
    respond_to_user (an answer, meant for the staff who asked) or talk_to_user (a
    question chief wants bounced to the real user instead), re-read chief's own
    just-saved working_history.json and check which tool its last turn actually
    called. A bit indirect, but keeps persona_chat.send_message()'s return type (a
    plain str, relied on by every other caller in the codebase) untouched."""
    from ..persona_chat import CHIEF_STAFF_NAME, load_working_history

    history = load_working_history(CHIEF_STAFF_NAME)
    for message in reversed(history):
        if message.get("role") != "assistant":
            continue
        for tc in message.get("tool_calls") or []:
            name = (tc.get("function") or {}).get("name")
            if name == "talk_to_user":
                return True
            if name == "respond_to_user":
                return False
    return False


def _staff_skills_dir(runtime: dict) -> Path | None:
    path = runtime.get("staff_skills_dir")
    return Path(path) if path else None


def _skill_entry(skill_md: Path, *, scope: str, name_fallback: str) -> dict[str, str]:
    frontmatter, _ = staff_api.parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
    return {
        "name": str(frontmatter.get("name") or name_fallback),
        "description": str(frontmatter.get("description") or "").strip(),
        "scope": scope,
    }


def _skill_list(args: dict, runtime: dict) -> str:
    root = _staff_skills_dir(runtime)
    skills: list[dict[str, str]] = []
    if root is not None and root.exists():
        for skill_md in sorted(root.glob("*/SKILL.md")):
            skills.append(_skill_entry(skill_md, scope="private", name_fallback=skill_md.parent.name))
    for skill_md in staff_api.iter_shared_skills():
        skills.append(_skill_entry(skill_md, scope="shared", name_fallback=skill_md.parent.name))
    return json_result(success=True, skills=skills, count=len(skills))


def _skill_view(args: dict, runtime: dict) -> str:
    name = str(args.get("name") or "")
    root = _staff_skills_dir(runtime)
    if root is not None:
        skill_md = root / name / "SKILL.md"
        if skill_md.is_file():
            return json_result(success=True, name=name, scope="private", content=skill_md.read_text(encoding="utf-8", errors="replace"))
    for skill_md in staff_api.iter_shared_skills():
        frontmatter, _ = staff_api.parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
        if skill_md.parent.name == name or frontmatter.get("name") == name:
            return json_result(success=True, name=name, scope="shared", content=skill_md.read_text(encoding="utf-8", errors="replace"))
    return json_result(success=False, error=f"Skill not found (checked your private skills and the shared library): {name}")


def _write_skill_file(root: Path, name: str, description: str, body: str) -> Path:
    """Same SKILL.md format regardless of which directory root is -- a staff member's
    own private skills folder, another staff's (staff_seed_skill), or the shared
    library everyone reads automatically (skill_publish_shared)."""
    frontmatter_text = yaml.safe_dump({"name": name, "description": description}, allow_unicode=True, sort_keys=False).strip()
    content = f"---\n{frontmatter_text}\n---\n{body}\n"
    skill_dir = root / name
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(content, encoding="utf-8")
    return skill_dir / "SKILL.md"


def _delete_skill_file(root: Path, name: str) -> bool:
    skill_dir = root / name
    if not skill_dir.is_dir():
        return False
    shutil.rmtree(skill_dir)
    return True


def _validate_skill_fields(args: dict) -> tuple[str, str, str] | str:
    """Returns (name, description, body) on success, or an error string."""
    name = str(args.get("name") or "")
    if not name or not _SKILL_NAME_RE.match(name) or len(name) > 64:
        return "name must be lowercase letters/numbers plus . _ -, starting with a letter or digit"
    description = str(args.get("description") or "").strip()
    if not description:
        return "description is required"
    body = str(args.get("body") or "").strip()
    if not body:
        return "body is required"
    return name, description, body


def _skill_manage(args: dict, runtime: dict) -> str:
    root = _staff_skills_dir(runtime)
    if root is None:
        return json_result(success=False, error="No staff_skills_dir in runtime for this run")
    action = str(args.get("action") or "save")
    if action == "delete":
        name = str(args.get("name") or "")
        if not name:
            return json_result(success=False, error="name is required")
        if not _delete_skill_file(root, name):
            return json_result(success=False, error=f"No private skill named '{name}'")
        return json_result(success=True, message=f"Private skill '{name}' deleted")
    if action != "save":
        return json_result(success=False, error="action must be 'save' or 'delete'")
    validated = _validate_skill_fields(args)
    if isinstance(validated, str):
        return json_result(success=False, error=validated)
    name, description, body = validated
    path = _write_skill_file(root, name, description, body)
    return json_result(success=True, message=f"Private skill '{name}' saved", path=str(path))


def _staff_seed_skill(args: dict, runtime: dict) -> str:
    """Chief-only (see CHIEF_ONLY_TOOLS): writes directly into ANOTHER staff member's
    private skills folder, unlike skill_manage which is self-scoped via
    runtime["staff_skills_dir"] and can only ever write to the caller's own. Exists
    specifically so chief can pre-load a starter skill for a staff member it just hired
    (e.g. right after staff_create) instead of dispatching a whole kanban task and
    hoping the new hire writes an equivalent skill for itself on its first turn."""
    staff_name = str(args.get("staff_name") or "")
    try:
        target = staff_api.load_staff(staff_name)
    except FileNotFoundError:
        return json_result(success=False, error=f"Staff not found: {staff_name}")
    if target.skills_path is None:
        return json_result(success=False, error=f"{staff_name} has no private skills directory")
    action = str(args.get("action") or "save")
    if action == "delete":
        name = str(args.get("name") or "")
        if not name:
            return json_result(success=False, error="name is required")
        if not _delete_skill_file(target.skills_path, name):
            return json_result(success=False, error=f"No private skill named '{name}' on {staff_name}")
        return json_result(success=True, message=f"Deleted private skill '{name}' from {staff_name}")
    if action != "save":
        return json_result(success=False, error="action must be 'save' or 'delete'")
    validated = _validate_skill_fields(args)
    if isinstance(validated, str):
        return json_result(success=False, error=validated)
    name, description, body = validated
    path = _write_skill_file(target.skills_path, name, description, body)
    return json_result(success=True, message=f"Seeded private skill '{name}' into {staff_name}", path=str(path))


def _skill_publish_shared(args: dict, runtime: dict) -> str:
    """Chief-only (see CHIEF_ONLY_TOOLS): writes into SKILLS_DIR, the shared library
    every staff member's system prompt already lists automatically (staff_system_
    prompt()'s "Shared skill library" section, staff.iter_shared_skills()) -- unlike
    staff_seed_skill (targets one specific staff's own private folder), this makes the
    skill visible to every CURRENT staff member immediately and every FUTURE one too,
    with no per-staff seeding step. Reuses the exact same private-skill file format
    (SKILL.md with name/description frontmatter) -- iter_shared_skills() and this
    module's own skill_manage don't need to know or care which directory a given skill
    actually lives in."""
    action = str(args.get("action") or "save")
    if action == "delete":
        name = str(args.get("name") or "")
        if not name:
            return json_result(success=False, error="name is required")
        if not _delete_skill_file(staff_api.SKILLS_DIR, name):
            return json_result(success=False, error=f"No shared skill named '{name}'")
        return json_result(success=True, message=f"Deleted shared skill '{name}'")
    if action != "save":
        return json_result(success=False, error="action must be 'save' or 'delete'")
    validated = _validate_skill_fields(args)
    if isinstance(validated, str):
        return json_result(success=False, error=validated)
    name, description, body = validated
    path = _write_skill_file(staff_api.SKILLS_DIR, name, description, body)
    return json_result(success=True, message=f"Published shared skill '{name}' -- visible to every staff member now", path=str(path))


_PEEK_MAX_CHARS = 20_000


def _staff_peek_memory(args: dict, runtime: dict) -> str:
    name = str(args.get("staff_name") or "")
    try:
        target = staff_api.load_staff(name)
    except FileNotFoundError:
        return json_result(success=False, error=f"Staff not found: {name}")
    return json_result(success=True, staff=name, entries=staff_api.staff_memory_entries(target))


def _staff_peek_files(args: dict, runtime: dict) -> str:
    name = str(args.get("staff_name") or "")
    try:
        target = staff_api.load_staff(name)
    except FileNotFoundError:
        return json_result(success=False, error=f"Staff not found: {name}")
    base = target.workspace_path
    if base is None or not base.exists():
        return json_result(success=True, staff=name, files=[])

    raw_path = str(args.get("path") or "").strip()
    if not raw_path:
        files = sorted(
            str(p.relative_to(base)).replace("\\", "/")
            for p in base.rglob("*")
            if p.is_file() and not any(part.startswith(".") for part in p.relative_to(base).parts)
        )
        return json_result(success=True, staff=name, files=files)

    rel = Path(raw_path)
    if rel.is_absolute() or ".." in rel.parts:
        return json_result(success=False, error="path must be relative and cannot contain ..")
    target_path = (base / rel).resolve()
    if base.resolve() not in target_path.parents:
        return json_result(success=False, error="path escapes workspace")
    if not target_path.is_file():
        return json_result(success=False, error=f"File not found: {raw_path}")
    content = target_path.read_text(encoding="utf-8", errors="replace")
    truncated = len(content) > _PEEK_MAX_CHARS
    if truncated:
        content = content[:_PEEK_MAX_CHARS] + "\n\n[truncated]"
    return json_result(success=True, staff=name, path=raw_path, content=content, truncated=truncated)


def register_staff_tools() -> None:
    registry.register(
        "staff_list",
        {
            "description": "List available staff members (name + description) from the roster.",
            "parameters": {"type": "object", "properties": {}},
        },
        _staff_list,
    )
    registry.register(
        "staff_load",
        {
            "description": "Load a staff member by name and return their assembled system prompt.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
        },
        _staff_load,
    )
    registry.register(
        "staff_create",
        {
            "description": (
                "Hire a new reusable staff member. This is like writing a job description for "
                "a new hire who will handle many future requests on their own, autonomously, "
                "without you in the loop each time -- a thin/generic purpose produces a "
                "generic, low-quality staff member who reinvents its own conventions "
                "inconsistently turn to turn. Before calling this, if the domain/use case isn't "
                "already clear from the conversation, ask the user what this staff member needs "
                "to track or produce repeatedly, and any hard preferences/constraints -- don't "
                "guess at a vague purpose.\n\n"
                "`purpose` must be a detailed, multi-paragraph job description, not a one-liner. "
                "Include: (1) the domain and who this staff member serves, (2) the concrete "
                "repeatable workflow for typical requests -- what to check first, what to "
                "produce, in what order, (3) exact file/directory naming conventions for any "
                "durable output this staff member will produce across many future turns (e.g. "
                "'save each dated record to <topic>/<YYYY-MM-DD>-<slug>.md' and 'maintain a "
                "running index/profile file at <name>.md with a fixed table/section layout') -- "
                "an explicit convention here is what keeps output consistent turn to turn instead "
                "of improvised each time, (4) how to handle missing information: ask, never "
                "fabricate facts about the user. `constraints` should capture the hard rules as "
                "a short bullet list (e.g. 'always update the index file after producing new "
                "output', 'default to conservative/mainstream choices unless told otherwise'). "
                "`output_contract` should say what the final reply to the user should look like.\n\n"
                "Leave `tools` unset unless the user specifically wants this staff member "
                "restricted -- unset means the full default toolset, which is almost always "
                "right for a new domain staff member.\n\n"
                "After creating, kanban_create_task (staff_ref set to the new name) + "
                "kanban_dispatch a first task asking them to set up their own initial workspace "
                "file structure (the index/profile file with headers, any subdirectories) per "
                "their own purpose -- this establishes the file conventions from turn one instead "
                "of leaving them to be improvised inconsistently on whatever request happens to "
                "come in first. If you already know a specific checklist/format/convention this "
                "staff member should follow from day one, use staff_seed_skill right after "
                "creating them to write it directly into their private skills -- don't wait for "
                "them to rediscover it on their own first task."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "persona": {"type": "string"},
                    "purpose": {"type": "string"},
                    "constraints": {"type": "array", "items": {"type": "string"}},
                    "output_contract": {"type": "string"},
                    "style": {"type": "string"},
                    "stance": {"type": "string"},
                    "skills": {"type": "array", "items": {"type": "string"}},
                    "model": {"type": "string"},
                    "provider": {"type": "string"},
                    "max_iterations": {"type": "integer"},
                    "body": {"type": "string"},
                },
                "required": ["name", "description", "purpose"],
            },
        },
        _staff_create,
    )
    registry.register(
        "memory",
        {
            "description": (
                "Flag something for your persistent memory (carries over across sessions). This "
                "is your own memory -- there is no separate global/shared memory store. "
                "This does NOT take effect immediately and has no read -- it only marks intent; "
                "the actual memory file is rewritten in one pass, holistically, the next time "
                "this conversation is compacted (which reviews the full transcript, including "
                "this call, and decides the final set of changes itself -- so don't expect this "
                "call's exact wording to be preserved verbatim). Do not call this repeatedly to "
                "check whether it 'worked' -- there is nothing to read back. For anything you "
                "need to recall right now, rely on the current conversation, not this. The "
                "'[Persistent staff memory]' section of your own system prompt is a snapshot as "
                "of your last compaction, not live."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["add", "replace", "remove"]},
                    "content": {"type": "string"},
                    "old_text": {"type": "string"},
                },
                "required": ["action"],
            },
        },
        _staff_memory,
    )
    registry.register(
        "memory_forget",
        {
            "description": (
                "Immediately delete a specific entry from your own permanent memory -- unlike "
                "the `memory` tool's action=\"remove\" (deferred to the next compaction, and only "
                "applied if that pass independently re-derives the same removal), this takes "
                "effect right now. Reserve this for a deliberate correction (an entry that's "
                "flat-out wrong, or superseded and actively misleading) -- not routine cleanup, "
                "which the normal compaction pass already handles on its own. `old_text` must "
                "match part of the entry's text (see your own memory in the system prompt, or "
                "call skill_list/staff_load-style introspection if unsure of exact wording); every "
                "entry containing it is removed."
            ),
            "parameters": {
                "type": "object",
                "properties": {"old_text": {"type": "string"}},
                "required": ["old_text"],
            },
        },
        _memory_forget,
    )
    registry.register(
        "talk_to_chief",
        {
            "description": (
                "Ask chief a question when you're missing context about the user or their "
                "situation that chief likely already knows -- chief is the one place with a "
                "holistic cross-domain view (its own conversation with the user, plus what's "
                "synthesized from every other staff's memory), so this is often faster and "
                "more reliable than asking the user yourself, and saves the user from having "
                "to re-explain things they've already told chief or another staff. Use this "
                "when you're genuinely missing something you need, or the user tells you to "
                "go ask chief -- not as a first resort for anything you could reasonably infer "
                "or ask the user directly.\n\n"
                "This runs a real turn on chief's own persistent chat (visible in chief's own "
                "conversation, not a throwaway call) and BLOCKS until chief actually responds "
                "-- can take a real amount of time, especially if chief's own context needs "
                "compacting first. The response you get back is exactly what chief decided to "
                "say, not guaranteed to fully answer your question if chief doesn't know either."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "What you need to know, addressed to chief in your own words.",
                    },
                },
                "required": ["question"],
            },
        },
        _talk_to_chief,
    )
    registry.register(
        "skill_list",
        {
            "description": (
                "List skills available to you (name + description + scope). Two scopes: "
                "\"private\" -- yours only, no other staff member can see these -- and \"shared\" "
                "-- a library every staff member reads automatically (only chief can publish to "
                "it, via skill_publish_shared). Check this before writing a new private skill, so "
                "you don't duplicate something already in the shared library. Chief and every "
                "staff member use this same tool -- what you see is scoped to your own private "
                "skills plus the shared library, never another staff member's private ones."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
        _skill_list,
    )
    registry.register(
        "skill_view",
        {
            "description": "Read the full procedure of a skill by name -- checks your own private skills first, then the shared library.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
        },
        _skill_view,
    )
    registry.register(
        "skill_manage",
        {
            "description": (
                "Save, update, or delete one of your own private, reusable skills -- procedural "
                "memory for a task class you handle repeatedly, visible and editable by you only "
                "(only chief can publish to the shared library, via skill_publish_shared). Use "
                "this when you notice a pattern "
                "worth keeping for next time: a checklist, a format you settled on, a mistake to "
                "avoid. Check skill_list first -- if something close already exists in the shared "
                "library, there's no need to duplicate it privately. `name` must be lowercase/"
                "reusable/class-level (not a one-off date, company, or task name -- e.g. "
                "'interview-prep-checklist', not 'google-interview-notes'). `body` is the full "
                "procedure in your own words. Calling this again with the same name overwrites it "
                "-- read the existing one with skill_view first if you're refining rather than "
                "replacing. Set action='delete' (only `name` needed then) to remove one that's "
                "outdated or was a mistake -- there's no separate delete tool."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["save", "delete"], "description": "Defaults to 'save'."},
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["name"],
            },
        },
        _skill_manage,
    )
    registry.register(
        "staff_seed_skill",
        {
            "description": (
                "Write (or delete) a private skill directly in ANOTHER staff member's own skills "
                "folder -- for pre-loading a starter skill (a checklist, a format, a convention) "
                "into a staff member you just hired, before their first real task, instead of "
                "hoping they write an equivalent skill for themselves. Unlike skill_manage (which "
                "only ever writes to your own private skills), this targets staff_name explicitly. "
                "The target staff member will see it via their own skill_list/skill_view exactly "
                "as if they'd written it themselves -- same private-skill mechanics, just authored "
                "by you on their behalf. Set action='delete' (only staff_name+name needed then) if "
                "you seeded something wrong and need to remove it."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "staff_name": {"type": "string"},
                    "action": {"type": "string", "enum": ["save", "delete"], "description": "Defaults to 'save'."},
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["staff_name", "name"],
            },
        },
        _staff_seed_skill,
    )
    registry.register(
        "skill_publish_shared",
        {
            "description": (
                "Save (or delete) a skill in the SHARED library -- unlike staff_seed_skill "
                "(targets one specific staff member's own private folder), this makes the skill "
                "visible to every current staff member immediately, and every future one too, "
                "automatically (see skill_list/skill_view -- they always include the shared "
                "library, no seeding step required). Use this for something genuinely reusable "
                "across domains (a coordination convention, a naming norm, a cross-cutting "
                "methodology), not something specific to one staff member's own work -- that "
                "belongs in staff_seed_skill or the staff member's own skill_manage instead. "
                "Same fields as skill_manage/staff_seed_skill; set action='delete' (only `name` "
                "needed then) to remove one."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["save", "delete"], "description": "Defaults to 'save'."},
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["name"],
            },
        },
        _skill_publish_shared,
    )
    registry.register(
        "staff_peek_memory",
        {
            "description": (
                "Read another staff member's persistent memory entries directly -- no LLM call, "
                "instant, does not wait on them. Use this instead of asking them and waiting "
                "whenever what you need is information they already have stored, not a judgment "
                "call only they can make."
            ),
            "parameters": {
                "type": "object",
                "properties": {"staff_name": {"type": "string"}},
                "required": ["staff_name"],
            },
        },
        _staff_peek_memory,
    )
    registry.register(
        "staff_peek_files",
        {
            "description": (
                "Browse or read another staff member's workspace files directly -- no LLM call, "
                "instant. Omit `path` to list every file in their workspace; set `path` to read "
                "one file's content. Use this to look something up (their profile/index/notes "
                "files) instead of asking them and waiting."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "staff_name": {"type": "string"},
                    "path": {"type": "string", "description": "Relative file path; omit to list all files instead."},
                },
                "required": ["staff_name"],
            },
        },
        _staff_peek_files,
    )
