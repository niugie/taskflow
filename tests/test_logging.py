import logging


def test_auth_events_are_logged(client, caplog):
    with caplog.at_level(logging.INFO, logger="taskflow.auth"):
        client.post(
            "/api/v1/auth/register",
            json={"email": "log@example.com", "username": "logger", "password": "secret12"},
        )
        client.post(
            "/api/v1/auth/login",
            json={"email": "log@example.com", "password": "secret12"},
        )

    messages = caplog.text
    assert "注册成功" in messages
    assert "登录成功" in messages


def test_login_failure_is_logged(client, caplog):
    client.post(
        "/api/v1/auth/register",
        json={"email": "fail@example.com", "username": "failuser", "password": "secret12"},
    )

    with caplog.at_level(logging.WARNING, logger="taskflow.auth"):
        client.post(
            "/api/v1/auth/login",
            json={"email": "fail@example.com", "password": "wrong-password"},
        )

    assert "登录失败" in caplog.text
