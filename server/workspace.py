from datetime import date
from decimal import Decimal
from io import BytesIO
import secrets
from typing import Annotated, Literal
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import Field, field_validator
from sqlalchemy import select, insert, update, delete, func
from reportlab.pdfgen.canvas import Canvas

from . import schema_v1 as s
from .accounts import (
    DB,
    USER,
    Input,
    Email,
    Token,
    digest,
    origin,
    require,
    record,
    notice,
)
from .intelligence import MAX_BYTES, CURRENCIES, read_document, extract, minor

router = APIRouter(prefix="/api/v1")
Money = Annotated[Decimal, Field(ge=0, lt=10**12, decimal_places=2)]
Short = Annotated[str, Field(min_length=1, max_length=160)]


class NewCase(Input):
    title: Short


class Revision(Input):
    revision: int = Field(ge=1)


class Facts(Revision):
    institution: Short
    university_id: str | None = None
    currency: str
    amount: Money
    deadline: date
    reference: Short
    beneficiary: Short
    confirmed: Literal[True]

    @field_validator("amount")
    @classmethod
    def positive(cls, v):
        if not v:
            raise ValueError("Enter a positive fee.")
        return v

    @field_validator("currency")
    @classmethod
    def currency_ok(cls, v):
        if v not in CURRENCIES:
            raise ValueError("Unsupported currency.")
        return v


class Quote(Revision):
    provider: Short
    currency: str = Field(pattern="^[A-Z]{3}$")
    debit: Money | None = None
    net: Money | None = None
    rate: Decimal | None = Field(None, gt=0, lt=1000000, decimal_places=8)
    eta: date | None = None
    expiry: date | None = None
    beneficiary: Short
    charges: dict[Literal["transfer", "processing", "intermediary", "tax"], Money]


class Directory(Input):
    name: Short
    country: Short
    beneficiary: Short
    source: str = Field(max_length=500)
    providers: list[Short] = Field(default_factory=list, max_length=40)

    @field_validator("source")
    @classmethod
    def official(cls, v):
        if urlparse(v).scheme != "https" or not urlparse(v).hostname:
            raise ValueError("An HTTPS verification source is required.")
        return v


class Invite(Email):
    days: int = Field(default=7, ge=1, le=30)


class Vote(Revision):
    recommendation_id: str
    decision: Literal["approve", "reject", "correct"]
    note: str = Field(default="", max_length=300)


def rows(db, stmt):
    return [dict(r) for r in db.execute(stmt).mappings()]


def one(db, stmt):
    return db.execute(stmt).mappings().first()


def stored(db, table, **data):
    key = s.uid()
    db.execute(insert(table).values(id=key, **data))
    return key


def share_filter(user):
    return (
        (s.shares.c.parent_id == user["id"])
        & (s.shares.c.expires > s.now())
        & s.shares.c.revoked.is_(False)
    )


def case_for(db, user, cid, write=False):
    q = select(s.cases).where(s.cases.c.id == cid)
    c = one(db, q.with_for_update() if write else q)
    if not c:
        raise HTTPException(404, "Case unavailable.")
    if c["owner"] != user["id"] and (
        write
        or user["role"] != "parent"
        or not one(
            db,
            select(s.shares.c.id).where(s.shares.c.case_id == cid, share_filter(user)),
        )
    ):
        raise HTTPException(404, "Case unavailable.")
    return c


def check_revision(c, revision):
    if c["revision"] != revision:
        raise HTTPException(409, "Case changed. Reload before continuing.")


def advance(db, c, **changes):
    active = one(
        db,
        select(s.payments.c.id).where(
            s.payments.c.case_id == c["id"],
            ~s.payments.c.state.in_(["cancelled", "failed"]),
        ),
    )
    if active:
        raise HTTPException(
            409,
            "A payment request is active or delivered. Reconcile it before editing.",
        )
    n = db.execute(
        update(s.cases)
        .where(s.cases.c.id == c["id"], s.cases.c.revision == c["revision"])
        .values(revision=c["revision"] + 1, **changes)
    ).rowcount
    if n != 1:
        raise HTTPException(409, "Concurrent change. Reload the case.")


def due_day(db, cid):
    return db.scalar(select(s.deadlines.c.due).where(s.deadlines.c.case_id == cid))


def offers_for(db, cid):
    items = rows(
        db,
        select(s.offers)
        .where(s.offers.c.case_id == cid)
        .order_by(s.offers.c.created, s.offers.c.id),
    )
    for item in items:
        item["charges"] = {
            f["kind"]: f["paise"]
            for f in rows(db, select(s.fees).where(s.fees.c.offer_id == item["id"]))
        }
    return items


def norm(value):
    return " ".join((value or "").casefold().split())


def rank(db, c):
    university = one(
        db, select(s.universities).where(s.universities.c.id == c["university_id"])
    )
    deadline = due_day(db, c["id"])
    duplicate = db.scalar(
        select(s.payments.c.id)
        .join(s.cases)
        .where(
            s.cases.c.owner == c["owner"],
            s.cases.c.university_id == c["university_id"],
            s.cases.c.reference == c["reference"],
            s.cases.c.amount == c["amount"],
            ~s.payments.c.state.in_(["failed", "cancelled"]),
        )
        .limit(1)
    )
    evaluated = []
    eligible = []
    for offer in offers_for(db, c["id"]):
        reasons = []
        if duplicate:
            reasons.append("A matching active or delivered payment request exists.")
        if not c["reviewed"] or deadline is None:
            reasons.append("Confirm the bill and deadline.")
        if (
            not university
            or norm(c["institution"]) != norm(university["name"])
            or norm(c["beneficiary"]) != norm(university["beneficiary"])
            or norm(offer["beneficiary"]) != norm(c["beneficiary"])
        ):
            reasons.append(
                "Beneficiary does not match an independently reviewed directory record."
            )
        if (
            university
            and university["providers"]
            and norm(offer["provider"])
            not in {norm(p) for p in university["providers"]}
        ):
            reasons.append("University restricts this provider.")
        if offer["currency"] != c["currency"]:
            reasons.append("Net credit currency differs from the bill.")
        if (
            None in [offer[x] for x in ("net", "debit", "rate", "eta", "expiry")]
            or len(offer["charges"]) != 4
        ):
            reasons.append("Missing confirmed financial terms or charges.")
        if offer["expiry"] and offer["expiry"] < date.today():
            reasons.append("Quote has expired.")
        if offer["eta"] and (
            offer["eta"] < date.today() or deadline and offer["eta"] > deadline
        ):
            reasons.append("Estimated receipt falls outside the payment window.")
        if (
            offer["net"] is not None
            and c["amount"] is not None
            and offer["net"] != c["amount"]
        ):
            reasons.append(
                "Insufficient recipient amount."
                if offer["net"] < c["amount"]
                else "Overpayment."
            )
        if offer["debit"] is not None and (
            sum(offer["charges"].values()) > offer["debit"] or offer["debit"] <= 0
        ):
            reasons.append("Charges exceed the quoted total or total is invalid.")
        evaluated.append(
            {
                "id": offer["id"],
                "provider": offer["provider"],
                "reasons": reasons,
                "debit": offer["debit"],
            }
        )
        if not reasons:
            eligible.append(offer)
    eligible.sort(key=lambda o: (o["debit"], o["id"]))
    if eligible:
        minimum_fees = min(sum(o["charges"].values()) for o in eligible)
        by_id = {o["id"]: o for o in eligible}
        for row in evaluated:
            offer = by_id.get(row["id"])
            row["extra_charges_paise"] = (
                sum(offer["charges"].values()) - minimum_fees if offer else None
            )
    return {
        "winner": eligible[0]["id"] if eligible else None,
        "savings": eligible[1]["debit"] - eligible[0]["debit"]
        if len(eligible) > 1
        else None,
        "rows": evaluated,
    }


def latest(db, c):
    return one(
        db,
        select(s.recommendations)
        .where(
            s.recommendations.c.case_id == c["id"],
            s.recommendations.c.revision == c["revision"],
        )
        .order_by(s.recommendations.c.created.desc())
        .limit(1),
    )


def displayed_recommendation(db, c):
    rec = latest(db, c)
    if not rec:
        return None
    handed_off = db.scalar(
        select(s.payments.c.id).where(s.payments.c.recommendation_id == rec["id"])
    )
    if handed_off or rank(db, c) == rec["detail"]:
        return dict(rec)
    return None


def current_recommendation(db, c):
    rec = latest(db, c)
    if not rec or not rec["offer_id"] or rank(db, c) != rec["detail"]:
        raise HTTPException(409, "A fresh eligible recommendation is required.")
    return rec


@router.get("/cases")
def case_list(user=USER, db=DB):
    query = select(
        s.cases.c.id,
        s.cases.c.title,
        s.cases.c.institution,
        s.cases.c.amount,
        s.cases.c.currency,
        s.cases.c.revision,
        s.cases.c.created,
    )
    shared = select(s.shares.c.case_id).where(share_filter(user))
    return rows(
        db,
        query.where(
            (s.cases.c.owner == user["id"]) | s.cases.c.id.in_(shared)
        ).order_by(s.cases.c.created.desc()),
    )


@router.post("/cases", status_code=201)
def create_case(data: NewCase, user=USER, db=DB):
    require(user, "student")
    return {"id": stored(db, s.cases, owner=user["id"], title=data.title)}


@router.get("/cases/{cid}")
def detail(cid: str, user=USER, db=DB):
    c = case_for(db, user, cid)
    owner = c["owner"] == user["id"]
    rec = displayed_recommendation(db, c)
    result = {
        **c,
        "deadline": due_day(db, cid),
        "offers": offers_for(db, cid),
        "documents": [],
        "shares": [],
        "recommendation": rec,
        "approvals": rows(
            db,
            select(s.approvals)
            .join(s.shares)
            .where(
                s.approvals.c.case_id == cid,
                s.approvals.c.revision == c["revision"],
                s.shares.c.revoked.is_(False),
                s.shares.c.expires > s.now(),
            ),
        ),
        "payments": rows(
            db,
            select(
                s.payments.c.id,
                s.payments.c.state,
                s.payments.c.provider,
                s.payments.c.created,
            ).where(s.payments.c.case_id == cid),
        ),
    }
    if owner:
        result["documents"] = rows(
            db,
            select(
                s.documents.c.id,
                s.documents.c.kind,
                s.documents.c.media,
                s.documents.c.created,
            ).where(s.documents.c.case_id == cid),
        )
        result["shares"] = rows(
            db,
            select(
                s.shares.c.id, s.shares.c.email, s.shares.c.revoked, s.shares.c.expires
            ).where(s.shares.c.case_id == cid),
        )
    else:
        result["reference"] = "••" + (c["reference"] or "")[-2:]
    return result


@router.post("/cases/{cid}/documents", status_code=201)
async def upload(
    cid: str, request: Request, revision: int, consent: bool = False, user=USER, db=DB
):
    c = case_for(db, user, cid, True)
    check_revision(c, revision)
    if not consent:
        raise HTTPException(422, "Consent to local processing and storage is required.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Document exceeds 5 MiB.")
        data.extend(chunk)
    media = request.headers.get("content-type", "").split(";")[0]
    text = await run_in_threadpool(read_document, bytes(data), media)
    parsed = await run_in_threadpool(extract, text)
    advance(db, c, reviewed=False)
    did = stored(
        db,
        s.documents,
        case_id=cid,
        kind=parsed["kind"],
        media=media,
        body=bytes(data),
        text=text,
        issues=parsed["issues"],
        consent=True,
    )
    for f in parsed["fields"]:
        stored(db, s.fields, document_id=did, **f)
    record(db, user["id"], "document.analysed")
    return {"id": did, **parsed, "text": text}


@router.get("/cases/{cid}/documents/{did}")
def document(cid: str, did: str, user=USER, db=DB):
    c = case_for(db, user, cid)
    if c["owner"] != user["id"]:
        raise HTTPException(404)
    doc = one(
        db,
        select(s.documents.c.text, s.documents.c.kind, s.documents.c.issues).where(
            s.documents.c.case_id == cid, s.documents.c.id == did
        ),
    )
    if not doc:
        raise HTTPException(404)
    return {
        **doc,
        "fields": rows(
            db,
            select(
                s.fields.c.id, s.fields.c.label, s.fields.c.value, s.fields.c.line
            ).where(s.fields.c.document_id == did),
        ),
    }


class Correction(Revision):
    field_id: str | None = Field(default=None, max_length=64)
    line: int = Field(ge=0, le=800)
    label: str = Field(pattern=r"^[a-z_]{1,40}$")
    value: str = Field(min_length=1, max_length=250)


@router.patch("/cases/{cid}/documents/{did}/field")
def correct_field(cid: str, did: str, data: Correction, user=USER, db=DB):
    c = case_for(db, user, cid, True)
    check_revision(c, data.revision)
    query = (
        select(s.fields.c.id)
        .join(s.documents)
        .where(
            s.documents.c.case_id == cid,
            s.fields.c.document_id == did,
            s.fields.c.line == data.line,
            s.fields.c.label == data.label,
        )
    )
    if data.field_id:
        query = query.where(s.fields.c.id == data.field_id)
    candidates = db.scalars(query.limit(2)).all()
    if len(candidates) > 1:
        raise HTTPException(409, "Select the specific field on this source line.")
    if not candidates:
        raise HTTPException(404, "Source field unavailable.")
    advance(db, c, reviewed=False)
    db.execute(
        update(s.fields).where(s.fields.c.id == candidates[0]).values(value=data.value)
    )
    record(db, user["id"], "document.field.corrected")
    return {"message": "Field corrected. Review the bill again before comparing."}


@router.delete("/cases/{cid}/documents/{did}")
def erase_document(cid: str, did: str, revision: int, user=USER, db=DB):
    c = case_for(db, user, cid, True)
    check_revision(c, revision)
    result = db.execute(
        delete(s.documents).where(s.documents.c.case_id == cid, s.documents.c.id == did)
    )
    if not result.rowcount:
        raise HTTPException(404)
    advance(db, c, reviewed=False)
    record(db, user["id"], "document.deleted")
    return {"message": "Document and extracted fields deleted."}


@router.put("/cases/{cid}/facts")
def confirm_facts(cid: str, data: Facts, user=USER, db=DB):
    c = case_for(db, user, cid, True)
    check_revision(c, data.revision)
    if data.university_id and not db.scalar(
        select(s.universities.c.id).where(s.universities.c.id == data.university_id)
    ):
        raise HTTPException(422, "Unknown directory record.")
    advance(
        db,
        c,
        **data.model_dump(exclude={"revision", "deadline", "confirmed", "amount"}),
        amount=minor(data.amount),
        reviewed=True,
    )
    db.execute(delete(s.deadlines).where(s.deadlines.c.case_id == cid))
    stored(db, s.deadlines, case_id=cid, due=data.deadline)
    record(db, user["id"], "case.confirmed")
    return {"message": "Reviewed fields saved."}


@router.post("/cases/{cid}/offers")
def add_quote(cid: str, data: Quote, user=USER, db=DB):
    c = case_for(db, user, cid, True)
    check_revision(c, data.revision)
    advance(db, c)
    if data.debit == 0:
        raise HTTPException(422, "Total debit must be positive.")
    oid = stored(
        db,
        s.offers,
        case_id=cid,
        **data.model_dump(exclude={"revision", "charges", "debit", "net"}),
        debit=minor(data.debit) if data.debit is not None else None,
        net=minor(data.net) if data.net is not None else None,
    )
    for k, v in data.charges.items():
        stored(db, s.fees, offer_id=oid, kind=k, paise=minor(v))
    return {"id": oid}


@router.delete("/cases/{cid}/offers/{oid}")
def remove_quote(cid: str, oid: str, revision: int, user=USER, db=DB):
    c = case_for(db, user, cid, True)
    check_revision(c, revision)
    advance(db, c)
    db.execute(delete(s.offers).where(s.offers.c.id == oid, s.offers.c.case_id == cid))
    return {"message": "Quote removed."}


@router.post("/cases/{cid}/recommend")
def recommend(cid: str, data: Revision, user=USER, db=DB):
    c = case_for(db, user, cid, True)
    check_revision(c, data.revision)
    decision = rank(db, c)
    prev = latest(db, c)
    if prev and prev["detail"] == decision:
        return dict(prev)
    if prev:
        advance(db, c)
    revision = c["revision"] + bool(prev)
    rid = stored(
        db,
        s.recommendations,
        case_id=cid,
        revision=revision,
        offer_id=decision["winner"],
        detail=decision,
    )
    return {"id": rid, "detail": decision, "revision": revision}


@router.get("/universities")
def directory(user=USER, db=DB):
    return rows(db, select(s.universities).order_by(s.universities.c.name))


@router.post("/admin/universities")
def add_university(data: Directory, user=USER, db=DB):
    require(user, "admin")
    record(db, user["id"], "directory.attested")
    return {"id": stored(db, s.universities, **data.model_dump())}


@router.post("/cases/{cid}/shares")
def share(cid: str, data: Invite, user=USER, db=DB):
    case_for(db, user, cid, True)
    raw = secrets.token_urlsafe(32)
    stored(
        db,
        s.shares,
        case_id=cid,
        email=data.email,
        digest=digest(raw),
        expires=s.now() + 86400 * data.days,
    )
    return {"url": origin() + "/#/accept?token=" + raw}


@router.post("/shares/accept")
def accept(data: Token, user=USER, db=DB):
    require(user, "parent")
    cid = db.execute(
        update(s.shares)
        .where(
            s.shares.c.digest == digest(data.token),
            s.shares.c.email == user["email"],
            s.shares.c.expires > s.now(),
            s.shares.c.revoked.is_(False),
        )
        .values(parent_id=user["id"])
        .returning(s.shares.c.case_id)
    ).scalar_one_or_none()
    if not cid:
        raise HTTPException(404, "Invitation unavailable for this account.")
    return {"id": cid}


@router.delete("/cases/{cid}/shares/{sid}")
def revoke(cid: str, sid: str, user=USER, db=DB):
    case_for(db, user, cid, True)
    db.execute(
        update(s.shares)
        .where(s.shares.c.case_id == cid, s.shares.c.id == sid)
        .values(revoked=True)
    )
    return {"message": "Invitation and shared access revoked."}


@router.post("/cases/{cid}/approvals")
def approve(cid: str, data: Vote, user=USER, db=DB):
    require(user, "parent")
    c = case_for(db, user, cid)
    db.execute(select(s.cases.c.id).where(s.cases.c.id == cid).with_for_update())
    c = case_for(db, user, cid)
    check_revision(c, data.revision)
    rec = current_recommendation(db, c)
    if rec["id"] != data.recommendation_id:
        raise HTTPException(409, "Recommendation changed.")
    sh = one(
        db,
        select(s.shares)
        .where(s.shares.c.case_id == cid, share_filter(user))
        .with_for_update(),
    )
    if not sh:
        raise HTTPException(403)
    db.execute(
        delete(s.approvals).where(
            s.approvals.c.share_id == sh["id"],
            s.approvals.c.recommendation_id == rec["id"],
        )
    )
    stored(db, s.approvals, case_id=cid, share_id=sh["id"], **data.model_dump())
    notice(db, c["owner"], "Family review updated: " + data.decision)
    return {"message": "Family decision recorded."}


@router.get("/cases/{cid}/report.pdf")
def report(cid: str, user=USER, db=DB):
    c = case_for(db, user, cid)
    rec = displayed_recommendation(db, c)
    buf = BytesIO()
    pdf = Canvas(buf)
    y = 790

    def line(value):
        nonlocal y
        if y < 50:
            pdf.showPage()
            y = 790
        pdf.drawString(42, y, str(value)[:100])
        y -= 21

    line("FeeRoute AI | Family comparison report")
    line(c["title"])
    line(c["institution"] or "Institution awaiting review")
    line(
        f"Bill: {c['currency'] or ''} {(c['amount'] or 0) / 100:,.2f}"
        if c["amount"] is not None
        else "Bill awaiting review"
    )
    line(f"Receipt deadline: {due_day(db, cid) or 'Awaiting review'}")
    line("Reference: **" + (c["reference"] or "")[-2:])
    if rec:
        if db.scalar(
            select(s.payments.c.id).where(s.payments.c.recommendation_id == rec["id"])
        ):
            line("Comparison recorded at payment handoff.")
        for item in rec["detail"]["rows"]:
            line(
                item["provider"]
                + " | "
                + (
                    "INR %.2f" % (item["debit"] / 100)
                    if item["debit"]
                    else "Incomplete debit"
                )
            )
            line(
                ", ".join(item["reasons"])
                or ("Recommended" if item["id"] == rec["offer_id"] else "Eligible")
            )
    else:
        line("A current comparison is needed.")
    line("Estimates only. Confirm final terms with the authorised provider.")
    pdf.save()
    return Response(
        buf.getvalue(),
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="FeeRoute-family-report.pdf"'
        },
    )


@router.get("/notifications")
def notifications(user=USER, db=DB):
    return rows(
        db,
        select(s.notifications)
        .where(s.notifications.c.user_id == user["id"])
        .order_by(s.notifications.c.created.desc()),
    )


@router.post("/notifications/read")
def mark_read(user=USER, db=DB):
    db.execute(
        update(s.notifications)
        .where(s.notifications.c.user_id == user["id"])
        .values(seen=True)
    )
    return {"message": "Marked as read."}


@router.get("/admin")
def admin(user=USER, db=DB):
    require(user, "admin")
    return {
        "counts": {
            t.name: db.scalar(select(func.count()).select_from(t))
            for t in (s.users, s.cases, s.documents, s.universities, s.payments)
        },
        "events": rows(
            db,
            select(s.audit.c.action, s.audit.c.created)
            .order_by(s.audit.c.created.desc())
            .limit(30),
        ),
    }
