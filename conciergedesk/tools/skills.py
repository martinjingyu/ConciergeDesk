from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from ..paths import SKILLS_DIR
from .registry import json_result, registry

VALID_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9./._-]*$")
ALLOWED_SUBDIRS = {"references", "templates", "scripts", "assets"}
VALID_AUDIENCES = {
    "main",
    "kanban_worker",
    "tool_subagent",
    "meeting_moderator",
    "participant",
    "self_review",
    "all",
    "*",
}


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    match = re.search(r"\n---\s*\n", text[3:])
    if not match:
        return {}, text
    end = match.start() + 3
    data = yaml.safe_load(text[3:end]) or {}
    body = text[match.end() + 3 :]
    return data if isinstance(data, dict) else {}, body


def _iter_skill_files() -> list[Path]:
    if not SKILLS_DIR.exists():
        return []
    return sorted(SKILLS_DIR.rglob("SKILL.md"))


def _find_skill(name: str) -> Path | None:
    fallback: Path | None = None
    for skill_md in _iter_skill_files():
        if fallback is None and skill_md.parent.name == name:
            fallback = skill_md.parent
        try:
            frontmatter, _ = _parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
            if frontmatter.get("name") == name:
                return skill_md.parent
        except OSError:
            continue
    return fallback


def _audience_values(frontmatter: dict) -> set[str]:
    audience = frontmatter.get("audience")
    if isinstance(audience, list):
        return {str(item).strip() for item in audience if str(item).strip()}
    if audience:
        return {part.strip() for part in str(audience).split(",") if part.strip()}
    return set()


def _skill_visible_for_role(frontmatter: dict, runtime: dict) -> bool:
    # An explicit per-run skill allowlist (e.g. a staff member's own DEFINITION.md
    # `skills:` list, threaded in via GeneralAgent's extra_runtime -> runtime["staff_skills"])
    # bypasses the audience gate below -- it's an opt-in from the caller for this
    # specific run, not a change to the skill's own declared audience.
    name = str(frontmatter.get("name") or "")
    if name and name in (runtime.get("staff_skills") or ()):
        return True
    audiences = _audience_values(frontmatter)
    if not audiences or "all" in audiences or "*" in audiences:
        return True
    role = str(runtime.get("agent_role") or "main")
    return role in audiences


def _audience_display(frontmatter: dict) -> str | None:
    audiences = sorted(_audience_values(frontmatter))
    return ",".join(audiences) if audiences else None


def _touches_main_audience(frontmatter: dict) -> bool:
    audiences = _audience_values(frontmatter)
    return bool(audiences & {"main", "all", "*"})


def _can_modify_skill(frontmatter: dict, runtime: dict) -> bool:
    role = str(runtime.get("agent_role") or "main")
    return role == "main" or not _touches_main_audience(frontmatter)


def _deny_modify_message(name: str, runtime: dict) -> str:
    role = str(runtime.get("agent_role") or "main")
    return f"agent_role '{role}' cannot modify main-audience skill: {name}"


def _validate_skill_name(name: str) -> str | None:
    if not name:
        return "name is required"
    if len(name) > 64 or not VALID_NAME_RE.match(name):
        return "name must be lowercase letters/numbers plus . _ -, starting with a letter or digit"
    return None


def _validate_skill_content(content: str) -> str | None:
    if not content.strip():
        return "content cannot be empty"
    frontmatter, body = _parse_frontmatter(content)
    if not frontmatter:
        return "SKILL.md must start with YAML frontmatter"
    if "name" not in frontmatter or "description" not in frontmatter:
        return "frontmatter must include name and description"
    audiences = _audience_values(frontmatter)
    if not audiences:
        return "frontmatter must include audience; use one or more of: main, kanban_worker, tool_subagent, meeting_moderator, participant, self_review, all"
    invalid = sorted(audiences - VALID_AUDIENCES)
    if invalid:
        return f"frontmatter audience contains unknown role(s): {', '.join(invalid)}"
    if not body.strip():
        return "SKILL.md body cannot be empty"
    return None


def _safe_support_path(skill_dir: Path, file_path: str) -> Path:
    raw = Path(file_path)
    if raw.is_absolute() or ".." in raw.parts:
        raise ValueError("supporting file path must be relative and cannot contain ..")
    if not raw.parts or raw.parts[0] not in ALLOWED_SUBDIRS or len(raw.parts) < 2:
        raise ValueError(f"file_path must be under one of: {', '.join(sorted(ALLOWED_SUBDIRS))}")
    target = (skill_dir / raw).resolve()
    if skill_dir.resolve() not in target.parents:
        raise ValueError("file_path escapes skill directory")
    return target


def _skills_list(args: dict, runtime: dict) -> str:
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)
    category = args.get("category")
    skills: list[dict[str, str | None]] = []
    for skill_md in _iter_skill_files():
        try:
            text = skill_md.read_text(encoding="utf-8", errors="replace")
            frontmatter, body = _parse_frontmatter(text)
            name = str(frontmatter.get("name") or skill_md.parent.name)
            description = str(frontmatter.get("description") or "").strip()
            rel = skill_md.parent.relative_to(SKILLS_DIR)
            cat = rel.parts[0] if len(rel.parts) > 1 else None
            if category and cat != category:
                continue
            if not _skill_visible_for_role(frontmatter, runtime):
                continue
            audience_value = _audience_display(frontmatter)
            skills.append({
                "name": name,
                "description": description[:1024],
                "category": cat,
                "audience": audience_value,
            })
        except OSError:
            continue
    return json_result(success=True, skills=skills, count=len(skills))


def _skill_view(args: dict, runtime: dict) -> str:
    name = str(args.get("name") or "")
    skill_dir = _find_skill(name)
    if not skill_dir:
        return json_result(success=False, error=f"Skill not found: {name}")
    skill_md = skill_dir / "SKILL.md"
    frontmatter, _ = _parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
    if not _skill_visible_for_role(frontmatter, runtime):
        role = str(runtime.get("agent_role") or "main")
        audience = _audience_display(frontmatter) or "unspecified"
        return json_result(
            success=False,
            error=f"Skill not available for agent_role '{role}': {name}",
            audience=audience,
            agent_role=role,
        )
    file_path = args.get("file_path")
    target = _safe_support_path(skill_dir, file_path) if file_path else skill_dir / "SKILL.md"
    if not target.exists():
        return json_result(success=False, error=f"File not found: {file_path or 'SKILL.md'}")
    content = target.read_text(encoding="utf-8", errors="replace")
    linked_files = []
    if not file_path:
        for subdir in ALLOWED_SUBDIRS:
            root = skill_dir / subdir
            if root.exists():
                linked_files.extend(str(p.relative_to(skill_dir)) for p in root.rglob("*") if p.is_file())
    return json_result(success=True, name=name, path=str(target), content=content, linked_files=linked_files)


def _skill_manage(args: dict, runtime: dict) -> str:
    action = str(args.get("action") or "")
    name = str(args.get("name") or "")
    err = _validate_skill_name(name)
    if err:
        return json_result(success=False, error=err)

    if action == "create":
        content = str(args.get("content") or "")
        err = _validate_skill_content(content)
        if err:
            return json_result(success=False, error=err)
        frontmatter, _ = _parse_frontmatter(content)
        if not _can_modify_skill(frontmatter, runtime):
            return json_result(success=False, error=_deny_modify_message(name, runtime))
        if _find_skill(name):
            return json_result(success=False, error=f"Skill already exists: {name}")
        category = str(args.get("category") or "").strip()
        skill_dir = (SKILLS_DIR / category / name) if category else (SKILLS_DIR / name)
        skill_dir.mkdir(parents=True, exist_ok=True)
        (skill_dir / "SKILL.md").write_text(content, encoding="utf-8")
        return json_result(success=True, message=f"Skill '{name}' created", path=str(skill_dir))

    skill_dir = _find_skill(name)
    if not skill_dir:
        return json_result(success=False, error=f"Skill not found: {name}")
    skill_md = skill_dir / "SKILL.md"
    existing_frontmatter, _ = _parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
    if not _can_modify_skill(existing_frontmatter, runtime):
        return json_result(success=False, error=_deny_modify_message(name, runtime))

    if action == "edit":
        content = str(args.get("content") or "")
        err = _validate_skill_content(content)
        if err:
            return json_result(success=False, error=err)
        new_frontmatter, _ = _parse_frontmatter(content)
        if not _can_modify_skill(new_frontmatter, runtime):
            return json_result(success=False, error=_deny_modify_message(name, runtime))
        (skill_dir / "SKILL.md").write_text(content, encoding="utf-8")
        return json_result(success=True, message=f"Skill '{name}' updated")

    if action == "patch":
        file_path = args.get("file_path")
        target = _safe_support_path(skill_dir, file_path) if file_path else skill_dir / "SKILL.md"
        old = str(args.get("old_text") or "")
        new = args.get("new_text")
        if not old or new is None:
            return json_result(success=False, error="old_text and new_text are required")
        text = target.read_text(encoding="utf-8", errors="replace")
        count = text.count(old)
        replace_all = bool(args.get("replace_all"))
        if count != 1 and not replace_all:
            return json_result(success=False, error=f"Expected one match, found {count}")
        updated = text.replace(old, str(new), -1 if replace_all else 1)
        if target.name == "SKILL.md":
            err = _validate_skill_content(updated)
            if err:
                return json_result(success=False, error=err)
            new_frontmatter, _ = _parse_frontmatter(updated)
            if not _can_modify_skill(new_frontmatter, runtime):
                return json_result(success=False, error=_deny_modify_message(name, runtime))
        target.write_text(updated, encoding="utf-8")
        return json_result(success=True, message=f"Patched {target.name}", replacements=count if replace_all else 1)

    if action == "write_file":
        file_path = str(args.get("file_path") or "")
        content = args.get("file_content")
        if content is None:
            return json_result(success=False, error="file_content is required")
        target = _safe_support_path(skill_dir, file_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(content), encoding="utf-8")
        return json_result(success=True, message=f"Wrote {file_path}", path=str(target))

    if action == "remove_file":
        target = _safe_support_path(skill_dir, str(args.get("file_path") or ""))
        if target.exists():
            target.unlink()
        return json_result(success=True, message=f"Removed {target.name}")

    return json_result(success=False, error="action must be create, edit, patch, write_file, or remove_file")


registry.register(
    "skills_list",
    {
        "description": "List available skills with brief descriptions.",
        "parameters": {
            "type": "object",
            "properties": {"category": {"type": "string"}},
            "required": [],
        },
    },
    _skills_list,
)
registry.register(
    "skill_view",
    {
        "description": "Read a skill's SKILL.md or a supporting file such as references/source-priority.md.",
        "parameters": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "file_path": {"type": "string"}},
            "required": ["name"],
        },
    },
    _skill_view,
)
registry.register(
    "skill_manage",
    {
        "description": (
            "Create or update project-local skills, which are procedural memory for reusable task classes. "
            "Every SKILL.md must declare frontmatter audience with valid roles: main, kanban_worker, "
            "tool_subagent, meeting_moderator, participant, self_review, or all. "
            "Only agent_role=main may modify skills whose audience includes main, all, or *. "
            "Prefer improving existing skills over creating new ones. Use patch for small SKILL.md changes; "
            "use edit only for major full rewrites after reading the current skill. Use write_file for "
            "supporting files under references/, templates/, scripts/, or assets/. references/ is for detailed "
            "checklists, source patterns, examples, and session-derived reusable notes; templates/ is for reusable "
            "output formats; scripts/ is for repeatable commands or probes. If you add a supporting file, also "
            "patch SKILL.md with a short pointer so future runs know it exists. Create a new skill only when no "
            "existing umbrella skill fits, and make the name class-level and reusable, not a one-off school, URL, "
            "date, error string, report name, or transient task."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["create", "edit", "patch", "write_file", "remove_file"],
                    "description": "Use patch for targeted updates, write_file for supporting files, create only for a new reusable class-level skill.",
                },
                "name": {
                    "type": "string",
                    "description": "Skill name. Must be lowercase and class-level/reusable, not a one-off task or source name.",
                },
                "category": {
                    "type": "string",
                    "description": "Optional category for create, such as research or software-development.",
                },
                "content": {
                    "type": "string",
                    "description": "Full SKILL.md content with YAML frontmatter including name, description, and audience. Required for create/edit.",
                },
                "file_path": {
                    "type": "string",
                    "description": "Supporting file path under references/, templates/, scripts/, or assets/. For patch, omit to patch SKILL.md.",
                },
                "file_content": {
                    "type": "string",
                    "description": "Content for write_file. Keep it reusable and concise.",
                },
                "old_text": {
                    "type": "string",
                    "description": "Existing text to replace for patch. Include enough context to make the match unique.",
                },
                "new_text": {
                    "type": "string",
                    "description": "Replacement text for patch.",
                },
                "replace_all": {
                    "type": "boolean",
                    "default": False,
                    "description": "Replace all occurrences when patching; otherwise old_text must match exactly once.",
                },
            },
            "required": ["action", "name"],
        },
    },
    _skill_manage,
)
