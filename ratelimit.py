from __future__ import annotations

import collections
import os
import threading
import time
from collections import deque
from typing import Any

# Optional Redis: define a tuple of exception types we can catch
try:
    import redis  # type: ignore[import-not-found]

    _REDIS_EXC: tuple[type[BaseException], ...] = (
        redis.exceptions.RedisError,
        redis.exceptions.TimeoutError,
        OSError,
        ConnectionError,
    )
except Exception:  # noqa: BLE001
    redis = None  # type: ignore[assignment]
    _REDIS_EXC: tuple[type[BaseException], ...] = (OSError, ConnectionError)

_R_CLIENT: Any | None = None


def _get_redis() -> Any | None:
    """Lazy init; ping; return None if not available."""
    global _R_CLIENT

    if _R_CLIENT is not None:
        return _R_CLIENT

    url = os.getenv("REDIS_URL")
    if not url or redis is None:
        return None

    try:
        client = redis.from_url(url, socket_connect_timeout=0.2, socket_timeout=0.2)  # type: ignore[attr-defined]
        client.ping()
        _R_CLIENT = client
        return _R_CLIENT
    except _REDIS_EXC:
        return None


# In-memory sliding window (fallback)
_LOCK = threading.Lock()
_BUCKETS: collections.defaultdict[str, deque[int]] = collections.defaultdict(deque)  # key -> deque[timestamps]


def allow(ip: str, key: str, limit: int = 5, window: int = 60) -> bool:
    """Sliding-window rate-limit per (ip,key). True if allowed, False if over limit."""
    # Dev bypass
    if os.getenv("RL_BYPASS") == "1":
        return True

    now = int(time.time())
    bucket = f"rl:{key}:{ip}"
    client = _get_redis()

    if client is not None:
        try:
            with client.pipeline() as pipe:
                pipe.zadd(bucket, {str(now): now})
                pipe.zremrangebyscore(bucket, 0, now - window)
                pipe.zcard(bucket)
                pipe.expire(bucket, window)
                _, _, count, _ = pipe.execute()
            return count <= limit
        except _REDIS_EXC:
            # Fallback to in-memory below
            pass

    # In-memory fallback
    with _LOCK:
        dq = _BUCKETS[bucket]
        cutoff = now - window
        while dq and dq[0] <= cutoff:
            dq.popleft()
        dq.append(now)
        return len(dq) <= limit
