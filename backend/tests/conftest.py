"""Tests run against real PostgreSQL, in a separate database named *_test."""

import os

os.environ["ENVIRONMENT"] = "test"
os.environ["JWT_SECRET"] = "test-only-secret-test-only-secret-1234"
os.environ["SMTP_HOST"] = ""
os.environ["ENCRYPTION_KEY"] = "test-only-encryption-key-0123456789abc"

import psycopg
import pytest
from alembic import command
from fastapi.testclient import TestClient
from psycopg import sql
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings

# Point the app at the test database before anything creates an engine.
_name = get_settings().postgres_db
TEST_DB = _name if _name.endswith("_test") else f"{_name}_test"
os.environ["POSTGRES_DB"] = TEST_DB
get_settings.cache_clear()

from app.db.base import Base  # noqa: E402
from app.db.migrations import alembic_config  # noqa: E402
from app.db.session import get_engine  # noqa: E402
from app.main import app  # noqa: E402
from tests.factory import World  # noqa: E402
from tests.office import Office  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database():
    settings = get_settings()
    assert settings.postgres_db.endswith("_test")
    with psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        dbname="postgres",
        autocommit=True,
    ) as connection:
        name = sql.Identifier(TEST_DB)
        connection.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(name))
        connection.execute(sql.SQL("CREATE DATABASE {}").format(name))
    command.upgrade(alembic_config(), "head")
    yield
    get_engine().dispose()


REFERENCE_TABLES = {"roles", "permissions", "role_permissions"}


@pytest.fixture
def session():
    names = [t.name for t in Base.metadata.sorted_tables if t.name not in REFERENCE_TABLES]
    with Session(get_engine(), expire_on_commit=False) as db:
        db.execute(text(f"TRUNCATE {', '.join(names)}"))
        db.commit()
        yield db


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def world(session, client):
    return World(session, client)


@pytest.fixture
def office(world):
    return Office(world)


@pytest.fixture(autouse=True)
def storage(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "storage_dir", tmp_path)
    return tmp_path
