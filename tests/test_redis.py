from app.redis_client import blacklist_token, cache_delete, cache_get, cache_set, is_token_blacklisted


def test_cache_roundtrip():
    cache_set("test:key", {"a": 1}, ttl=60)
    assert cache_get("test:key") == {"a": 1}
    cache_delete("test:key")
    assert cache_get("test:key") is None


def test_token_blacklist():
    blacklist_token("jti-123", 60)
    assert is_token_blacklisted("jti-123") is True
    assert is_token_blacklisted("jti-other") is False
