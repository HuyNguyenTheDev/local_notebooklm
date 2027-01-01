"""Where LangGraph keeps what the chat agent remembers between questions.

LangGraph brings its own Postgres tables and needs the psycopg driver. Everything else in the app
uses SQLAlchemy with asyncpg.
"""

from collections.abc import Iterable
from functools import lru_cache
from uuid import UUID

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from backend.core.config import get_settings


@lru_cache
def get_pool() -> AsyncConnectionPool:
    """The app opens the pool when it starts."""
    return AsyncConnectionPool(
        _get_url(),
        min_size=1,
        open=False,
        check=AsyncConnectionPool.check_connection,  # Postgres may have restarted
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
    )


@lru_cache
def get_checkpointer() -> AsyncPostgresSaver:
    return AsyncPostgresSaver(get_pool())


def create_tables() -> None:
    """Create or update the tables of LangGraph. Nothing happens if they are up to date."""
    with PostgresSaver.from_conn_string(_get_url()) as checkpointer:
        checkpointer.setup()


async def forget_chats(session_ids: Iterable[UUID]) -> None:
    for session_id in session_ids:
        await get_checkpointer().adelete_thread(str(session_id))


def _get_url() -> str:
    url = get_settings().database_url.set(drivername="postgresql")
    return url.render_as_string(hide_password=False)
