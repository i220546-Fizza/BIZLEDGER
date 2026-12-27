import uuid

from fastapi import APIRouter, Response

from app.api.deps import CanManageSettings, CanSendEmails, CompanyAccess
from app.core.errors import AppError
from app.core.permissions import Perm
from app.db.session import SessionDep
from app.schemas.common import Page
from app.schemas.email import (
    DocumentType,
    EmailDraft,
    EmailRead,
    EmailSettingsWrite,
    EmailSetup,
    EmailStatus,
    EmailWrite,
    TestResult,
)
from app.schemas.query import PageNumber, SearchText
from app.services import emails, mailboxes

router = APIRouter(prefix="/companies/{company_id}", tags=["emails"])

VIEW_PERMISSIONS = {
    "invoice": Perm.INVOICES_VIEW,
    "quotation": Perm.QUOTATIONS_VIEW,
    "receipt": Perm.PAYMENTS_VIEW,
}


def _check_may_view(allowed: CompanyAccess, document_type: str) -> None:
    if VIEW_PERMISSIONS[document_type] not in allowed.permissions:
        raise AppError(403, "forbidden", "Your role does not allow this.")


@router.get("/settings/email")
def read_email_settings(session: SessionDep, allowed: CanManageSettings) -> EmailSetup:
    return mailboxes.read(session, allowed.company)


@router.put("/settings/email")
def update_email_settings(
    data: EmailSettingsWrite, session: SessionDep, allowed: CanManageSettings
) -> EmailSetup:
    caller = allowed.caller
    return mailboxes.update(session, allowed.company, data, caller.user, caller.ip)


@router.delete("/settings/email", status_code=204, response_class=Response)
def remove_email_settings(session: SessionDep, allowed: CanManageSettings) -> None:
    caller = allowed.caller
    mailboxes.remove(session, allowed.company, caller.user, caller.ip)


@router.post("/settings/email/test")
def send_test_email(session: SessionDep, allowed: CanManageSettings) -> TestResult:
    """Send a test to your own address with the saved settings."""
    return mailboxes.send_test(session, allowed.company, allowed.caller.user)


@router.get("/emails")
def list_emails(
    session: SessionDep,
    allowed: CanSendEmails,
    search: SearchText = "",
    status: EmailStatus | None = None,
    document_id: uuid.UUID | None = None,
    page: PageNumber = 1,
) -> Page[EmailRead]:
    rows, total = emails.search(
        session,
        allowed.company,
        text=search,
        status=status,
        document_id=document_id,
        page=page,
    )
    return Page(items=[emails.read(session, row) for row in rows], total=total)


@router.get("/emails/draft")
def draft_email(
    document_type: DocumentType,
    document_id: uuid.UUID,
    session: SessionDep,
    allowed: CanSendEmails,
) -> EmailDraft:
    _check_may_view(allowed, document_type)
    return emails.draft(session, allowed.company, document_type, document_id)


@router.post("/emails", status_code=202)
def send_email(data: EmailWrite, session: SessionDep, allowed: CanSendEmails) -> EmailRead:
    """Queue an email with the document's PDF attached. It is sent within seconds."""
    _check_may_view(allowed, data.document_type)
    caller = allowed.caller
    row = emails.queue(session, allowed.company, data, caller.user, caller.ip)
    return emails.read(session, row)


@router.post("/emails/{email_id}/retry", status_code=202)
def retry_email(email_id: uuid.UUID, session: SessionDep, allowed: CanSendEmails) -> EmailRead:
    caller = allowed.caller
    row = emails.retry(session, allowed.company, email_id, caller.user, caller.ip)
    return emails.read(session, row)
