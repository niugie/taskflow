import os
import tempfile
from pathlib import Path

# 要在 import app 之前设好，不然连错库
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("LOCAL_DEV", "true")
os.environ.setdefault("REDIS_URL", "memory://")

import pytest
from fakeredis import FakeRedis
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db


@pytest.fixture()
def db_session():
    db_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    db_path = Path(db_file.name)
    db_file.close()

    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
        db_path.unlink(missing_ok=True)


@pytest.fixture()
def client(db_session, monkeypatch):
    fake_redis = FakeRedis(decode_responses=True)
    monkeypatch.setattr("app.redis_client.redis_client", fake_redis)

    test_engine = db_session.get_bind()
    test_session_factory = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    monkeypatch.setattr("app.database.engine", test_engine)
    monkeypatch.setattr("app.main.engine", test_engine)
    monkeypatch.setattr("app.database.SessionLocal", test_session_factory)
    monkeypatch.setattr("app.routers.ws.SessionLocal", test_session_factory)

    from app.main import app

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    fake_redis.flushall()


@pytest.fixture()
def auth_headers(client):
    client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "username": "alice", "password": "secret12"},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "secret12"},
    )
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
