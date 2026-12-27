"""Application settings, read from the environment and the repository's .env file."""

from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    # Production is the default so that a missing setting locks things down
    # instead of opening them up.
    environment: Literal["development", "test", "production"] = "production"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5433
    postgres_db: str = "bizledger"
    postgres_user: str = "bizledger"
    postgres_password: SecretStr = Field(min_length=1)

    cors_origins: str = ""

    # Signs access tokens. Changing it signs everyone out within minutes.
    jwt_secret: SecretStr = Field(min_length=32)
    access_token_minutes: int = Field(default=15, ge=1, le=60)
    session_days: int = Field(default=7, ge=1, le=30)

    # Encrypts the passwords of company mailboxes. Blank means they cannot be saved.
    # Changing it makes saved ones unreadable, and they must be entered again.
    encryption_key: SecretStr = SecretStr("")

    # Where the web app is opened. Used to build links in emails.
    app_url: str = ""
    frontend_port: int = 5173

    # Decides which day "today" is, for due dates and new documents.
    business_timezone: str = "Asia/Karachi"

    storage_dir: Path = REPO_ROOT / "storage"

    # In production, company mailboxes may only use mail servers on the internet, so the
    # form cannot reach other machines on the server's network. Set this when your
    # mail server is on that network.
    allow_private_mail_servers: bool = False

    # System email, used for password links. Blank host means email is off.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_security: Literal["starttls", "ssl", "none"] = "starttls"
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_from: str = ""

    @field_validator("encryption_key")
    @classmethod
    def _key_is_long(cls, value: SecretStr) -> SecretStr:
        if 0 < len(value.get_secret_value()) < 32:
            raise ValueError("ENCRYPTION_KEY needs at least 32 characters")
        return value

    @model_validator(mode="after")
    def _email_needs_a_sender(self) -> "Settings":
        if self.smtp_host and not self.smtp_from:
            raise ValueError("SMTP_FROM is required when SMTP_HOST is set")
        return self

    @field_validator("business_timezone")
    @classmethod
    def _timezone_exists(cls, value: str) -> str:
        ZoneInfo(value)
        return value

    def today(self) -> date:
        return datetime.now(ZoneInfo(self.business_timezone)).date()

    @property
    def public_url(self) -> str:
        return (self.app_url or f"http://127.0.0.1:{self.frontend_port}").rstrip("/")

    @property
    def database_url(self) -> URL:
        # URL.create escapes special characters in the password.
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
