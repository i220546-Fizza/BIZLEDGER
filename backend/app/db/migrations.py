"""Alembic configuration that works from any working directory."""

from pathlib import Path

from alembic.config import Config

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def alembic_config() -> Config:
    config = Config(BACKEND_ROOT / "alembic.ini")
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic").replace("%", "%%"))
    return config
