"""Exercise cookie and case persistence across two independent application processes."""

from contextlib import contextmanager
import os
import socket
import subprocess
import sys
import time

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool
from alembic import command
from alembic.config import Config
from server.database import engine
from server.schema_v1 import uid
from test_workspace import body, token_from_mail


@contextmanager
def serving(env, port):
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "server.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--no-access-log",
        ],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(240):
            if proc.poll() is not None:
                raise AssertionError("Test server exited before startup")
            try:
                if httpx.get(
                    f"http://127.0.0.1:{port}/api/health", timeout=1, trust_env=False
                ).is_success:
                    break
            except httpx.TransportError:
                pass
            time.sleep(0.25)
        else:
            raise AssertionError("Test server startup timeout")
        yield
    finally:
        proc.terminate()
        proc.wait(20)


def test_restart_preserves_case_and_session(tmp_path, monkeypatch):
    admin = create_engine(engine().url, poolclass=NullPool)
    postgres = os.getenv("FEEROUTE_TEST_POSTGRES") == "1"
    name = "restart_" + uid()
    if postgres:
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.execute(text("CREATE DATABASE " + name))
        url = admin.url.set(database=name).render_as_string(hide_password=False)
    else:
        url = "sqlite:///" + str(tmp_path / "restart.db")
    try:
        monkeypatch.setenv("DATABASE_URL", url)
        engine.cache_clear()
        command.upgrade(Config("alembic.ini"), "head")
        engine().dispose()
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        env = {
            **os.environ,
            "PUBLIC_ORIGIN": origin,
            "LOCAL_MAIL_DIR": str(tmp_path / "mail"),
        }
        credentials = {
            "email": "restart@example.test",
            "password": "restart-example-long-password",
        }
        with httpx.Client(
            base_url=origin, headers={"X-FeeRoute": "workspace"}, trust_env=False
        ) as client:
            with serving(env, port):
                body(
                    client.post(
                        "/api/v1/auth/register",
                        json={**credentials, "name": "Restart", "role": "student"},
                    )
                )
                body(
                    client.post(
                        "/api/v1/auth/verify",
                        json={"token": token_from_mail(tmp_path, credentials["email"])},
                    )
                )
                body(client.post("/api/v1/auth/login", json=credentials))
                cid = body(
                    client.post(
                        "/api/v1/cases", json={"title": "Stored across restart"}
                    )
                )["id"]
                cookies = dict(client.cookies)
            with (
                serving(env, port),
                httpx.Client(
                    base_url=origin,
                    cookies=cookies,
                    headers={"X-FeeRoute": "workspace"},
                    trust_env=False,
                ) as reopened,
            ):
                assert (
                    body(reopened.get("/api/v1/cases/" + cid))["title"]
                    == "Stored across restart"
                )
                body(reopened.post("/api/v1/auth/logout"))
                assert reopened.get("/api/v1/cases/" + cid).status_code == 401
                body(reopened.post("/api/v1/auth/login", json=credentials))
                assert body(reopened.get("/api/v1/cases/" + cid))["id"] == cid
    finally:
        engine().dispose()
        engine.cache_clear()
        if postgres:
            with admin.connect().execution_options(
                isolation_level="AUTOCOMMIT"
            ) as conn:
                conn.execute(text("DROP DATABASE " + name))
        admin.dispose()
