"""Run the migrated local app. Select PostgreSQL or the explicit lightweight SQLite option."""

import argparse
import os
from pathlib import Path
import socket
import subprocess
import sys

from alembic import command
from alembic.config import Config
import uvicorn

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--standalone-postgres",
        action="store_true",
        help="Use this workspace's existing Windows PostgreSQL cluster",
    )
    group.add_argument("--sqlite", action="store_true", help="Use local SQLite storage")
    parser.add_argument(
        "--grant-role",
        nargs=2,
        metavar=("EMAIL", "ROLE"),
        help="Grant admin or provider to an existing verified user and exit",
    )
    args = parser.parse_args()
    os.chdir(ROOT)
    if args.standalone_postgres:
        data = ROOT / ".local-state" / "database"
        ctl = (
            ROOT
            / ".local-tools/node_modules/@embedded-postgres/windows-x64/native/bin/pg_ctl.exe"
        )
        secret = ROOT / ".local-state/pg-password"
        if (
            not ctl.is_file()
            or not (data / "PG_VERSION").is_file()
            or not secret.is_file()
        ):
            parser.error(
                "No standalone cluster in this checkout. Use Compose, DATABASE_URL, or --sqlite."
            )
        with socket.socket() as probe:
            probe.settimeout(2)
            listening = probe.connect_ex(("127.0.0.1", 55447)) == 0
        if not listening:
            subprocess.run(
                [
                    str(ctl),
                    "start",
                    "-D",
                    str(data),
                    "-l",
                    str(ROOT / ".local-state/postgres.log"),
                    "-o",
                    "-p 55447 -h 127.0.0.1",
                    "-w",
                ],
                check=True,
            )
        os.environ.update(
            DB_HOST="127.0.0.1",
            DB_PORT="55447",
            DB_NAME="postgres",
            DB_PASSWORD_FILE=str(secret),
        )
        os.environ.pop("DATABASE_URL", None)
    elif args.sqlite:
        os.environ["DATABASE_URL"] = "sqlite:///./feeroute-local.db"
    elif not (os.getenv("DATABASE_URL") or os.getenv("DB_PASSWORD_FILE")):
        parser.error(
            "Choose a database with DATABASE_URL, --standalone-postgres or --sqlite."
        )
    if not (ROOT / "dist/index.html").exists():
        parser.error("Run npm ci and npm run build first.")
    if not os.getenv("SMTP_HOST"):
        os.environ.setdefault("LOCAL_MAIL_DIR", str(ROOT / ".local-state/mail"))
        if os.name == "nt":
            os.environ["FEEROUTE_WINDOWS_GMAIL"] = "1"
    os.environ.setdefault("PUBLIC_ORIGIN", "http://127.0.0.1:8047")
    command.upgrade(Config("alembic.ini"), "head")
    if args.grant_role:
        return subprocess.run(
            [sys.executable, "-m", "server.manage", *args.grant_role]
        ).returncode
    print("FeeRoute AI at http://127.0.0.1:8047", flush=True)
    if os.getenv("LOCAL_MAIL_DIR"):
        print(
            "Local inbox used when no sender is configured:",
            os.environ["LOCAL_MAIL_DIR"],
            flush=True,
        )
    uvicorn.run("server.main:app", host="127.0.0.1", port=8047, access_log=False)


if __name__ == "__main__":
    sys.exit(main())
