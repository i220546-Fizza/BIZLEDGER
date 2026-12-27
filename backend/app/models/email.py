"""Each company's mailbox, and the emails sent from it."""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class EmailSettings(TimestampMixin, Base):
    """No row means the company cannot send email yet."""

    __tablename__ = "email_settings"
    __table_args__ = (
        CheckConstraint("security IN ('starttls', 'ssl', 'none')", name="security"),
        CheckConstraint("port BETWEEN 1 AND 65535", name="port"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"), primary_key=True)
    host: Mapped[str] = mapped_column(String(255))
    port: Mapped[int]
    security: Mapped[str] = mapped_column(String(10))
    username: Mapped[str | None] = mapped_column(String(320))
    # Encrypted with ENCRYPTION_KEY, which is not in the database.
    password_encrypted: Mapped[str | None] = mapped_column(Text)
    from_name: Mapped[str] = mapped_column(String(200))
    from_address: Mapped[str] = mapped_column(String(320))


class EmailLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """An email to a customer. The row is both the queue entry and the delivery log."""

    __tablename__ = "email_logs"
    __table_args__ = (
        UniqueConstraint("company_id", "request_id"),
        CheckConstraint(
            "document_type IN ('invoice', 'quotation', 'receipt')", name="document_type"
        ),
        CheckConstraint("status IN ('queued', 'sending', 'sent', 'failed')", name="status"),
        CheckConstraint("(status = 'sent') = (sent_at IS NOT NULL)", name="sent_has_time"),
        Index(None, "company_id", "created_at"),
        Index(None, "document_id"),
        Index(
            "ix_email_logs_waiting",
            "next_attempt_at",
            postgresql_where=text("status IN ('queued', 'sending')"),
        ),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"))
    request_id: Mapped[uuid.UUID]
    document_type: Mapped[str] = mapped_column(String(20))
    # An invoice, quotation or payment, by document_type.
    document_id: Mapped[uuid.UUID]
    document_number: Mapped[str] = mapped_column(String(40))
    to_addresses: Mapped[str] = mapped_column(Text)
    subject: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="queued")
    attempts: Mapped[int] = mapped_column(default=0)
    # When to try, or while "sending", when to give up waiting for the result.
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(500))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
