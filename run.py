"""Run one local demo. The data survives a restart, but passwords rotate."""

import argparse
from pathlib import Path

import uvicorn

from app import sessions
from app.access import PEOPLE
from app.main import create_app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", action="store_true", help="Use inside loopback-published Docker")
    args = parser.parse_args()
    passwords = sessions.new_passwords()
    app = create_app(Path(__file__).parent / "data" / "lab.sqlite3", passwords, examples=True)
    print("\nGrantdesk | http://127.0.0.1:8000")
    print("Demo passwords for this run only. Restart to replace them.\n")
    for username, profile in PEOPLE.items():
        print(f"{profile.name:14} {profile.role:10} {passwords[username]}")
    print(flush=True)
    passwords.clear()
    uvicorn.run(app, host="0.0.0.0" if args.container else "127.0.0.1",
                port=8000, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
