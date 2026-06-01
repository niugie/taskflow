import json
from typing import Any

import redis

from app.config import settings


def _create_redis_client():
    if settings.local_dev or settings.redis_url.startswith("memory://"):
        import fakeredis

        return fakeredis.FakeRedis(decode_responses=True)
    return redis.from_url(settings.redis_url, decode_responses=True)


redis_client = _create_redis_client()


def cache_get(key: str) -> Any | None:
    value = redis_client.get(key)
    if value is None:
        return None
    return json.loads(value)


def cache_set(key: str, value: Any, ttl: int | None = None) -> None:
    redis_client.setex(key, ttl or settings.cache_ttl_seconds, json.dumps(value, default=str))


def cache_delete(*keys: str) -> None:
    if keys:
        redis_client.delete(*keys)


def cache_delete_pattern(pattern: str) -> None:
    for key in redis_client.scan_iter(match=pattern):
        redis_client.delete(key)


def blacklist_token(jti: str, ttl_seconds: int) -> None:
    redis_client.setex(f"blacklist:{jti}", ttl_seconds, "1")


def is_token_blacklisted(jti: str) -> bool:
    return redis_client.exists(f"blacklist:{jti}") == 1
