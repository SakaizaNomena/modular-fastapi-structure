from arq.connections import RedisSettings

from src.core.queue import QueueSettings

settings = QueueSettings()


async def ping(ctx) -> str:
    return "pong"


async def example_task(ctx, value: str) -> str:
    return value


class WorkerSettings:
    functions = [ping, example_task]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
    queue_name = settings.QUEUE_NAME
