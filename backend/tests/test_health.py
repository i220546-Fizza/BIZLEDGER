from alembic import command
from sqlalchemy import create_engine

from app.api.v1.endpoints import health
from app.db.migrations import alembic_config


def test_health_reports_connected_database(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["migrations"] == "current"


def test_health_is_503_when_database_is_unreachable(client, monkeypatch):
    dead_engine = create_engine("postgresql+psycopg://nobody@127.0.0.1:1/none")
    monkeypatch.setattr(health, "get_engine", lambda: dead_engine)

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json()["database"] == "disconnected"
    # The process itself is still alive.
    assert client.get("/api/v1/health/live").status_code == 200


def test_health_is_503_when_migrations_are_pending(client):
    config = alembic_config()
    command.downgrade(config, "base")
    try:
        response = client.get("/api/v1/health")
    finally:
        command.upgrade(config, "head")

    assert response.status_code == 503
    assert response.json() | {"version": ""} == {
        "status": "unavailable",
        "version": "",
        "environment": "test",
        "database": "connected",
        "migrations": "pending",
    }
