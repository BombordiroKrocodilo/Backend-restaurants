import json
import os
import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
STREAM = "restaurant_events"

_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)


def publish_restaurant_created(restaurant_id: int, title: str) -> None:
    try:
        payload = json.dumps({
            "event": "restaurant_created",
            "restaurant_id": restaurant_id,
            "title": title,
        })
        _client.xadd(STREAM, {"payload": payload})
    except Exception as exc:
        print(f"publish failed: {exc}")