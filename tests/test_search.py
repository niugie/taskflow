from app.models import TaskStatus


def test_task_search(client, auth_headers):
    project = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={"name": "Search Project"},
    ).json()

    client.post(
        f"/api/v1/projects/{project['id']}/tasks",
        headers=auth_headers,
        json={"title": "Write README", "description": "documentation"},
    )
    client.post(
        f"/api/v1/projects/{project['id']}/tasks",
        headers=auth_headers,
        json={"title": "Fix bug", "description": "urgent"},
    )

    result = client.get(
        f"/api/v1/projects/{project['id']}/tasks",
        headers=auth_headers,
        params={"q": "README"},
    )
    assert result.status_code == 200
    data = result.json()
    assert data["total"] == 1
    assert data["items"][0]["title"] == "Write README"


def test_task_pagination(client, auth_headers):
    project = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={"name": "Page Project"},
    ).json()

    for i in range(3):
        client.post(
            f"/api/v1/projects/{project['id']}/tasks",
            headers=auth_headers,
            json={"title": f"Task {i}"},
        )

    page1 = client.get(
        f"/api/v1/projects/{project['id']}/tasks",
        headers=auth_headers,
        params={"page": 1, "page_size": 2},
    ).json()
    assert page1["total"] == 3
    assert len(page1["items"]) == 2
    assert page1["pages"] == 2


def test_task_status_change_logs_activity(client, auth_headers):
    project = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={"name": "Activity Project"},
    ).json()
    task = client.post(
        f"/api/v1/projects/{project['id']}/tasks",
        headers=auth_headers,
        json={"title": "Move me", "status": TaskStatus.TODO.value},
    ).json()

    client.patch(
        f"/api/v1/projects/{project['id']}/tasks/{task['id']}",
        headers=auth_headers,
        json={"status": TaskStatus.IN_PROGRESS.value},
    )

    activities = client.get(
        f"/api/v1/projects/{project['id']}/activities",
        headers=auth_headers,
    ).json()
    assert any(a["action"] == "task_status_changed" for a in activities)
