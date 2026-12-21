"""CI acceptance check for a disposable Compose project on a dedicated runner."""

import os
import re
import secrets
import subprocess
import time
import uuid

import httpx


def main():
    project = os.environ.get("COMPOSE_PROJECT_NAME", "")
    if not re.fullmatch(r"feeroute-ci-[0-9]+-[0-9]+", project):
        raise SystemExit("Use the isolated project created by the Compose CI job.")
    cli = ["docker", "compose", "--project-name", project]
    url = "http://127.0.0.1:8047"

    def wait_for_app():
        for _ in range(90):
            try:
                if httpx.get(url + "/api/ready", timeout=2, trust_env=False).is_success:
                    return
            except httpx.TransportError:
                pass
            time.sleep(1)
        raise RuntimeError("Compose service did not become available")

    wait_for_app()
    email = "compose-" + uuid.uuid4().hex + "@example.test"
    password = secrets.token_urlsafe(24)
    # Verify one fixture identity directly in this isolated database.
    provision = """
from server.accounts import hasher
from server.database import engine
from server.schema_v1 import users
import sys,json
email,password=json.load(sys.stdin)
with engine().begin() as db:
    db.execute(users.insert().values(name='Compose test',email=email,role='student',
        verified=True,password_hash=hasher.hash(password)))
"""
    import json

    subprocess.run(
        cli + ["exec", "-T", "app", "python", "-c", provision],
        input=json.dumps([email, password]),
        text=True,
        check=True,
    )
    with httpx.Client(
        base_url=url, headers={"X-FeeRoute": "workspace"}, trust_env=False
    ) as client:
        client.post(
            "/api/v1/auth/login", json={"email": email, "password": password}
        ).raise_for_status()
        case = client.post("/api/v1/cases", json={"title": "Compose restart check"})
        case.raise_for_status()
        cid = case.json()["id"]
        subprocess.run(cli + ["restart", "db", "app"], check=True)
        wait_for_app()
        for _ in range(30):
            try:
                loaded = client.get("/api/v1/cases/" + cid)
                if (
                    loaded.is_success
                    and loaded.json()["title"] == "Compose restart check"
                ):
                    print(
                        "Same signed-in session and case after app and database container restart"
                    )
                    return
            except httpx.TransportError:
                pass
            time.sleep(1)
        raise RuntimeError("Saved case was not readable after container restart")


if __name__ == "__main__":
    main()
