from unittest.mock import MagicMock

import pytest

from app import create_app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("APP_VERSION", raising=False)
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def test_home_page_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"notes app" in response.data


def test_home_page_shows_version(client, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "v1.2.0")
    response = client.get("/")
    assert response.status_code == 200
    assert b"v1.2.0" in response.data
    assert b"/version" in response.data


def test_health_without_redis(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "redis": "not configured"}


def test_version_is_dev_by_default(client):
    assert client.get("/version").get_json() == {"version": "dev"}


def test_version_comes_from_the_environment(client, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "v1.2.0")
    assert client.get("/version").get_json() == {"version": "v1.2.0"}


def test_add_list_get_and_delete_a_note(client):
    created = client.post("/api/notes", json={"text": "Buy milk"})
    assert created.status_code == 201
    note = created.get_json()
    assert note["text"] == "Buy milk"

    assert client.get("/api/notes").get_json() == [note]
    assert client.get(f"/api/notes/{note['id']}").get_json() == note

    assert client.delete(f"/api/notes/{note['id']}").status_code == 204
    assert client.get(f"/api/notes/{note['id']}").status_code == 404


@pytest.mark.parametrize("payload", [{}, {"text": ""}, {"text": "   "}, {"text": "x" * 201}])
def test_bad_notes_are_rejected(client, payload):
    assert client.post("/api/notes", json=payload).status_code == 400


def test_a_200_character_note_is_accepted(client):
    assert client.post("/api/notes", json={"text": "x" * 200}).status_code == 201


def test_visits_are_counted_in_memory_without_redis(client):
    first = client.get("/visits").get_json()
    second = client.get("/visits").get_json()
    assert second["visits"] == first["visits"] + 1
    assert first["storage"].startswith("memory")


def test_about_page_loads(client):
    response = client.get("/about")
    assert response.status_code == 200
    assert b"About this app" in response.data


def test_health_with_redis_connected(client, monkeypatch):
    fake_redis = MagicMock()
    monkeypatch.setattr("app.redis_client", lambda: fake_redis)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "redis": "connected"}
    fake_redis.ping.assert_called_once()


def test_health_with_redis_unavailable(client, monkeypatch):
    fake_redis = MagicMock()
    fake_redis.ping.side_effect = ConnectionError("redis down")
    monkeypatch.setattr("app.redis_client", lambda: fake_redis)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "redis": "unavailable"}


def test_visits_use_redis_when_available(client, monkeypatch):
    fake_redis = MagicMock()
    fake_redis.incr.side_effect = [1, 2]
    monkeypatch.setattr("app.redis_client", lambda: fake_redis)

    first = client.get("/visits").get_json()
    second = client.get("/visits").get_json()

    assert first == {"storage": "redis", "visits": 1}
    assert second == {"storage": "redis", "visits": 2}
    assert fake_redis.incr.call_count == 2


def test_visits_fall_back_to_memory_when_redis_fails(client, monkeypatch):
    fake_redis = MagicMock()
    fake_redis.incr.side_effect = ConnectionError("secret host details")
    monkeypatch.setattr("app.redis_client", lambda: fake_redis)

    response = client.get("/visits")
    data = response.get_json()

    assert response.status_code == 200
    assert data["visits"] == 1
    assert data["storage"].startswith("memory")
    assert "secret host details" not in response.get_data(as_text=True)
