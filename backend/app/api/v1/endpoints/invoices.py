import uuid
from datetime import date

from fastapi import APIRouter, Response

from app.api.deps import CanApproveInvoices, CanCreateInvoices, CanViewInvoices
from app.db.session import SessionDep
from app.documents import build
from app.schemas.common import Page
from app.schemas.invoice import (
    CalculationRead,
    CreditNoteCreate,
    InvoiceAmounts,
    InvoiceHistory,
    InvoiceKind,
    InvoiceRead,
    InvoiceStatus,
    InvoiceSummary,
    InvoiceUpdate,
    InvoiceWrite,
    ReasonOnly,
    VersionOnly,
)
from app.schemas.query import PageNumber, SearchText
from app.services import audit, credit_notes, invoices

router = APIRouter(prefix="/companies/{company_id}", tags=["invoices"])


class PDFResponse(Response):
    media_type = "application/pdf"


def _pdf(content: bytes, name: str) -> PDFResponse:
    safe = "".join(char if char.isalnum() or char in "-_" else "-" for char in name)
    return PDFResponse(content, headers={"Content-Disposition": f'inline; filename="{safe}.pdf"'})


@router.get("/invoices")
def list_invoices(
    session: SessionDep,
    allowed: CanViewInvoices,
    search: SearchText = "",
    status: InvoiceStatus | None = None,
    kind: InvoiceKind | None = None,
    customer_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: PageNumber = 1,
) -> Page[InvoiceSummary]:
    rows, total = invoices.search(
        session,
        allowed.company,
        text=search,
        status=status,
        kind=kind,
        customer_id=customer_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
    )
    return Page(items=[invoices.summarise(row) for row in rows], total=total)


@router.post("/invoices/calculate")
def calculate_invoice(
    data: InvoiceAmounts, session: SessionDep, allowed: CanCreateInvoices
) -> CalculationRead:
    """Work out totals without saving, so clients never do the arithmetic themselves."""
    return invoices.calculate(session, allowed.company, data)


@router.post("/invoices", status_code=201)
def create_invoice(
    data: InvoiceWrite, session: SessionDep, allowed: CanCreateInvoices
) -> InvoiceRead:
    caller = allowed.caller
    invoice = invoices.create(session, allowed.company, data, caller.user, caller.ip)
    return invoices.read(session, allowed.company, invoice)


@router.get("/invoices/{invoice_id}")
def read_invoice(
    invoice_id: uuid.UUID, session: SessionDep, allowed: CanViewInvoices
) -> InvoiceRead:
    invoice = invoices.get(session, allowed.company, invoice_id)
    return invoices.read(session, allowed.company, invoice)


@router.put("/invoices/{invoice_id}")
def update_invoice(
    invoice_id: uuid.UUID, data: InvoiceUpdate, session: SessionDep, allowed: CanCreateInvoices
) -> InvoiceRead:
    """Replace the content of a draft."""
    caller = allowed.caller
    invoice = invoices.update(session, allowed.company, invoice_id, data, caller.user, caller.ip)
    return invoices.read(session, allowed.company, invoice)


@router.delete("/invoices/{invoice_id}", status_code=204)
def delete_draft(invoice_id: uuid.UUID, session: SessionDep, allowed: CanCreateInvoices) -> None:
    caller = allowed.caller
    invoices.delete_draft(session, allowed.company, invoice_id, caller.user, caller.ip)


@router.post("/invoices/{invoice_id}/submit")
def submit_invoice(
    invoice_id: uuid.UUID, data: VersionOnly, session: SessionDep, allowed: CanCreateInvoices
) -> InvoiceRead:
    caller = allowed.caller
    invoice = invoices.submit(
        session, allowed.company, invoice_id, data.version, caller.user, caller.ip
    )
    return invoices.read(session, allowed.company, invoice)


@router.post("/invoices/{invoice_id}/send-back")
def send_invoice_back(
    invoice_id: uuid.UUID, data: ReasonOnly, session: SessionDep, allowed: CanApproveInvoices
) -> InvoiceRead:
    """Return a submitted invoice to draft, so that it can be changed."""
    caller = allowed.caller
    invoice = invoices.send_back(
        session, allowed.company, invoice_id, data.version, data.reason, caller.user, caller.ip
    )
    return invoices.read(session, allowed.company, invoice)


@router.post("/invoices/{invoice_id}/approve")
def approve_invoice(
    invoice_id: uuid.UUID, data: VersionOnly, session: SessionDep, allowed: CanApproveInvoices
) -> InvoiceRead:
    """Give the invoice its number. Its content can never change after this."""
    caller = allowed.caller
    invoice = invoices.approve(
        session, allowed.company, invoice_id, data.version, caller.user, caller.ip
    )
    return invoices.read(session, allowed.company, invoice)


@router.post("/invoices/{invoice_id}/mark-sent")
def mark_invoice_sent(
    invoice_id: uuid.UUID, data: VersionOnly, session: SessionDep, allowed: CanCreateInvoices
) -> InvoiceRead:
    caller = allowed.caller
    invoice = invoices.mark_sent(
        session, allowed.company, invoice_id, data.version, caller.user, caller.ip
    )
    return invoices.read(session, allowed.company, invoice)


@router.post("/invoices/{invoice_id}/cancel")
def cancel_invoice(
    invoice_id: uuid.UUID, data: ReasonOnly, session: SessionDep, allowed: CanApproveInvoices
) -> InvoiceRead:
    caller = allowed.caller
    invoice = invoices.cancel(
        session, allowed.company, invoice_id, data.version, data.reason, caller.user, caller.ip
    )
    return invoices.read(session, allowed.company, invoice)


@router.post("/invoices/{invoice_id}/duplicate", status_code=201)
def duplicate_invoice(
    invoice_id: uuid.UUID, session: SessionDep, allowed: CanCreateInvoices
) -> InvoiceRead:
    """Copy an invoice into a new draft dated today."""
    caller = allowed.caller
    invoice = invoices.duplicate(session, allowed.company, invoice_id, caller.user, caller.ip)
    return invoices.read(session, allowed.company, invoice)


@router.post("/invoices/{invoice_id}/correct", status_code=201)
def correct_invoice(
    invoice_id: uuid.UUID, data: ReasonOnly, session: SessionDep, allowed: CanApproveInvoices
) -> InvoiceRead:
    """Credit the whole invoice and return a new draft to correct and approve."""
    caller = allowed.caller
    draft = credit_notes.correct(
        session, allowed.company, invoice_id, data.version, data.reason, caller.user, caller.ip
    )
    return invoices.read(session, allowed.company, draft)


@router.post("/invoices/{invoice_id}/credit-notes", status_code=201)
def create_credit_note(
    invoice_id: uuid.UUID, data: CreditNoteCreate, session: SessionDep, allowed: CanApproveInvoices
) -> InvoiceRead:
    """Credit some quantities of an approved invoice. Returns the updated invoice."""
    caller = allowed.caller
    invoice = credit_notes.create(
        session,
        allowed.company,
        invoice_id,
        data.version,
        data.reason,
        data.items,
        caller.user,
        caller.ip,
    )
    return invoices.read(session, allowed.company, invoice)


@router.get("/invoices/{invoice_id}/history")
def read_invoice_history(
    invoice_id: uuid.UUID, session: SessionDep, allowed: CanViewInvoices
) -> InvoiceHistory:
    invoice = invoices.get(session, allowed.company, invoice_id)
    page = audit.list_entries(session, company_id=allowed.company.id, record_id=invoice.id)
    return InvoiceHistory(entries=page.entries)


@router.get("/invoices/{invoice_id}/pdf", response_class=PDFResponse)
def read_invoice_pdf(
    invoice_id: uuid.UUID, session: SessionDep, allowed: CanViewInvoices
) -> PDFResponse:
    invoice = invoices.get(session, allowed.company, invoice_id)
    content = build.invoice_pdf(session, allowed.company, invoice)
    return _pdf(content, invoice.number or "draft-invoice")


@router.get("/credit-notes/{credit_note_id}/pdf", response_class=PDFResponse)
def read_credit_note_pdf(
    credit_note_id: uuid.UUID, session: SessionDep, allowed: CanViewInvoices
) -> PDFResponse:
    note = credit_notes.get(session, allowed.company, credit_note_id)
    return _pdf(build.credit_note_pdf(session, allowed.company, note), note.number)
