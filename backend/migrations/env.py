"""Alembic entry point: connect with the app settings and run the migrations."""

import asyncio
import logging

from alembic import context
from sqlalchemy import Connection, pool
from sqlalchemy.ext.asyncio import create_async_engine

# Importing the models registers their tables on Base.metadata.
import backend.modules.auth.models
import backend.modules.chat.models
import backend.modules.documents.models
import backend.modules.workspaces.models  # noqa: F401
from backend.core.config import get_settings
from backend.core.db import Base

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def connect_and_run() -> None:
    engine = create_async_engine(get_settings().database_url, poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


asyncio.run(connect_and_run())
