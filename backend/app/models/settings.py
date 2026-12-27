"""Settings that shape a company's documents."""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class CompanySettings(TimestampMixin, Base):
    """How documents look and what new ones start with. No row means the defaults."""

    __tablename__ = "company_settings"

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"), primary_key=True)
    accent_color: Mapped[str] = mapped_column(String(7), default="#404040")
    # The pale band down the right edge that holds the address.
    show_side_strip: Mapped[bool] = mapped_column(default=True)
    show_amount_in_words: Mapped[bool] = mapped_column(default=False)
    invoice_note: Mapped[str | None] = mapped_column(Text)
    prices_include_tax: Mapped[bool] = mapped_column(default=False)
    payment_terms: Mapped[str | None] = mapped_column(String(200))
    due_days: Mapped[int | None]
    quotation_terms: Mapped[str | None] = mapped_column(Text)
    quotation_valid_days: Mapped[int | None]


class TaxRate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A percentage that applies from a date until a later rate replaces it."""

    __tablename__ = "tax_rates"
    __table_args__ = (
        UniqueConstraint("company_id", "tax_category", "effective_from"),
        # Zero-rated and exempt lines are 0% by definition and need no row.
        CheckConstraint("tax_category IN ('standard', 'reduced')", name="tax_category"),
        CheckConstraint("rate >= 0 AND rate <= 100", name="rate_range"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"))
    tax_category: Mapped[str] = mapped_column(String(20))
    rate: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    effective_from: Mapped[date]


class DocumentSequence(TimestampMixin, Base):
    """The next number for one kind of document in one company."""

    __tablename__ = "document_sequences"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('sales_tax', 'non_tax', 'credit_note', 'quotation', 'receipt')",
            name="kind",
        ),
        CheckConstraint("next_number > 0", name="next_number_positive"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), primary_key=True)
    prefix: Mapped[str] = mapped_column(String(20))
    next_number: Mapped[int]
