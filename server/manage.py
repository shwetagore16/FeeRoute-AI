"""Operator-only role provisioning. Requires database access."""

import argparse
from sqlalchemy import update, select, delete
from .database import engine
from . import schema_v1 as s
from .accounts import record

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    parser.add_argument("role", choices=["admin", "provider"])
    args = parser.parse_args()
    with engine().begin() as db:
        uid = db.scalar(
            select(s.users.c.id).where(
                s.users.c.email == args.email.lower(), s.users.c.verified.is_(True)
            )
        )
        if not uid:
            raise SystemExit("A verified account is required.")
        db.execute(update(s.users).where(s.users.c.id == uid).values(role=args.role))
        db.execute(delete(s.sessions).where(s.sessions.c.user_id == uid))
        record(db, uid, "role.granted." + args.role)
        print("Role granted. Sign in again.")
