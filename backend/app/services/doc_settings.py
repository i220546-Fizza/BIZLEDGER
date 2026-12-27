"""Document design, tax rates and numbering of one company."""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    Company,
    CompanySettings,
    CreditNote,
    DocumentSequence,
    Invoice,
    Payment,
    Quotation,
    TaxRate,
    User,
)
from app.schemas.settings import DocumentSettings, SequenceUpdate, TaxRateCreate
from app.services import audit

DEFAULTS = DocumentSettings(
    accent_color="#404040",
    show_side_strip=True,
    show_amount_in_words=False,
    invoice_note=None,
    prices_include_tax=False,
    payment_terms=None,
    due_days=None,
    quotation_terms=None,
    quotation_valid_days=None,
)
DEFAULT_PREFIXES = {
    "sales_tax": "ST-",
    "non_tax": "NT-",
    "credit_note": "CN-",
    "quotation": "QT-",
    "receipt": "RC-",
}
CATEGORY_NAMES = {"standard": "Standard rate", "reduced": "Reduced rate"}


def read(session: Session, company: Company) -> DocumentSettings:
    row = session.get(CompanySettings, company.id)
    return DocumentSettings.model_validate(row, from_attributes=True) if row else DEFAULTS


def update(
    session: Session, company: Company, data: DocumentSettings, actor: User, ip: str
) -> DocumentSettings:
    row = session.get(CompanySettings, company.id)
    if row is None:
        row = CompanySettings(company_id=company.id, **DEFAULTS.model_dump())
        session.add(row)
    changes = audit.apply_changes(row, data.model_dump())
    if changes:
        audit.record(
            session,
            "settings.updated",
            subject=company.name,
            actor=actor,
            ip=ip,
            company_id=company.id,
            details=changes,
        )
        session.commit()
    return data


def list_tax_rates(session: Session, company: Company) -> list[TaxRate]:
    query = select(TaxRate).where(TaxRate.company_id == company.id)
    return list(
        session.scalars(query.order_by(TaxRate.tax_category.desc(), TaxRate.effective_from.desc()))
    )


def find_rate(session: Session, company_id: uuid.UUID, category: str, on: date) -> Decimal:
    """The rate in force on a date. Never guesses: a missing rate is an error."""
    if category not in CATEGORY_NAMES:
        return Decimal(0)
    rate = session.scalar(
        select(TaxRate.rate)
        .where(
            TaxRate.company_id == company_id,
            TaxRate.tax_category == category,
            TaxRate.effective_from <= on,
        )
        .order_by(TaxRate.effective_from.desc())
        .limit(1)
    )
    if rate is None:
        raise AppError(
            409,
            "no_tax_rate",
            f"No tax rate is set for {CATEGORY_NAMES[category]} on {on:%d %b %Y}. "
            "A company admin can add it in Settings.",
        )
    return rate


def add_tax_rate(
    session: Session, company: Company, data: TaxRateCreate, actor: User, ip: str
) -> TaxRate:
    exists = select(TaxRate.id).where(
        TaxRate.company_id == company.id,
        TaxRate.tax_category == data.tax_category,
        TaxRate.effective_from == data.effective_from,
    )
    if session.scalar(exists):
        raise AppError(
            409, "duplicate_rate", "A rate already starts on this date. Delete it first."
        )
    rate = TaxRate(id=uuid.uuid4(), company_id=company.id, **data.model_dump())
    session.add(rate)
    _record_rate(session, "tax_rate.added", company, rate, actor, ip)
    session.commit()
    session.refresh(rate)
    return rate


def delete_tax_rate(
    session: Session, company: Company, rate_id: uuid.UUID, actor: User, ip: str
) -> None:
    """Approved invoices keep the rate they were issued with."""
    rate = session.scalar(
        select(TaxRate).where(TaxRate.id == rate_id, TaxRate.company_id == company.id)
    )
    if rate is None:
        raise AppError(404, "not_found", "Tax rate not found in this company.")
    session.delete(rate)
    _record_rate(session, "tax_rate.deleted", company, rate, actor, ip)
    session.commit()


def _record_rate(
    session: Session, action: str, company: Company, rate: TaxRate, actor: User, ip: str
) -> None:
    audit.record(
        session,
        action,
        subject=CATEGORY_NAMES[rate.tax_category],
        actor=actor,
        ip=ip,
        company_id=company.id,
        details={"rate": f"{rate.rate.normalize():f}%", "effective_from": str(rate.effective_from)},
    )


def list_sequences(session: Session, company: Company) -> list[DocumentSequence]:
    return [_get_sequence(session, company.id, kind) for kind in DEFAULT_PREFIXES]


def update_sequence(
    session: Session, company: Company, kind: str, data: SequenceUpdate, actor: User, ip: str
) -> DocumentSequence:
    sequence = _get_sequence(session, company.id, kind, lock=True)
    number = f"{data.prefix}{data.next_number}"
    if _is_used(session, company.id, number):
        raise AppError(409, "number_used", f"{number} is already used by another document.")
    changes = audit.apply_changes(sequence, data.model_dump())
    if changes:
        audit.record(
            session,
            "numbering.updated",
            subject=kind,
            actor=actor,
            ip=ip,
            company_id=company.id,
            details=changes,
        )
    session.commit()
    return sequence


def take_number(session: Session, company_id: uuid.UUID, kind: str) -> str:
    """Give out the next number inside the caller's transaction.

    The row stays locked until that transaction ends. Two approvals at the same
    moment therefore wait for each other, and a failed one gives its number back.
    """
    sequence = _get_sequence(session, company_id, kind, lock=True)
    number = f"{sequence.prefix}{sequence.next_number}"
    if _is_used(session, company_id, number):
        raise AppError(
            409,
            "number_used",
            f"The next number, {number}, is already used. Change the numbering in Settings.",
        )
    sequence.next_number += 1
    session.flush()
    return number


def _get_sequence(
    session: Session, company_id: uuid.UUID, kind: str, *, lock: bool = False
) -> DocumentSequence:
    session.execute(
        insert(DocumentSequence)
        .values(company_id=company_id, kind=kind, prefix=DEFAULT_PREFIXES[kind], next_number=1)
        .on_conflict_do_nothing()
    )
    query = select(DocumentSequence).where(
        DocumentSequence.company_id == company_id, DocumentSequence.kind == kind
    )
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return session.scalars(query).one()


def _is_used(session: Session, company_id: uuid.UUID, number: str) -> bool:
    return any(
        session.scalar(
            select(model.id).where(model.company_id == company_id, model.number == number)
        )
        for model in (Invoice, CreditNote, Quotation, Payment)
    )
