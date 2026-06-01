def test_register_and_login(client):
    register = client.post(
        "/api/v1/auth/register",
        json={"email": "bob@example.com", "username": "bob", "password": "password1"},
    )
    assert register.status_code == 201
    assert register.json()["email"] == "bob@example.com"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "password1"},
    )
    assert login.status_code == 200
    assert "access_token" in login.json()


def test_get_me(client, auth_headers):
    response = client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["username"] == "alice"


def test_logout_blacklists_token(client, auth_headers):
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "secret12"},
    )
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    logout = client.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 200

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 401


def test_register_duplicate_email(client, auth_headers):
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "username": "other", "password": "secret12"},
    )
    assert response.status_code == 400


def test_refresh_token(client, auth_headers):
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "secret12"},
    )
    refresh = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login.json()["refresh_token"]},
    )
    assert refresh.status_code == 200
    assert "access_token" in refresh.json()


def test_login_wrong_password(client):
    client.post(
        "/api/v1/auth/register",
        json={"email": "wrong@example.com", "username": "wronguser", "password": "secret12"},
    )
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "wrong@example.com", "password": "badpassword"},
    )
    assert response.status_code == 401
