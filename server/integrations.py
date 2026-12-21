"""Public FX and sandbox-only payment adapters. No live settlement endpoints."""

import base64
from datetime import date, timedelta
from decimal import Decimal
import hashlib
import hmac
import json
import os
import re
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as lite_insert

from . import schema_v1 as s
from .database import engine
from .payment_terms import terms
from .accounts import DB, USER, Input, origin, notice, require
from .workspace import (
    case_for,
    check_revision,
    current_recommendation,
    stored,
    one,
    rows,
    Revision,
)
from .intelligence import CURRENCIES

router = APIRouter(prefix="/api/v1")
SOURCE = "Frankfurter"


@router.get("/fx/{base}")
def forex(base: str, user=USER, db=DB):
    if base not in CURRENCIES or base == "INR":
        raise HTTPException(422, "Choose a supported foreign currency.")
    query = (
        select(s.rates.c.day, s.rates.c.rate, s.rates.c.created)
        .where(
            s.rates.c.base == base, s.rates.c.quote == "INR", s.rates.c.source == SOURCE
        )
        .order_by(s.rates.c.day.desc())
        .limit(32)
    )
    cache = rows(db, query)
    fresh = cache and max(x["created"] for x in cache) > s.now() - 3600
    status = "cached"
    if not fresh:
        try:
            response = httpx.get(
                "https://api.frankfurter.dev/v2/rates",
                params={
                    "base": base,
                    "quotes": "INR",
                    "from": (date.today() - timedelta(days=30)).isoformat(),
                },
                timeout=10,
            )
            response.raise_for_status()
            items = response.json()
            valid = [
                (date.fromisoformat(r["date"]), Decimal(str(r["rate"])))
                for r in items
                if r["base"] == base
                and r["quote"] == "INR"
                and Decimal(str(r["rate"])) > 0
            ]
            if not valid:
                raise ValueError
            make = pg_insert if db.dialect.name == "postgresql" else lite_insert
            for day, rate in valid:
                cmd = make(s.rates).values(
                    id=s.uid(),
                    base=base,
                    quote="INR",
                    day=day,
                    rate=rate,
                    source=SOURCE,
                    created=s.now(),
                )
                db.execute(
                    cmd.on_conflict_do_update(
                        index_elements=["base", "quote", "day", "source"],
                        set_={"rate": rate, "created": s.now()},
                    )
                )
            cache = rows(db, query)
            status = "refreshed"
        except (httpx.HTTPError, ValueError, TypeError, KeyError):
            if not cache:
                raise HTTPException(
                    503,
                    "Reference-rate service unavailable. No cached observation for this currency.",
                ) from None
            status = "offline cache"
    return {
        "base": base,
        "quote": "INR",
        "source": SOURCE,
        "status": status,
        "observations": list(reversed(cache)),
    }


class Flywire:
    name = "Flywire"
    keys = (
        "FLYWIRE_SHARED_SECRET",
        "FLYWIRE_API_KEY",
        "FLYWIRE_PORTAL",
        "FLYWIRE_DIRECTORY_ID",
        "FLYWIRE_CURRENCY",
    )

    def ready(self):
        return all(os.getenv(k) for k in self.keys)

    def signature(self, body):
        return base64.b64encode(
            hmac.digest(os.environ["FLYWIRE_SHARED_SECRET"].encode(), body, "sha256")
        ).decode()

    def link(self, c, pid):
        data = {
            "provider": "PayByJSON",
            "payment_destination": os.environ["FLYWIRE_PORTAL"],
            "amount": c["amount"],
            "max_amount": c["amount"],
            "country": "IN",
            "callback_id": pid,
            "callback_version": "2",
            "callback_url": origin() + "/api/v1/integrations/flywire/webhook",
            "days_to_expire": "1",
        }
        reference_field = os.getenv("FLYWIRE_REFERENCE_FIELD")
        if reference_field:
            data["dynamic_fields"] = {reference_field: c["reference"]}
        body = json.dumps(data, separators=(",", ":")).encode()
        resp = httpx.post(
            "https://gateway.demo.flywire.com/v1/transfers.json",
            content=body,
            headers={
                "Content-Type": "application/json",
                "X-Flywire-Digest": self.signature(body),
            },
            timeout=12,
        )
        resp.raise_for_status()
        url = resp.json()["url"]
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname != "payment.demo.flywire.com":
            raise ValueError("Unexpected sandbox destination")
        return url

    def lookup(self, tracking, cancel=False):
        if not re.fullmatch("[A-Za-z0-9]{5,32}", tracking):
            raise HTTPException(422, "Invalid provider reference.")
        url = (
            "https://api-platform-sandbox.flywire.com/payments/v1/payments/" + tracking
        )
        headers = {"X-Authentication-Key": os.environ["FLYWIRE_API_KEY"]}
        if cancel:
            resp = httpx.post(url + "/cancel", headers=headers, timeout=10)
            resp.raise_for_status()
        resp = httpx.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        return resp.json()


flywire = Flywire()
adapters = {"flywire": flywire}


@router.get("/integrations")
def status(user=USER):
    return {
        "flywire": "configured, sandbox verification required"
        if flywire.ready()
        else "requires external credentials",
        "live_processing": False,
        "chain": 11155111,
        "contract": os.getenv("FEEROUTE_CONTRACT") or None,
        "rpc_configured": bool(os.getenv("SEPOLIA_RPC_URL")),
    }


@router.post("/cases/{cid}/handoff")
def handoff(cid: str, data: Revision, user=USER, db=DB):
    require(user, "student")
    if not flywire.ready():
        raise HTTPException(
            503,
            "Flywire sandbox requires partner credentials and a mapped university portal.",
        )
    db.execute(select(s.users.c.id).where(s.users.c.id == user["id"]).with_for_update())
    c = case_for(db, user, cid, True)
    check_revision(c, data.revision)
    existing = one(
        db,
        select(s.payments).where(
            s.payments.c.case_id == cid, s.payments.c.revision == data.revision
        ),
    )
    if existing:
        existing_offer = one(
            db,
            select(s.offers)
            .join(s.recommendations, s.recommendations.c.offer_id == s.offers.c.id)
            .where(s.recommendations.c.id == existing["recommendation_id"]),
        )
        votes = rows(
            db,
            select(s.approvals.c.decision)
            .join(s.shares)
            .where(
                s.approvals.c.recommendation_id == existing["recommendation_id"],
                s.shares.c.revoked.is_(False),
                s.shares.c.expires > s.now(),
            ),
        )
        usable = (
            existing["state"] == "link_ready"
            and s.now() < existing["created"] + 600
            and existing_offer
            and existing_offer["expiry"] >= date.today()
            and votes
            and all(v["decision"] == "approve" for v in votes)
        )
        return {
            "id": existing["id"],
            "state": existing["state"],
            "redirect": existing["redirect"] if usable else None,
        }
    rec = current_recommendation(db, c)
    offer = one(db, select(s.offers).where(s.offers.c.id == rec["offer_id"]))
    if (
        offer["provider"].casefold() not in adapters
        or c["university_id"] != os.environ["FLYWIRE_DIRECTORY_ID"]
        or c["currency"] != os.environ["FLYWIRE_CURRENCY"]
    ):
        raise HTTPException(
            409,
            "The selected quote or university is outside the configured sandbox portal.",
        )
    votes = rows(
        db,
        select(s.approvals.c.decision)
        .join(s.shares)
        .where(
            s.approvals.c.recommendation_id == rec["id"],
            s.shares.c.revoked.is_(False),
            s.shares.c.expires > s.now(),
        ),
    )
    if not votes or any(v["decision"] != "approve" for v in votes):
        raise HTTPException(409, "A current family approval is required.")
    pid = stored(
        db,
        s.payments,
        case_id=cid,
        revision=data.revision,
        recommendation_id=rec["id"],
        state="creating",
        provider=flywire.name,
    )
    db.execute(
        terms.insert().values(
            payment_id=pid,
            amount=c["amount"],
            currency=c["currency"],
            portal=os.environ["FLYWIRE_PORTAL"],
        )
    )
    db.commit()  # Durable reservation precedes the network call, including on process failure.
    redirect = None
    try:
        redirect = flywire.link(c, pid)
        state = "link_ready"
    except httpx.HTTPStatusError as err:
        state = (
            "failed"
            if err.response.status_code in (400, 401, 403, 404, 422)
            else "reconcile_required"
        )
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        state = "reconcile_required"
    with engine().begin() as conn:
        conn.execute(
            update(s.payments)
            .where(s.payments.c.id == pid, s.payments.c.state == "creating")
            .values(state=state, redirect=redirect)
        )
        saved = one(
            conn,
            select(s.payments.c.id, s.payments.c.state, s.payments.c.redirect).where(
                s.payments.c.id == pid
            ),
        )
    return saved


def verified_update(db, payment, tracking):
    c = one(db, select(s.cases).where(s.cases.c.id == payment["case_id"]))
    snapshot = one(db, select(terms).where(terms.c.payment_id == payment["id"]))
    if not snapshot:
        raise HTTPException(
            409, "This historical request requires manual provider verification."
        )
    try:
        raw = flywire.lookup(tracking)
        if not isinstance(raw, dict):
            raise ValueError
        data = raw.get("payment", raw)
        state = data["status"]
        if not isinstance(state, str):
            raise ValueError
        match = (
            data.get("external_reference") == payment["id"]
            and str(data["amount_to"]) == str(snapshot["amount"])
            and data["currency_to"] == snapshot["currency"]
            and data["recipient"]["id"] == snapshot["portal"]
            and data["payment_id"] == tracking
        )
    except (KeyError, ValueError, TypeError, httpx.HTTPError):
        raise HTTPException(502, "Provider reconciliation unavailable.") from None
    if not match or state not in {
        "initiated",
        "authorized",
        "processed",
        "guaranteed",
        "delivered",
        "failed",
        "cancelled",
        "reversed",
    }:
        raise HTTPException(409, "Provider record does not match this request.")
    if payment["tracking"] and payment["tracking"] != tracking:
        raise HTTPException(409, "Conflicting provider reference.")
    db.execute(
        update(s.payments)
        .where(s.payments.c.id == payment["id"])
        .values(state=state, tracking=tracking, redirect=None)
    )
    key = hashlib.sha256((tracking + "|" + state).encode()).hexdigest()
    if not db.scalar(select(s.events.c.id).where(s.events.c.event_key == key)):
        stored(db, s.events, payment_id=payment["id"], event_key=key, state=state)
        notice(db, c["owner"], "Sandbox provider status: " + state)
    return {"state": state}


@router.post("/integrations/flywire/webhook")
async def webhook(request: Request, db=DB):
    if not flywire.ready():
        raise HTTPException(503, "Sandbox adapter is not configured.")
    body = await request.body()
    if not hmac.compare_digest(
        flywire.signature(body), request.headers.get("X-Flywire-Digest", "")
    ):
        raise HTTPException(403, "Invalid provider signature.")
    try:
        payload = json.loads(body)["data"]
        pid = payload["external_reference"]
        tracking = payload["payment_id"]
        if not isinstance(pid, str) or not isinstance(tracking, str):
            raise ValueError
    except (KeyError, ValueError, TypeError):
        raise HTTPException(422, "Invalid payment notification.") from None
    p = one(db, select(s.payments).where(s.payments.c.id == pid).with_for_update())
    if not p:
        raise HTTPException(404)
    return verified_update(db, p, tracking)


@router.get("/payments")
def history(user=USER, db=DB):
    result = rows(
        db,
        select(
            s.payments.c.id,
            s.payments.c.case_id,
            s.cases.c.title,
            s.payments.c.provider,
            s.payments.c.state,
            s.payments.c.created,
        )
        .join(s.cases)
        .where(s.cases.c.owner == user["id"])
        .order_by(s.payments.c.created.desc()),
    )
    for payment in result:
        payment["events"] = rows(
            db,
            select(s.events.c.created, s.events.c.state)
            .where(s.events.c.payment_id == payment["id"])
            .order_by(s.events.c.created),
        )
    return result


@router.post("/payments/{pid}/retry")
def retry(pid: str, user=USER, db=DB):
    from .workspace import advance, rank

    payment = one(
        db,
        select(s.payments)
        .join(s.cases)
        .where(s.payments.c.id == pid, s.cases.c.owner == user["id"]),
    )
    if not payment:
        raise HTTPException(404)
    c = case_for(db, user, payment["case_id"], True)
    if (
        payment["state"] not in ("failed", "cancelled")
        or payment["revision"] != c["revision"]
    ):
        raise HTTPException(
            409,
            "Only the latest definitively failed or cancelled request can be retried.",
        )
    decision = rank(db, c)
    if not decision["winner"]:
        raise HTTPException(409, "Refresh quote terms before retrying.")
    advance(db, c)
    stored(
        db,
        s.recommendations,
        case_id=c["id"],
        revision=c["revision"] + 1,
        offer_id=decision["winner"],
        detail=decision,
    )
    return {
        "case_id": c["id"],
        "message": "New attempt prepared. Review the current offer and obtain a fresh approval.",
    }


class Track(Input):
    tracking: str


@router.post("/payments/{pid}/{action}")
def reconcile(pid: str, action: str, data: Track, user=USER, db=DB):
    p = one(
        db,
        select(s.payments)
        .join(s.cases)
        .where(s.payments.c.id == pid, s.cases.c.owner == user["id"])
        .with_for_update(),
    )
    if not p:
        raise HTTPException(404)
    if not flywire.ready():
        raise HTTPException(503, "Sandbox credentials required.")
    if action == "cancel":
        if not p["tracking"] or p["state"] not in ("initiated", "failed"):
            raise HTTPException(
                409, "Provider cancellation unavailable for this state."
            )
        try:
            flywire.lookup(p["tracking"], cancel=True)
        except httpx.HTTPError:
            raise HTTPException(
                502, "Provider cancellation could not be verified."
            ) from None
    elif action != "reconcile":
        raise HTTPException(404)
    return verified_update(db, p, p["tracking"] or data.tracking)


class ChainTx(Input):
    tx: str


@router.get("/blockchain/history")
def chain_history(user=USER, db=DB):
    return rows(
        db,
        select(s.rounds)
        .where(s.rounds.c.owner == user["id"])
        .order_by(s.rounds.c.created.desc()),
    )


@router.post("/blockchain/history")
def chain_receipt(data: ChainTx, user=USER, db=DB):
    rpc = os.getenv("SEPOLIA_RPC_URL")
    address = os.getenv("FEEROUTE_CONTRACT", "").lower()
    if not rpc or not address:
        raise HTTPException(
            503, "Sepolia RPC and verified deployment address required."
        )
    if not re.fullmatch("0x[0-9a-fA-F]{64}", data.tx):
        raise HTTPException(422, "Invalid transaction hash.")

    def call(method, params):
        res = httpx.post(
            rpc,
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
            timeout=12,
        )
        res.raise_for_status()
        return res.json()["result"]

    try:
        if int(call("eth_chainId", []), 16) != 11155111:
            raise ValueError
        receipt = call("eth_getTransactionReceipt", [data.tx])
        if (
            not receipt
            or receipt["status"] != "0x1"
            or (receipt.get("to") or "").lower() != address
        ):
            raise ValueError
    except (ValueError, KeyError, httpx.HTTPError):
        raise HTTPException(
            409, "No matching successful Sepolia contract receipt verified."
        ) from None
    before = db.scalar(
        select(s.rounds.c.id).where(
            s.rounds.c.owner == user["id"], s.rounds.c.tx == data.tx
        )
    )
    return {
        "id": before
        or stored(
            db, s.rounds, owner=user["id"], chain=11155111, address=address, tx=data.tx
        ),
        "block": receipt["blockNumber"],
    }
