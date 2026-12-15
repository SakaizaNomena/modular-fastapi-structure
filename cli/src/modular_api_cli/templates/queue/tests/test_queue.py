import asyncio

from src.core.queue import QueueService, QueueSettings


class FakeJob:

    def __init__(self, job_id):
        self.job_id = job_id


class FakePool:

    def __init__(self, job_id="job-1"):
        self.job_id = job_id
        self.calls = []
        self.closed = False

    async def enqueue_job(self, function, *args, **kwargs):
        self.calls.append((function, args, kwargs))
        if self.job_id is None:
            return None
        return FakeJob(self.job_id)

    async def aclose(self):
        self.closed = True


def _service(pool, **overrides):
    settings = QueueSettings(
        _env_file=None,
        QUEUE_NAME="default",
        **overrides,
    )
    return QueueService(settings, pool=pool)


def test_queue_enqueue_uses_configured_queue():
    pool = FakePool()
    service = _service(pool)

    job_id = asyncio.run(
        service.enqueue("example_task", "hello", count=2)
    )

    assert job_id == "job-1"
    assert pool.calls == [
        (
            "example_task",
            ("hello",),
            {"count": 2, "_queue_name": "default"},
        )
    ]


def test_queue_enqueue_returns_none_when_job_is_duplicate():
    pool = FakePool(job_id=None)
    service = _service(pool)

    assert asyncio.run(service.enqueue("example_task", "hello")) is None


def test_queue_disabled_is_noop():
    pool = FakePool()
    service = _service(pool, QUEUE_ENABLED=False)

    assert asyncio.run(service.enqueue("example_task", "hello")) is None
    assert pool.calls == []


def test_queue_close_closes_pool():
    pool = FakePool()
    service = _service(pool)

    asyncio.run(service.close())

    assert pool.closed is True


def test_queue_close_without_pool_is_noop():
    service = _service(None)

    asyncio.run(service.close())
