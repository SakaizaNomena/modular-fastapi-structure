import inspect
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict


class QueueSettings(BaseSettings):
    REDIS_URL: str = "redis://localhost:6379/0"
    QUEUE_NAME: str = "default"
    QUEUE_ENABLED: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


class QueueService:

    def __init__(
        self,
        settings: QueueSettings | None = None,
        pool: Any = None,
    ):
        self.settings = settings or QueueSettings()
        self._pool = pool

    async def _get_pool(self) -> Any:
        if self._pool is not None:
            return self._pool

        try:
            from arq import create_pool
            from arq.connections import RedisSettings
        except ImportError as error:
            raise RuntimeError(
                "arq is required for the queue service; run 'uv add arq'"
            ) from error

        self._pool = await create_pool(
            RedisSettings.from_dsn(self.settings.REDIS_URL)
        )
        return self._pool

    async def enqueue(
        self,
        function: str,
        *args: Any,
        **kwargs: Any,
    ) -> str | None:
        if not self.settings.QUEUE_ENABLED:
            return None

        pool = await self._get_pool()
        job = await pool.enqueue_job(
            function,
            *args,
            _queue_name=self.settings.QUEUE_NAME,
            **kwargs,
        )

        return job.job_id if job is not None else None

    async def close(self) -> None:
        if self._pool is None:
            return

        close = getattr(self._pool, "aclose", None)
        if close is None:
            close = self._pool.close

        result = close()
        if inspect.isawaitable(result):
            await result
