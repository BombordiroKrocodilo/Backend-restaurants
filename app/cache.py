import os
import json
import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)


def get_json(key: str):
    raw = _client.get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None


def set_json(key: str, value, ttl: int = 60) -> None:
    _client.set(key, json.dumps(value), ex=ttl)


def invalidate_stats() -> None:
    _client.delete("stats:restaurants")