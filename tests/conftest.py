"""Shared migrated test storage."""

import os
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from server import schema_v1 as s
from server.database import engine


@pytest.fixture(autouse=True)
def isolate_mail_delivery(monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("FEEROUTE_WINDOWS_GMAIL", raising=False)


@pytest.fixture
def environment(tmp_path, monkeypatch):
    original = engine()
    schema = "test_" + s.uid()
    postgres = os.getenv("FEEROUTE_TEST_POSTGRES") == "1"
    if postgres:
        assert original.dialect.name == "postgresql"
        with original.begin() as conn:
            conn.execute(text("CREATE SCHEMA " + schema))
    else:
        monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(tmp_path / "case.db"))
    engine.cache_clear()
    if postgres:
        from sqlalchemy import event

        @event.listens_for(engine(), "connect")
        def use_schema(dbapi, record):
            cursor = dbapi.cursor()
            cursor.execute("SET search_path TO " + schema)
            dbapi.commit()
            cursor.close()

    monkeypatch.setenv("LOCAL_MAIL_DIR", str(tmp_path / "mail"))
    monkeypatch.setenv("PUBLIC_ORIGIN", "http://127.0.0.1:8047")
    command.upgrade(Config("alembic.ini"), "head")
    yield tmp_path
    engine().dispose()
    engine.cache_clear()
    if postgres:
        with original.begin() as conn:
            conn.execute(text("DROP SCHEMA " + schema + " CASCADE"))
