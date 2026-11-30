"""
Sliding-window rate limiter with:
- Endpoint category quotas (STT, conversation, TTS, summary_save, general)
- Optional Redis shared backend when REDIS_URL is configured
- Safe fallback to per-process in-memory sliding windows for local dev / Redis outages
- Explicit trusted-proxy X-Forwarded-For resolution (ignores spoofed headers)
"""

from collections import defaultdict, deque
import time
from typing import Dict, Optional, Set, Tuple
import uuid

from fastapi import Request

try:
    import redis.asyncio as aioredis
except Exception:  # pragma: no cover
    aioredis = None


RATE_LIMITS_PER_MINUTE: Dict[str, int] = {
    "stt": 30,
    "conversation": 45,
    "tts": 60,
    "summary_save": 30,
    "medora_booking": 20,
    "medora_discovery": 60,
    "general": 120,
}

RATE_WINDOW_SECONDS = 60.0

_REDIS_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window_ms)
local count = redis.call('ZCARD', key)
if count >= limit then
    return {0, count}
end
redis.call('ZADD', key, now, member)
redis.call('PEXPIRE', key, window_ms)
return {1, count + 1}
"""


def classify_rate_limit_bucket(path: str) -> str:
    clean = (path or "").lower()
    if clean.startswith("/api/voice/transcribe") or clean.startswith("/api/voice/wispr-clean"):
        return "stt"
    if (
        clean.startswith("/api/awaaz/process-turn")
        or clean.startswith("/api/awaaz/verify-transcript")
        or clean.startswith("/api/awaaz/summarize")
    ):
        return "conversation"
    if clean.startswith("/api/voice/synthesize") or clean.startswith("/api/voice/stream-tts"):
        return "tts"
    if (
        clean.startswith("/api/awaaz/save-summary")
        or clean.startswith("/api/awaaz/saved-summaries")
        or clean.startswith("/api/awaaz/migrate-legacy-tokens")
    ):
        return "summary_save"
    if (
        clean.startswith("/api/medora/book")
        or clean.startswith("/api/medora/patients")
    ):
        return "medora_booking"
    if clean.startswith("/api/medora/"):
        return "medora_discovery"
    return "general"


def resolve_client_ip(request: Request, trusted_proxies: Set[str]) -> str:
    peer_ip = (request.client.host if request.client else None) or "local"
    if not trusted_proxies or peer_ip not in trusted_proxies:
        return peer_ip

    forwarded = request.headers.get("x-forwarded-for", "")
    if not forwarded:
        return peer_ip

    hops = [h.strip() for h in forwarded.split(",") if h.strip()]
    for hop in reversed(hops):
        if hop not in trusted_proxies:
            return hop
    return hops[0] if hops else peer_ip


class SlidingWindowRateLimiter:
    def __init__(
        self,
        redis_url: Optional[str] = None,
        window_seconds: float = RATE_WINDOW_SECONDS,
        limits: Optional[Dict[str, int]] = None,
    ) -> None:
        self.redis_url = (redis_url or "").strip() or None
        self.window_seconds = window_seconds
        self.limits = dict(limits or RATE_LIMITS_PER_MINUTE)
        self._memory_buckets: Dict[str, deque[float]] = defaultdict(deque)
        self._redis_client = None
        self._warned_fallback = False
        self.active_backend = "memory_dev_only"

        if self.redis_url and aioredis is not None:
            try:
                self._redis_client = aioredis.from_url(
                    self.redis_url,
                    decode_responses=True,
                    socket_connect_timeout=0.5,
                    socket_timeout=0.5,
                )
                self.active_backend = "redis"
            except Exception as e:
                print(f"⚠️ Redis rate limiter init failed ({e}); using local memory fallback.")
                self._redis_client = None
                self.active_backend = "memory_fallback"

    def clear(self) -> None:
        self._memory_buckets.clear()

    def _check_memory(self, key: str, limit: int) -> Tuple[bool, int, int]:
        now = time.monotonic()
        bucket = self._memory_buckets[key]
        while bucket and now - bucket[0] >= self.window_seconds:
            bucket.popleft()
        if len(bucket) >= limit:
            return False, 0, limit
        bucket.append(now)
        remaining = max(0, limit - len(bucket))
        return True, remaining, limit

    async def check(self, client_ip: str, path: str) -> Tuple[bool, str, int, int, str]:
        """
        Check & record one API call BEFORE request execution so failed calls also count.
        Returns: (allowed, category, remaining, limit, backend_mode)
        """
        category = classify_rate_limit_bucket(path)
        limit = self.limits.get(category, 120)
        bucket_key = f"rl:{category}:{client_ip}"

        if self._redis_client is not None:
            try:
                now_ms = int(time.time() * 1000)
                window_ms = int(self.window_seconds * 1000)
                member = f"{now_ms}:{uuid.uuid4().hex[:8]}"
                res = await self._redis_client.eval(
                    _REDIS_SLIDING_WINDOW_LUA,
                    1,
                    bucket_key,
                    now_ms,
                    window_ms,
                    limit,
                    member,
                )
                allowed = bool(int(res[0]))
                used = int(res[1])
                remaining = max(0, limit - used) if allowed else 0
                self.active_backend = "redis"
                return allowed, category, remaining, limit, "redis"
            except Exception as e:
                if not self._warned_fallback:
                    print(
                        f"⚠️ Redis rate limiter unavailable ({e}); falling back safely to in-memory limiter (development/single-worker only)."
                    )
                    self._warned_fallback = True
                self.active_backend = "memory_fallback"
                allowed, remaining, lim = self._check_memory(bucket_key, limit)
                return allowed, category, remaining, lim, "memory_fallback"

        allowed, remaining, lim = self._check_memory(bucket_key, limit)
        mode = "memory_dev_only" if not self.redis_url else "memory_fallback"
        return allowed, category, remaining, lim, mode
