"""Maintenance commands. Run `python -m backend.cli --help` to list them."""

import argparse
import asyncio
import logging

import backend.models  # noqa: F401
from backend.core.db import get_engine
from backend.infra import checkpoints, qdrant
from backend.modules.documents.reindex import rebuild_index

logger = logging.getLogger(__name__)


async def reindex(if_missing: bool) -> None:
    try:
        if if_missing and await qdrant.index_exists():
            logger.info("The search index exists")
            return
        logger.info("Built the search index with %d chunks", await rebuild_index())
    finally:
        await qdrant.get_client().close()
        await get_engine().dispose()


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m backend.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("reindex", help="rebuild the Qdrant index from PostgreSQL")
    command.add_argument(
        "--if-missing", action="store_true", help="do nothing if there is already an index"
    )
    commands.add_parser("setup-memory", help="create the tables for the memory of the chat agent")
    arguments = parser.parse_args()
    if arguments.command == "setup-memory":
        checkpoints.create_tables()
    else:
        asyncio.run(reindex(arguments.if_missing))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    main()
