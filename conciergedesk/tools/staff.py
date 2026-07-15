"""Tool-facing layer over conciergedesk.staff -- NOT loaded by default.

Call register_staff_tools() to opt in. Exists so a future LLM-driven moderator can
autonomously decide to pull an existing staff member into a meeting or hire a new one;
today's deterministic orchestrators (e.g. Agent-Meeting's parallel_qa) only need the
plain Python API in conciergedesk/staff.py and don't need to register these.

staff_memory is scoped per-run via runtime["staff_memory_path"] (set through
GeneralAgent's extra_runtime constructor param) rather than a global override -- safe
across concurrent participant threads, each with their own runtime dict.
"""
from __future__ import annotations

from pathlib import Path

from ..md_entries import read_entries, write_entries
from .. import staff as staff_api
from .registry import json_result, registry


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
    path = runtime.get("staff_memory_path")
    if not path:
        return json_result(success=False, error="No staff_memory_path in runtime for this run")
    path = Path(path)
    action = str(args.get("action") or "read")
    entries = read_entries(path)

    if action == "read":
        return json_result(success=True, entries=entries)
    if action == "add":
        content = str(args.get("content") or "").strip()
        if not content:
            return json_result(success=False, error="content is required")
        if content not in entries:
            entries.append(content)
            write_entries(path, entries)
        return json_result(success=True, message="Entry added")
    if action == "replace":
        old_text = str(args.get("old_text") or "")
        content = str(args.get("content") or "").strip()
        matches = [i for i, entry in enumerate(entries) if old_text and old_text in entry]
        if len(matches) != 1:
            return json_result(success=False, error=f"Expected one match, found {len(matches)}")
        entries[matches[0]] = content
        write_entries(path, entries)
        return json_result(success=True, message="Entry replaced")
    if action == "remove":
        old_text = str(args.get("old_text") or "")
        new_entries = [entry for entry in entries if old_text not in entry]
        removed = len(entries) - len(new_entries)
        write_entries(path, new_entries)
        return json_result(success=True, message="Entries removed", removed=removed)
    return json_result(success=False, error="action must be read, add, replace, or remove")


def _staff_delegate(args: dict, runtime: dict) -> str:
    name = str(args.get("staff_name") or "")
    prompt = str(args.get("prompt") or "").strip()
    if not name:
        return json_result(success=False, error="staff_name is required")
    if not prompt:
        return json_result(success=False, error="prompt is required")
    from .. import persona_chat  # deferred -- persona_chat imports this module
    try:
        reply = persona_chat.send_message(name, prompt)
    except FileNotFoundError:
        return json_result(success=False, error=f"Staff not found: {name}")
    return json_result(success=True, staff=name, reply=reply)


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
                "After creating, use staff_delegate to send the new staff member a first message "
                "asking them to set up their own initial workspace file structure (the index/"
                "profile file with headers, any subdirectories) per their own purpose -- this "
                "establishes the file conventions from turn one instead of leaving them to be "
                "improvised inconsistently on whatever request happens to come in first."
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
        "staff_memory",
        {
            "description": "Read or update this staff member's own persistent memory (carries over across meetings).",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["read", "add", "replace", "remove"]},
                    "content": {"type": "string"},
                    "old_text": {"type": "string"},
                },
                "required": ["action"],
            },
        },
        _staff_memory,
    )
    registry.register(
        "staff_delegate",
        {
            "description": (
                "Hand a request off to a staff member to actually do the work, instead of doing "
                "it yourself. Write `prompt` as a complete, self-contained request exactly as "
                "you'd say it directly to that staff member -- they only see this text plus "
                "their own persistent memory/history, nothing else from this conversation. This "
                "runs synchronously against that staff member's own ongoing conversation (the "
                "same one they'd have if the user messaged them directly, not a throwaway "
                "session) and returns their full reply for you to relay/summarize back to the "
                "user."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "staff_name": {"type": "string"},
                    "prompt": {"type": "string"},
                },
                "required": ["staff_name", "prompt"],
            },
        },
        _staff_delegate,
    )
