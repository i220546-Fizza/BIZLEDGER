"""Recording payments, applying them to invoices, and voiding mistakes."""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, contains_eager, selectinload

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Company, Customer, Invoice, Payment, PaymentAllocation, User
from app.schemas.payment import (
    AllocationRead,
    AllocationsUpdate,
    AllocationWrite,
    Applied,
    CustomerBalance,
    PaymentRead,
    PaymentSummary,
    PaymentWrite,
)
from app.services import audit, customers, doc_settings, documents, invoices
from app.services.amounts import ZERO
from app.services.listing import fetch_page, filter_words

MOST_OPEN_INVOICES = 200
METHOD_NAMES = {
    "cash": "Cash",
    "bank_transfer": "Bank transfer",
    "cheque": "Cheque",
    "card": "Card",
    "online": "Online payment",
    "tax_withheld": "Tax withheld by customer",
    "other": "Other",
}

# --- Reading -----------------------------------------------------------------


def search(
    session: Session,
    company: Company,
    *,
    text: str,
    method: str | None,
    customer_id: uuid.UUID | None,
    invoice_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
    page: int,
) -> tuple[list[Payment], int]:
    query = (
        select(Payment)
        .join(Payment.customer)
        .options(contains_eager(Payment.customer), selectinload(Payment.allocations))
        .where(Payment.company_id == company.id)
    )
    if method is not None:
        query = query.where(Payment.method == method)
    if customer_id is not None:
        query = query.where(Payment.customer_id == customer_id)
    if invoice_id is not None:
        query = query.where(Payment.allocations.any(PaymentAllocation.invoice_id == invoice_id))
    if date_from is not None:
        query = query.where(Payment.paid_on >= date_from)
    if date_to is not None:
        query = query.where(Payment.paid_on <= date_to)
    query = filter_words(
        query,
        text,
        Payment.number,
        Payment.reference,
        Customer.name,
        Customer.business_name,
    )
    order = (Payment.paid_on.desc(), Payment.created_at.desc(), Payment.id)
    return fetch_page(session, query.order_by(*order), page)


def get(
    session: Session, company: Company, payment_id: uuid.UUID, *, lock: bool = False
) -> Payment:
    query = select(Payment).where(Payment.id == payment_id, Payment.company_id == company.id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    payment = session.scalar(query)
    if payment is None:
        raise AppError(404, "not_found", "Payment not found in this company.")
    return payment


def summarise(payment: Payment) -> PaymentSummary:
    applied = [Applied(invoice_id=row.invoice_id, amount=row.amount) for row in payment.allocations]
    return PaymentSummary(**_summary_fields(payment), allocations=applied)


def _summary_fields(payment: Payment) -> dict:
    return {
        "id": payment.id,
        "number": payment.number,
        "customer_id": payment.customer_id,
        "customer_name": documents.buyer_of(payment)["name"],
        "paid_on": payment.paid_on,
        "method": payment.method,
        "reference": payment.reference,
        "amount": payment.amount,
        "unapplied": payment.unapplied,
        "is_void": payment.voided_at is not None,
    }


def read(payment: Payment) -> PaymentRead:
    return PaymentRead(
        **_summary_fields(payment),
        version=payment.version,
        notes=payment.notes,
        void_reason=payment.void_reason,
        allocations=[
            AllocationRead(
                invoice_id=row.invoice_id,
                invoice_number=row.invoice.number,
                invoice_total=row.invoice.total,
                amount=row.amount,
            )
            for row in payment.allocations
        ],
    )


def open_invoices(session: Session, company: Company, customer_id: uuid.UUID) -> list[Invoice]:
    """What a customer still owes on, oldest first."""
    customers.get(session, company, customer_id)
    query = (
        select(Invoice)
        .where(
            Invoice.company_id == company.id,
            Invoice.customer_id == customer_id,
            Invoice.status.in_(invoices.OPEN),
            invoices.BALANCE > 0,
        )
        .order_by(func.coalesce(Invoice.due_date, Invoice.issue_date), Invoice.issue_date)
        .limit(MOST_OPEN_INVOICES)
    )
    return list(session.scalars(query))


def balance_of(session: Session, company: Company, customer_id: uuid.UUID) -> CustomerBalance:
    customers.get(session, company, customer_id)
    today = get_settings().today()
    outstanding, overdue = session.execute(
        select(
            func.coalesce(func.sum(invoices.BALANCE), ZERO),
            func.coalesce(func.sum(invoices.BALANCE).filter(invoices.is_overdue(today)), ZERO),
        ).where(
            Invoice.company_id == company.id,
            Invoice.customer_id == customer_id,
            Invoice.status.in_(invoices.OPEN),
        )
    ).one()
    return CustomerBalance(
        outstanding=outstanding,
        overdue=overdue,
        unapplied=unapplied_by_customer(session, company).get(customer_id, ZERO),
    )


def unapplied_by_customer(session: Session, company: Company) -> dict[uuid.UUID, Decimal]:
    """Money on account, for customers who have any."""
    applied = (
        select(func.coalesce(func.sum(PaymentAllocation.amount), 0))
        .where(PaymentAllocation.payment_id == Payment.id)
        .correlate(Payment)
        .scalar_subquery()
    )
    left = func.sum(Payment.amount - applied)
    rows = session.execute(
        select(Payment.customer_id, left)
        .where(Payment.company_id == company.id, Payment.voided_at.is_(None))
        .group_by(Payment.customer_id)
        .having(left > 0)
    )
    return dict(rows.tuples().all())


# --- Recording ---------------------------------------------------------------


def create(session: Session, company: Company, data: PaymentWrite, actor: User, ip: str) -> Payment:
    # One payment at a time for each customer, so the checks below cannot race.
    customer = session.scalar(
        select(Customer)
        .where(Customer.id == data.customer_id, Customer.company_id == company.id)
        .with_for_update(key_share=True)
    )
    if customer is None:
        raise AppError(404, "not_found", "Customer not found in this company.")
    earlier = _find_repeat(session, company, data)
    if earlier is not None:
        return earlier
    if data.paid_on > get_settings().today():
        raise AppError(422, "invalid_date", "The payment date cannot be in the future.")
    if not data.allow_similar:
        _refuse_similar(session, company, data)

    payment = Payment(
        id=uuid.uuid4(),
        company_id=company.id,
        created_by_id=actor.id,
        version=1,
        customer=customer,
        **data.model_dump(exclude={"allocations", "allow_similar"}),
    )
    documents.freeze(session, company, payment)
    payment.number = doc_settings.take_number(session, company.id, "receipt")
    session.add(payment)
    session.flush()
    _record(
        session,
        "payment.recorded",
        company,
        payment,
        actor,
        ip,
        {
            "amount": f"{payment.amount:,.2f}",
            "method": METHOD_NAMES[payment.method],
            "paid_on": str(payment.paid_on),
        },
    )
    _apply(session, company, payment, data.allocations, actor, ip)
    return _save(session, payment)


def _find_repeat(session: Session, company: Company, data: PaymentWrite) -> Payment | None:
    """The payment an earlier copy of this request made, if any."""
    payment = session.scalar(
        select(Payment).where(
            Payment.company_id == company.id, Payment.request_id == data.request_id
        )
    )
    if payment is None:
        return None
    if (payment.customer_id, payment.amount) != (data.customer_id, data.amount):
        raise AppError(409, "request_reused", "This form was already used for another payment.")
    return payment


def _refuse_similar(session: Session, company: Company, data: PaymentWrite) -> None:
    same_day = (Payment.paid_on == data.paid_on) & (Payment.amount == data.amount)
    similar = same_day & (Payment.method == data.method)
    if data.reference:
        same_reference = func.lower(Payment.reference) == data.reference.lower()
        # Another reference on the same day means another payment.
        similar = same_reference | (similar & Payment.reference.is_(None))
    found = session.scalar(
        select(Payment.number)
        .where(
            Payment.company_id == company.id,
            Payment.customer_id == data.customer_id,
            Payment.voided_at.is_(None),
            similar,
        )
        .limit(1)
    )
    if found:
        raise AppError(
            409,
            "similar_payment",
            f"{found} looks like the same payment. Check it before you record this one.",
        )


def reallocate(
    session: Session,
    company: Company,
    payment_id: uuid.UUID,
    data: AllocationsUpdate,
    actor: User,
    ip: str,
) -> Payment:
    """Replace what a payment is applied to. The payment itself does not change."""
    payment = _open(session, company, payment_id, data.version)
    _apply(session, company, payment, data.allocations, actor, ip)
    payment.version += 1
    return _save(session, payment)


def void(
    session: Session,
    company: Company,
    payment_id: uuid.UUID,
    version: int,
    reason: str,
    actor: User,
    ip: str,
) -> Payment:
    """Take back a payment that was recorded by mistake. It keeps its number."""
    payment = _open(session, company, payment_id, version)
    _apply(session, company, payment, [], actor, ip)
    payment.voided_at = datetime.now(UTC)
    payment.void_reason = reason
    payment.version += 1
    _record(session, "payment.voided", company, payment, actor, ip, {"reason": reason})
    return _save(session, payment)


def _open(session: Session, company: Company, payment_id: uuid.UUID, version: int) -> Payment:
    payment = get(session, company, payment_id, lock=True)
    if payment.voided_at is not None:
        raise AppError(409, "wrong_status", "This payment was voided.")
    if payment.version != version:
        raise AppError(
            409, "version_conflict", "Someone changed this payment. Reload it and check again."
        )
    return payment


def _apply(
    session: Session,
    company: Company,
    payment: Payment,
    wanted: list[AllocationWrite],
    actor: User,
    ip: str,
) -> None:
    """Make the payment's allocations match, and move each invoice's paid amount along."""
    amounts = {row.invoice_id: row.amount for row in wanted}
    if len(amounts) != len(wanted):
        raise AppError(422, "duplicate_invoice", "An invoice or cash memo is listed twice.")
    if sum(amounts.values(), ZERO) > payment.amount:
        raise AppError(409, "over_allocated", "This applies more than the payment's amount.")

    current = {row.invoice_id: row for row in payment.allocations}
    # Always locked in the same order, so two payments cannot wait for each other.
    locked = session.scalars(
        select(Invoice)
        .where(
            Invoice.company_id == company.id,
            or_(Invoice.id.in_(amounts), Invoice.id.in_(current)),
        )
        .order_by(Invoice.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    by_id = {invoice.id: invoice for invoice in locked}
    for invoice_id in amounts:
        invoice = by_id.get(invoice_id)
        if invoice is None or invoice.customer_id != payment.customer_id:
            raise AppError(404, "not_found", "Invoice or cash memo not found for this customer.")

    for invoice in locked:
        row = current.get(invoice.id)
        change = amounts.get(invoice.id, ZERO) - (row.amount if row else ZERO)
        if change:
            _change_paid(session, company, payment, invoice, change, actor, ip)

    for invoice_id, row in current.items():
        if invoice_id not in amounts:
            payment.allocations.remove(row)
    for position, (invoice_id, amount) in enumerate(amounts.items(), start=1):
        row = current.get(invoice_id)
        if row is None:
            row = PaymentAllocation(
                id=uuid.uuid4(), company_id=company.id, invoice_id=invoice_id, position=position
            )
            payment.allocations.append(row)
        row.amount, row.position = amount, position
    session.flush()


def _change_paid(
    session: Session,
    company: Company,
    payment: Payment,
    invoice: Invoice,
    change: Decimal,
    actor: User,
    ip: str,
) -> None:
    if invoice.status not in (*invoices.OPEN, "paid"):
        status = invoice.status.replace("_", " ")
        name = documents.name_of(invoice)
        raise AppError(
            409, "wrong_status", f"A payment cannot be applied to a {name} that is {status}."
        )
    if change > invoice.balance:
        raise AppError(
            409,
            "over_allocated",
            f"Only {invoice.balance:,.2f} is left to pay on {invoice.number}.",
        )
    invoice.amount_paid += change
    invoice.version += 1
    invoices.settle_status(invoice)
    action = "invoice.payment_applied" if change > 0 else "invoice.payment_removed"
    details = {"payment": payment.number, "amount": f"{abs(change):,.2f}"}
    invoices.record(session, action, company, invoice, actor, ip, details)


def _save(session: Session, payment: Payment) -> Payment:
    session.commit()
    session.refresh(payment)
    return payment


def _record(
    session: Session,
    action: str,
    company: Company,
    payment: Payment,
    actor: User,
    ip: str,
    details: dict | None = None,
) -> None:
    audit.record(
        session,
        action,
        subject=f"{payment.number} from {documents.buyer_of(payment)['name']}",
        actor=actor,
        ip=ip,
        company_id=company.id,
        record_id=payment.id,
        details=details,
    )
