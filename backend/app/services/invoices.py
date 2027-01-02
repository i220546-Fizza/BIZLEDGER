"""Invoice drafts, approval, and what can happen to an invoice afterwards."""

import uuid
from datetime import UTC, date, datetime, timedelta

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
    Quotation,
    User,
)
from app.schemas.document import LinkedDocument
from app.schemas.invoice import (
    CreditNoteRead,
    InvoiceItemRead,
    InvoiceRead,
    InvoiceSummary,
    InvoiceUpdate,
    InvoiceWrite,
    SourceQuotation,
)
from app.services import audit, doc_settings, documents
from app.services.listing import fetch_page, filter_words

EDITABLE = ("draft",)
OPEN = ("approved", "sent", "partially_paid")
BALANCE = Invoice.total - Invoice.amount_credited - Invoice.amount_paid

# --- Reading -----------------------------------------------------------------


def is_overdue(today: date) -> ColumnElement[bool]:
    """The same rule as display_status, for queries."""
    return and_(
        Invoice.status.in_(OPEN),
        Invoice.due_date < today,
        BALANCE > 0,
    )


def display_status(invoice: Invoice) -> str:
    late = invoice.due_date is not None and invoice.due_date < get_settings().today()
    if invoice.status in OPEN and late and invoice.balance > 0:
        return "overdue"
    return invoice.status


def settle_status(invoice: Invoice) -> None:
    """Set the status of an approved invoice from what has been paid and sent."""
    if invoice.amount_paid > 0:
        invoice.status = "partially_paid" if invoice.balance > 0 else "paid"
    else:
        invoice.status = "sent" if invoice.sent_at else "approved"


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
        raise AppError(404, "not_found", "Invoice or cash memo not found in this company.")
    return invoice


def summarise(invoice: Invoice) -> InvoiceSummary:
    return InvoiceSummary(**_summary_fields(invoice))


def _summary_fields(invoice: Invoice) -> dict:
    return {
        "id": invoice.id,
        "kind": invoice.kind,
        "status": display_status(invoice),
        "number": invoice.number,
        "customer_id": invoice.customer_id,
        "customer_name": documents.buyer_of(invoice)["name"],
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
        buyer=documents.buyer_of(invoice),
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
        quotation=SourceQuotation.model_validate(invoice.quotation, from_attributes=True)
        if invoice.quotation
        else None,
        corrects=LinkedDocument(id=corrects.id, number=corrects.number) if corrects else None,
        corrected_by=[LinkedDocument(id=link.id, number=link.number) for link in links],
        cancel_reason=invoice.cancel_reason,
        created_at=invoice.created_at,
        blockers=[] if invoice.finalized_at else _blockers(company, invoice),
        reminders=[] if invoice.finalized_at else _reminders(invoice),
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


def _write(session: Session, company: Company, invoice: Invoice, data: InvoiceWrite) -> None:
    documents.write_content(session, company, invoice, data, InvoiceItem)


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
    source: Invoice | Quotation | None = None,
) -> Invoice:
    invoice = Invoice(
        id=uuid.uuid4(),
        company_id=company.id,
        status="draft",
        version=1,
        created_by_id=actor.id,
        # Copying a document of a customer who has since become inactive is allowed.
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
    _release_quotation(session, invoice)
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
    shown = documents.totals_of(invoice)
    _write(session, company, invoice, data)
    if shown != documents.totals_of(invoice):
        invoice.version += 1
        record(session, "invoice.recalculated", company, invoice, actor, ip)
        session.commit()
        raise documents.totals_changed()
    # The new lines must be saved while the invoice is still open.
    session.flush()

    documents.freeze(session, company, invoice)
    invoice.number = doc_settings.take_number(session, company.id, invoice.kind)
    invoice.finalized_at = datetime.now(UTC)
    invoice.finalized_by_id = actor.id
    return _move(session, company, invoice, "approved", "invoice.approved", actor, ip)


def mark_sent(
    session: Session, company: Company, invoice_id: uuid.UUID, version: int, actor: User, ip: str
) -> Invoice:
    allowed = (*OPEN, "paid")
    invoice = open_for(session, company, invoice_id, version, allowed, "marked as sent")
    if invoice.sent_at is not None:
        raise AppError(
            409, "wrong_status", f"This {documents.name_of(invoice)} is already marked as sent."
        )
    note_sent(session, company, invoice, actor, ip)
    session.commit()
    session.refresh(invoice)
    return invoice


def note_sent(session: Session, company: Company, invoice: Invoice, actor: User, ip: str) -> None:
    """Does not commit. A paid invoice stays paid."""
    invoice.sent_at = datetime.now(UTC)
    invoice.version += 1
    settle_status(invoice)
    record(session, "invoice.sent", company, invoice, actor, ip)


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
            409,
            "has_transactions",
            f"This {documents.name_of(invoice)} has a payment or credit note. Use a credit note.",
        )
    _release_quotation(session, invoice)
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


def new_from_quotation(
    session: Session, company: Company, quotation: Quotation, actor: User, ip: str
) -> Invoice:
    """A draft with the quoted content, dated today. Does not commit."""
    today = get_settings().today()
    settings = doc_settings.read(session, company)
    # A cash memo is paid on the spot, so the usual credit terms are for invoices.
    is_credit = quotation.kind == "sales_tax"
    due_days = settings.due_days if is_credit else None
    due_date = today + timedelta(days=due_days) if due_days is not None else None
    data = InvoiceWrite(
        **documents.content_of(quotation),
        issue_date=today,
        due_date=due_date,
        po_number=quotation.po_number,
        payment_terms=settings.payment_terms if is_credit else None,
    )
    draft = _new_draft(session, company, data, actor, quotation)
    draft.quotation_id = quotation.id
    details = {"quotation": quotation.number}
    record(session, "invoice.created", company, draft, actor, ip, details)
    return draft


def _release_quotation(session: Session, invoice: Invoice) -> None:
    """Let an accepted quotation be converted again once its invoice is gone."""
    if invoice.quotation_id is None:
        return
    quotation = session.scalars(
        select(Quotation)
        .where(Quotation.company_id == invoice.company_id, Quotation.id == invoice.quotation_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    quotation.status = "accepted"
    quotation.version += 1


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
        **documents.content_of(invoice),
        issue_date=issue_date,
        due_date=due_date,
        po_number=invoice.po_number,
        payment_terms=invoice.payment_terms,
    )


def _blockers(company: Company, invoice: Invoice) -> list[str]:
    """Details that cannot be added once the invoice is approved."""
    missing = [
        label
        for label, value in (
            ("address", company.address),
            ("NTN", company.ntn),
            ("STRN", company.strn),
        )
        if invoice.kind == "sales_tax" and not value
    ]
    if not missing:
        return []
    return [f"Add the company's {_listed(missing)} under Companies before approving."]


def _reminders(invoice: Invoice) -> list[str]:
    """What a sales tax invoice should say about the buyer, if only the user can know it."""
    if invoice.kind != "sales_tax":
        return []
    buyer = documents.buyer_of(invoice)
    missing = []
    if not buyer["address"]:
        missing.append("address")
    if not (buyer["ntn"] or buyer["strn"]):
        missing.append("NTN, STRN or CNIC")
    if not missing:
        return []
    return [
        f"The customer has no {_listed(missing)}. A sales tax invoice should show them, "
        "and a registered buyer needs them to claim the tax."
    ]


def _listed(words: list[str]) -> str:
    return " and ".join(filter(None, [", ".join(words[:-1]), words[-1]]))


def open_for(
    session: Session,
    company: Company,
    invoice_id: uuid.UUID,
    version: int,
    statuses: tuple[str, ...],
    action: str,
) -> Invoice:
    """Lock the invoice and check it is still what the user was looking at."""
    invoice = get(session, company, invoice_id, lock=True)
    documents.check_open(invoice, version, statuses, action, documents.name_of(invoice))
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
