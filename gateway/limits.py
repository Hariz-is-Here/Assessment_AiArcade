import hashlib
import math
import threading
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

import config
import logs
from arcade import setting

SLIDING_WINDOW = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local mode = ARGV[4]
redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
local count = redis.call('ZCARD', key)
if mode ~= 'hit' and count >= limit then
  local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
  return {0, tonumber(oldest[2])}
end
if mode ~= 'peek' then
  redis.call('ZADD', key, now, ARGV[5])
  redis.call('PEXPIRE', key, window)
end
return {1, 0}
"""


class MemoryStore:
    kind = "memory"

    def __init__(self):
        self.hits = defaultdict(deque)
        self.counters = {}
        self.lock = threading.Lock()

    def window(self, key, now_ms, window_ms, limit, mode):
        with self.lock:
            hits = self.hits[key]
            while hits and hits[0] <= now_ms - window_ms:
                hits.popleft()
            if mode != "hit" and len(hits) >= limit:
                return False, hits[0]
            if mode != "peek":
                hits.append(now_ms)
            return True, 0

    def clear(self, key):
        with self.lock:
            self.hits.pop(key, None)

    def add_daily(self, key, amount, expires_at):
        with self.lock:
            value, expiry = self.counters.get(key, (0, expires_at))
            if time.time() > expiry:
                value = 0
            value += amount
            self.counters[key] = (value, expires_at)
            return value

    def reset(self):
        with self.lock:
            self.hits.clear()
            self.counters.clear()


class RedisStore:
    kind = "redis"

    def __init__(self, url):
        import redis
        self.client = redis.Redis.from_url(url, decode_responses=True, socket_timeout=2)
        self.script = self.client.register_script(SLIDING_WINDOW)

    def window(self, key, now_ms, window_ms, limit, mode):
        allowed, oldest = self.script(keys=[key], args=[now_ms, window_ms, limit, mode, f"{now_ms}-{uuid.uuid4().hex[:8]}"])
        return bool(allowed), int(oldest or 0)

    def clear(self, key):
        self.client.delete(key)

    def add_daily(self, key, amount, expires_at):
        pipe = self.client.pipeline()
        pipe.incrby(key, amount)
        pipe.expireat(key, int(expires_at))
        return int(pipe.execute()[0])

    def reset(self):
        for key in self.client.scan_iter("rl:*"):
            self.client.delete(key)


def make_store():
    url = setting("REDIS_URL", "")
    if url:
        return RedisStore(url)
    logs.log_event("WARNING", "limiter_in_memory", note="Rate-limit counts live in this one process only")
    return MemoryStore()


store = make_store()


def key_for(rule, who):
    return f"rl:{rule}:{hashlib.sha256(str(who).lower().encode()).hexdigest()[:24]}"


def too_many(wait, message="Too many requests. Please wait a moment."):
    wait = max(1, int(math.ceil(wait)))
    return HTTPException(429, f"{message} Try again in {wait} seconds.", headers={"Retry-After": str(wait)})


def _window(rule, who, mode):
    size, seconds = config.LIMITS[rule]
    now_ms = int(time.time() * 1000)
    allowed, oldest = store.window(key_for(rule, who), now_ms, seconds * 1000, size, mode)
    if not allowed:
        wait = (oldest + seconds * 1000 - now_ms) / 1000
        logs.log_event("WARNING", "rate_limited", rule=rule, retry_after=int(math.ceil(wait)))
        raise too_many(wait)


def take(rule, who):
    _window(rule, who, "take")


def check(rule, who):
    _window(rule, who, "peek")


def hit(rule, who):
    _window(rule, who, "hit")


def clear(rule, who):
    store.clear(key_for(rule, who))


def next_midnight():
    tomorrow = datetime.now(timezone.utc).date() + timedelta(days=1)
    return datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=timezone.utc).timestamp()


def daily_key(kind, player_id):
    return f"rl:daily:{kind}:{datetime.now(timezone.utc):%Y%m%d}:{player_id}"


def take_daily_model_action(player_id):
    used = store.add_daily(daily_key("actions", player_id), 1, next_midnight())
    if used > config.DAILY_MODEL_ACTIONS:
        raise too_many(next_midnight() - time.time(), "You have used today's AI budget.")
    tokens = store.add_daily(daily_key("tokens", player_id), 0, next_midnight())
    if tokens >= config.DAILY_MODEL_TOKENS:
        raise too_many(next_midnight() - time.time(), "You have used today's AI budget.")


def add_tokens(player_id, amount):
    if amount > 0:
        store.add_daily(daily_key("tokens", player_id), int(amount), next_midnight())
