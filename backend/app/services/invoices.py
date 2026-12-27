"""Invoice drafts, approval, and what can happen to an invoice afterwards."""

import uuid
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.orm import Session, contains_eager

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import (
    Company,
    CreditNoteItem,
    Customer,
    Invoice,
    InvoiceItem,
    Product,
    User,
)
from app.schemas.invoice import (
    CalculationRead,
    CreditNoteRead,
    InvoiceAmounts,
    InvoiceItemRead,
    InvoiceRead,
    InvoiceSummary,
    InvoiceUpdate,
    InvoiceWrite,
    LinkedInvoice,
)
from app.services import audit, doc_settings
from app.services.amounts import LineAmounts, add_up, calculate_line
from app.services.listing import fetch_page, filter_words

EDITABLE = ("draft",)
OPEN = ("approved", "sent", "partially_paid")
SELLER_FIELDS = (
    "name",
    "address",
    "phone",
    "email",
    "ntn",
    "strn",
    "cnic",
    "bank_details",
    "logo_path",
)


# --- Reading -----------------------------------------------------------------


def is_overdue(today: date) -> ColumnElement[bool]:
    """The same rule as display_status, for queries."""
    return and_(
        Invoice.status.in_(OPEN),
        Invoice.due_date < today,
        Invoice.total > Invoice.amount_credited + Invoice.amount_paid,
    )


def display_status(invoice: Invoice) -> str:
    late = invoice.due_date is not None and invoice.due_date < get_settings().today()
    if invoice.status in OPEN and late and invoice.balance > 0:
        return "overdue"
    return invoice.status


def search(
    session: Session,
    company: Company,
    *,
    text: str,
    status: str | None,
    kind: str | None,
    customer_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
    page: int,
) -> tuple[list[Invoice], int]:
    query = (
        select(Invoice)
        .join(Invoice.customer)
        .options(contains_eager(Invoice.customer))
        .where(Invoice.company_id == company.id)
    )
    overdue = is_overdue(get_settings().today())
    if status == "overdue":
        query = query.where(overdue)
    elif status is not None:
        # An overdue invoice is listed as overdue only, as it is shown.
        query = query.where(Invoice.status == status, func.coalesce(overdue, False).is_(False))
    if kind is not None:
        query = query.where(Invoice.kind == kind)
    if customer_id is not None:
        query = query.where(Invoice.customer_id == customer_id)
    if date_from is not None:
        query = query.where(Invoice.issue_date >= date_from)
    if date_to is not None:
        query = query.where(Invoice.issue_date <= date_to)
    query = filter_words(
        query,
        text,
        Invoice.number,
        Invoice.po_number,
        Customer.name,
        Customer.business_name,
    )
    order = (Invoice.issue_date.desc(), Invoice.created_at.desc(), Invoice.id)
    return fetch_page(session, query.order_by(*order), page)


def get(
    session: Session, company: Company, invoice_id: uuid.UUID, *, lock: bool = False
) -> Invoice:
    query = select(Invoice).where(Invoice.id == invoice_id, Invoice.company_id == company.id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    invoice = session.scalar(query)
    if invoice is None:
        raise AppError(404, "not_found", "Invoice not found in this company.")
    return invoice


def buyer_of(invoice: Invoice) -> dict[str, str | None]:
    """The buyer as printed: the approved copy, or the customer's current details."""
    if invoice.buyer is not None:
        return invoice.buyer
    customer = invoice.customer
    return {
        "name": customer.business_name or customer.name,
        "address": customer.billing_address,
        "ntn": customer.ntn,
        "strn": customer.strn,
    }


def seller_of(invoice: Invoice, company: Company) -> dict[str, str | None]:
    return invoice.seller or {field: getattr(company, field) for field in SELLER_FIELDS}


def design_of(session: Session, invoice: Invoice, company: Company) -> dict:
    fields = {"accent_color", "show_side_strip", "show_amount_in_words", "invoice_note"}
    return invoice.design or doc_settings.read(session, company).model_dump(include=fields)


def summarise(invoice: Invoice) -> InvoiceSummary:
    return InvoiceSummary(**_summary_fields(invoice))


def _summary_fields(invoice: Invoice) -> dict:
    return {
        "id": invoice.id,
        "kind": invoice.kind,
        "status": display_status(invoice),
        "number": invoice.number,
        "customer_id": invoice.customer_id,
        "customer_name": buyer_of(invoice)["name"],
        "issue_date": invoice.issue_date,
        "due_date": invoice.due_date,
        "po_number": invoice.po_number,
        "total": invoice.total,
        "balance": invoice.balance,
    }


def read(session: Session, company: Company, invoice: Invoice) -> InvoiceRead:
    credited = credited_quantities(session, invoice)
    links = session.scalars(
        select(Invoice).where(
            Invoice.company_id == company.id, Invoice.corrects_invoice_id == invoice.id
        )
    )
    corrects = invoice.corrects_invoice_id and session.get(Invoice, invoice.corrects_invoice_id)
    return InvoiceRead(
        **_summary_fields(invoice),
        subtotal=invoice.subtotal,
        discount_total=invoice.discount_total,
        tax_total=invoice.tax_total,
        version=invoice.version,
        is_final=invoice.finalized_at is not None,
        was_sent=invoice.sent_at is not None,
        payment_terms=invoice.payment_terms,
        notes=invoice.notes,
        prices_include_tax=invoice.prices_include_tax,
        amount_credited=invoice.amount_credited,
        amount_paid=invoice.amount_paid,
        buyer=buyer_of(invoice),
        items=[
            InvoiceItemRead(
                **{
                    name: getattr(item, name)
                    for name in InvoiceItemRead.model_fields
                    if name != "quantity_credited"
                },
                quantity_credited=credited.get(item.id, 0),
            )
            for item in invoice.items
        ],
        credit_notes=[
            CreditNoteRead.model_validate(note, from_attributes=True)
            for note in invoice.credit_notes
        ],
        corrects=LinkedInvoice(id=corrects.id, number=corrects.number) if corrects else None,
        corrected_by=[LinkedInvoice(id=link.id, number=link.number) for link in links],
        cancel_reason=invoice.cancel_reason,
        created_at=invoice.created_at,
        blockers=[] if invoice.finalized_at else _blockers(company, invoice),
    )


def credited_quantities(session: Session, invoice: Invoice) -> dict:
    rows = session.execute(
        select(CreditNoteItem.invoice_item_id, func.sum(CreditNoteItem.quantity))
        .join(InvoiceItem, InvoiceItem.id == CreditNoteItem.invoice_item_id)
        .where(InvoiceItem.invoice_id == invoice.id)
        .group_by(CreditNoteItem.invoice_item_id)
    )
    return dict(rows.tuples().all())


# --- Drafts ------------------------------------------------------------------


def calculate(session: Session, company: Company, data: InvoiceAmounts) -> CalculationRead:
    lines = _calculate_lines(session, company, data)
    return CalculationRead(items=[asdict(line) for line in lines], **asdict(add_up(lines)))


def _calculate_lines(session: Session, company: Company, data: InvoiceAmounts) -> list[LineAmounts]:
    is_taxed = data.kind == "sales_tax"
    rates = {
        category: doc_settings.find_rate(session, company.id, category, data.issue_date)
        for category in ({item.tax_category for item in data.items} if is_taxed else ())
    }
    return [
        calculate_line(
            item.quantity,
            item.unit_price,
            item.discount,
            # The kind decides, so a non-tax invoice cannot pick up tax from a line.
            rates[item.tax_category] if is_taxed else Decimal(0),
            includes_tax=is_taxed and data.prices_include_tax,
        )
        for item in data.items
    ]


def _write(session: Session, company: Company, invoice: Invoice, data: InvoiceWrite) -> None:
    """Put the submitted content on a draft and work out its amounts."""
    _check_customer(session, company, invoice, data.customer_id)
    _check_products(session, company, data)
    lines = _calculate_lines(session, company, data)
    totals = add_up(lines)
    is_taxed = data.kind == "sales_tax"

    for field in (
        "kind",
        "customer_id",
        "issue_date",
        "due_date",
        "po_number",
        "payment_terms",
        "notes",
    ):
        setattr(invoice, field, getattr(data, field))
    invoice.prices_include_tax = is_taxed and data.prices_include_tax
    invoice.subtotal = totals.subtotal
    invoice.discount_total = totals.discount_total
    invoice.tax_total = totals.tax_total
    invoice.total = totals.total
    invoice.items = [
        InvoiceItem(
            id=uuid.uuid4(),
            company_id=company.id,
            position=position,
            product_id=item.product_id,
            description=item.description,
            quantity=item.quantity,
            unit=item.unit,
            unit_price=item.unit_price,
            discount=item.discount,
            tax_category=item.tax_category if is_taxed else None,
            tax_rate=line.tax_rate,
            net_amount=line.net_amount,
            tax_amount=line.tax_amount,
            gross_amount=line.gross_amount,
        )
        for position, (item, line) in enumerate(zip(data.items, lines, strict=True), start=1)
    ]


def _check_customer(
    session: Session, company: Company, invoice: Invoice, customer_id: uuid.UUID
) -> None:
    customer = session.scalar(
        select(Customer).where(Customer.id == customer_id, Customer.company_id == company.id)
    )
    if customer is None:
        raise AppError(404, "not_found", "Customer not found in this company.")
    if not customer.is_active and invoice.customer_id != customer_id:
        raise AppError(409, "customer_inactive", "This customer is inactive.")


def _check_products(session: Session, company: Company, data: InvoiceWrite) -> None:
    wanted = {item.product_id for item in data.items if item.product_id is not None}
    found = session.scalar(
        select(func.count())
        .select_from(Product)
        .where(Product.company_id == company.id, Product.id.in_(wanted))
    )
    if found != len(wanted):
        raise AppError(404, "not_found", "Product not found in this company.")


def create(session: Session, company: Company, data: InvoiceWrite, actor: User, ip: str) -> Invoice:
    invoice = _new_draft(session, company, data, actor)
    record(session, "invoice.created", company, invoice, actor, ip)
    session.commit()
    session.refresh(invoice)
    return invoice


def _new_draft(
    session: Session,
    company: Company,
    data: InvoiceWrite,
    actor: User,
    source: Invoice | None = None,
) -> Invoice:
    invoice = Invoice(
        id=uuid.uuid4(),
        company_id=company.id,
        status="draft",
        version=1,
        created_by_id=actor.id,
        # Copying an invoice of a customer who has since become inactive is allowed.
        customer_id=source.customer_id if source else None,
    )
    _write(session, company, invoice, data)
    session.add(invoice)
    session.flush()
    return invoice


def update(
    session: Session,
    company: Company,
    invoice_id: uuid.UUID,
    data: InvoiceUpdate,
    actor: User,
    ip: str,
) -> Invoice:
    invoice = open_for(session, company, invoice_id, data.version, EDITABLE, "edited")
    before = invoice.total
    _write(session, company, invoice, data)
    invoice.version += 1
    details = {}
    if before != invoice.total:
        details["total"] = {"from": str(before), "to": str(invoice.total)}
    record(session, "invoice.updated", company, invoice, actor, ip, details)
    session.commit()
    session.refresh(invoice)
    return invoice


def delete_draft(
    session: Session, company: Company, invoice_id: uuid.UUID, actor: User, ip: str
) -> None:
    """Drafts have no number, so removing one leaves no gap."""
    invoice = get(session, company, invoice_id, lock=True)
    if invoice.status not in EDITABLE:
        raise AppError(409, "wrong_status", "Only a draft can be deleted.")
    record(session, "invoice.deleted", company, invoice, actor, ip)
    session.delete(invoice)
    session.commit()


# --- Workflow ----------------------------------------------------------------


def submit(
    session: Session, company: Company, invoice_id: uuid.UUID, version: int, actor: User, ip: str
) -> Invoice:
    invoice = open_for(session, company, invoice_id, version, ("draft",), "submitted")
    return _move(session, company, invoice, "pending_approval", "invoice.submitted", actor, ip)


def send_back(
    session: Session,
    company: Company,
    invoice_id: uuid.UUID,
    version: int,
    reason: str,
    actor: User,
    ip: str,
) -> Invoice:
    allowed = ("pending_approval",)
    invoice = open_for(session, company, invoice_id, version, allowed, "sent back")
    details = {"reason": reason}
    return _move(session, company, invoice, "draft", "invoice.sent_back", actor, ip, details)


def approve(
    session: Session, company: Company, invoice_id: uuid.UUID, version: int, actor: User, ip: str
) -> Invoice:
    """Give the invoice its number and freeze it."""
    allowed = ("draft", "pending_approval")
    invoice = open_for(session, company, invoice_id, version, allowed, "approved")
    blockers = _blockers(company, invoice)
    if blockers:
        raise AppError(409, "not_ready", " ".join(blockers))

    # A tax rate may have been added or removed since the draft was saved.
    data = _as_input(invoice, invoice.issue_date, invoice.due_date)
    shown = (invoice.subtotal, invoice.discount_total, invoice.tax_total, invoice.total)
    _write(session, company, invoice, data)
    if shown != (invoice.subtotal, invoice.discount_total, invoice.tax_total, invoice.total):
        invoice.version += 1
        record(session, "invoice.recalculated", company, invoice, actor, ip)
        session.commit()
        raise AppError(
            409,
            "totals_changed",
            "The tax rate has changed since this was saved, so the totals are now different. "
            "Check them and approve again.",
        )
    # The new lines must be saved while the invoice is still open.
    session.flush()

    invoice.seller = seller_of(invoice, company)
    invoice.buyer = buyer_of(invoice)
    invoice.design = design_of(session, invoice, company)
    invoice.number = doc_settings.take_number(session, company.id, invoice.kind)
    invoice.finalized_at = datetime.now(UTC)
    invoice.finalized_by_id = actor.id
    return _move(session, company, invoice, "approved", "invoice.approved", actor, ip)


def mark_sent(
    session: Session, company: Company, invoice_id: uuid.UUID, version: int, actor: User, ip: str
) -> Invoice:
    invoice = open_for(session, company, invoice_id, version, ("approved",), "marked as sent")
    invoice.sent_at = datetime.now(UTC)
    return _move(session, company, invoice, "sent", "invoice.sent", actor, ip)


def cancel(
    session: Session,
    company: Company,
    invoice_id: uuid.UUID,
    version: int,
    reason: str,
    actor: User,
    ip: str,
) -> Invoice:
    """Keep the invoice and its number, but stop it counting."""
    allowed = ("approved", "sent")
    invoice = open_for(session, company, invoice_id, version, allowed, "cancelled")
    if invoice.amount_credited or invoice.amount_paid:
        raise AppError(
            409, "has_transactions", "This invoice has a payment or credit note. Use a credit note."
        )
    invoice.cancelled_at = datetime.now(UTC)
    invoice.cancel_reason = reason
    details = {"reason": reason}
    return _move(session, company, invoice, "cancelled", "invoice.cancelled", actor, ip, details)


def duplicate(
    session: Session, company: Company, invoice_id: uuid.UUID, actor: User, ip: str
) -> Invoice:
    source = get(session, company, invoice_id)
    copy = _new_draft(session, company, _as_input_today(source), actor, source)
    details = {"copied_from": source.number or "a draft"}
    record(session, "invoice.created", company, copy, actor, ip, details)
    session.commit()
    session.refresh(copy)
    return copy


def new_correction(
    session: Session, company: Company, source: Invoice, actor: User, ip: str
) -> Invoice:
    """A draft with the same content that replaces an approved invoice. Does not commit."""
    draft = _new_draft(session, company, _as_input_today(source), actor, source)
    draft.corrects_invoice_id = source.id
    record(session, "invoice.created", company, draft, actor, ip, {"corrects": source.number})
    return draft


def _as_input_today(source: Invoice) -> InvoiceWrite:
    """The same content dated today, with as many days to pay as before."""
    today = get_settings().today()
    if source.due_date is None:
        return _as_input(source, today, None)
    return _as_input(source, today, today + (source.due_date - source.issue_date))


def _as_input(invoice: Invoice, issue_date: date, due_date: date | None) -> InvoiceWrite:
    return InvoiceWrite(
        kind=invoice.kind,
        issue_date=issue_date,
        due_date=due_date,
        prices_include_tax=invoice.prices_include_tax,
        customer_id=invoice.customer_id,
        po_number=invoice.po_number,
        payment_terms=invoice.payment_terms,
        notes=invoice.notes,
        items=[
            {
                "product_id": item.product_id,
                "description": item.description,
                "quantity": item.quantity,
                "unit": item.unit,
                "unit_price": item.unit_price,
                "discount": item.discount,
                "tax_category": item.tax_category or "standard",
            }
            for item in invoice.items
        ],
    )


def _blockers(company: Company, invoice: Invoice) -> list[str]:
    """Details that cannot be added once the invoice is approved."""
    missing = [
        label
        for label, value in (("NTN", company.ntn), ("STRN", company.strn))
        if invoice.kind == "sales_tax" and not value
    ]
    if not missing:
        return []
    return [f"Add the company's {' and '.join(missing)} under Companies before approving."]


def open_for(
    session: Session,
    company: Company,
    invoice_id: uuid.UUID,
    version: int,
    statuses: Sequence[str],
    action: str,
) -> Invoice:
    """Lock the invoice and check it is still what the user was looking at."""
    invoice = get(session, company, invoice_id, lock=True)
    if invoice.status not in statuses:
        raise AppError(
            409,
            "wrong_status",
            f"This invoice cannot be {action} because it is {invoice.status.replace('_', ' ')}.",
        )
    if invoice.version != version:
        raise AppError(
            409, "version_conflict", "Someone changed this invoice. Reload it and check again."
        )
    return invoice


def _move(
    session: Session,
    company: Company,
    invoice: Invoice,
    status: str,
    action: str,
    actor: User,
    ip: str,
    details: dict | None = None,
) -> Invoice:
    invoice.status = status
    invoice.version += 1
    record(session, action, company, invoice, actor, ip, details)
    session.commit()
    session.refresh(invoice)
    return invoice


def record(
    session: Session,
    action: str,
    company: Company,
    invoice: Invoice,
    actor: User,
    ip: str,
    details: dict | None = None,
) -> None:
    customer = session.get(Customer, invoice.customer_id)
    audit.record(
        session,
        action,
        subject=f"{invoice.number or 'Draft'} for {customer.business_name or customer.name}",
        actor=actor,
        ip=ip,
        company_id=company.id,
        record_id=invoice.id,
        details=details,
    )
