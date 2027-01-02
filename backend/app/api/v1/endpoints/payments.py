import uuid
from datetime import date

from fastapi import APIRouter

from app.api.deps import CanManagePayments, CanViewPayments
from app.api.pdf import Paper, PDFResponse, pdf_response
from app.db.session import SessionDep
from app.documents import build
from app.schemas.common import Page
from app.schemas.document import DocumentHistory, ReasonOnly
from app.schemas.invoice import InvoiceSummary
from app.schemas.payment import (
    AllocationsUpdate,
    PaymentMethod,
    PaymentRead,
    PaymentSummary,
    PaymentWrite,
)
from app.schemas.query import PageNumber, SearchText
from app.services import audit, invoices, payments

router = APIRouter(prefix="/companies/{company_id}/payments", tags=["payments"])


@router.get("")
def list_payments(
    session: SessionDep,
    allowed: CanViewPayments,
    search: SearchText = "",
    method: PaymentMethod | None = None,
    customer_id: uuid.UUID | None = None,
    invoice_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: PageNumber = 1,
) -> Page[PaymentSummary]:
    rows, total = payments.search(
        session,
        allowed.company,
        text=search,
        method=method,
        customer_id=customer_id,
        invoice_id=invoice_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
    )
    return Page(items=[payments.summarise(row) for row in rows], total=total)


@router.get("/open-invoices")
def list_open_invoices(
    customer_id: uuid.UUID, session: SessionDep, allowed: CanManagePayments
) -> list[InvoiceSummary]:
    """The invoices a payment from this customer can be applied to, oldest first."""
    rows = payments.open_invoices(session, allowed.company, customer_id)
    return [invoices.summarise(row) for row in rows]


@router.post("", status_code=201)
def record_payment(
    data: PaymentWrite, session: SessionDep, allowed: CanManagePayments
) -> PaymentRead:
    """Sending the same request_id again returns the payment it already made."""
    caller = allowed.caller
    return payments.read(payments.create(session, allowed.company, data, caller.user, caller.ip))


@router.get("/{payment_id}")
def read_payment(
    payment_id: uuid.UUID, session: SessionDep, allowed: CanViewPayments
) -> PaymentRead:
    return payments.read(payments.get(session, allowed.company, payment_id))


@router.put("/{payment_id}/allocations")
def change_allocations(
    payment_id: uuid.UUID,
    data: AllocationsUpdate,
    session: SessionDep,
    allowed: CanManagePayments,
) -> PaymentRead:
    caller = allowed.caller
    return payments.read(
        payments.reallocate(session, allowed.company, payment_id, data, caller.user, caller.ip)
    )


@router.post("/{payment_id}/void")
def void_payment(
    payment_id: uuid.UUID, data: ReasonOnly, session: SessionDep, allowed: CanManagePayments
) -> PaymentRead:
    caller = allowed.caller
    return payments.read(
        payments.void(
            session, allowed.company, payment_id, data.version, data.reason, caller.user, caller.ip
        )
    )


@router.get("/{payment_id}/history")
def read_payment_history(
    payment_id: uuid.UUID, session: SessionDep, allowed: CanViewPayments
) -> DocumentHistory:
    payment = payments.get(session, allowed.company, payment_id)
    page = audit.list_entries(session, company_id=allowed.company.id, record_id=payment.id)
    return DocumentHistory(entries=page.entries)


@router.get("/{payment_id}/receipt", response_class=PDFResponse)
def read_receipt(
    payment_id: uuid.UUID, session: SessionDep, allowed: CanViewPayments, paper: Paper = "A4"
) -> PDFResponse:
    payment = payments.get(session, allowed.company, payment_id)
    return pdf_response(build.receipt_pdf(payment, paper), payment.number)
