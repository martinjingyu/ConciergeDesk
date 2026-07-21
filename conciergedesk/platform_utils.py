"""Centralized OS-specific behavior -- every place in this codebase that needs to act
differently on Windows vs macOS (vs Linux, treated as a POSIX fallback alongside Mac)
should import from here instead of branching on os.name/sys.platform inline. Keeps the
actual differences in one auditable place instead of scattered across every module that
happens to need one (paths.py's PROJECT_ROOT/SESSIONS_DIR re-export problem earlier this
session was exactly this kind of scatter, just for a different concern).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")


def open_in_file_explorer(path: Path) -> None:
    """Open a folder in the OS's native file browser (Explorer / Finder)."""
    if IS_WINDOWS:
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif IS_MAC:
        subprocess.run(["open", str(path)], check=False)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


def chrome_user_data_dir() -> Path:
    """The OS-conventional location of the user's real (everyday, logged-in) Chrome
    profile data -- used by browser_profile.setup_profile() when the user opts in to
    copying their existing login state into the agent's own profile."""
    if IS_WINDOWS:
        return Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "User Data"
    if IS_MAC:
        return Path.home() / "Library" / "Application Support" / "Google" / "Chrome"
    return Path.home() / ".config" / "google-chrome"


def chrome_candidates() -> list[str]:
    """Likely Chrome install locations, checked in order -- first existing path wins.
    CHROME_PATH env var should still be checked first by the caller; this is only the
    OS-conventional fallback list."""
    if IS_WINDOWS:
        local = os.environ.get("LOCALAPPDATA", "")
        return [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            *([os.path.join(local, r"Google\Chrome\Application\chrome.exe")] if local else []),
        ]
    if IS_MAC:
        return [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            str(Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        ]
    return ["/usr/bin/google-chrome", "/usr/bin/chromium-browser", "/usr/bin/chromium"]


def hidden_subprocess_kwargs() -> dict:
    """Popen kwargs to keep a spawned background process from popping up a visible
    console window / from dying when its parent's console does. Windows-only concept --
    POSIX processes are already detached from any console by default in this codebase's
    usage (no window to hide in the first place)."""
    if IS_WINDOWS:
        return {"creationflags": 0x08000000}  # CREATE_NO_WINDOW
    return {}


def new_process_group_kwargs() -> dict:
    """Popen kwargs so a background job survives independently of this process's own
    signal handling (run_background's use case: the job must keep running even if the
    tool call that started it times out). Windows-only constant; on POSIX the default
    process-group behavior already achieves this."""
    if IS_WINDOWS:
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {}


def shell_kind() -> str:
    """What `terminal`/`run_background`'s shell=True actually invokes on this OS --
    used both for prompt guidance text and for deciding whether to run command-syntax
    normalization (see tools/terminal.py's _normalize_windows_cmd)."""
    return "cmd.exe" if IS_WINDOWS else "/bin/sh"


def shell_guidance_text() -> str:
    """Prompt text describing shell command conventions for whichever OS this process
    is actually running on -- shown to every agent (persona_chat and the legacy
    non-staff path both use this, see staff.py/prompts.py)."""
    if IS_WINDOWS:
        return (
            "- terminal executes with shell=True (cmd.exe).\n"
            "- On Windows, write cmd.exe or explicit PowerShell commands. Prefer dir/type/copy/move/mkdir/rmdir/del or powershell -Command.\n"
            "- Avoid Unix-only commands and flags such as mkdir -p, cp -r, rm -rf, grep, sed, head, tail, and chmod."
        )
    return (
        "- terminal executes with shell=True (/bin/sh).\n"
        "- Write standard POSIX/bash commands (ls, cp, mv, rm, mkdir -p, grep, sed, head, tail, chmod).\n"
        "- Avoid Windows-only commands such as dir, type, copy, move, or powershell -Command."
    )
