import pytest


def test_create_task(client):
    response = client.post(
        "/tasks/", json={"title": "Test task", "description": "Test desc"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Test task"
    assert data["description"] == "Test desc"
    assert data["completed"] is False
    assert "id" in data


def test_read_tasks(client):
    response = client.get("/tasks/")
    assert response.status_code == 200
    # Each test gets a new database, so nothing from other tests leaks in.
    assert response.json() == []


def test_update_task(client):
    # Create a task first
    response = client.post("/tasks/", json={"title": "Update me"})
    task_id = response.json()["id"]

    # Update task
    response = client.put(f"/tasks/{task_id}", json={"completed": True})
    assert response.status_code == 200
    data = response.json()
    assert data["completed"] is True


@pytest.mark.parametrize(
    "body",
    [
        {"title": ""},
        {"title": "x" * 101},
        {"description": "x" * 501},
    ],
    ids=["empty-title", "title-101-chars", "description-501-chars"],
)
def test_update_rejects_invalid_values(client, body):
    task_id = client.post("/tasks/", json={"title": "Valid task"}).json()["id"]

    response = client.put(f"/tasks/{task_id}", json=body)
    assert response.status_code == 422

    # The bad value must not be saved, or every later list request fails.
    task = client.get(f"/tasks/{task_id}").json()
    assert task["title"] == "Valid task"
    assert task["description"] is None
    assert client.get("/tasks/").status_code == 200


def test_update_accepts_values_at_the_limits(client):
    task_id = client.post("/tasks/", json={"title": "Valid task"}).json()["id"]

    response = client.put(
        f"/tasks/{task_id}", json={"title": "x" * 100, "description": "x" * 500}
    )
    assert response.status_code == 200
