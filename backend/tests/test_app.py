import pytest
from alembic import command
from pydantic import ValidationError

from app.core.config import Settings
from app.db.migrations import alembic_config
from app.services import companies


def test_models_match_migrations():
    # Raises if a model changed without a migration.
    command.check(alembic_config())


def test_unknown_route_uses_the_error_shape(client):
    response = client.get("/api/v1/nope")

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["request_id"] == response.headers["X-Request-ID"]


def test_unexpected_error_hides_internals(client, monkeypatch):
    def fail(_session):
        raise RuntimeError("internal detail")

    monkeypatch.setattr(companies, "list_companies", fail)

    response = client.get("/api/v1/companies")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert response.json()["error"]["request_id"]
    assert "internal detail" not in response.text


def test_password_is_required():
    with pytest.raises(ValidationError):
        Settings(postgres_password="", _env_file=None)


def test_environment_defaults_to_production(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT")
    assert Settings(postgres_password="x", _env_file=None).is_production


def test_password_with_special_characters_survives_the_url():
    settings = Settings(postgres_password="p@ss/w:rd%", _env_file=None)
    assert settings.database_url.password == "p@ss/w:rd%"
    assert "p@ss" not in str(settings.database_url)
