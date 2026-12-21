"""Immutable provider terms recorded at the moment a handoff is reserved."""

from sqlalchemy import BigInteger, Column, ForeignKey, MetaData, String, Table
from .schema_v1 import payments

terms = Table(
    "payment_request_terms",
    MetaData(),
    Column(
        "payment_id",
        String(64),
        ForeignKey(payments.c.id, ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("amount", BigInteger, nullable=False),
    Column("currency", String(3), nullable=False),
    Column("portal", String(100), nullable=False),
)
