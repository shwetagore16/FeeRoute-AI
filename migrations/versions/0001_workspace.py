"""Account, document, case, quote, approval and integration storage."""

from alembic import op
from server.schema_v1 import meta

revision = "0001_workspace"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    meta.create_all(op.get_bind())


def downgrade():
    meta.drop_all(op.get_bind())
