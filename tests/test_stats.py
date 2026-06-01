import pytest

from app.models import TaskStatus


@pytest.fixture()
def project(client, auth_headers):
    response = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={"name": "Stats Project", "description": "for testing"},
    )
    return response.json()


@pytest.fixture()
def task(client, auth_headers, project):
    response = client.post(
        f"/api/v1/projects/{project['id']}/tasks",
        headers=auth_headers,
        json={"title": "Stat task", "status": TaskStatus.TODO.value},
    )
    return response.json()


def test_project_stats(client, auth_headers, project, task):
    response = client.get(f"/api/v1/projects/{project['id']}/stats", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total_tasks"] == 1
    assert data["todo"] == 1
    assert data["member_count"] >= 1
    assert data["completion_rate"] == 0.0


def test_project_activities(client, auth_headers, project, task):
    response = client.get(f"/api/v1/projects/{project['id']}/activities", headers=auth_headers)
    assert response.status_code == 200
    activities = response.json()
    assert len(activities) >= 2
    assert activities[0]["username"] == "alice"
    assert "action" in activities[0]


def test_stats_forbidden_without_auth(client, project):
    response = client.get(f"/api/v1/projects/{project['id']}/stats")
    assert response.status_code == 403
