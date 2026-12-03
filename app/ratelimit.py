import time
from collections import defaultdict, deque

WINDOW_SECONDS = 60
MAX_ATTEMPTS = 5

_attempts: dict[str, deque] = defaultdict(deque)


def _prune(key: str, now: float) -> None:
    q = _attempts[key]
    while q and now - q[0] > WINDOW_SECONDS:
        q.popleft()


def is_locked(key: str) -> bool:
    now = time.monotonic()
    _prune(key, now)
    return len(_attempts[key]) >= MAX_ATTEMPTS


def register_failure(key: str) -> None:
    now = time.monotonic()
    _prune(key, now)
    _attempts[key].append(now)


def reset(key: str) -> None:
    _attempts.pop(key, None)