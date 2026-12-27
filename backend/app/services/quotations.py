"""Quotation drafts, issuing, the customer's answer, and conversion to an invoice."""

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import ColumnElement, and_, select
from sqlalchemy.orm import Session, contains_eager

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Company, Customer, Invoice, Quotation, QuotationItem, User
from app.schemas.document import LineRead, LinkedDocument
from app.schemas.quotation import (
    QuotationAccept,
    QuotationRead,
    QuotationSummary,
    QuotationUpdate,
    QuotationWrite,
)
from app.services import audit, doc_settings, documents, invoices
from app.services.listing import fetch_page, filter_words

# --- Reading -----------------------------------------------------------------


def is_expired(today: date) -> ColumnElement[bool]:
    """The same rule as display_status, for queries."""
    return and_(Quotation.status == "sent", Quotation.valid_until < today)


def display_status(quotation: Quotation) -> str:
    if quotation.status == "sent" and quotation.valid_until < get_settings().today():
        return "expired"
    return quotation.status


def search(
    session: Session,
    company: Company,
    *,
    text: str,
    status: str | None,
    customer_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
    page: int,
) -> tuple[list[Quotation], int]:
    query = (
        select(Quotation)
        .join(Quotation.customer)
        .options(contains_eager(Quotation.customer))
        .where(Quotation.company_id == company.id)
    )
    expired = is_expired(get_settings().today())
    if status == "expired":
        query = query.where(expired)
    elif status is not None:
        query = query.where(Quotation.status == status, ~expired)
    if customer_id is not None:
        query = query.where(Quotation.customer_id == customer_id)
    if date_from is not None:
        query = query.where(Quotation.issue_date >= date_from)
    if date_to is not None:
        query = query.where(Quotation.issue_date <= date_to)
    query = filter_words(
        query,
        text,
        Quotation.number,
        Quotation.po_number,
        Customer.name,
        Customer.business_name,
    )
    order = (Quotation.issue_date.desc(), Quotation.created_at.desc(), Quotation.id)
    return fetch_page(session, query.order_by(*order), page)


def get(
    session: Session, company: Company, quotation_id: uuid.UUID, *, lock: bool = False
) -> Quotation:
    query = select(Quotation).where(
        Quotation.id == quotation_id, Quotation.company_id == company.id
    )
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    quotation = session.scalar(query)
    if quotation is None:
        raise AppError(404, "not_found", "Quotation not found in this company.")
    return quotation


def summarise(quotation: Quotation) -> QuotationSummary:
    return QuotationSummary(**_summary_fields(quotation))


def _summary_fields(quotation: Quotation) -> dict:
    return {
        "id": quotation.id,
        "kind": quotation.kind,
        "status": display_status(quotation),
        "number": quotation.number,
        "customer_id": quotation.customer_id,
        "customer_name": documents.buyer_of(quotation)["name"],
        "issue_date": quotation.issue_date,
        "valid_until": quotation.valid_until,
        "total": quotation.total,
    }


def read(session: Session, company: Company, quotation: Quotation) -> QuotationRead:
    invoice = session.scalar(
        select(Invoice).where(
            Invoice.company_id == company.id,
            Invoice.quotation_id == quotation.id,
            Invoice.status != "cancelled",
        )
    )
    return QuotationRead(
        **_summary_fields(quotation),
        subtotal=quotation.subtotal,
        discount_total=quotation.discount_total,
        tax_total=quotation.tax_total,
        version=quotation.version,
        is_final=quotation.issued_at is not None,
        prices_include_tax=quotation.prices_include_tax,
        terms=quotation.terms,
        notes=quotation.notes,
        buyer=documents.buyer_of(quotation),
        accepted_on=quotation.accepted_on,
        po_number=quotation.po_number,
        reject_reason=quotation.reject_reason,
        items=[LineRead.model_validate(item, from_attributes=True) for item in quotation.items],
        invoice=LinkedDocument(id=invoice.id, number=invoice.number) if invoice else None,
    )


# --- Drafts ------------------------------------------------------------------


def create(
    session: Session, company: Company, data: QuotationWrite, actor: User, ip: str
) -> Quotation:
    quotation = _new_draft(session, company, data, actor)
    _record(session, "quotation.created", company, quotation, actor, ip)
    return _save(session, quotation)


def duplicate(
    session: Session, company: Company, quotation_id: uuid.UUID, actor: User, ip: str
) -> Quotation:
    """Copy into a new draft dated today, valid for as many days as before."""
    source = get(session, company, quotation_id)
    today = get_settings().today()
    data = _as_input(source, today, today + (source.valid_until - source.issue_date))
    copy = _new_draft(session, company, data, actor, source)
    details = {"copied_from": source.number or "a draft"}
    _record(session, "quotation.created", company, copy, actor, ip, details)
    return _save(session, copy)


def _new_draft(
    session: Session,
    company: Company,
    data: QuotationWrite,
    actor: User,
    source: Quotation | None = None,
) -> Quotation:
    quotation = Quotation(
        id=uuid.uuid4(),
        company_id=company.id,
        status="draft",
        version=1,
        created_by_id=actor.id,
        # Copying a quotation of a customer who has since become inactive is allowed.
        customer_id=source.customer_id if source else None,
    )
    documents.write_content(session, company, quotation, data, QuotationItem)
    session.add(quotation)
    session.flush()
    return quotation


def update(
    session: Session,
    company: Company,
    quotation_id: uuid.UUID,
    data: QuotationUpdate,
    actor: User,
    ip: str,
) -> Quotation:
    quotation = _open(session, company, quotation_id, data.version, ("draft",), "edited")
    before = quotation.total
    documents.write_content(session, company, quotation, data, QuotationItem)
    quotation.version += 1
    details = {}
    if before != quotation.total:
        details["total"] = {"from": str(before), "to": str(quotation.total)}
    _record(session, "quotation.updated", company, quotation, actor, ip, details)
    return _save(session, quotation)


def delete_draft(
    session: Session, company: Company, quotation_id: uuid.UUID, actor: User, ip: str
) -> None:
    quotation = get(session, company, quotation_id, lock=True)
    if quotation.status != "draft":
        raise AppError(409, "wrong_status", "Only a draft can be deleted.")
    _record(session, "quotation.deleted", company, quotation, actor, ip)
    session.delete(quotation)
    session.commit()


# --- Workflow ----------------------------------------------------------------


def issue(
    session: Session, company: Company, quotation_id: uuid.UUID, version: int, actor: User, ip: str
) -> Quotation:
    """Give the quotation its number and freeze it, ready to hand to the customer."""
    quotation = _open(session, company, quotation_id, version, ("draft",), "issued")
    if quotation.valid_until < get_settings().today():
        raise AppError(
            409, "already_expired", "The valid-until date has passed. Change it before issuing."
        )

    # A tax rate may have been added or removed since the draft was saved.
    shown = documents.totals_of(quotation)
    data = _as_input(quotation, quotation.issue_date, quotation.valid_until)
    documents.write_content(session, company, quotation, data, QuotationItem)
    if shown != documents.totals_of(quotation):
        quotation.version += 1
        _record(session, "quotation.recalculated", company, quotation, actor, ip)
        session.commit()
        raise documents.totals_changed()
    # The new lines must be saved while the quotation is still open.
    session.flush()

    documents.freeze(session, company, quotation)
    quotation.number = doc_settings.take_number(session, company.id, "quotation")
    quotation.issued_at = datetime.now(UTC)
    quotation.issued_by_id = actor.id
    return _move(session, company, quotation, "sent", "quotation.issued", actor, ip)


def accept(
    session: Session,
    company: Company,
    quotation_id: uuid.UUID,
    data: QuotationAccept,
    actor: User,
    ip: str,
) -> Quotation:
    """Record the customer's yes. It may be entered late, but must have come in time."""
    quotation = _open(session, company, quotation_id, data.version, ("sent",), "accepted")
    if data.accepted_on > get_settings().today() or data.accepted_on < quotation.issue_date:
        raise AppError(422, "invalid_date", "Enter a date from the quotation date up to today.")
    if data.accepted_on > quotation.valid_until:
        raise AppError(
            409,
            "expired",
            "The quotation had expired by then. Duplicate it to make a new offer.",
        )
    quotation.accepted_on = data.accepted_on
    quotation.po_number = data.po_number
    details = {"accepted_on": str(data.accepted_on), "po_number": data.po_number}
    details = {name: value for name, value in details.items() if value}
    return _move(session, company, quotation, "accepted", "quotation.accepted", actor, ip, details)


def reject(
    session: Session,
    company: Company,
    quotation_id: uuid.UUID,
    version: int,
    reason: str,
    actor: User,
    ip: str,
) -> Quotation:
    quotation = _open(session, company, quotation_id, version, ("sent",), "rejected")
    quotation.reject_reason = reason
    details = {"reason": reason}
    return _move(session, company, quotation, "rejected", "quotation.rejected", actor, ip, details)


def reopen(
    session: Session, company: Company, quotation_id: uuid.UUID, version: int, actor: User, ip: str
) -> Quotation:
    """Take back an answer that was recorded by mistake."""
    answered = ("accepted", "rejected")
    quotation = _open(session, company, quotation_id, version, answered, "reopened")
    quotation.accepted_on = None
    quotation.po_number = None
    quotation.reject_reason = None
    return _move(session, company, quotation, "sent", "quotation.reopened", actor, ip)


def convert(
    session: Session, company: Company, quotation_id: uuid.UUID, version: int, actor: User, ip: str
) -> Invoice:
    """Open an invoice draft with the quoted content.

    The quotation stays locked until both changes are saved, so two clicks at the
    same moment make one invoice. A unique index in the database guards this too.
    """
    quotation = _open(session, company, quotation_id, version, ("accepted",), "converted")
    invoice = invoices.new_from_quotation(session, company, quotation, actor, ip)
    _move(session, company, quotation, "converted", "quotation.converted", actor, ip)
    session.refresh(invoice)
    return invoice


def _as_input(quotation: Quotation, issue_date: date, valid_until: date) -> QuotationWrite:
    return QuotationWrite(
        **documents.content_of(quotation),
        issue_date=issue_date,
        valid_until=valid_until,
        terms=quotation.terms,
    )


def _open(
    session: Session,
    company: Company,
    quotation_id: uuid.UUID,
    version: int,
    statuses: tuple[str, ...],
    action: str,
) -> Quotation:
    quotation = get(session, company, quotation_id, lock=True)
    documents.check_open(quotation, version, statuses, action, "quotation")
    return quotation


def _move(
    session: Session,
    company: Company,
    quotation: Quotation,
    status: str,
    action: str,
    actor: User,
    ip: str,
    details: dict | None = None,
) -> Quotation:
    quotation.status = status
    quotation.version += 1
    _record(session, action, company, quotation, actor, ip, details)
    return _save(session, quotation)


def _save(session: Session, quotation: Quotation) -> Quotation:
    session.commit()
    session.refresh(quotation)
    return quotation


def _record(
    session: Session,
    action: str,
    company: Company,
    quotation: Quotation,
    actor: User,
    ip: str,
    details: dict | None = None,
) -> None:
    customer = session.get(Customer, quotation.customer_id)
    audit.record(
        session,
        action,
        subject=f"{quotation.number or 'Draft'} for {customer.business_name or customer.name}",
        actor=actor,
        ip=ip,
        company_id=company.id,
        record_id=quotation.id,
        details=details,
    )
