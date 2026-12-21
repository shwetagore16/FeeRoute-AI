"""Session and account lifecycle. Only digests of random bearer tokens enter SQL."""

import hashlib
import os
import re
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, delete, insert, update
from sqlalchemy.exc import IntegrityError

from .database import database
from . import schema_v1 as s
from . import gmail

router = APIRouter(prefix="/api/v1")
DB = Depends(database, scope="function")
hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=1)
dummy = hasher.hash(secrets.token_urlsafe(32))


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def clean_email(value):
    value = value.strip().lower()
    if not re.fullmatch(r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+", value) or len(value) > 254:
        raise ValueError("Enter a valid email address.")
    return value


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Email(Input):
    email: str = Field(max_length=254)
    _email = field_validator("email")(clean_email)


class Login(Email):
    password: str = Field(min_length=1, max_length=128)


class Register(Login):
    name: str = Field(min_length=1, max_length=100)
    role: Literal["student", "parent"]
    password: str = Field(min_length=12, max_length=128)


class Token(Input):
    token: str = Field(min_length=24, max_length=128)


class Reset(Token):
    password: str = Field(min_length=12, max_length=128)


class Profile(Input):
    name: str = Field(min_length=1, max_length=100)
    language: Literal["en", "hi"]


class Password(Input):
    password: str = Field(min_length=1, max_length=128)


def origin():
    return os.getenv("PUBLIC_ORIGIN", "http://127.0.0.1:8047").rstrip("/")


def cookie_name():
    return "__Host-feeroute" if origin().startswith("https://") else "feeroute_local"


def account(request: Request, db=DB):
    raw = request.cookies.get(cookie_name(), "")
    row = (
        db.execute(
            select(s.users)
            .join(s.sessions, s.sessions.c.user_id == s.users.c.id)
            .where(s.sessions.c.digest == digest(raw), s.sessions.c.expires > s.now())
        )
        .mappings()
        .first()
    )
    if not row:
        raise HTTPException(401, "Sign in to your FeeRoute account.")
    return row


USER = Depends(account)


def require(user, *roles):
    if user["role"] not in roles:
        raise HTTPException(403, "Your role cannot perform this action.")


def record(db, user, action):
    db.execute(insert(s.audit).values(user_id=user, action=action))


def notice(db, user, message):
    db.execute(insert(s.notifications).values(user_id=user, message=message))


def public(user):
    return {k: user[k] for k in ("id", "name", "email", "role", "language", "verified")}


def windows_sender():
    if (
        os.name == "nt"
        and os.getenv("FEEROUTE_WINDOWS_GMAIL") == "1"
        and not os.getenv("SMTP_HOST")
        and origin().startswith(("http://127.0.0.1:", "http://localhost:"))
    ):
        try:
            return gmail.load_sender()
        except OSError:
            raise HTTPException(
                503, "The local Gmail sender could not be loaded."
            ) from None
    return None


def local_spool(sender):
    if (
        not sender
        and not os.getenv("SMTP_HOST")
        and origin().startswith(("http://127.0.0.1:", "http://localhost:"))
    ):
        return os.getenv("LOCAL_MAIL_DIR")
    return None


def inbox_hint(sender):
    if local_spool(sender):
        return "FeeRoute saves mail on this PC in the .local-state/mail folder. Open the newest message for your address."
    if (
        os.getenv("SMTP_HOST") == "mail"
        and os.getenv("SMTP_PORT") == "1025"
        and origin().startswith(("http://127.0.0.1:", "http://localhost:"))
    ):
        return "Open the local Mailpit inbox at http://127.0.0.1:8025."
    return "Check your email inbox and spam folder."


def deliver(email, subject, link, sender):
    msg = EmailMessage()
    msg["To"] = email
    msg["From"] = (
        f"FeeRoute <{sender[0]}>"
        if sender
        else os.getenv("MAIL_FROM", "FeeRoute <no-reply@feeroute.local>")
    )
    msg["Subject"] = subject
    # Keep the URL on one line even when the saved .eml is opened as plain text.
    msg.set_content(
        "Open this link in FeeRoute:\n\n"
        + link
        + "\n\nIgnore this message if you did not request it.",
        cte="7bit" if link.isascii() and len(link) <= 998 else None,
    )
    spool = local_spool(sender)
    if spool:
        path = Path(spool)
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        (path / (s.uid() + ".eml")).write_bytes(msg.as_bytes())
        return
    try:
        if sender:
            with gmail.connection(*sender) as smtp:
                smtp.send_message(msg)
            return
        with smtplib.SMTP(
            os.getenv("SMTP_HOST", "127.0.0.1"),
            int(os.getenv("SMTP_PORT", "1025")),
            timeout=8,
        ) as smtp:
            if os.getenv("SMTP_TLS", "true") == "true":
                smtp.starttls(context=ssl.create_default_context())
            if os.getenv("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            smtp.send_message(msg)
    except (OSError, smtplib.SMTPException, KeyError, ValueError):
        raise HTTPException(
            503, "Email delivery is unavailable. Check the SMTP configuration."
        ) from None


def mail_token(db, user, kind, sender):
    raw = secrets.token_urlsafe(32)
    db.execute(
        delete(s.tokens).where(
            s.tokens.c.user_id == user["id"], s.tokens.c.kind == kind
        )
    )
    db.execute(
        insert(s.tokens).values(
            user_id=user["id"], kind=kind, digest=digest(raw), expires=s.now() + 1800
        )
    )
    deliver(
        user["email"],
        "FeeRoute email verification"
        if kind == "verify"
        else "FeeRoute password reset",
        origin() + "/#/" + kind + "?token=" + raw,
        sender,
    )


def consume(db, token, kind):
    user_id = db.execute(
        delete(s.tokens)
        .where(
            s.tokens.c.digest == digest(token),
            s.tokens.c.kind == kind,
            s.tokens.c.expires > s.now(),
        )
        .returning(s.tokens.c.user_id)
    ).scalar_one_or_none()
    if not user_id:
        if kind == "verify":
            raise HTTPException(
                400,
                "This verification link is no longer valid. If you already verified your email, sign in. Otherwise, request a new verification email and open the newest message.",
            )
        raise HTTPException(400, "The link has expired or was already used.")
    return user_id


def password_ok(stored, password):
    try:
        return hasher.verify(stored, password)
    except VerificationError:
        return False


@router.post("/auth/register", status_code=201)
def register(data: Register, db=DB):
    user_id = s.uid()
    try:
        db.execute(
            insert(s.users).values(
                id=user_id,
                name=data.name.strip(),
                email=data.email,
                password_hash=hasher.hash(data.password),
                role=data.role,
            )
        )
    except IntegrityError:
        raise HTTPException(409, "Registration unavailable for this address.") from None
    db.execute(
        insert(s.students if data.role == "student" else s.parents).values(
            user_id=user_id
        )
    )
    record(db, user_id, "account.registered")
    sender = windows_sender()
    mail_token(db, {"id": user_id, "email": data.email}, "verify", sender)
    return {
        "message": inbox_hint(sender) + " The verification link expires in 30 minutes."
    }


@router.post("/auth/verify")
def verify(data: Token, db=DB):
    uid = consume(db, data.token, "verify")
    db.execute(update(s.users).where(s.users.c.id == uid).values(verified=True))
    return {"message": "Email verified. You can sign in."}


@router.post("/auth/forgot")
def forgot(data: Email, db=DB):
    sender = windows_sender()
    row = (
        db.execute(select(s.users).where(s.users.c.email == data.email))
        .mappings()
        .first()
    )
    if row:
        mail_token(db, row, "reset" if row["verified"] else "verify", sender)
    return {
        "message": "If this address has an account, a link has been requested. "
        + inbox_hint(sender)
    }


@router.post("/auth/resend")
def resend_verification(data: Email, db=DB):
    sender = windows_sender()
    channel = "gmail" if sender else "local" if local_spool(sender) else "smtp"
    event = "verification.resent." + channel
    row = (
        db.execute(
            select(s.users.c.id, s.users.c.email)
            .where(s.users.c.email == data.email, s.users.c.verified.is_(False))
            .with_for_update()
        )
        .mappings()
        .first()
    )
    if row:
        recent = db.scalar(
            select(s.audit.c.id)
            .where(
                s.audit.c.user_id == row["id"],
                s.audit.c.action == event,
                s.audit.c.created > s.now() - 60,
            )
            .limit(1)
        )
        if not recent:
            mail_token(db, row, "verify", sender)
            record(db, row["id"], event)
    return {
        "message": "If this account still needs verification, check the newest link. "
        + inbox_hint(sender),
        "delivery": channel,
    }


@router.post("/auth/reset")
def reset(data: Reset, db=DB):
    uid = consume(db, data.token, "reset")
    db.execute(
        update(s.users)
        .where(s.users.c.id == uid)
        .values(password_hash=hasher.hash(data.password))
    )
    db.execute(delete(s.sessions).where(s.sessions.c.user_id == uid))
    record(db, uid, "password.reset")
    return {"message": "Password changed. Sign in again."}


@router.post("/auth/login")
def login(data: Login, response: Response, db=DB):
    row = (
        db.execute(
            select(s.users).where(s.users.c.email == data.email).with_for_update()
        )
        .mappings()
        .first()
    )
    if (
        not password_ok(row["password_hash"] if row else dummy, data.password)
        or not row
    ):
        raise HTTPException(401, "Invalid email or password.")
    if not row["verified"]:
        raise HTTPException(403, "Verify your email before signing in.")
    raw = secrets.token_urlsafe(32)
    db.execute(
        insert(s.sessions).values(
            user_id=row["id"], digest=digest(raw), expires=s.now() + 604800
        )
    )
    response.set_cookie(
        cookie_name(),
        raw,
        httponly=True,
        secure=origin().startswith("https://"),
        samesite="strict",
        max_age=604800,
        path="/",
    )
    record(db, row["id"], "session.login")
    return public(row)


@router.post("/auth/logout")
def logout(request: Request, response: Response, db=DB):
    db.execute(
        delete(s.sessions).where(
            s.sessions.c.digest == digest(request.cookies.get(cookie_name(), ""))
        )
    )
    response.delete_cookie(
        cookie_name(),
        path="/",
        secure=origin().startswith("https://"),
        httponly=True,
        samesite="strict",
    )
    return {"message": "Signed out."}


@router.get("/me")
def me(user=USER):
    return public(user)


@router.patch("/me")
def profile(data: Profile, user=USER, db=DB):
    db.execute(
        update(s.users).where(s.users.c.id == user["id"]).values(**data.model_dump())
    )
    return {"message": "Profile saved."}


@router.delete("/me")
def erase(data: Password, response: Response, user=USER, db=DB):
    if not password_ok(user["password_hash"], data.password):
        raise HTTPException(403, "Password confirmation failed.")
    db.execute(delete(s.shares).where(s.shares.c.email == user["email"]))
    db.execute(delete(s.users).where(s.users.c.id == user["id"]))
    response.delete_cookie(cookie_name(), path="/")
    return {"message": "Account and owned cases deleted."}


@router.get("/me/security")
def security(user=USER, db=DB):
    return {
        "sessions": [
            dict(r)
            for r in db.execute(
                select(
                    s.sessions.c.id, s.sessions.c.created, s.sessions.c.expires
                ).where(
                    s.sessions.c.user_id == user["id"], s.sessions.c.expires > s.now()
                )
            ).mappings()
        ],
        "audit": [
            dict(r)
            for r in db.execute(
                select(s.audit.c.action, s.audit.c.created)
                .where(s.audit.c.user_id == user["id"])
                .order_by(s.audit.c.created.desc())
                .limit(50)
            ).mappings()
        ],
    }


@router.delete("/me/sessions/{sid}")
def revoke_session(sid: str, user=USER, db=DB):
    db.execute(
        delete(s.sessions).where(
            s.sessions.c.id == sid, s.sessions.c.user_id == user["id"]
        )
    )
    return {"message": "Session revoked."}
