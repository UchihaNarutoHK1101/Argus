"""HA-34: hourly upload allowance per IP."""

import shutil
import socket
import subprocess
import time
from collections.abc import AsyncIterator, Iterator
from typing import Annotated, Any

import pytest
from arq import ArqRedis, create_pool
from arq.connections import RedisSettings
from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient

from hireagent.config import settings
from hireagent.services import rate_limit


class CounterRedis:
    """The three commands the limiter uses, in memory."""

    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.ttl: dict[str, int] = {}
        self.results: list[int] = []

    def pipeline(self, transaction: bool) -> "CounterRedis":
        self.results = []
        return self

    async def __aenter__(self) -> "CounterRedis":
        return self

    async def __aexit__(self, *_: object) -> None: ...

    def incrby(self, key: str, n: int) -> None:
        self.counts[key] = self.counts.get(key, 0) + n
        self.results.append(self.counts[key])

    def expire(self, key: str, seconds: int) -> None:
        self.ttl[key] = seconds

    async def execute(self) -> list[int]:
        return self.results

    async def decrby(self, key: str, n: int) -> None:
        self.counts[key] -= n


def make_client(redis_dep: Any) -> TestClient:
    app = FastAPI()

    @app.post("/upload/{n}")
    async def upload(n: int, request: Request, redis: Annotated[Any, Depends(redis_dep)]) -> str:
        await rate_limit.limit_uploads(redis, request, n)
        return rate_limit.client_ip(request)

    return TestClient(app)


@pytest.fixture(autouse=True)
def mid_hour(monkeypatch: pytest.MonkeyPatch) -> None:
    now = time.time() // 3600 * 3600 + 1800
    monkeypatch.setattr(rate_limit.time, "time", lambda: now)


def test_off_by_default() -> None:
    redis = CounterRedis()
    client = make_client(lambda: redis)
    assert client.post("/upload/50").status_code == 200
    assert redis.counts == {}


def test_counts_files_and_a_refused_batch_is_free(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_max_files_per_hour", 5)
    redis = CounterRedis()
    client = make_client(lambda: redis)
    assert client.post("/upload/3").status_code == 200
    refused = client.post("/upload/3")
    assert refused.status_code == 429
    assert refused.headers["Retry-After"] == "1800" and "5 CV" in refused.json()["detail"]
    assert client.post("/upload/2").status_code == 200
    assert client.post("/upload/1").status_code == 429
    assert set(redis.ttl.values()) == {3600}


def test_a_forged_header_does_not_reset_the_allowance(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_max_files_per_hour", 1)
    redis = CounterRedis()
    client = make_client(lambda: redis)

    # No proxy: the header is the caller's own text.
    assert client.post("/upload/1", headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 200
    assert client.post("/upload/1", headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 429

    # One proxy: it appends the real address on the right.
    monkeypatch.setattr(settings, "trusted_proxies", 1)
    first = client.post("/upload/1", headers={"X-Forwarded-For": "1.1.1.1, 9.9.9.9"})
    assert first.json() == "9.9.9.9"
    again = client.post("/upload/1", headers={"X-Forwarded-For": "2.2.2.2, 9.9.9.9"})
    assert again.status_code == 429
    other = client.post("/upload/1", headers={"X-Forwarded-For": "8.8.8.8"})
    assert other.json() == "8.8.8.8"


@pytest.fixture
def redis_port() -> Iterator[int]:
    server = shutil.which("redis-server")
    if server is None:
        pytest.skip("redis-server not installed")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = int(s.getsockname()[1])
    proc = subprocess.Popen(
        [server, "--port", str(port), "--bind", "127.0.0.1", "--save", ""],
        stdout=subprocess.DEVNULL,
    )
    yield port
    proc.terminate()
    proc.wait()


def test_on_a_real_redis(monkeypatch: pytest.MonkeyPatch, redis_port: int) -> None:
    monkeypatch.setattr(settings, "upload_max_files_per_hour", 2)

    async def real() -> AsyncIterator[ArqRedis]:
        redis = await create_pool(RedisSettings(host="127.0.0.1", port=redis_port))
        yield redis
        await redis.aclose()

    client = make_client(real)
    assert [client.post(f"/upload/{n}").status_code for n in (2, 1)] == [200, 429]
