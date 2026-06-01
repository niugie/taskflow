def test_project_crud(client, auth_headers):
    create = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={"name": "Backend Sprint", "description": "Intern project"},
    )
    assert create.status_code == 201
    project_id = create.json()["id"]

    listing = client.get("/api/v1/projects", headers=auth_headers)
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    detail = client.get(f"/api/v1/projects/{project_id}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["name"] == "Backend Sprint"

    update = client.patch(
        f"/api/v1/projects/{project_id}",
        headers=auth_headers,
        json={"name": "Backend Sprint v2"},
    )
    assert update.status_code == 200
    assert update.json()["name"] == "Backend Sprint v2"

    delete = client.delete(f"/api/v1/projects/{project_id}", headers=auth_headers)
    assert delete.status_code == 200


def test_add_project_member(client, auth_headers):
    client.post(
        "/api/v1/auth/register",
        json={"email": "member@example.com", "username": "member", "password": "secret12"},
    )
    member_login = client.post(
        "/api/v1/auth/login",
        json={"email": "member@example.com", "password": "secret12"},
    )
    member_id = member_login.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {member_id}"})
    member_user_id = me.json()["id"]

    project = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={"name": "Team Project"},
    )
    project_id = project.json()["id"]

    add_member = client.post(
        f"/api/v1/projects/{project_id}/members",
        headers=auth_headers,
        json={"user_id": member_user_id},
    )
    assert add_member.status_code == 201

    members = client.get(f"/api/v1/projects/{project_id}/members", headers=auth_headers)
    assert members.status_code == 200
    assert len(members.json()) == 2
