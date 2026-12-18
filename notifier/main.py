import json
import os
import time
import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
STREAM = "restaurant_events"
GROUP = "notifier"
CONSUMER = "notifier-1"


def ensure_group(client: redis.Redis) -> None:
    try:
        client.xgroup_create(STREAM, GROUP, id="$", mkstream=True)
        print(f"created group {GROUP} on {STREAM}", flush=True)
    except redis.exceptions.ResponseError as e:
        if "BUSYGROUP" not in str(e):
            raise


def run():
    client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    ensure_group(client)
    print(f"notifier subscribed to {STREAM}, waiting for events...", flush=True)

    while True:
        try:
            entries = client.xreadgroup(
                GROUP, CONSUMER,
                {STREAM: ">"},
                count=10, block=5000,
            )
        except Exception as exc:
            print(f"notifier read error: {exc}, reconnect in 3s", flush=True)
            time.sleep(3)
            continue

        if not entries:
            continue

        for _stream, messages in entries:
            for msg_id, fields in messages:
                try:
                    data = json.loads(fields["payload"])
                    rid = data.get("restaurant_id")
                    title = data.get("title")
                    print(f"NOTIFY restaurant_created id={rid} title={title}", flush=True)
                except Exception as exc:
                    print(f"NOTIFY parse error: {exc} raw={fields}", flush=True)
                client.xack(STREAM, GROUP, msg_id)


if __name__ == "__main__":
    while True:
        try:
            run()
        except Exception as exc:
            print(f"notifier fatal: {exc}, restart in 3s", flush=True)
            time.sleep(3)