from __future__ import annotations

import os
import shutil
import sys
import threading
from pathlib import Path

SOURCE_DIR = Path(__file__).resolve().parent

# Bundled seed content, addressed relative to the code (not PROJECT_ROOT) so it
# resolves correctly whether this is a git checkout, a pip install, or a PyInstaller
# build (same treatment as web/frontend/dist -- __file__-relative resolution works
# fine for bundled read-only assets, unlike PROJECT_ROOT which must point at
# writable runtime data). Read-only templates, never written to at runtime.
#
# SEED_SKILLS_DIR is the single, git-tracked source for the shared skill library --
# lives at the repo root (SOURCE_DIR.parent), not duplicated under conciergedesk/, so
# there's exactly one place to edit shared skills. In normal dev use SKILLS_DIR (below)
# IS this same directory, so ensure_project_dirs()'s seed-copy is a no-op; it only
# actually copies when PROJECT_ROOT has been pointed elsewhere (AGENT_DATA_ROOT, or a
# packaged build's first launch) -- see setup.ps1/build_exe.ps1 for how a PyInstaller
# build bundles this at the same relative path.
SEED_SKILLS_DIR = SOURCE_DIR.parent / "skills"
# Chief's private skills, unlike the shared library, must live inside conciergedesk/
# (not staff/) even in dev: staff/ is untracked/regenerated on main (see .gitattributes
# -- staff/** merge=ours keeps personal-branch staff data from crossing into main), so
# a seed living inside staff/chief/skills/ itself would never survive on main to seed
# from in the first place.
SEED_CHIEF_SKILLS_DIR = SOURCE_DIR / "bootstrap_data" / "chief_skills"


def _default_data_root() -> Path:
    # Packaged (PyInstaller) builds: sys.frozen is set and __file__ points inside the
    # bundle's extracted/internal folder, not next to the exe -- deriving the data root
    # from __file__ there would put staff/sessions/skills/.env inside the app bundle
    # itself (gets wiped on every reinstall/update). Use the exe's own folder instead.
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


# AGENT_DATA_ROOT is an explicit escape hatch for anyone who wants staff/sessions/skills
# stored somewhere other than next to the code/exe (e.g. a synced folder) -- set as a
# real OS/process environment variable before the app starts, not via .env (loading
# .env itself depends on PROJECT_ROOT being resolved first, see env.py).
PROJECT_ROOT = (
    Path(os.environ["AGENT_DATA_ROOT"]).expanduser().resolve()
    if os.environ.get("AGENT_DATA_ROOT")
    else _default_data_root()
)
SKILLS_DIR = PROJECT_ROOT / "skills"
SESSIONS_DIR = PROJECT_ROOT / "sessions"


def ensure_project_dirs() -> None:
    for path in (SKILLS_DIR, SESSIONS_DIR):
        path.mkdir(parents=True, exist_ok=True)
    # First run against this PROJECT_ROOT (a fresh AGENT_DATA_ROOT, or a packaged
    # build's first launch): populate the shared skill library from the bundled seed.
    # Only when the live dir is genuinely empty -- never overwrites a user's own edits,
    # and is a no-op for the normal git checkout where SKILLS_DIR already has content.
    if SEED_SKILLS_DIR.exists() and not any(SKILLS_DIR.iterdir()):
        shutil.copytree(SEED_SKILLS_DIR, SKILLS_DIR, dirs_exist_ok=True)


# Thread-local, not a plain module global: embedding projects that run multiple
# GeneralAgent instances concurrently in different threads (e.g. Agent-Meeting's
# parallel participants) each need their own workspace_root override without racing
# each other -- a plain global would let one thread's set_workspace_root() clobber
# another's mid-run, since file/terminal tools re-read workspace_root() on every call,
# not just once at construction time. Each thread gets its own independent override;
# a thread that never calls set_workspace_root() falls through to the env var / default
# below exactly as before (single-threaded callers see no behavior change).
_workspace_local = threading.local()


def set_workspace_root(path: str | Path) -> None:
    """Programmatic override for workspace_root(), for callers embedding this
    library that need file/terminal tools sandboxed to a different directory.
    Scoped to the calling thread only."""
    _workspace_local.override = Path(path).expanduser().resolve()


def workspace_root() -> Path:
    override = getattr(_workspace_local, "override", None)
    if override is not None:
        return override
    env_override = os.getenv("AGENT_WORKSPACE_ROOT")
    if env_override:
        return Path(env_override).expanduser().resolve()
    return Path(PROJECT_ROOT / "workspace").expanduser().resolve()


_staff_root_override: Path | None = None


def set_staff_root(path: str | Path) -> None:
    """Programmatic override for staff_root(), for embedding projects (e.g.
    Agent-Meeting) that keep their own private staff roster instead of sharing
    this package's own staff/ directory."""
    global _staff_root_override
    _staff_root_override = Path(path).expanduser().resolve()


def staff_root() -> Path:
    if _staff_root_override is not None:
        return _staff_root_override
    env_override = os.getenv("AGENT_STAFF_ROOT")
    if env_override:
        return Path(env_override).expanduser().resolve()
    return Path(PROJECT_ROOT / "staff").expanduser().resolve()
