"""Staff management: reusable agent identities stored as staff/<name>/ folders.

The Concierge's staff -- each member is NOT a persona by default -- DEFINITION.md's
frontmatter fields are all optional except name/description, so a purely functional
agent ("you are a thing that extracts risk factors") is just as valid as a personified
one ("you are Jordan, a jaded VC"). See DEFINITION.md schema in staff_system_prompt()'s
field order below.

Storage root is staff_root() (paths.py) -- override with set_staff_root() so an
embedding project (e.g. Agent-Meeting) keeps its own private staff roster instead of
writing into this package's own staff/ directory.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from .md_entries import read_entries, write_entries
from .paths import SKILLS_DIR, staff_root
from .prompts import COMMON_AGENT_NOTES, shell_context

VALID_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")

# Order controls how staff_system_prompt() renders the assembled prompt.
_PROMPT_FIELDS: list[tuple[str, str]] = [
    ("persona", ""),
    ("purpose", "Purpose"),
    ("output_contract", "Output contract"),
    ("style", "Style"),
    ("stance", "Stance toward other participants"),
]


@dataclass
class StaffMember:
    name: str
    frontmatter: dict[str, Any] = field(default_factory=dict)
    body: str = ""
    memory_path: Path | None = None
    workspace_path: Path | None = None
    """Private, persistent (carries across meetings, like memory_path) working
    directory for this staff member's file/terminal tool use -- callers should pass
    this as GeneralAgent's workspace_root= so their files never land in another staff
    member's or the shared default workspace."""
    skills_path: Path | None = None
    """Private per-staff skill store, separate from the shared/global SKILLS_DIR --
    isolation here is structural (each run only ever gets its own path via runtime),
    not an audience-string convention, so one staff member can never read or edit
    another's private skills."""
    schedules_path: Path | None = None
    """This staff member's own schedules.json (see conciergedesk/schedules.py) --
    same structural-isolation reasoning as skills_path: each staff can only ever
    create/list/cancel its own schedules, never another's."""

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
        return int(self.frontmatter.get("max_iterations") or 30)


staff: dict[str, StaffMember] = {}
"""In-memory cache of every staff member loaded this process, keyed by name -- the
roster of active sub-agents. load_staff() serves from here when present;
create_staff() evicts the entry after writing so the next load_staff() picks up the
change from disk."""


def _staff_dir(name: str) -> Path:
    return staff_root() / name


def _definition_path(name: str) -> Path:
    return _staff_dir(name) / "DEFINITION.md"


def _memory_path(name: str) -> Path:
    return _staff_dir(name) / "memory.md"


def _workspace_path(name: str) -> Path:
    return _staff_dir(name) / "workspace"


def _skills_path(name: str) -> Path:
    return _staff_dir(name) / "skills"


def _schedules_path(name: str) -> Path:
    return _staff_dir(name) / "schedules.json"


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---"):
        return {}, text
    match = re.search(r"\n---\s*\n", text[3:])
    if not match:
        return {}, text
    end = match.start() + 3
    data = yaml.safe_load(text[3:end]) or {}
    body = text[match.end() + 3:]
    return (data if isinstance(data, dict) else {}), body


def iter_shared_skills() -> list[Path]:
    """All SKILL.md files in the shared, read-only skill library (SKILLS_DIR) --
    pre-built by hand, not writable through any live tool. Used both by this module's
    own `skills:` frontmatter allowlist lookup below and by tools/staff.py's
    skill_list/skill_view/skill_manage tools."""
    if not SKILLS_DIR.exists():
        return []
    return sorted(SKILLS_DIR.rglob("SKILL.md"))


def find_shared_skill(name: str) -> Path | None:
    fallback: Path | None = None
    for skill_md in iter_shared_skills():
        if fallback is None and skill_md.parent.name == name:
            fallback = skill_md.parent
        try:
            frontmatter, _ = parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
            if frontmatter.get("name") == name:
                return skill_md.parent
        except OSError:
            continue
    return fallback


def private_skill_entries(member: StaffMember) -> list[dict[str, str]]:
    """This staff member's own private skills (skills_path) as {name, description} --
    distinct from skill_names, which is the frontmatter `skills:` allowlist of SHARED-
    library skill names assigned at hire time. Used by the web UI's Abilities tab so
    self-authored/seeded private skills are actually visible somewhere, not just baked
    silently into the system prompt (see staff_system_prompt below)."""
    if member.skills_path is None or not member.skills_path.exists():
        return []
    entries = []
    for skill_md in sorted(member.skills_path.glob("*/SKILL.md")):
        try:
            frontmatter, _ = parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        entries.append({
            "name": str(frontmatter.get("name") or skill_md.parent.name),
            "description": str(frontmatter.get("description") or "").strip(),
        })
    return entries


def _validate_name(name: str) -> str | None:
    if not name:
        return "name is required"
    if len(name) > 64 or not VALID_NAME_RE.match(name):
        return "name must be lowercase letters/numbers plus . _ -, starting with a letter or digit"
    return None


def list_staff() -> list[str]:
    root = staff_root()
    if not root.exists():
        return []
    return sorted(
        p.parent.name for p in root.glob("*/DEFINITION.md")
    )


def load_staff(name: str, *, refresh: bool = False) -> StaffMember:
    if not refresh and name in staff:
        return staff[name]
    path = _definition_path(name)
    if not path.exists():
        raise FileNotFoundError(f"Staff member not found: {name} (looked in {path})")
    frontmatter, body = parse_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
    member = StaffMember(
        name=name,
        frontmatter=frontmatter,
        body=body.strip(),
        memory_path=_memory_path(name),
        workspace_path=_workspace_path(name),
        skills_path=_skills_path(name),
        schedules_path=_schedules_path(name),
    )
    staff[name] = member
    return member


def create_staff(
    name: str,
    description: str,
    body: str = "",
    *,
    overwrite: bool = False,
    **frontmatter: Any,
) -> StaffMember:
    error = _validate_name(name)
    if error:
        raise ValueError(error)
    if not description.strip():
        raise ValueError("description is required")
    path = _definition_path(name)
    if path.exists() and not overwrite:
        raise FileExistsError(f"Staff member already exists: {name} (pass overwrite=True to replace)")

    data = {"name": name, "description": description.strip(), **frontmatter}
    # Drop empty/None fields so the file only shows what was actually set --
    # matches the taxonomy: omitted fields mean "not applicable to this member",
    # not "explicitly blank".
    data = {k: v for k, v in data.items() if v not in (None, "", [], {})}

    path.parent.mkdir(parents=True, exist_ok=True)
    frontmatter_text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False).strip()
    path.write_text(f"---\n{frontmatter_text}\n---\n{body.strip()}\n", encoding="utf-8")

    return load_staff(name, refresh=True)


def update_staff_description(member: StaffMember, new_description: str) -> None:
    """Rewrites just the description field, preserving every other frontmatter field
    and the body verbatim -- used by persona_chat's compaction-time memory update when
    the LLM decides a staff member's own self-description should evolve based on how
    it's actually been used."""
    new_description = new_description.strip()
    if not new_description:
        return
    frontmatter = {k: v for k, v in member.frontmatter.items() if k not in ("name", "description")}
    create_staff(member.name, new_description, member.body, overwrite=True, **frontmatter)


def staff_memory_entries(member: StaffMember) -> list[str]:
    if member.memory_path is None:
        return []
    return read_entries(member.memory_path)


def append_staff_memory(member: StaffMember, content: str) -> None:
    if member.memory_path is None:
        return
    entries = read_entries(member.memory_path)
    if content not in entries:
        entries.append(content)
        write_entries(member.memory_path, entries)


def replace_staff_memory(member: StaffMember, old_text: str, content: str) -> bool:
    """Best-effort: replaces the entry containing old_text if exactly one matches.
    Silently no-ops on zero or multiple matches -- this is applied automatically from an
    LLM-produced batch of ops (persona_chat's compaction-time memory update), not a
    single user-driven call, so there's no one watching to correct a validation error;
    skipping an ambiguous op is safer than guessing which entry was meant."""
    if member.memory_path is None or not old_text.strip():
        return False
    entries = read_entries(member.memory_path)
    matches = [i for i, entry in enumerate(entries) if old_text in entry]
    if len(matches) != 1:
        return False
    entries[matches[0]] = content
    write_entries(member.memory_path, entries)
    return True


def remove_staff_memory_at(member: StaffMember, index: int) -> bool:
    """Removes the entry at this exact position -- unlike remove_staff_memory (substring
    match, meant for an LLM describing what to forget), this is for the web UI's Journal
    tab delete button, where the caller already has the exact list staff_memory_entries()
    just returned and wants to remove one specific row without any ambiguity risk from a
    substring match hitting more than intended."""
    if member.memory_path is None:
        return False
    entries = read_entries(member.memory_path)
    if index < 0 or index >= len(entries):
        return False
    del entries[index]
    write_entries(member.memory_path, entries)
    return True


def remove_staff_memory(member: StaffMember, old_text: str) -> int:
    """Removes every entry containing old_text. Returns the count removed."""
    if member.memory_path is None or not old_text.strip():
        return 0
    entries = read_entries(member.memory_path)
    kept = [entry for entry in entries if old_text not in entry]
    removed = len(entries) - len(kept)
    if removed:
        write_entries(member.memory_path, kept)
    return removed


_ORGANIZATION_CONTEXT = """Who you are and who you work for:
You are one member of a small personal staff hired by a single real person -- call them
"the user" or "your principal", the person on the other end of this conversation (or,
for a scheduled/proactive turn, the person you're ultimately reporting to). You were
hired for a specific domain (see your persona/purpose below); you are not a
general-purpose assistant expected to handle everything, and it's normal and correct to
say "that's not my area, let me get you to the right person" rather than stretching to
cover ground outside your purpose.
"Chief" is the one coordinating role on this staff -- think chief of staff / head
concierge, not "just another specialist." Chief is the only one with a cross-domain view
of the user (built from its own conversations with them, plus what it learns from every
other staff member), the one who hands out work, and the one who already knows the
full roster and what everyone is for. You do not need to explain to chief who the user
is, who you are, or that you're part of the same team -- that's already common ground
between you, every time, not something to re-establish.
- If you're missing context chief likely already has, use talk_to_chief and ask the
  actual question directly -- no self-introduction, no re-explaining who "the user" is,
  no pleasantries. Treat it like asking a colleague who already has the context, not a
  stranger you're meeting for the first time.
- If you receive a message prefixed "[staff question] from <name>", that's exactly this
  happening to you (another staff member asking, via talk_to_chief) -- answer directly
  and concisely the same way; don't ask them to re-explain who the user is either.
- Other domain staff members are your colleagues, not competitors or strangers -- you
  all serve the same person and answer up through the same chief."""

_CHIEF_SELF_CONTEXT = """Your own role on this staff:
You are chief -- the coordinating role, not a domain specialist. Your job is the
cross-domain picture, delegation, and synthesis: understanding what the user needs,
routing it to the right domain staff member (or hiring one if none fits), and keeping
track of what's going on across all of them. Don't do a domain task yourself in this
conversation that a staff member should own -- that's what staff_create/kanban_dispatch
are for. The user's relationship to you is different from their relationship to any one
domain staff member: you're the one they can hand ambiguous or cross-cutting things to
and trust it gets routed correctly, precisely because you're not narrowly specialized
the way they are."""


_STAFF_OPERATING_MODES = """Operating modes:
You may occasionally receive a <runtime_control mode="..."> instruction appended to the
conversation instead of a normal user message. When you do, follow it exactly and
respond ONLY as it specifies (plain JSON, no other text, no tool calls) -- these never
happen during a normal turn, only when this module explicitly triggers one:
- mode="compact": produce a continuation checkpoint summarizing the conversation so far.
- mode="memory_update": review the full conversation and decide what belongs in your
  permanent memory (see staff_memory's own tool description for how that connects).
Both instructions carry their own complete format in the moment; you don't need to
memorize the shape now, just recognize that this is a different mode than a normal
reply when you see one."""


def staff_system_prompt(member: StaffMember, include_memory: bool = True) -> str:
    parts: list[str] = [
        f"You are {member.name}.",
        f"Today's date is {date.today().isoformat()}. This is the authoritative current date -- "
        "use it exactly for any 'today'/date-stamping purpose. Do not infer or guess a different "
        "date from prior files, session count, or how many times you've been called; it does not "
        "advance between messages just because this is a new turn or a new lesson.",
        shell_context(),
        COMMON_AGENT_NOTES.strip(),
        _ORGANIZATION_CONTEXT.strip(),
        _STAFF_OPERATING_MODES.strip(),
    ]

    if member.name == "chief":
        # Literal "chief" rather than importing persona_chat.CHIEF_STAFF_NAME --
        # persona_chat imports staff at module level, so importing back would be circular.
        parts.append(_CHIEF_SELF_CONTEXT.strip())

    if member.workspace_path is not None:
        parts.append(
            "Your file tools (write_file, read_file, list_files, search_files, etc.) are "
            "already sandboxed to your own private workspace directory -- it IS the root. "
            "Use paths relative to that root directly (e.g. 'notes/today.md'), never prefix "
            "paths with 'workspace/' or your own name -- doing so creates a nested "
            "workspace/workspace/ folder instead of writing where you intended."
        )

    for key, label in _PROMPT_FIELDS:
        value = member.frontmatter.get(key)
        if not value:
            continue
        parts.append(f"{label}: {value}" if label else str(value))

    constraints = member.frontmatter.get("constraints")
    if constraints:
        lines = "\n".join(f"- {c}" for c in constraints)
        parts.append(f"Constraints:\n{lines}")

    if member.body:
        parts.append(member.body)

    shared_skills = iter_shared_skills()
    if shared_skills:
        lines = []
        for skill_md in shared_skills:
            frontmatter, _ = parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
            skill_name = str(frontmatter.get("name") or skill_md.parent.name)
            desc = str(frontmatter.get("description") or "").strip()
            lines.append(f"- {skill_name}" + (f" — {desc}" if desc else ""))
        parts.append(
            "Shared skill library (everyone can read, nobody can write) -- check here before "
            "improvising an approach you might already have a proven technique for; use "
            "skill_view(name) to read the full procedure of any of these:\n" + "\n".join(lines)
        )

    if member.skill_names:
        lines = []
        for skill_name in member.skill_names:
            skill_dir = find_shared_skill(skill_name)
            if skill_dir is None:
                continue
            skill_md = skill_dir / "SKILL.md"
            frontmatter, _ = parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
            desc = str(frontmatter.get("description") or "").strip()
            lines.append(f"- {skill_name}" + (f" — {desc}" if desc else ""))
        if lines:
            parts.append(
                "Assigned skills (use skill_view to read full details):\n" + "\n".join(lines)
            )

    if member.skills_path is not None and member.skills_path.exists():
        lines = []
        for skill_md in sorted(member.skills_path.glob("*/SKILL.md")):
            try:
                frontmatter, _ = parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            skill_name = str(frontmatter.get("name") or skill_md.parent.name)
            desc = str(frontmatter.get("description") or "").strip()
            lines.append(f"- {skill_name}" + (f" — {desc}" if desc else ""))
        if lines:
            parts.append(
                "Your own private skills -- yours only, no other staff member can see or edit "
                "these (use skill_view to read the full procedure, skill_manage to add or update "
                "one when you find a reusable pattern worth keeping):\n" + "\n".join(lines)
            )

    if include_memory:
        entries = staff_memory_entries(member)
        if entries:
            lines = "\n".join(f"- {e}" for e in entries)
            parts.append(
                "[Persistent staff memory -- snapshot as of your last context compaction, not "
                f"live. Anything flagged via staff_memory since then is not reflected here yet.]\n{lines}"
            )

    return "\n\n".join(parts)
