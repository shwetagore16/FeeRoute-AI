"""Start a disposable browser-test workspace on loopback. No access to the normal database."""

import os
from pathlib import Path
import tempfile
from alembic import command
from alembic.config import Config
import uvicorn


def main():
    from server.database import engine
    from server.schema_v1 import universities, users
    from server.accounts import hasher

    root = Path(os.environ["FEEROUTE_BROWSER_STATE"]).resolve()
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        os.environ["DATABASE_URL"] = "sqlite:///" + str(Path(tmp) / "browser.db")
        os.environ["LOCAL_MAIL_DIR"] = str(root / "mail")
        os.environ.pop("SMTP_HOST", None)
        os.environ.pop("FEEROUTE_WINDOWS_GMAIL", None)
        os.environ["PUBLIC_ORIGIN"] = "http://127.0.0.1:8051"
        for key in tuple(os.environ):
            if key.startswith(("FLYWIRE_", "SEPOLIA_", "FEEROUTE_CONTRACT")):
                del os.environ[key]
        command.upgrade(Config("alembic.ini"), "head")
        with engine().begin() as db:
            # These identities exist only in this disposable browser-test database.
            for role in ("admin", "provider"):
                db.execute(
                    users.insert().values(
                        email=role + "@example.test",
                        name=role,
                        password_hash=hasher.hash("browser-suite-password-84"),
                        role=role,
                        verified=True,
                    )
                )
            db.execute(
                universities.insert().values(
                    name="Aster College",
                    country="Ireland",
                    beneficiary="ASTER-TUITION",
                    source="https://example.test/aster",
                    providers=["Elm Bank", "Larch Bank"],
                )
            )
        try:
            uvicorn.run(
                "server.main:app", host="127.0.0.1", port=8051, access_log=False
            )
        finally:
            engine().dispose()


if __name__ == "__main__":
    main()
