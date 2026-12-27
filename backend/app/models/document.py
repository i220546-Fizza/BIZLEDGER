"""Columns that invoices and quotations have in common."""

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

Money = Numeric(16, 2)
Quantity = Numeric(14, 3)


class DocumentColumns:
    """A document with lines, totals, and copies of what it was issued with."""

    kind: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="draft")
    # Given when the document is final, so an abandoned draft never leaves a gap.
    number: Mapped[str | None] = mapped_column(String(40))
    # Goes up with every change, so nobody approves or overwrites what they did not see.
    version: Mapped[int] = mapped_column(default=1)

    customer_id: Mapped[uuid.UUID]
    issue_date: Mapped[date]
    notes: Mapped[str | None] = mapped_column(Text)
    prices_include_tax: Mapped[bool]

    # All without tax except total. total = subtotal - discount_total + tax_total.
    subtotal: Mapped[Decimal] = mapped_column(Money)
    discount_total: Mapped[Decimal] = mapped_column(Money)
    tax_total: Mapped[Decimal] = mapped_column(Money)
    total: Mapped[Decimal] = mapped_column(Money)

    # Copies taken when the document becomes final, so later edits elsewhere never alter it.
    seller: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    buyer: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    design: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))


class LineColumns:
    company_id: Mapped[uuid.UUID]
    position: Mapped[int]
    product_id: Mapped[uuid.UUID | None]
    description: Mapped[str] = mapped_column(Text)
    quantity: Mapped[Decimal] = mapped_column(Quantity)
    unit: Mapped[str | None] = mapped_column(String(30))
    # As typed: with tax when the document's prices include it.
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    discount: Mapped[Decimal] = mapped_column(Money)
    # NULL on a non-tax document.
    tax_category: Mapped[str | None] = mapped_column(String(20))
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    # Value excluding tax after discount, the tax on it, and both together.
    net_amount: Mapped[Decimal] = mapped_column(Money)
    tax_amount: Mapped[Decimal] = mapped_column(Money)
    gross_amount: Mapped[Decimal] = mapped_column(Money)
