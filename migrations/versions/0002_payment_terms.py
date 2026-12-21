"""Attach immutable reconciliation terms to new handoffs."""

from alembic import op
from server.payment_terms import terms

revision = "0002_payment_terms"
down_revision = "0001_workspace"
branch_labels = None
depends_on = None


def upgrade():
    terms.create(op.get_bind())


def downgrade():
    terms.drop(op.get_bind())
