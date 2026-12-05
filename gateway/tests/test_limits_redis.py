import os
import time

import pytest

import config
import limits

URL = os.environ.get("REDIS_TEST_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="Set REDIS_TEST_URL to run the shared Redis limiter tests")


@pytest.fixture
def redis_store(monkeypatch):
    store = limits.RedisStore(URL)
    store.reset()
    monkeypatch.setattr(limits, "store", store)
    return store


def test_sliding_window_in_redis(redis_store, monkeypatch):
    monkeypatch.setitem(config.LIMITS, "action", (3, 2))
    for _ in range(3):
        limits.take("action", "AR-REDIS001")
    with pytest.raises(Exception) as error:
        limits.take("action", "AR-REDIS001")
    assert error.value.status_code == 429 and int(error.value.headers["Retry-After"]) >= 1
    time.sleep(2.1)
    limits.take("action", "AR-REDIS001")


def test_two_gateway_workers_share_the_count(redis_store, monkeypatch):
    monkeypatch.setitem(config.LIMITS, "login", (2, 60))
    worker_a, worker_b = limits.RedisStore(URL), limits.RedisStore(URL)
    monkeypatch.setattr(limits, "store", worker_a)
    limits.hit("login", "1.2.3.4|a@example.com")
    monkeypatch.setattr(limits, "store", worker_b)
    limits.hit("login", "1.2.3.4|a@example.com")
    with pytest.raises(Exception):
        limits.check("login", "1.2.3.4|a@example.com")


def test_keys_do_not_contain_the_email(redis_store):
    limits.hit("login", "1.2.3.4|private@example.com")
    keys = list(redis_store.client.scan_iter("rl:*"))
    assert keys and all("private" not in key for key in keys)
