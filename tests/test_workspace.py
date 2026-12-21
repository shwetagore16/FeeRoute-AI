"""End-to-end HTTP tests on an isolated migrated database; optional real PostgreSQL."""

from datetime import date, timedelta
from io import BytesIO
import os
import re

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import update

from server import schema_v1 as s
from server.database import engine
from server.main import app
from server.intelligence import read_document, extract
from server.integrations import flywire


def browser():
    return TestClient(app, headers={"X-FeeRoute": "workspace"})


def body(r):
    assert 200 <= r.status_code < 300, (r.status_code, r.text)
    return r.json()


def token_from_mail(path, email):
    from email import policy
    from email.parser import BytesParser

    messages = [
        BytesParser(policy=policy.default).parsebytes(p.read_bytes())
        for p in sorted(
            (path / "mail").glob("*.eml"),
            key=lambda p: p.stat().st_mtime_ns,
            reverse=True,
        )
    ]
    msg = next(m for m in messages if m["To"] == email)
    return re.search(r"token=([A-Za-z0-9_-]+)", msg.get_body().get_content())[1]


def account(path, name, role):
    client = browser()
    email = name + "@example.test"
    password = "synthetic-password-482"
    credentials = {"email": email, "password": password}
    body(
        client.post(
            "/api/v1/auth/register", json={**credentials, "role": role, "name": name}
        )
    )
    assert client.post("/api/v1/auth/login", json=credentials).status_code == 403
    token = token_from_mail(path, email)
    body(client.post("/api/v1/auth/verify", json={"token": token}))
    assert client.post("/api/v1/auth/verify", json={"token": token}).status_code == 400
    user = body(client.post("/api/v1/auth/login", json=credentials))
    return client, user


def test_accounts(environment):
    a, u = account(environment, "student", "student")
    url = "/api/v1"
    cookie = next(iter(a.cookies.jar))
    assert (
        cookie.has_nonstandard_attr("HttpOnly")
        and cookie.get_nonstandard_attr("SameSite") == "strict"
    )
    assert (
        a.post(
            url + "/cases",
            json={"title": "outside"},
            headers={"Origin": "https://other.invalid"},
        ).status_code
        == 403
    )
    assert (
        browser()
        .post(
            url + "/auth/register",
            json={
                "email": "x@example.test",
                "password": "synthetic-password",
                "name": "x",
                "role": "admin",
            },
        )
        .status_code
        == 422
    )
    assert a.get(url + "/admin").status_code == 403
    body(a.patch(url + "/me", json={"name": "Revised name", "language": "hi"}))
    assert body(a.get(url + "/me"))["language"] == "hi"
    body(a.post(url + "/auth/forgot", json={"email": u["email"]}))
    token = token_from_mail(environment, u["email"])
    body(
        a.post(
            url + "/auth/reset",
            json={"token": token, "password": "another-example-pass-28"},
        )
    )
    assert a.get(url + "/me").status_code == 401
    body(
        a.post(
            url + "/auth/login",
            json={"email": u["email"], "password": "another-example-pass-28"},
        )
    )
    body(a.request("DELETE", url + "/me", json={"password": "another-example-pass-28"}))
    assert a.get(url + "/me").status_code == 401


def test_case_to_family_and_revocation(environment):
    student, u = account(environment, "learner", "student")
    parent, p = account(environment, "sponsor", "parent")
    stranger, _ = account(environment, "other", "student")
    staff, staff_user = account(environment, "staff", "student")
    with engine().begin() as db:
        db.execute(
            update(s.users).where(s.users.c.id == staff_user["id"]).values(role="admin")
        )
    directory = body(
        staff.post(
            "/api/v1/admin/universities",
            json={
                "name": "Elm Coast College",
                "country": "Ireland",
                "source": "https://example.test/finance",
                "beneficiary": "ECC-FIN",
                "providers": ["First Bank", "Second Bank"],
            },
        )
    )
    cid = body(student.post("/api/v1/cases", json={"title": "Spring semester"}))["id"]
    path = "/api/v1/cases/" + cid
    deadline = date.today() + timedelta(days=12)
    letter = f"University: Elm Coast College\nStudent: Example Student\nCountry: Ireland\nAnnual tuition EUR 12,000\nScholarship award EUR 800\nDeposit paid EUR 600\nCurrent instalment EUR 2,480.50\nReceipt deadline {deadline.isoformat()}\nPayment reference EC-8801\nBeneficiary: ECC-FIN"
    doc = body(
        student.post(
            path + "/documents?revision=1&consent=true",
            content=letter.encode(),
            headers={"Content-Type": "text/plain"},
        )
    )
    assert any(f["value"] == "2480.50" and f["label"] == "due" for f in doc["fields"])
    assert stranger.get(path).status_code == 404
    facts = {
        "revision": 2,
        "university_id": directory["id"],
        "institution": "Elm Coast College",
        "currency": "EUR",
        "amount": "2480.50",
        "deadline": str(deadline),
        "reference": "EC-8801",
        "beneficiary": "ECC-FIN",
        "confirmed": True,
    }
    body(student.put(path + "/facts", json=facts))
    quote = {
        "currency": "EUR",
        "net": "2480.50",
        "rate": "90.0",
        "eta": str(deadline),
        "expiry": str(date.today() + timedelta(days=2)),
        "beneficiary": "ECC-FIN",
        "charges": {"transfer": 0, "processing": 20, "intermediary": 0, "tax": 0},
    }
    for revision, provider, debit in [
        (3, "First Bank", 224000),
        (4, "Second Bank", 225000),
    ]:
        body(
            student.post(
                path + "/offers",
                json={
                    **quote,
                    "provider": provider,
                    "debit": debit,
                    "revision": revision,
                },
            )
        )
    rec = body(student.post(path + "/recommend", json={"revision": 5}))
    assert rec["detail"]["savings"] == 100000
    assert rec["detail"]["winner"] == next(
        r["id"] for r in rec["detail"]["rows"] if r["provider"] == "First Bank"
    )
    share = body(student.post(path + "/shares", json={"email": p["email"]}))
    tok = share["url"].split("token=")[1]
    assert parent.get(path).status_code == 404
    body(parent.post("/api/v1/shares/accept", json={"token": tok}))
    assert parent.get(path + "/documents/" + doc["id"]).status_code == 404
    assert (
        parent.post(
            path + "/offers",
            json={**quote, "revision": 5, "debit": 100, "provider": "Second Bank"},
        ).status_code
        == 404
    )
    body(
        parent.post(
            path + "/approvals",
            json={"decision": "approve", "revision": 5, "recommendation_id": rec["id"]},
        )
    )
    assert body(student.get(path))["approvals"][0]["decision"] == "approve"
    assert parent.get(path + "/report.pdf").content.startswith(b"%PDF")
    assert student.post(path + "/handoff", json={"revision": 5}).status_code == 503
    engine().dispose()  # re-open connections against persistent storage
    assert body(student.get(path))["title"] == "Spring semester"
    body(
        student.put(
            path + "/facts",
            json={
                **facts,
                "revision": 5,
                "deadline": str(deadline - timedelta(days=1)),
            },
        )
    )
    current = body(student.get(path))
    assert not current["approvals"] and not current["recommendation"]
    assert (
        parent.post(
            path + "/approvals",
            json={"decision": "approve", "revision": 5, "recommendation_id": rec["id"]},
        ).status_code
        == 409
    )
    body(student.delete(path + "/shares/" + current["shares"][0]["id"]))
    assert parent.get(path).status_code == 404
    assert parent.post("/api/v1/shares/accept", json={"token": tok}).status_code == 404
    assert body(student.get("/api/v1/notifications"))
    body(student.post("/api/v1/auth/logout"))
    assert student.get(path).status_code == 401


def test_local_ocr():
    im = Image.new("RGB", (1000, 170), "white")
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype(
        "C:/Windows/Fonts/arial.ttf"
        if os.name == "nt"
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        36,
    )
    draw.text((18, 10), "University: Elm Coast College", fill="black", font=font)
    draw.text((18, 70), "Current instalment EUR 2480.50", fill="black", font=font)
    buffer = BytesIO()
    im.save(buffer, format="PNG")
    out = read_document(buffer.getvalue(), "image/png")
    assert "2480.50" in out
    assert any(
        f["label"] == "due" and f["value"] == "2480.50" for f in extract(out)["fields"]
    )


def test_webhook_authentication(environment, monkeypatch):
    for k in flywire.keys:
        monkeypatch.setenv(k, "fixture")
    c = browser()
    r = c.post(
        "/api/v1/integrations/flywire/webhook",
        content=b"{}",
        headers={"X-Flywire-Digest": "invalid"},
    )
    assert r.status_code == 403
    assert (
        c.post(
            "/api/v1/integrations/flywire/webhook",
            content=b"{}",
            headers={"X-Flywire-Digest": flywire.signature(b"{}")},
        ).status_code
        == 422
    )
