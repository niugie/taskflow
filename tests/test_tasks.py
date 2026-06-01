from app.models import TaskStatus


def test_task_lifecycle(client, auth_headers):
    project = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={"name": "Task Board"},
    )
    project_id = project.json()["id"]

    create = client.post(
        f"/api/v1/projects/{project_id}/tasks",
        headers=auth_headers,
        json={"title": "Write README", "status": TaskStatus.TODO.value},
    )
    assert create.status_code == 201
    task_id = create.json()["id"]

    listing = client.get(f"/api/v1/projects/{project_id}/tasks", headers=auth_headers)
    assert listing.status_code == 200
    assert len(listing.json()["items"]) == 1

    update = client.patch(
        f"/api/v1/projects/{project_id}/tasks/{task_id}",
        headers=auth_headers,
        json={"status": TaskStatus.IN_PROGRESS.value},
    )
    assert update.status_code == 200
    assert update.json()["status"] == TaskStatus.IN_PROGRESS.value

    filtered = client.get(
        f"/api/v1/projects/{project_id}/tasks",
        headers=auth_headers,
        params={"status": TaskStatus.IN_PROGRESS.value},
    )
    assert filtered.status_code == 200
    assert len(filtered.json()["items"]) == 1

    delete = client.delete(
        f"/api/v1/projects/{project_id}/tasks/{task_id}",
        headers=auth_headers,
    )
    assert delete.status_code == 200
