import os
import sys
import argparse
from pathlib import Path


def _add_bundled_node_to_path() -> None:
    """A packaged build ships a portable Node.js runtime (see build_exe.ps1) under the
    bundle's data root -- agent_browser shells out to a plain `node` on PATH, so it has
    no idea this is a frozen app. sys._MEIPASS is where PyInstaller's --add-data content
    actually lands, for both --onedir and --onefile builds. No-op in normal dev runs
    (sys.frozen unset) where the user's own Node install is expected to already be on PATH."""
    if not getattr(sys, "frozen", False):
        return
    node_dir = Path(getattr(sys, "_MEIPASS", "")) / "node"
    if node_dir.exists():
        os.environ["PATH"] = str(node_dir) + os.pathsep + os.environ.get("PATH", "")


_add_bundled_node_to_path()

from conciergedesk.env import load_dotenv


def main() -> None:
    # In a packaged (PyInstaller) build there's no separate python.exe to spawn kanban
    # workers with `-m` -- sys.executable IS this frozen app. kanban.py's _spawn_worker()
    # re-execs this same exe with a `--subprocess-worker <payload.json>` marker instead;
    # intercept it before argparse since it's an internal dispatch, not a user-facing flag.
    if len(sys.argv) >= 3 and sys.argv[1] == "--subprocess-worker":
        from conciergedesk.subprocess_worker import main as worker_main
        raise SystemExit(worker_main(sys.argv[2:]))

    parser = argparse.ArgumentParser(description="Launch the ConciergeDesk web UI.")
    parser.add_argument("--port", type=int, default=7855)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--setup-browser-profile", nargs="?", const="", metavar="CHROME_PROFILE")
    parser.add_argument("--login-browser", action="store_true")
    args = parser.parse_args()

    load_dotenv()

    if args.setup_browser_profile is not None:
        from conciergedesk.browser_profile import setup_profile
        setup_profile(args.setup_browser_profile or None)
        return

    if args.login_browser:
        from conciergedesk.browser_profile import login_session
        login_session()
        return

    from conciergedesk.web.server import run as run_web
    run_web(port=args.port, host=args.host)


if __name__ == "__main__":
    main()
