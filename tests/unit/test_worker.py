import subprocess
import sys

from backend.worker import broker


def test_worker_knows_every_table_without_the_api():
    # A new process, because the other tests have already imported the API and all its tables.
    code = (
        "import backend.worker; from sqlalchemy.orm import configure_mappers;"
        "from backend.core.db import Base; configure_mappers();"
        "[key.column for table in Base.metadata.tables.values() for key in table.foreign_keys]"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)

    assert result.returncode == 0, result.stderr


def test_worker_registers_its_tasks():
    assert broker.get_all_tasks().keys() >= {
        "documents.ingest",
        "documents.clean_up",
        "study.run",
        "study.requeue",
    }


def test_an_idle_worker_waits_for_redis_without_a_time_limit():
    assert broker.connection_pool.connection_kwargs["socket_timeout"] is None
