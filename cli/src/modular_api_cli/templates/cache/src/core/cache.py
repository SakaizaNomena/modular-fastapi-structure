import inspect
import json
from collections.abc import Awaitable, Callable
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict

_MISSING = object()


class CacheSettings(BaseSettings):
    REDIS_URL: str = "redis://localhost:6379/0"
    CACHE_PREFIX: str = "app"
    CACHE_DEFAULT_TTL: int = 300
    CACHE_ENABLED: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


class CacheService:

    def __init__(
        self,
        settings: CacheSettings | None = None,
        client: Any = None,
    ):
        self.settings = settings or CacheSettings()
        self._redis = client

    def _key(self, key: str) -> str:
        clean_key = key.strip().lstrip(":")
        if not clean_key:
            raise ValueError("Cache key is required")

        prefix = self.settings.CACHE_PREFIX.strip().strip(":")
        return f"{prefix}:{clean_key}" if prefix else clean_key

    def _client(self) -> Any:
        if self._redis is not None:
            return self._redis

        try:
            import redis.asyncio as aioredis
        except ImportError as error:
            raise RuntimeError(
                "redis is required for the cache service; run 'uv add redis'"
            ) from error

        self._redis = aioredis.from_url(
            self.settings.REDIS_URL,
            decode_responses=True,
        )
        return self._redis

    async def get(self, key: str) -> str | None:
        if not self.settings.CACHE_ENABLED:
            return None

        return await self._client().get(self._key(key))

    async def set(
        self,
        key: str,
        value: str,
        ttl: int | None = None,
    ) -> None:
        if not self.settings.CACHE_ENABLED:
            return

        effective_ttl = (
            self.settings.CACHE_DEFAULT_TTL if ttl is None else ttl
        )
        full_key = self._key(key)

        if effective_ttl > 0:
            await self._client().set(full_key, value, ex=effective_ttl)
        else:
            await self._client().set(full_key, value)

    async def delete(self, *keys: str) -> int:
        if not self.settings.CACHE_ENABLED or not keys:
            return 0

        full_keys = [self._key(key) for key in keys]
        return int(await self._client().delete(*full_keys))

    async def exists(self, key: str) -> bool:
        if not self.settings.CACHE_ENABLED:
            return False

        return bool(await self._client().exists(self._key(key)))

    async def get_json(self, key: str, default: Any = None) -> Any:
        raw = await self.get(key)
        if raw is None:
            return default

        return json.loads(raw)

    async def set_json(
        self,
        key: str,
        value: Any,
        ttl: int | None = None,
    ) -> None:
        await self.set(
            key,
            json.dumps(value, default=str),
            ttl=ttl,
        )

    async def get_or_set_json(
        self,
        key: str,
        factory: Callable[[], Awaitable[Any]],
        ttl: int | None = None,
    ) -> Any:
        cached = await self.get_json(key, _MISSING)
        if cached is not _MISSING:
            return cached

        value = await factory()
        await self.set_json(key, value, ttl=ttl)
        return value

    async def ping(self) -> bool:
        if not self.settings.CACHE_ENABLED:
            return False

        return bool(await self._client().ping())

    async def close(self) -> None:
        if self._redis is None:
            return

        close = getattr(self._redis, "aclose", None)
        if close is None:
            close = self._redis.close

        result = close()
        if inspect.isawaitable(result):
            await result
