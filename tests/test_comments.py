import pytest

from app.models import TaskStatus


@pytest.fixture()
def project(client, auth_headers):
    response = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={"name": "Comment Project"},
    )
    return response.json()


@pytest.fixture()
def task(client, auth_headers, project):
    response = client.post(
        f"/api/v1/projects/{project['id']}/tasks",
        headers=auth_headers,
        json={"title": "Commentable task", "status": TaskStatus.TODO.value},
    )
    return response.json()


def test_comment_crud(client, auth_headers, project, task):
    create = client.post(
        f"/api/v1/projects/{project['id']}/tasks/{task['id']}/comments",
        headers=auth_headers,
        json={"content": "Looks good to me"},
    )
    assert create.status_code == 201
    assert create.json()["content"] == "Looks good to me"
    assert create.json()["author_username"] == "alice"

    listing = client.get(
        f"/api/v1/projects/{project['id']}/tasks/{task['id']}/comments",
        headers=auth_headers,
    )
    assert listing.status_code == 200
    assert len(listing.json()) == 1


def test_comment_requires_auth(client, project, task):
    response = client.post(
        f"/api/v1/projects/{project['id']}/tasks/{task['id']}/comments",
        json={"content": "anonymous"},
    )
    assert response.status_code == 403
