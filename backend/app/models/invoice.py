"""Invoices and credit notes.

Once an invoice is approved, database triggers (see the migration) refuse any
change to its content. Only its progress, such as sent or cancelled, can move on.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.customer import Customer
from app.models.document import DocumentColumns, LineColumns, Money, Quantity
from app.models.quotation import Quotation


class Invoice(DocumentColumns, UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "invoices"
    __table_args__ = (
        UniqueConstraint("company_id", "id"),
        UniqueConstraint("company_id", "number"),
        ForeignKeyConstraint(
            ["company_id", "customer_id"], ["customers.company_id", "customers.id"]
        ),
        ForeignKeyConstraint(
            ["company_id", "corrects_invoice_id"], ["invoices.company_id", "invoices.id"]
        ),
        CheckConstraint("kind IN ('sales_tax', 'non_tax')", name="kind"),
        CheckConstraint(
            "status IN ('draft', 'pending_approval', 'approved', 'sent', "
            "'partially_paid', 'paid', 'cancelled')",
            name="status",
        ),
        CheckConstraint("kind = 'sales_tax' OR tax_total = 0", name="non_tax_has_no_tax"),
        CheckConstraint("total = subtotal - discount_total + tax_total", name="total_adds_up"),
        CheckConstraint(
            "amount_credited >= 0 AND amount_paid >= 0 AND amount_credited + amount_paid <= total",
            name="not_over_settled",
        ),
        CheckConstraint("(finalized_at IS NULL) = (number IS NULL)", name="number_when_finalized"),
        CheckConstraint(
            "(status IN ('draft', 'pending_approval')) = (finalized_at IS NULL)",
            name="status_matches_finalized",
        ),
        ForeignKeyConstraint(
            ["company_id", "quotation_id"], ["quotations.company_id", "quotations.id"]
        ),
        # One live invoice for each quotation, whatever the application does.
        Index(
            "uq_invoices_company_id_quotation_id",
            "company_id",
            "quotation_id",
            unique=True,
            postgresql_where=text("status <> 'cancelled'"),
        ),
        Index(None, "company_id", "issue_date"),
        Index(None, "company_id", "customer_id"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"))
    due_date: Mapped[date | None]
    po_number: Mapped[str | None] = mapped_column(String(100))
    payment_terms: Mapped[str | None] = mapped_column(String(200))
    amount_credited: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))
    amount_paid: Mapped[Decimal] = mapped_column(Money, default=Decimal(0))

    # The accepted quotation this invoice came from.
    quotation_id: Mapped[uuid.UUID | None]
    corrects_invoice_id: Mapped[uuid.UUID | None]
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    finalized_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_reason: Mapped[str | None] = mapped_column(String(500))

    customer: Mapped[Customer] = relationship(viewonly=True)
    quotation: Mapped[Quotation | None] = relationship(viewonly=True)
    items: Mapped[list["InvoiceItem"]] = relationship(
        order_by="InvoiceItem.position", cascade="all, delete-orphan"
    )
    credit_notes: Mapped[list["CreditNote"]] = relationship(
        order_by="CreditNote.created_at", viewonly=True
    )

    @property
    def balance(self) -> Decimal:
        return self.total - self.amount_credited - self.amount_paid


class InvoiceItem(LineColumns, UUIDPrimaryKeyMixin, Base):
    __tablename__ = "invoice_items"
    __table_args__ = (
        ForeignKeyConstraint(["company_id", "invoice_id"], ["invoices.company_id", "invoices.id"]),
        ForeignKeyConstraint(["company_id", "product_id"], ["products.company_id", "products.id"]),
        UniqueConstraint("invoice_id", "position", deferrable=True, initially="DEFERRED"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0 AND discount >= 0", name="not_negative"),
        CheckConstraint("gross_amount = net_amount + tax_amount", name="gross_adds_up"),
    )

    invoice_id: Mapped[uuid.UUID]


class CreditNote(UUIDPrimaryKeyMixin, Base):
    """Takes back part or all of an approved invoice. Never changes once issued."""

    __tablename__ = "credit_notes"
    __table_args__ = (
        UniqueConstraint("company_id", "id"),
        UniqueConstraint("company_id", "number"),
        ForeignKeyConstraint(["company_id", "invoice_id"], ["invoices.company_id", "invoices.id"]),
        CheckConstraint("total = net_total + tax_total AND total > 0", name="total_adds_up"),
        Index(None, "company_id", "invoice_id"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"))
    invoice_id: Mapped[uuid.UUID]
    number: Mapped[str] = mapped_column(String(40))
    issue_date: Mapped[date]
    reason: Mapped[str] = mapped_column(String(500))
    net_total: Mapped[Decimal] = mapped_column(Money)
    tax_total: Mapped[Decimal] = mapped_column(Money)
    total: Mapped[Decimal] = mapped_column(Money)
    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    invoice: Mapped[Invoice] = relationship(viewonly=True)
    items: Mapped[list["CreditNoteItem"]] = relationship(order_by="CreditNoteItem.position")


class CreditNoteItem(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "credit_note_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["company_id", "credit_note_id"], ["credit_notes.company_id", "credit_notes.id"]
        ),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("gross_amount = net_amount + tax_amount", name="gross_adds_up"),
    )

    company_id: Mapped[uuid.UUID]
    credit_note_id: Mapped[uuid.UUID] = mapped_column(index=True)
    invoice_item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("invoice_items.id"), index=True)
    position: Mapped[int]
    quantity: Mapped[Decimal] = mapped_column(Quantity)
    net_amount: Mapped[Decimal] = mapped_column(Money)
    tax_amount: Mapped[Decimal] = mapped_column(Money)
    gross_amount: Mapped[Decimal] = mapped_column(Money)

    invoice_item: Mapped[InvoiceItem] = relationship(viewonly=True)
