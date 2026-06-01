import pytest
from fakeredis import FakeRedis
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.middleware.rate_limit import RateLimitMiddleware


@pytest.fixture()
def rate_limited_client(monkeypatch):
    fake_redis = FakeRedis(decode_responses=True)
    monkeypatch.setattr("app.redis_client.redis_client", fake_redis)
    mini = FastAPI()
    mini.add_middleware(RateLimitMiddleware, limit=5, window_seconds=60)

    @mini.get("/api/v1/ping")
    def ping():
        return {"ok": True}

    with TestClient(mini) as test_client:
        yield test_client


def test_rate_limit_allows_under_limit(rate_limited_client):
    for _ in range(5):
        response = rate_limited_client.get("/api/v1/ping")
        assert response.status_code == 200


def test_rate_limit_blocks_over_limit(rate_limited_client):
    for _ in range(5):
        rate_limited_client.get("/api/v1/ping")
    response = rate_limited_client.get("/api/v1/ping")
    assert response.status_code == 429
    assert "Too many requests" in response.json()["detail"]
    assert "Retry-After" in response.headers
