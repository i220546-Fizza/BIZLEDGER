"""Payments received, and which invoices each one settles.

A payment's amount, date and customer never change once recorded (a trigger in the
migration sees to that). A mistake is voided. What it is applied to can change.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.customer import Customer
from app.models.document import Money
from app.models.invoice import Invoice


class Payment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("company_id", "id"),
        UniqueConstraint("company_id", "number"),
        # The same form sent twice records one payment.
        UniqueConstraint("company_id", "request_id"),
        ForeignKeyConstraint(
            ["company_id", "customer_id"], ["customers.company_id", "customers.id"]
        ),
        CheckConstraint(
            "method IN ('cash', 'bank_transfer', 'cheque', 'card', 'online', "
            "'tax_withheld', 'other')",
            name="method",
        ),
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("(voided_at IS NULL) = (void_reason IS NULL)", name="void_has_reason"),
        Index(None, "company_id", "paid_on"),
        Index(None, "company_id", "customer_id"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"))
    customer_id: Mapped[uuid.UUID]
    request_id: Mapped[uuid.UUID]
    number: Mapped[str] = mapped_column(String(40))
    paid_on: Mapped[date]
    method: Mapped[str] = mapped_column(String(20))
    reference: Mapped[str | None] = mapped_column(String(100))
    amount: Mapped[Decimal] = mapped_column(Money)
    notes: Mapped[str | None] = mapped_column(String(500))
    version: Mapped[int] = mapped_column(default=1)
    # Copies for the receipt, as on an approved invoice.
    seller: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    buyer: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    design: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    void_reason: Mapped[str | None] = mapped_column(String(500))

    customer: Mapped[Customer] = relationship(viewonly=True)
    allocations: Mapped[list["PaymentAllocation"]] = relationship(
        cascade="all, delete-orphan", order_by="PaymentAllocation.position"
    )

    @property
    def unapplied(self) -> Decimal:
        """Money received that is not used for any invoice yet."""
        if self.voided_at is not None:
            return Decimal("0.00")
        return self.amount - sum((row.amount for row in self.allocations), Decimal(0))


class PaymentAllocation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "payment_allocations"
    __table_args__ = (
        ForeignKeyConstraint(["company_id", "payment_id"], ["payments.company_id", "payments.id"]),
        ForeignKeyConstraint(["company_id", "invoice_id"], ["invoices.company_id", "invoices.id"]),
        UniqueConstraint("payment_id", "invoice_id"),
        CheckConstraint("amount > 0", name="amount_positive"),
    )

    company_id: Mapped[uuid.UUID]
    payment_id: Mapped[uuid.UUID]
    invoice_id: Mapped[uuid.UUID] = mapped_column(index=True)
    position: Mapped[int]
    amount: Mapped[Decimal] = mapped_column(Money)

    invoice: Mapped[Invoice] = relationship(viewonly=True)
