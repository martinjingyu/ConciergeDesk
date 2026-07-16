"""Tool-facing layer over conciergedesk.staff -- NOT loaded by default.

Call register_staff_tools() to opt in. Exists so a future LLM-driven moderator can
autonomously decide to pull an existing staff member into a meeting or hire a new one;
today's deterministic orchestrators (e.g. Agent-Meeting's parallel_qa) only need the
plain Python API in conciergedesk/staff.py and don't need to register these.

staff_memory does not write anywhere itself -- see _staff_memory's docstring below for
why. staff_skill_* is scoped per-run via runtime["staff_skills_dir"] (set through
GeneralAgent's extra_runtime constructor param) rather than a global override -- each
staff member only ever gets its own private skills directory threaded in, never
another's, so isolation is structural rather than an audience-string convention like
the global skill_manage tool uses.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from .. import staff as staff_api
from .registry import json_result, registry

_SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")

CHIEF_ONLY_TOOLS = {"staff_peek_memory", "staff_peek_files"}
"""Registered globally (register_staff_tools() runs for every staff member so
staff_list/staff_memory/staff_skill_* are available to all), but reading another
staff member's private memory/workspace should not be something every staff member
can do to every other one -- persona_chat._build_staff_registry() excludes this set
from any staff whose tool_names is unset (the 'full default toolset' case), so only
the chief (which explicitly allowlists these) actually gets them."""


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
                "come in first."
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
            "description": (
                "Flag something for your persistent memory (carries over across sessions). "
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
