import pytest
from alembic import command
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.core.config import Settings, get_settings
from app.db.migrations import alembic_config
from app.main import create_app
from app.services import companies


def test_models_match_migrations():
    # Raises if a model changed without a migration.
    command.check(alembic_config())


def test_unknown_route_uses_the_error_shape(client):
    response = client.get("/api/v1/nope")

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_unexpected_error_hides_internals(world, monkeypatch):
    def fail(*_args):
        raise RuntimeError("internal detail")

    monkeypatch.setattr(companies, "list_for_user", fail)

    response = world.client.get("/api/v1/companies", headers=world.super_admin())

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert response.json()["error"]["request_id"]
    assert "internal detail" not in response.text


def test_database_failure_is_reported_without_internals(world, monkeypatch):
    def fail(*_args):
        raise OperationalError("SELECT secret", {}, Exception("password=hunter2"))

    monkeypatch.setattr(companies, "list_for_user", fail)

    response = world.client.get("/api/v1/companies", headers=world.super_admin())

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "hunter2" not in response.text


def test_docs_are_hidden_in_production(monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "production")
    production = TestClient(create_app())
    assert production.get("/api/docs").status_code == 404
    assert production.get("/api/openapi.json").status_code == 404


@pytest.mark.parametrize(
    "values",
    [
        {"postgres_password": ""},
        {"jwt_secret": "too short"},
        {"smtp_host": "smtp.example.com"},
    ],
)
def test_unsafe_settings_stop_the_app(values):
    with pytest.raises(ValidationError):
        Settings(**{"postgres_password": "x", **values}, _env_file=None)


def test_environment_defaults_to_production(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT")
    assert Settings(postgres_password="x", _env_file=None).is_production


def test_password_with_special_characters_survives_the_url():
    settings = Settings(postgres_password="p@ss/w:rd%", _env_file=None)
    assert settings.database_url.password == "p@ss/w:rd%"
    assert "p@ss" not in str(settings.database_url)
