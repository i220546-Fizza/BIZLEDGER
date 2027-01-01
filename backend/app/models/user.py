from sqlalchemy import CheckConstraint, String, false, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One person. What they may do in a company is on CompanyMember."""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)

    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(200))
    # NULL until the person sets their own password from a link.
    password_hash: Mapped[str | None] = mapped_column(String(255))
    # Resets a forgotten password once, without email. NULL until the person asks for one.
    recovery_code_hash: Mapped[str | None] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    # Reaches every company. Given to the first registered account, or with app.cli.
    is_super_admin: Mapped[bool] = mapped_column(default=False, server_default=false())

    @property
    def has_recovery_code(self) -> bool:
        return self.recovery_code_hash is not None
