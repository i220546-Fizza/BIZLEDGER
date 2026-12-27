"""Quotations. Database triggers refuse changes to the content of an issued one."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.customer import Customer
from app.models.document import DocumentColumns, LineColumns


class Quotation(DocumentColumns, UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "quotations"
    __table_args__ = (
        UniqueConstraint("company_id", "id"),
        UniqueConstraint("company_id", "number"),
        ForeignKeyConstraint(
            ["company_id", "customer_id"], ["customers.company_id", "customers.id"]
        ),
        CheckConstraint("kind IN ('sales_tax', 'non_tax')", name="kind"),
        CheckConstraint(
            "status IN ('draft', 'sent', 'accepted', 'rejected', 'converted')", name="status"
        ),
        CheckConstraint("kind = 'sales_tax' OR tax_total = 0", name="non_tax_has_no_tax"),
        CheckConstraint("total = subtotal - discount_total + tax_total", name="total_adds_up"),
        CheckConstraint("valid_until >= issue_date", name="valid_after_issue"),
        CheckConstraint(
            "(status = 'draft') = (issued_at IS NULL) AND (issued_at IS NULL) = (number IS NULL)",
            name="number_when_issued",
        ),
        CheckConstraint(
            "(status IN ('accepted', 'converted')) = (accepted_on IS NOT NULL)",
            name="accepted_has_date",
        ),
        Index(None, "company_id", "issue_date"),
        Index(None, "company_id", "customer_id"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"))
    valid_until: Mapped[date]
    terms: Mapped[str | None] = mapped_column(Text)

    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    issued_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    accepted_on: Mapped[date | None]
    # The customer's order number, if they gave one when accepting.
    po_number: Mapped[str | None] = mapped_column(String(100))
    reject_reason: Mapped[str | None] = mapped_column(String(500))

    customer: Mapped[Customer] = relationship(viewonly=True)
    items: Mapped[list["QuotationItem"]] = relationship(
        order_by="QuotationItem.position", cascade="all, delete-orphan"
    )


class QuotationItem(LineColumns, UUIDPrimaryKeyMixin, Base):
    __tablename__ = "quotation_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "quotation_id"], ["quotations.company_id", "quotations.id"]
        ),
        ForeignKeyConstraint(["company_id", "product_id"], ["products.company_id", "products.id"]),
        UniqueConstraint("quotation_id", "position", deferrable=True, initially="DEFERRED"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0 AND discount >= 0", name="not_negative"),
        CheckConstraint("gross_amount = net_amount + tax_amount", name="gross_adds_up"),
    )

    quotation_id: Mapped[uuid.UUID]
