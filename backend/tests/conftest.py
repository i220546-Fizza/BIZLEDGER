"""Tests run against real PostgreSQL, in a separate database named *_test."""

import os

os.environ["ENVIRONMENT"] = "test"

import psycopg
import pytest
from alembic import command
from fastapi.testclient import TestClient
from psycopg import sql
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import get_settings

# Point the app at the test database before anything creates an engine.
_name = get_settings().postgres_db
TEST_DB = _name if _name.endswith("_test") else f"{_name}_test"
os.environ["POSTGRES_DB"] = TEST_DB
get_settings.cache_clear()

from app.db.migrations import alembic_config  # noqa: E402
from app.db.session import get_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Company  # noqa: E402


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


@pytest.fixture
def session():
    with Session(get_engine()) as db:
        yield db
        db.rollback()
        db.execute(delete(Company))
        db.commit()


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)
