"""Role management: reusable agent identities stored as roles/<name>/ folders.

A role is NOT a persona by default -- DEFINITION.md's frontmatter fields are all
optional except name/description, so a purely functional agent ("you are a thing that
extracts risk factors") is just as valid as a personified one ("you are Jordan, a
jaded VC"). See DEFINITION.md schema in role_system_prompt()'s field order below.

Storage root is roles_root() (paths.py) -- override with set_roles_root() so an
embedding project (e.g. Agent-Meeting) keeps its own private role library instead of
writing into this package's own roles/ directory.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .md_entries import read_entries, write_entries
from .paths import roles_root
from .tools.skills import _find_skill

VALID_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")

# Order controls how role_system_prompt() renders the assembled prompt.
_PROMPT_FIELDS: list[tuple[str, str]] = [
    ("persona", ""),
    ("purpose", "Purpose"),
    ("output_contract", "Output contract"),
    ("style", "Style"),
    ("stance", "Stance toward other participants"),
]


@dataclass
class RoleDefinition:
    name: str
    frontmatter: dict[str, Any] = field(default_factory=dict)
    body: str = ""
    memory_path: Path | None = None
    workspace_path: Path | None = None
    """Private, persistent (carries across meetings, like memory_path) working
    directory for this role's file/terminal tool use -- callers should pass this as
    GeneralAgent's workspace_root= so this role's files never land in another role's
    or the shared default workspace."""

    @property
    def description(self) -> str:
        return str(self.frontmatter.get("description") or "")

    @property
    def skill_names(self) -> list[str]:
        skills = self.frontmatter.get("skills") or []
        return [str(s) for s in skills] if isinstance(skills, list) else []

    @property
    def tool_names(self) -> list[str] | None:
        """Explicit tool allowlist, or None if unset (caller falls back to the full
        default registry -- an empty/unset `tools:` field means "no restriction", not
        "no tools")."""
        tools = self.frontmatter.get("tools")
        if not tools or not isinstance(tools, list):
            return None
        return [str(t) for t in tools]

    @property
    def model(self) -> str | None:
        return self.frontmatter.get("model")

    @property
    def provider(self) -> str | None:
        return self.frontmatter.get("provider")

    @property
    def max_iterations(self) -> int:
        return int(self.frontmatter.get("max_iterations") or 8)


staff: dict[str, RoleDefinition] = {}
"""In-memory cache of every role loaded this process, keyed by name -- the roster of
active sub-agents. load_role() serves from here when present; create_role() evicts an
entry after writing so the next load_role() picks up the change from disk."""


def _role_dir(name: str) -> Path:
    return roles_root() / name


def _definition_path(name: str) -> Path:
    return _role_dir(name) / "DEFINITION.md"


def _memory_path(name: str) -> Path:
    return _role_dir(name) / "memory.md"


def _workspace_path(name: str) -> Path:
    return _role_dir(name) / "workspace"


def _parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---"):
        return {}, text
    match = re.search(r"\n---\s*\n", text[3:])
    if not match:
        return {}, text
    end = match.start() + 3
    data = yaml.safe_load(text[3:end]) or {}
    body = text[match.end() + 3:]
    return (data if isinstance(data, dict) else {}), body


def _validate_name(name: str) -> str | None:
    if not name:
        return "name is required"
    if len(name) > 64 or not VALID_NAME_RE.match(name):
        return "name must be lowercase letters/numbers plus . _ -, starting with a letter or digit"
    return None


def list_roles() -> list[str]:
    root = roles_root()
    if not root.exists():
        return []
    return sorted(
        p.parent.name for p in root.glob("*/DEFINITION.md")
    )


def load_role(name: str, *, refresh: bool = False) -> RoleDefinition:
    if not refresh and name in staff:
        return staff[name]
    path = _definition_path(name)
    if not path.exists():
        raise FileNotFoundError(f"Role not found: {name} (looked in {path})")
    frontmatter, body = _parse_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
    role = RoleDefinition(
        name=name,
        frontmatter=frontmatter,
        body=body.strip(),
        memory_path=_memory_path(name),
        workspace_path=_workspace_path(name),
    )
    staff[name] = role
    return role


def create_role(
    name: str,
    description: str,
    body: str = "",
    *,
    overwrite: bool = False,
    **frontmatter: Any,
) -> RoleDefinition:
    error = _validate_name(name)
    if error:
        raise ValueError(error)
    if not description.strip():
        raise ValueError("description is required")
    path = _definition_path(name)
    if path.exists() and not overwrite:
        raise FileExistsError(f"Role already exists: {name} (pass overwrite=True to replace)")

    data = {"name": name, "description": description.strip(), **frontmatter}
    # Drop empty/None fields so the file only shows what was actually set --
    # matches the taxonomy: omitted fields mean "not applicable to this role",
    # not "explicitly blank".
    data = {k: v for k, v in data.items() if v not in (None, "", [], {})}

    path.parent.mkdir(parents=True, exist_ok=True)
    frontmatter_text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False).strip()
    path.write_text(f"---\n{frontmatter_text}\n---\n{body.strip()}\n", encoding="utf-8")

    return load_role(name)


def role_memory_entries(role: RoleDefinition) -> list[str]:
    if role.memory_path is None:
        return []
    return read_entries(role.memory_path)


def append_role_memory(role: RoleDefinition, content: str) -> None:
    if role.memory_path is None:
        return
    entries = read_entries(role.memory_path)
    if content not in entries:
        entries.append(content)
        write_entries(role.memory_path, entries)


def role_system_prompt(role: RoleDefinition, include_memory: bool = True) -> str:
    parts: list[str] = [f"You are {role.name}."]

    for key, label in _PROMPT_FIELDS:
        value = role.frontmatter.get(key)
        if not value:
            continue
        parts.append(f"{label}: {value}" if label else str(value))

    constraints = role.frontmatter.get("constraints")
    if constraints:
        lines = "\n".join(f"- {c}" for c in constraints)
        parts.append(f"Constraints:\n{lines}")

    if role.body:
        parts.append(role.body)

    if role.skill_names:
        lines = []
        for skill_name in role.skill_names:
            skill_dir = _find_skill(skill_name)
            if skill_dir is None:
                continue
            skill_md = skill_dir / "SKILL.md"
            frontmatter, _ = _parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
            desc = str(frontmatter.get("description") or "").strip()
            lines.append(f"- {skill_name}" + (f" — {desc}" if desc else ""))
        if lines:
            parts.append(
                "Assigned skills (use skill_view to read full details):\n" + "\n".join(lines)
            )

    if include_memory:
        entries = role_memory_entries(role)
        if entries:
            lines = "\n".join(f"- {e}" for e in entries)
            parts.append(f"[Persistent role memory]\n{lines}")

    return "\n\n".join(parts)
