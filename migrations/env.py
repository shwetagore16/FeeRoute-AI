from alembic import context
from server.database import engine
from server.schema_v1 import meta
from server.payment_terms import terms

with engine().connect() as connection:
    context.configure(connection=connection, target_metadata=[meta, terms.metadata])
    with context.begin_transaction():
        context.run_migrations()
