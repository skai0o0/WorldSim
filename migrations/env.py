from alembic import context
from sqlalchemy import create_engine

from server.config import database_url

cfg = context.config
url = cfg.attributes.get("database_url") or database_url()
engine = create_engine(url)
with engine.connect() as conn:
    context.configure(connection=conn)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
