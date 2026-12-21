"""Sandbox protocol fixtures. These tests make no external payment requests."""

import base64
from datetime import date, timedelta
import hmac
import json

import httpx
import pytest
from sqlalchemy import select
from server import schema_v1 as s
from server.database import engine
from server.integrations import flywire
from server.workspace import stored, rank
from test_workspace import account, body, browser


@pytest.fixture
def approved_case(environment, monkeypatch):
    client, user = account(environment, "payment-student", "student")
    _, parent = account(environment, "payment-parent", "parent")
    due = date.today() + timedelta(days=7)
    with engine().begin() as db:
        university = stored(
            db,
            s.universities,
            name="College",
            country="Ireland",
            beneficiary="COLLEGE",
            source="https://example.test",
            providers=["Flywire"],
        )
        case = stored(
            db,
            s.cases,
            owner=user["id"],
            university_id=university,
            title="Sandbox case",
            institution="College",
            reviewed=True,
            amount=248050,
            currency="EUR",
            reference="C-17",
            beneficiary="COLLEGE",
        )
        stored(db, s.deadlines, case_id=case, due=due)
        offer = stored(
            db,
            s.offers,
            case_id=case,
            provider="Flywire",
            currency="EUR",
            net=248050,
            debit=22500000,
            rate=90,
            eta=due,
            expiry=due,
            beneficiary="COLLEGE",
        )
        for name in ("transfer", "processing", "intermediary", "tax"):
            stored(db, s.fees, offer_id=offer, kind=name, paise=0)
        facts = db.execute(select(s.cases).where(s.cases.c.id == case)).mappings().one()
        rec = stored(
            db,
            s.recommendations,
            case_id=case,
            revision=1,
            offer_id=offer,
            detail=rank(db, facts),
        )
        share = stored(
            db,
            s.shares,
            case_id=case,
            email=parent["email"],
            digest=s.uid(),
            parent_id=parent["id"],
            expires=s.now() + 3600,
        )
        stored(
            db,
            s.approvals,
            case_id=case,
            share_id=share,
            recommendation_id=rec,
            revision=1,
            decision="approve",
            note="",
        )
    for name, value in zip(
        flywire.keys, ("test-only-secret", "test-only-key", "TST", university, "EUR")
    ):
        monkeypatch.setenv(name, value)
    return client, "/api/v1/cases/" + case + "/handoff"


def signed(message):
    return base64.b64encode(
        hmac.digest(b"test-only-secret", message, "sha256")
    ).decode()


def test_provider_handoff_and_confirmation(approved_case, monkeypatch):
    client, path = approved_case
    monkeypatch.setenv("FLYWIRE_REFERENCE_FIELD", "student_ref")
    captured = []
    tracking = "TST123456789"
    link = "https://payment.demo.flywire.com/test-checkout"
    record = {
        "status": "initiated",
        "payment_id": tracking,
        "amount_to": 248050,
        "currency_to": "EUR",
        "recipient": {"id": "TST"},
    }

    def post(url, **args):
        if url.endswith("/cancel"):
            assert args["headers"]["X-Authentication-Key"] == "test-only-key"
            record["status"] = "cancelled"
        else:
            assert url == "https://gateway.demo.flywire.com/v1/transfers.json"
            raw = args["content"]
            assert args["headers"]["X-Flywire-Digest"] == signed(raw)
            request = json.loads(raw)
            assert (
                request["amount"] == 248050 and request["payment_destination"] == "TST"
            )
            assert request["dynamic_fields"] == {"student_ref": "C-17"}
            assert request["days_to_expire"] == "1"
            captured.append(request["callback_id"])
        return httpx.Response(
            200, json={"url": link}, request=httpx.Request("POST", url)
        )

    def get(url, **args):
        assert (
            url
            == "https://api-platform-sandbox.flywire.com/payments/v1/payments/"
            + tracking
        )
        assert args["headers"]["X-Authentication-Key"] == "test-only-key"
        return httpx.Response(200, json=record, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(httpx, "get", get)
    first = body(client.post(path, json={"revision": 1}))
    assert first["state"] == "link_ready" and first["redirect"] == link
    assert body(client.post(path, json={"revision": 1})) == first
    assert client.get("/api/ready").status_code == 200
    assert captured == [first["id"]]
    assert body(client.get(path.removesuffix("/handoff")))["recommendation"]["offer_id"]
    pid = first["id"]
    record["external_reference"] = pid
    payload = json.dumps(
        {
            "data": {
                "external_reference": pid,
                "payment_id": tracking,
                "status": "delivered",
            }
        }
    ).encode()

    def callback():
        return browser().post(
            "/api/v1/integrations/flywire/webhook",
            content=payload,
            headers={"X-Flywire-Digest": signed(payload)},
        )

    record["recipient"]["id"] = "OTHER"
    assert callback().status_code == 409
    record["recipient"]["id"] = "TST"
    record["amount_to"] = 248000
    assert callback().status_code == 409
    record["amount_to"] = 248050
    assert body(callback())["state"] == "initiated"
    assert body(callback())["state"] == "initiated"
    history = body(client.get("/api/v1/payments"))
    assert [e["state"] for e in history[0]["events"]] == ["initiated"]
    assert (
        body(
            client.post(
                "/api/v1/payments/" + pid + "/cancel", json={"tracking": tracking}
            )
        )["state"]
        == "cancelled"
    )
    retry = body(client.post("/api/v1/payments/" + pid + "/retry"))
    assert retry["case_id"] == path.split("/")[-2]
    assert client.post(path, json={"revision": 2}).status_code == 409


def test_delivered_callback_during_link_creation(approved_case, monkeypatch):
    client, path = approved_case

    def early_callback(c, pid):
        tracking = "TST123456789"
        monkeypatch.setattr(
            flywire,
            "lookup",
            lambda ref: {
                "payment_id": ref,
                "external_reference": pid,
                "amount_to": c["amount"],
                "currency_to": c["currency"],
                "recipient": {"id": "TST"},
                "status": "delivered",
            },
        )
        payload = json.dumps(
            {"data": {"external_reference": pid, "payment_id": tracking}}
        ).encode()
        confirmed = browser().post(
            "/api/v1/integrations/flywire/webhook",
            content=payload,
            headers={"X-Flywire-Digest": signed(payload)},
        )
        assert body(confirmed)["state"] == "delivered"
        return "https://payment.demo.flywire.com/test-only"

    monkeypatch.setattr(flywire, "link", early_callback)
    result = body(client.post(path, json={"revision": 1}))
    assert result["state"] == "delivered" and result["redirect"] is None
    assert body(client.post(path, json={"revision": 1})) == result


def test_unknown_handoff_requires_reconciliation(approved_case, monkeypatch):
    client, path = approved_case

    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("Synthetic transport timeout")

    monkeypatch.setattr(httpx, "post", timeout)
    first = body(client.post(path, json={"revision": 1}))
    assert first["state"] == "reconcile_required" and first["redirect"] is None
    assert body(client.post(path, json={"revision": 1})) == first
    assert client.post("/api/v1/payments/" + first["id"] + "/retry").status_code == 409
