import uuid
from datetime import date

from fastapi import APIRouter

from app.api.deps import CanManageQuotations, CanViewQuotations
from app.api.pdf import Paper, PDFResponse, pdf_response
from app.core.errors import AppError
from app.core.permissions import Perm
from app.db.session import SessionDep
from app.documents import build
from app.schemas.common import Page
from app.schemas.document import (
    CalculationRead,
    DocumentAmounts,
    DocumentHistory,
    ReasonOnly,
    VersionOnly,
)
from app.schemas.invoice import InvoiceRead
from app.schemas.query import PageNumber, SearchText
from app.schemas.quotation import (
    QuotationAccept,
    QuotationRead,
    QuotationStatus,
    QuotationSummary,
    QuotationUpdate,
    QuotationWrite,
)
from app.services import audit, documents, invoices, quotations

router = APIRouter(prefix="/companies/{company_id}/quotations", tags=["quotations"])


@router.get("")
def list_quotations(
    session: SessionDep,
    allowed: CanViewQuotations,
    search: SearchText = "",
    status: QuotationStatus | None = None,
    customer_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: PageNumber = 1,
) -> Page[QuotationSummary]:
    rows, total = quotations.search(
        session,
        allowed.company,
        text=search,
        status=status,
        customer_id=customer_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
    )
    return Page(items=[quotations.summarise(row) for row in rows], total=total)


@router.post("/calculate")
def calculate_quotation(
    data: DocumentAmounts, session: SessionDep, allowed: CanManageQuotations
) -> CalculationRead:
    """Work out totals without saving, so clients never do the arithmetic themselves."""
    return documents.calculate(session, allowed.company, data)


@router.post("", status_code=201)
def create_quotation(
    data: QuotationWrite, session: SessionDep, allowed: CanManageQuotations
) -> QuotationRead:
    caller = allowed.caller
    quotation = quotations.create(session, allowed.company, data, caller.user, caller.ip)
    return quotations.read(session, allowed.company, quotation)


@router.get("/{quotation_id}")
def read_quotation(
    quotation_id: uuid.UUID, session: SessionDep, allowed: CanViewQuotations
) -> QuotationRead:
    quotation = quotations.get(session, allowed.company, quotation_id)
    return quotations.read(session, allowed.company, quotation)


@router.put("/{quotation_id}")
def update_quotation(
    quotation_id: uuid.UUID,
    data: QuotationUpdate,
    session: SessionDep,
    allowed: CanManageQuotations,
) -> QuotationRead:
    """Replace the content of a draft."""
    caller = allowed.caller
    quotation = quotations.update(
        session, allowed.company, quotation_id, data, caller.user, caller.ip
    )
    return quotations.read(session, allowed.company, quotation)


@router.delete("/{quotation_id}", status_code=204)
def delete_draft(
    quotation_id: uuid.UUID, session: SessionDep, allowed: CanManageQuotations
) -> None:
    caller = allowed.caller
    quotations.delete_draft(session, allowed.company, quotation_id, caller.user, caller.ip)


@router.post("/{quotation_id}/issue")
def issue_quotation(
    quotation_id: uuid.UUID, data: VersionOnly, session: SessionDep, allowed: CanManageQuotations
) -> QuotationRead:
    """Give the quotation its number. Its content can never change after this."""
    caller = allowed.caller
    quotation = quotations.issue(
        session, allowed.company, quotation_id, data.version, caller.user, caller.ip
    )
    return quotations.read(session, allowed.company, quotation)


@router.post("/{quotation_id}/accept")
def accept_quotation(
    quotation_id: uuid.UUID,
    data: QuotationAccept,
    session: SessionDep,
    allowed: CanManageQuotations,
) -> QuotationRead:
    caller = allowed.caller
    quotation = quotations.accept(
        session, allowed.company, quotation_id, data, caller.user, caller.ip
    )
    return quotations.read(session, allowed.company, quotation)


@router.post("/{quotation_id}/reject")
def reject_quotation(
    quotation_id: uuid.UUID, data: ReasonOnly, session: SessionDep, allowed: CanManageQuotations
) -> QuotationRead:
    caller = allowed.caller
    quotation = quotations.reject(
        session, allowed.company, quotation_id, data.version, data.reason, caller.user, caller.ip
    )
    return quotations.read(session, allowed.company, quotation)


@router.post("/{quotation_id}/reopen")
def reopen_quotation(
    quotation_id: uuid.UUID, data: VersionOnly, session: SessionDep, allowed: CanManageQuotations
) -> QuotationRead:
    """Take back an answer that was recorded by mistake."""
    caller = allowed.caller
    quotation = quotations.reopen(
        session, allowed.company, quotation_id, data.version, caller.user, caller.ip
    )
    return quotations.read(session, allowed.company, quotation)


@router.post("/{quotation_id}/duplicate", status_code=201)
def duplicate_quotation(
    quotation_id: uuid.UUID, session: SessionDep, allowed: CanManageQuotations
) -> QuotationRead:
    caller = allowed.caller
    quotation = quotations.duplicate(session, allowed.company, quotation_id, caller.user, caller.ip)
    return quotations.read(session, allowed.company, quotation)


@router.post("/{quotation_id}/convert", status_code=201)
def convert_quotation(
    quotation_id: uuid.UUID, data: VersionOnly, session: SessionDep, allowed: CanManageQuotations
) -> InvoiceRead:
    """Turn an accepted quotation into an invoice draft, once. Returns the invoice."""
    if Perm.INVOICES_CREATE not in allowed.permissions:
        raise AppError(
            403, "forbidden", "Your role does not allow creating invoices and cash memos."
        )
    caller = allowed.caller
    invoice = quotations.convert(
        session, allowed.company, quotation_id, data.version, caller.user, caller.ip
    )
    return invoices.read(session, allowed.company, invoice)


@router.get("/{quotation_id}/history")
def read_quotation_history(
    quotation_id: uuid.UUID, session: SessionDep, allowed: CanViewQuotations
) -> DocumentHistory:
    quotation = quotations.get(session, allowed.company, quotation_id)
    page = audit.list_entries(session, company_id=allowed.company.id, record_id=quotation.id)
    return DocumentHistory(entries=page.entries)


@router.get("/{quotation_id}/pdf", response_class=PDFResponse)
def read_quotation_pdf(
    quotation_id: uuid.UUID, session: SessionDep, allowed: CanViewQuotations, paper: Paper = "A4"
) -> PDFResponse:
    quotation = quotations.get(session, allowed.company, quotation_id)
    content = build.quotation_pdf(session, allowed.company, quotation, paper)
    return pdf_response(content, quotation.number or "draft-quotation")
