"""
One-time OAuth2 setup script.
Run locally to generate google_token.json, then upload to Railway volume.

Usage:
  cd apex-telegram-bot
  python auth/setup_oauth.py

This opens a browser for Google OAuth consent.
Saves google_token.json to the current directory.
"""

import os
import json
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.send",
]

# Path to your client_secret_*.json file
CLIENT_SECRETS = os.getenv(
    "GOOGLE_CLIENT_SECRETS_FILE",
    os.path.expanduser(
        "~/claude-projects/client_secret_1086776369945-l5lar8lc52ublm1hurvcduu2g3qvhu5p.apps.googleusercontent.com.json"
    ),
)

OUTPUT = "google_token.json"


def main():
    if not os.path.exists(CLIENT_SECRETS):
        print(f"ERROR: Client secrets not found at {CLIENT_SECRETS}")
        print("Set GOOGLE_CLIENT_SECRETS_FILE env var to the correct path.")
        return

    flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRETS, SCOPES)
    creds = flow.run_local_server(port=0)

    with open(OUTPUT, "w") as f:
        f.write(creds.to_json())

    print(f"\nDone! Token saved to {OUTPUT}")
    print("\nNext step — upload to Railway:")
    print("  railway volume cp google_token.json apex-bot:/data/google_token.json")


if __name__ == "__main__":
    main()
