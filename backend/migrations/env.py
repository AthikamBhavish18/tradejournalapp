from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.db import resolve_database_url
from app.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# Held directly rather than round-tripped through Config.set_main_option,
# which stores it via configparser's default interpolation — that treats
# any "%" in the value as the start of an interpolation directive and
# crashes on a URL-encoded RDS password containing e.g. "%5E" (a literal
# "^"). Mirrors app/core/db.py's engine construction, resolving the RDS
# secret in the deployed Lambda rather than falling back to the local-dev
# default (settings.database_url alone would silently point migrations at
# localhost:5432 inside the Lambda).
DATABASE_URL = resolve_database_url()


def run_migrations_offline() -> None:
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(DATABASE_URL, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
