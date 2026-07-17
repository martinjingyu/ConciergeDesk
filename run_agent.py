import argparse

from conciergedesk.env import load_dotenv


def main() -> None:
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
