"""Emails to customers with a document attached.

A request only adds a row to email_logs. The worker (app.worker) sends it, so a slow
mail server never blocks the app, and an email survives a restart.
"""

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.documents import build
from app.models import Company, EmailLog, EmailSettings, Invoice, Payment, Quotation, User
from app.schemas.email import EmailDraft, EmailRead, EmailWrite
from app.services import audit, documents, invoices, mailboxes, payments, quotations, rate_limit
from app.services.listing import fetch_page, filter_words
from app.services.smtp import DeliveryError

logger = logging.getLogger("bizledger")

# Waits before each automatic retry. After the last one a person has to retry.
RETRY_MINUTES = (1, 5, 30)
# Longer than any attempt takes. A worker that stopped halfway is noticed after this.
LONGEST_ATTEMPT = timedelta(minutes=5)
MOST_PER_HOUR = 200

# --- What can be sent --------------------------------------------------------


@dataclass(frozen=True)
class Attached:
    record: Invoice | Quotation | Payment
    name: str
    pdf: Callable[[], bytes]


def _find(
    session: Session, company: Company, document_type: str, document_id: uuid.UUID
) -> Attached:
    """The document, if it is one that customers may be given."""
    if document_type == "invoice":
        invoice = invoices.get(session, company, document_id)
        if invoice.finalized_at is None or invoice.status == "cancelled":
            raise AppError(
                409,
                "wrong_status",
                f"Only an approved {documents.name_of(invoice)} can be emailed.",
            )
        return Attached(
            invoice,
            f"{documents.name_of(invoice)} {invoice.number}",
            lambda: build.invoice_pdf(session, company, invoice),
        )
    if document_type == "quotation":
        quotation = quotations.get(session, company, document_id)
        if quotation.issued_at is None:
            raise AppError(409, "wrong_status", "Issue the quotation before you email it.")
        return Attached(
            quotation,
            f"quotation {quotation.number}",
            lambda: build.quotation_pdf(session, company, quotation),
        )
    payment = payments.get(session, company, document_id)
    if payment.voided_at is not None:
        raise AppError(409, "wrong_status", "This payment was voided.")
    return Attached(
        payment, f"payment receipt {payment.number}", lambda: build.receipt_pdf(payment)
    )


def draft(
    session: Session, company: Company, document_type: str, document_id: uuid.UUID
) -> EmailDraft:
    found = _find(session, company, document_type, document_id)
    buyer = documents.buyer_of(found.record)["name"]
    return EmailDraft(
        is_set_up=session.get(EmailSettings, company.id) is not None,
        to=found.record.customer.email or "",
        subject=f"{found.name[0].upper()}{found.name[1:]} from {company.name}"[:200],
        message=(
            f"Dear {buyer},\n\nPlease find attached {found.name}.\n\nRegards,\n{company.name}"
        ),
    )


# --- Queue and log -----------------------------------------------------------


def queue(session: Session, company: Company, data: EmailWrite, actor: User, ip: str) -> EmailLog:
    found = _find(session, company, data.document_type, data.document_id)
    if session.get(EmailSettings, company.id) is None:
        raise AppError(
            409, "email_not_set_up", "Set up this company's email in Settings before sending."
        )
    rate_limit.check(session, f"email:{company.id}", limit=MOST_PER_HOUR, minutes=60)
    email_id = session.scalar(
        insert(EmailLog)
        .values(
            id=uuid.uuid4(),
            company_id=company.id,
            request_id=data.request_id,
            document_type=data.document_type,
            document_id=data.document_id,
            document_number=found.record.number,
            to_addresses=",".join(dict.fromkeys(data.to)),
            subject=data.subject,
            message=data.message,
            status="queued",
            attempts=0,
            next_attempt_at=datetime.now(UTC),
            created_by_id=actor.id,
        )
        .on_conflict_do_nothing(index_elements=["company_id", "request_id"])
        .returning(EmailLog.id)
    )
    if email_id is None:
        session.commit()
        return session.scalars(
            select(EmailLog).where(
                EmailLog.company_id == company.id, EmailLog.request_id == data.request_id
            )
        ).one()
    email = session.get(EmailLog, email_id)
    _record(session, "email.queued", email, actor, ip, {"to": ", ".join(data.to)})
    session.commit()
    return email


def search(
    session: Session,
    company: Company,
    *,
    text: str,
    status: str | None,
    document_id: uuid.UUID | None,
    page: int,
) -> tuple[list[EmailLog], int]:
    query = select(EmailLog).where(EmailLog.company_id == company.id)
    if status is not None:
        query = query.where(EmailLog.status == status)
    if document_id is not None:
        query = query.where(EmailLog.document_id == document_id)
    query = filter_words(
        query, text, EmailLog.document_number, EmailLog.to_addresses, EmailLog.subject
    )
    return fetch_page(session, query.order_by(EmailLog.created_at.desc(), EmailLog.id), page)


def read(session: Session, email: EmailLog) -> EmailRead:
    is_waiting = email.status == "queued" and email.attempts > 0
    return EmailRead(
        id=email.id,
        document_type=email.document_type,
        document_id=email.document_id,
        document_number=email.document_number,
        to=email.to_addresses.split(","),
        subject=email.subject,
        message=email.message,
        status=email.status,
        attempts=email.attempts,
        last_error=email.last_error,
        sender_name=session.get(User, email.created_by_id).full_name,
        created_at=email.created_at,
        next_attempt_at=email.next_attempt_at if is_waiting else None,
        sent_at=email.sent_at,
    )


def retry(
    session: Session, company: Company, email_id: uuid.UUID, actor: User, ip: str
) -> EmailLog:
    email = session.scalar(
        select(EmailLog)
        .where(EmailLog.id == email_id, EmailLog.company_id == company.id)
        .with_for_update()
    )
    if email is None:
        raise AppError(404, "not_found", "Email not found in this company.")
    if email.status != "failed":
        raise AppError(409, "wrong_status", "Only a failed email can be sent again.")
    _find(session, company, email.document_type, email.document_id)
    email.status = "queued"
    email.attempts = 0
    email.next_attempt_at = datetime.now(UTC)
    _record(session, "email.retried", email, actor, ip, {})
    session.commit()
    return email


def _record(
    session: Session, action: str, email: EmailLog, actor: User, ip: str | None, details: dict
) -> None:
    audit.record(
        session,
        action,
        subject=f"{email.document_type} {email.document_number}",
        actor=actor,
        ip=ip,
        company_id=email.company_id,
        record_id=email.document_id,
        details=details,
    )


# --- Sending (worker) --------------------------------------------------------


def send_next(session: Session) -> bool:
    """Send one waiting email. Returns False when none is due."""
    _give_up_on_interrupted(session)
    now = datetime.now(UTC)
    email = session.scalar(
        select(EmailLog)
        .where(EmailLog.status == "queued", EmailLog.next_attempt_at <= now)
        .order_by(EmailLog.next_attempt_at)
        .limit(1)
        # Several workers can run: each takes a different email.
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)
    )
    if email is None:
        session.rollback()
        return False
    email.status = "sending"
    email.attempts += 1
    email.next_attempt_at = now + LONGEST_ATTEMPT
    session.commit()

    try:
        refused = _attempt(session, email)
    except AppError as exc:
        _failed(session, email, exc.message, temporary=False)
    except DeliveryError as exc:
        _failed(session, email, exc.text, temporary=exc.temporary)
    except Exception:
        # A bug must not stop the emails behind this one.
        logger.exception("Email %s could not be prepared", email.id)
        _failed(session, email, "The email could not be prepared.", temporary=False)
    else:
        _sent(session, email, refused)
    return True


def _attempt(session: Session, email: EmailLog) -> list[str]:
    company = session.get(Company, email.company_id, populate_existing=True)
    found = _find(session, company, email.document_type, email.document_id)
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in found.record.number)
    return mailboxes.deliver_from(
        session,
        company,
        email.to_addresses.split(","),
        email.subject,
        email.message,
        attachment=(f"{safe}.pdf", found.pdf()),
    )


def _sent(session: Session, email: EmailLog, refused: list[str]) -> None:
    email.status = "sent"
    email.sent_at = datetime.now(UTC)
    email.last_error = f"Refused for: {', '.join(refused)}"[:500] if refused else None
    actor = session.get(User, email.created_by_id)
    _record(session, "email.sent", email, actor, None, {"to": email.to_addresses})
    if email.document_type == "invoice":
        company = session.get(Company, email.company_id)
        invoice = invoices.get(session, company, email.document_id, lock=True)
        if invoice.sent_at is None and invoice.status != "cancelled":
            invoices.note_sent(session, company, invoice, actor, None)
    session.commit()


def _failed(session: Session, email: EmailLog, reason: str, *, temporary: bool) -> None:
    email_id = email.id
    session.rollback()
    email = session.get(EmailLog, email_id, populate_existing=True)
    email.last_error = reason
    if temporary and email.attempts <= len(RETRY_MINUTES):
        email.status = "queued"
        wait = timedelta(minutes=RETRY_MINUTES[email.attempts - 1])
        email.next_attempt_at = datetime.now(UTC) + wait
    else:
        email.status = "failed"
        actor = session.get(User, email.created_by_id)
        _record(session, "email.failed", email, actor, None, {"reason": reason})
    session.commit()


def _give_up_on_interrupted(session: Session) -> None:
    """A worker stopped during these. They may have arrived, so nobody sends them again unasked."""
    stuck = session.scalars(
        select(EmailLog)
        .where(EmailLog.status == "sending", EmailLog.next_attempt_at < datetime.now(UTC))
        .with_for_update(skip_locked=True)
    ).all()
    for email in stuck:
        email.status = "failed"
        email.last_error = (
            "Sending was interrupted. The email may have arrived, "
            "so check before you send it again."
        )
    session.commit()
