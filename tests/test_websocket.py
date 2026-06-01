import pytest


def test_websocket_connect(client, auth_headers):
    project = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={"name": "WS Project"},
    ).json()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "secret12"},
    )
    token = login.json()["access_token"]

    with client.websocket_connect(
        f"/api/v1/ws/projects/{project['id']}?token={token}"
    ) as websocket:
        websocket.send_text("ping")


def test_websocket_rejects_invalid_token(client, auth_headers):
    project = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={"name": "WS Bad Token"},
    ).json()

    with pytest.raises(Exception):  # noqa: PT011 — starlette closes invalid WS
        with client.websocket_connect(
            f"/api/v1/ws/projects/{project['id']}?token=invalid.token.here"
        ):
            pass
