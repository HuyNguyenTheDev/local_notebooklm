"""Job queue on Redis. The API adds jobs; the worker container runs them."""

from taskiq import TaskiqScheduler
from taskiq.schedule_sources import LabelScheduleSource
from taskiq_redis import ListQueueBroker

from backend.core.config import get_settings

broker = ListQueueBroker(
    get_settings().redis_url,
    queue_name="notebook",
    # An idle worker waits on Redis for as long as it takes. By default, the client gives up after
    # five seconds, which stops the worker. Keepalive still notices a broken connection.
    socket_timeout=None,
    socket_keepalive=True,
)

# Runs in its own container and adds jobs that have a cron schedule.
scheduler = TaskiqScheduler(broker, [LabelScheduleSource(broker)])
