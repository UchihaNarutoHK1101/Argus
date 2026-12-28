"""Sign in to Google once and save the token the google backend uses. See docs/google.md.

Run on your own machine from the repo root (it opens a browser, which a container cannot):
`uv run --package hireagent-mcp python -m hireagent_mcp.google_login`
"""

import argparse
from pathlib import Path

from hireagent_mcp.backends.google import SCOPES


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", type=Path, default=Path("secrets/google-client.json"))
    parser.add_argument("--token", type=Path, default=Path("secrets/google-token.json"))
    args = parser.parse_args()
    if not args.client.is_file():
        raise SystemExit(f"No OAuth client file at {args.client}. See docs/google.md, step 4.")

    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(str(args.client), SCOPES)
    # prompt=consent: without it a second sign-in may come back with no refresh token.
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    args.token.parent.mkdir(parents=True, exist_ok=True)
    args.token.write_text(creds.to_json(), encoding="utf-8")
    print(f"Signed in. Token saved to {args.token}. Do not commit or share this file.")


if __name__ == "__main__":
    main()
