import asyncio

import pytest

from src.core.cache import CacheService, CacheSettings


class FakeRedis:

    def __init__(self):
        self.values = {}
        self.ttls = {}
        self.closed = False

    async def get(self, key):
        return self.values.get(key)

    async def set(self, key, value, ex=None):
        self.values[key] = value
        self.ttls[key] = ex

    async def delete(self, *keys):
        count = 0
        for key in keys:
            if key in self.values:
                del self.values[key]
                count += 1
        return count

    async def exists(self, key):
        return int(key in self.values)

    async def ping(self):
        return True

    async def aclose(self):
        self.closed = True


def _service(client=None, **overrides):
    settings = CacheSettings(
        _env_file=None,
        CACHE_PREFIX="app",
        CACHE_DEFAULT_TTL=300,
        **overrides,
    )
    return CacheService(settings, client=client or FakeRedis())


def test_cache_set_get_delete_and_prefix():
    client = FakeRedis()
    service = _service(client)

    asyncio.run(service.set("user:1", "Alice"))

    assert client.values["app:user:1"] == "Alice"
    assert client.ttls["app:user:1"] == 300
    assert asyncio.run(service.get("user:1")) == "Alice"
    assert asyncio.run(service.exists("user:1")) is True

    deleted = asyncio.run(service.delete("user:1"))

    assert deleted == 1
    assert asyncio.run(service.get("user:1")) is None
    assert asyncio.run(service.exists("user:1")) is False


def test_cache_ttl_zero_disables_expiration():
    client = FakeRedis()
    service = _service(client)

    asyncio.run(service.set("key", "value", ttl=0))

    assert client.values["app:key"] == "value"
    assert client.ttls["app:key"] is None


def test_cache_json_roundtrip():
    service = _service()

    asyncio.run(
        service.set_json("profile:1", {"name": "Alice", "roles": ["user"]})
    )

    assert asyncio.run(service.get_json("profile:1")) == {
        "name": "Alice",
        "roles": ["user"],
    }
    assert asyncio.run(service.get_json("missing", default={"x": 1})) == {
        "x": 1
    }


def test_cache_get_or_set_json_caches_value():
    client = FakeRedis()
    service = _service(client)
    calls = []

    async def factory():
        calls.append("called")
        return {"count": len(calls)}

    first = asyncio.run(
        service.get_or_set_json("item:1", factory, ttl=60)
    )
    second = asyncio.run(
        service.get_or_set_json("item:1", factory, ttl=60)
    )

    assert first == {"count": 1}
    assert second == {"count": 1}
    assert calls == ["called"]
    assert client.ttls["app:item:1"] == 60


def test_cache_disabled_is_noop():
    client = FakeRedis()
    service = _service(client, CACHE_ENABLED=False)

    asyncio.run(service.set("key", "value"))

    assert client.values == {}
    assert asyncio.run(service.get("key")) is None
    assert asyncio.run(service.delete("key")) == 0
    assert asyncio.run(service.exists("key")) is False
    assert asyncio.run(service.ping()) is False


def test_cache_requires_key():
    service = _service()

    with pytest.raises(ValueError, match="Cache key is required"):
        asyncio.run(service.get("   "))


def test_cache_ping_and_close():
    client = FakeRedis()
    service = _service(client)

    assert asyncio.run(service.ping()) is True

    asyncio.run(service.close())

    assert client.closed is True
