"""Credit notes, and correcting an approved invoice with one."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Company, CreditNote, CreditNoteItem, Invoice, InvoiceItem, User
from app.schemas.invoice import CreditItemWrite
from app.services import doc_settings, invoices
from app.services.amounts import ZERO, money


def get(session: Session, company: Company, note_id: uuid.UUID) -> CreditNote:
    note = session.scalar(
        select(CreditNote).where(CreditNote.id == note_id, CreditNote.company_id == company.id)
    )
    if note is None:
        raise AppError(404, "not_found", "Credit note not found in this company.")
    return note


def create(
    session: Session,
    company: Company,
    invoice_id: uuid.UUID,
    version: int,
    reason: str,
    items: list[CreditItemWrite],
    actor: User,
    ip: str,
) -> Invoice:
    invoice = _open(session, company, invoice_id, version)
    quantities = {item.invoice_item_id: item.quantity for item in items}
    if len(quantities) != len(items):
        raise AppError(422, "duplicate_line", "A line is listed twice.")
    _issue(session, company, invoice, reason, quantities, actor, ip)
    session.commit()
    session.refresh(invoice)
    return invoice


def correct(
    session: Session,
    company: Company,
    invoice_id: uuid.UUID,
    version: int,
    reason: str,
    actor: User,
    ip: str,
) -> Invoice:
    """Credit all that is left of an invoice and open a new draft to replace it."""
    invoice = _open(session, company, invoice_id, version)
    credited = invoices.credited_quantities(session, invoice)
    remaining = {
        item.id: item.quantity - credited.get(item.id, Decimal(0)) for item in invoice.items
    }
    quantities = {item_id: quantity for item_id, quantity in remaining.items() if quantity > 0}
    _issue(session, company, invoice, reason, quantities, actor, ip)
    draft = invoices.new_correction(session, company, invoice, actor, ip)
    session.commit()
    session.refresh(draft)
    return draft


def _open(session: Session, company: Company, invoice_id: uuid.UUID, version: int) -> Invoice:
    return invoices.open_for(session, company, invoice_id, version, invoices.OPEN, "credited")


def _issue(
    session: Session,
    company: Company,
    invoice: Invoice,
    reason: str,
    quantities: dict[uuid.UUID, Decimal],
    actor: User,
    ip: str,
) -> None:
    lines = {item.id: item for item in invoice.items}
    if not quantities.keys() <= lines.keys():
        raise AppError(404, "not_found", "That line is not on this cash memo.")
    credited = invoices.credited_quantities(session, invoice)
    note = CreditNote(
        id=uuid.uuid4(),
        company_id=company.id,
        invoice_id=invoice.id,
        issue_date=get_settings().today(),
        reason=reason,
        created_by_id=actor.id,
        created_at=datetime.now(UTC),
        items=[
            _credit_line(
                session, line, quantities[line.id], credited.get(line.id, Decimal(0)), position
            )
            for position, line in enumerate(
                (line for line in invoice.items if line.id in quantities), start=1
            )
        ],
    )
    note.net_total = sum((item.net_amount for item in note.items), ZERO)
    note.tax_total = sum((item.tax_amount for item in note.items), ZERO)
    note.total = note.net_total + note.tax_total
    if note.total <= 0:
        raise AppError(409, "nothing_to_credit", "There is no amount left to credit.")
    if note.total > invoice.balance:
        raise AppError(
            409, "over_credit", "This credits more than the customer still owes on the cash memo."
        )
    note.number = doc_settings.take_number(session, company.id, "credit_note")
    session.add(note)
    invoice.amount_credited += note.total
    invoices.settle_status(invoice)
    invoice.version += 1
    invoices.record(
        session,
        "credit_note.issued",
        company,
        invoice,
        actor,
        ip,
        {"credit_note": note.number, "total": str(note.total), "reason": reason},
    )
    session.flush()


def _credit_line(
    session: Session, line: InvoiceItem, quantity: Decimal, credited: Decimal, position: int
) -> CreditNoteItem:
    left = line.quantity - credited
    if quantity > left:
        raise AppError(
            409,
            "over_credit",
            f"Only {left.normalize():f} of '{line.description[:60]}' is left to credit.",
        )
    if quantity == left:
        # The last credit takes exactly what remains, so rounding never leaves a paisa over.
        net_before, tax_before = session.execute(
            select(
                func.coalesce(func.sum(CreditNoteItem.net_amount), 0),
                func.coalesce(func.sum(CreditNoteItem.tax_amount), 0),
            ).where(CreditNoteItem.invoice_item_id == line.id)
        ).one()
        net, tax = line.net_amount - net_before, line.tax_amount - tax_before
    else:
        net = money(line.net_amount * quantity / line.quantity)
        tax = money(line.tax_amount * quantity / line.quantity)
    return CreditNoteItem(
        id=uuid.uuid4(),
        company_id=line.company_id,
        invoice_item_id=line.id,
        position=position,
        quantity=quantity,
        net_amount=net,
        tax_amount=tax,
        gross_amount=net + tax,
    )
