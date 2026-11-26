from alembic import context
from sqlalchemy import create_engine

from leavedesk.db.models import Base
from leavedesk.settings import Settings

url = context.config.attributes.get("url") or Settings().migration_url.get_secret_value()


def run():
    engine = create_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run()
