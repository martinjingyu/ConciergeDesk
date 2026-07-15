"""Tool-facing layer over conciergedesk.staff -- NOT loaded by default.

Call register_staff_tools() to opt in. Exists so a future LLM-driven moderator can
autonomously decide to pull an existing staff member into a meeting or hire a new one;
today's deterministic orchestrators (e.g. Agent-Meeting's parallel_qa) only need the
plain Python API in conciergedesk/staff.py and don't need to register these.

staff_memory is scoped per-run via runtime["staff_memory_path"] (set through
GeneralAgent's extra_runtime constructor param) rather than a global override -- safe
across concurrent participant threads, each with their own runtime dict. staff_skill_*
follows the same pattern via runtime["staff_skills_dir"] -- each staff member only
ever gets its own private skills directory threaded in, never another's, so isolation
is structural rather than an audience-string convention like the global skill_manage
tool uses.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from ..md_entries import read_entries, write_entries
from .. import staff as staff_api
from .registry import json_result, registry

_SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


def _parse_skill_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    match = re.search(r"\n---\s*\n", text[3:])
    if not match:
        return {}, text
    end = match.start() + 3
    data = yaml.safe_load(text[3:end]) or {}
    body = text[match.end() + 3:]
    return (data if isinstance(data, dict) else {}), body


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


def _staff_skills_dir(runtime: dict) -> Path | None:
    path = runtime.get("staff_skills_dir")
    return Path(path) if path else None


def _staff_skill_list(args: dict, runtime: dict) -> str:
    root = _staff_skills_dir(runtime)
    if root is None:
        return json_result(success=False, error="No staff_skills_dir in runtime for this run")
    skills = []
    if root.exists():
        for skill_md in sorted(root.glob("*/SKILL.md")):
            frontmatter, _ = _parse_skill_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
            skills.append({
                "name": str(frontmatter.get("name") or skill_md.parent.name),
                "description": str(frontmatter.get("description") or "").strip(),
            })
    return json_result(success=True, skills=skills, count=len(skills))


def _staff_skill_view(args: dict, runtime: dict) -> str:
    root = _staff_skills_dir(runtime)
    if root is None:
        return json_result(success=False, error="No staff_skills_dir in runtime for this run")
    name = str(args.get("name") or "")
    skill_md = root / name / "SKILL.md"
    if not skill_md.is_file():
        return json_result(success=False, error=f"Private skill not found: {name}")
    content = skill_md.read_text(encoding="utf-8", errors="replace")
    return json_result(success=True, name=name, content=content)


def _staff_skill_save(args: dict, runtime: dict) -> str:
    root = _staff_skills_dir(runtime)
    if root is None:
        return json_result(success=False, error="No staff_skills_dir in runtime for this run")
    name = str(args.get("name") or "")
    if not name or not _SKILL_NAME_RE.match(name) or len(name) > 64:
        return json_result(success=False, error="name must be lowercase letters/numbers plus . _ -, starting with a letter or digit")
    description = str(args.get("description") or "").strip()
    if not description:
        return json_result(success=False, error="description is required")
    body = str(args.get("body") or "").strip()
    if not body:
        return json_result(success=False, error="body is required")

    frontmatter_text = yaml.safe_dump({"name": name, "description": description}, allow_unicode=True, sort_keys=False).strip()
    content = f"---\n{frontmatter_text}\n---\n{body}\n"
    skill_dir = root / name
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(content, encoding="utf-8")
    return json_result(success=True, message=f"Private skill '{name}' saved", path=str(skill_dir / "SKILL.md"))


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
        "staff_skill_list",
        {
            "description": "List your own private skills (name + description) -- yours only, no other staff member can see these.",
            "parameters": {"type": "object", "properties": {}},
        },
        _staff_skill_list,
    )
    registry.register(
        "staff_skill_view",
        {
            "description": "Read the full procedure of one of your own private skills, previously saved with staff_skill_save.",
            "parameters": {
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"],
            },
        },
        _staff_skill_view,
    )
    registry.register(
        "staff_skill_save",
        {
            "description": (
                "Save or update one of your own private, reusable skills -- procedural memory for a "
                "task class you handle repeatedly, visible and editable by you only (never shared "
                "with other staff members or the global skill library). Use this when you notice a "
                "pattern worth keeping for next time: a checklist, a format you settled on, a "
                "mistake to avoid. `name` must be lowercase/reusable/class-level (not a one-off "
                "date, company, or task name -- e.g. 'interview-prep-checklist', not "
                "'google-interview-notes'). `body` is the full procedure in your own words. Calling "
                "this again with the same name overwrites it -- read the existing one with "
                "staff_skill_view first if you're refining rather than replacing."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "body": {"type": "string"},
                },
                "required": ["name", "description", "body"],
            },
        },
        _staff_skill_save,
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
