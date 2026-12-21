"""Initial relational schema, shared by Alembic revision 0001 and the query layer."""

from sqlalchemy import (
    MetaData,
    Table,
    Column as C,
    String,
    Text,
    Integer,
    BigInteger,
    Boolean,
    Date,
    Numeric,
    JSON,
    LargeBinary,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
)
from uuid import uuid4
from time import time

meta = MetaData()


def uid():
    return uuid4().hex


def now():
    return int(time())


def pk():
    return C("id", String(64), primary_key=True, default=uid)


def fk(name, table, nullable=False):
    return C(
        name,
        String(64),
        ForeignKey(table + ".id", ondelete="CASCADE"),
        nullable=nullable,
        index=True,
    )


def stamp():
    return C("created", BigInteger, nullable=False, default=now)


def table(name, *cols):
    return Table(name, meta, pk(), *cols)


users = table(
    "users",
    C("email", String(254), unique=True, nullable=False),
    C("name", String(100), nullable=False),
    C("password_hash", Text, nullable=False),
    C("role", String(15), nullable=False),
    C("verified", Boolean, default=False, nullable=False),
    C("language", String(2), nullable=False, default="en"),
    stamp(),
    CheckConstraint("role IN ('student','parent','provider','admin')"),
)
students = table(
    "student_profiles", fk("user_id", "users"), UniqueConstraint("user_id")
)
parents = table("parent_profiles", fk("user_id", "users"), UniqueConstraint("user_id"))
sessions = table(
    "sessions",
    fk("user_id", "users"),
    C("digest", String(64), unique=True, nullable=False),
    C("expires", BigInteger, nullable=False),
    stamp(),
)
tokens = table(
    "account_tokens",
    fk("user_id", "users"),
    C("digest", String(64), unique=True, nullable=False),
    C("kind", String(12), nullable=False),
    C("expires", BigInteger, nullable=False),
)
universities = table(
    "universities",
    C("name", String(180), nullable=False),
    C("country", String(80), nullable=False),
    C("beneficiary", String(160), nullable=False),
    C("source", Text, nullable=False),
    C("providers", JSON, nullable=False),
    stamp(),
)
cases = table(
    "tuition_cases",
    fk("owner", "users"),
    C("title", String(160), nullable=False),
    C("revision", Integer, default=1, nullable=False),
    C("institution", String(180)),
    C("university_id", String(64), ForeignKey("universities.id")),
    C("currency", String(3)),
    C("amount", BigInteger),
    C("reference", String(100)),
    C("beneficiary", String(160)),
    C("reviewed", Boolean, default=False, nullable=False),
    stamp(),
)
deadlines = table(
    "payment_deadlines",
    fk("case_id", "tuition_cases"),
    C("due", Date, nullable=False),
    UniqueConstraint("case_id"),
)
documents = table(
    "documents",
    fk("case_id", "tuition_cases"),
    C("kind", String(40), nullable=False),
    C("media", String(50), nullable=False),
    C("body", LargeBinary, nullable=False),
    C("text", Text, nullable=False),
    C("issues", JSON, nullable=False),
    C("consent", Boolean, nullable=False),
    stamp(),
)
fields = table(
    "document_fields",
    fk("document_id", "documents"),
    C("label", String(40), nullable=False),
    C("value", Text, nullable=False),
    C("line", Integer, nullable=False),
)
offers = table(
    "bank_offers",
    fk("case_id", "tuition_cases"),
    C("provider", String(120), nullable=False),
    C("currency", String(3), nullable=False),
    C("debit", BigInteger),
    C("net", BigInteger),
    C("rate", Numeric(18, 8)),
    C("eta", Date),
    C("expiry", Date),
    C("beneficiary", String(160)),
    stamp(),
    CheckConstraint("debit IS NULL OR debit > 0"),
)
fees = table(
    "fee_breakdowns",
    fk("offer_id", "bank_offers"),
    C("kind", String(30), nullable=False),
    C("paise", BigInteger, nullable=False),
    UniqueConstraint("offer_id", "kind"),
    CheckConstraint("paise >= 0"),
)
rates = table(
    "exchange_rates",
    C("base", String(3), nullable=False),
    C("quote", String(3), nullable=False),
    C("day", Date, nullable=False),
    C("rate", Numeric(18, 8), nullable=False),
    C("source", String(80), nullable=False),
    stamp(),
    UniqueConstraint("base", "quote", "day", "source"),
)
recommendations = table(
    "recommendations",
    fk("case_id", "tuition_cases"),
    C("revision", Integer, nullable=False),
    C("offer_id", String(64), ForeignKey("bank_offers.id", ondelete="SET NULL")),
    C("detail", JSON, nullable=False),
    stamp(),
)
shares = table(
    "case_shares",
    fk("case_id", "tuition_cases"),
    C("email", String(254), nullable=False),
    C("digest", String(64), unique=True, nullable=False),
    C("parent_id", String(64), ForeignKey("users.id", ondelete="CASCADE")),
    C("expires", BigInteger, nullable=False),
    C("revoked", Boolean, nullable=False, default=False),
    stamp(),
)
approvals = table(
    "family_approvals",
    fk("share_id", "case_shares"),
    fk("case_id", "tuition_cases"),
    fk("recommendation_id", "recommendations"),
    C("revision", Integer, nullable=False),
    C("decision", String(15), nullable=False),
    C("note", String(300), nullable=False),
    stamp(),
    UniqueConstraint("recommendation_id", "share_id"),
)
payments = table(
    "payment_requests",
    fk("case_id", "tuition_cases"),
    fk("recommendation_id", "recommendations"),
    C("revision", Integer, nullable=False),
    C("state", String(30), nullable=False),
    C("provider", String(40), nullable=False),
    C("tracking", String(100), unique=True),
    C("redirect", Text),
    stamp(),
    UniqueConstraint("case_id", "revision"),
)
events = table(
    "provider_events",
    fk("payment_id", "payment_requests"),
    C("event_key", String(128), nullable=False, unique=True),
    C("state", String(30), nullable=False),
    stamp(),
)
rounds = table(
    "blockchain_rounds",
    fk("owner", "users"),
    C("chain", Integer, nullable=False),
    C("address", String(42), nullable=False),
    C("tx", String(66), nullable=False),
    stamp(),
    UniqueConstraint("owner", "chain", "tx"),
)
notifications = table(
    "notifications",
    fk("user_id", "users"),
    C("message", String(250), nullable=False),
    C("seen", Boolean, default=False, nullable=False),
    stamp(),
)
audit = table(
    "audit_logs",
    fk("user_id", "users"),
    C("action", String(80), nullable=False),
    stamp(),
)
limits = Table(
    "request_limits",
    meta,
    C("key", String(64), primary_key=True),
    C("bucket", BigInteger, nullable=False),
    C("count", Integer, nullable=False),
)
