from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque
from typing import Any

# ---------- Optional Redis import ----------
try:
    import redis  # type: ignore
    from redis.exceptions import RedisError, TimeoutError as RedisTimeoutError

    _REDIS_EXC: tuple[type[BaseException], ...] = (
        RedisError,
        RedisTimeoutError,
        OSError,
        ConnectionError,
    )
except Exception:  # noqa: BLE001
    redis = None  # type: ignore
    _REDIS_EXC: tuple[type[BaseException], ...] = (OSError, ConnectionError)

# ---------- Global toggles ----------
DISABLED = str(os.getenv("RATE_LIMIT_DISABLED", "")).lower() in ("1", "true", "yes")

# ---------- In-memory fallbacks ----------
# Fixed-window counter: key -> (reset_at_epoch, count)
_COUNTER_BUCKETS: dict[str, tuple[int, int]] = {}
# Sliding-window: key -> deque[timestamps]
_SLIDING_BUCKETS: dict[str, deque[int]] = defaultdict(deque)
_LOCK = threading.Lock()


# ---------- Redis helpers ----------
def _pick_redis_url() -> str:
    url = (os.getenv("RATELIMIT_REDIS_URL") or os.getenv("REDIS_URL") or os.getenv("UPSTASH_REDIS_URL") or "").strip()
    # kata placeholders kama ':PORT' ili kuepuka ValueError wakati wa parse
    if not url or "PORT" in url or url.endswith(":"):
        return ""
    return url


def _get_redis() -> Any | None:
    """Rudisha Redis client au None bila kuvunja request."""
    if redis is None:
        return None
    url = _pick_redis_url()
    if not url:
        return None
    try:
        client = redis.from_url(  # type: ignore[attr-defined]
            url,
            socket_connect_timeout=0.2,
            socket_timeout=0.2,
        )
        # Jaribu ping kwa upole; isipojibu, turudishe client bado na turuhusu fallback mahali panapofaa
        try:
            client.ping()
        except _REDIS_EXC:
            pass
        return client
    except _REDIS_EXC:
        return None


_CLIENT: Any | None = None  # lazy singleton


def _ensure_client() -> Any | None:
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = _get_redis()
    return _CLIENT


# ---------- Public API ----------
def allow(ip: str, key: str, *, limit: int = 5, window: int = 300, prefer_sliding: bool = True) -> bool:
    """
    Rate-limit per (ip,key) ndani ya sekunde `window`.
    - Ikiwa RATE_LIMIT_DISABLED imewashwa -> daima ruhusu.
    - Jaribu Redis kwanza (sliding-window kwa ZSET ikiwa prefer_sliding=True; la sivyo INCR+EXPIRE).
    - Kama Redis haipo/imefeli -> tumia fallback ya in-memory.

    Inarudisha True kama imeruhusiwa, False kama limit imevukwa.
    """
    if DISABLED:
        return True

    bucket = f"rl:{key}:{ip}"
    now = int(time.time())

    client = _ensure_client()

    # ---------- Redis path ----------
    if client is not None:
        try:
            if prefer_sliding:
                # Sliding-window via ZSET
                with client.pipeline() as pipe:
                    pipe.zadd(bucket, {str(now): now})
                    pipe.zremrangebyscore(bucket, 0, now - window)
                    pipe.zcard(bucket)
                    pipe.expire(bucket, window)
                    _, _, count, _ = pipe.execute()
                return int(count) <= limit
            else:
                # Fixed window via INCR + EXPIRE
                with client.pipeline(True) as pipe:
                    pipe.incr(bucket, 1)
                    pipe.expire(bucket, window)
                    count, _ = pipe.execute()
                return int(count) <= limit
        except _REDIS_EXC:
            # teleza hadi fallback
            pass

    # ---------- In-memory fallback ----------
    if prefer_sliding:
        # sliding-window (smooth)
        with _LOCK:
            dq = _SLIDING_BUCKETS[bucket]
            cutoff = now - window
            while dq and dq[0] <= cutoff:
                dq.popleft()
            dq.append(now)
            return len(dq) <= limit
    else:
        # fixed-window counter
        with _LOCK:
            reset_at, count = _COUNTER_BUCKETS.get(bucket, (0, 0))
            if now >= reset_at:
                reset_at = now + window
                count = 0
            count += 1
            _COUNTER_BUCKETS[bucket] = (reset_at, count)
            return count <= limit
