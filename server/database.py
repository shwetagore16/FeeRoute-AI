import os
from pathlib import Path
from functools import lru_cache
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL


@lru_cache
def engine():
    url = os.getenv("DATABASE_URL")
    if not url and os.getenv("DB_PASSWORD_FILE"):
        url = URL.create(
            "postgresql+pg8000",
            username="feeroute",
            password=Path(os.environ["DB_PASSWORD_FILE"]).read_text().strip(),
            host=os.getenv("DB_HOST", "db"),
            port=int(os.getenv("DB_PORT", "5432")),
            database=os.getenv("DB_NAME", "feeroute"),
        )
    if not url:
        url = "sqlite:///./feeroute-local.db"
    eng = create_engine(url, pool_pre_ping=True, hide_parameters=True)
    if eng.dialect.name == "sqlite":

        @event.listens_for(eng, "connect")
        def constraints(dbapi, _):
            dbapi.execute("PRAGMA foreign_keys=ON")
            dbapi.execute("PRAGMA busy_timeout=10000")

    return eng


def database():
    with engine().begin() as connection:
        yield connection
