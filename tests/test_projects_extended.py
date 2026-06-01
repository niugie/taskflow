def test_project_update_and_delete(client, auth_headers):
    create = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={"name": "To Update"},
    )
    project_id = create.json()["id"]

    update = client.patch(
        f"/api/v1/projects/{project_id}",
        headers=auth_headers,
        json={"name": "Updated Name"},
    )
    assert update.status_code == 200
    assert update.json()["name"] == "Updated Name"

    delete = client.delete(f"/api/v1/projects/{project_id}", headers=auth_headers)
    assert delete.status_code == 200

    detail = client.get(f"/api/v1/projects/{project_id}", headers=auth_headers)
    assert detail.status_code == 404


def test_project_forbidden_for_non_member(client, auth_headers):
    project = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={"name": "Private"},
    ).json()

    client.post(
        "/api/v1/auth/register",
        json={"email": "other@example.com", "username": "other", "password": "secret12"},
    )
    other_login = client.post(
        "/api/v1/auth/login",
        json={"email": "other@example.com", "password": "secret12"},
    )
    other_headers = {"Authorization": f"Bearer {other_login.json()['access_token']}"}

    response = client.get(f"/api/v1/projects/{project['id']}", headers=other_headers)
    assert response.status_code == 403
