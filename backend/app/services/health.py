"""Checks that the API can really do work, not only that the process is up."""

import logging

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from app import __version__
from app.core.config import Settings
from app.db.migrations import alembic_config
from app.schemas.health import HealthRead

logger = logging.getLogger("bizledger")


def _expected_heads(config: Config) -> set[str]:
    return set(ScriptDirectory.from_config(config).get_heads())


def check_health(engine: Engine, settings: Settings) -> HealthRead:
    database, migrations = "disconnected", "unknown"
    try:
        with engine.connect() as connection:
            # Reading the applied revision is itself a query, so it proves the connection.
            applied = set(MigrationContext.configure(connection).get_current_heads())
        database = "connected"
        migrations = "current" if applied == _expected_heads(alembic_config()) else "pending"
    except SQLAlchemyError as exc:
        logger.error("Health check could not query the database: %s", type(exc).__name__)

    return HealthRead(
        status="ok" if migrations == "current" else "unavailable",
        version=__version__,
        environment=settings.environment,
        database=database,
        migrations=migrations,
    )
