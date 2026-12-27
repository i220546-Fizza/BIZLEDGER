import uuid

from fastapi import APIRouter

from app.api.deps import CanViewAudit, SuperAdminDep
from app.db.session import SessionDep
from app.schemas.audit import AuditLogPage
from app.services import audit

router = APIRouter(tags=["activity"])


@router.get("/companies/{company_id}/audit-logs")
def list_company_activity(
    session: SessionDep, allowed: CanViewAudit, before: uuid.UUID | None = None
) -> AuditLogPage:
    return audit.list_entries(session, company_id=allowed.company.id, before=before)


@router.get("/audit-logs")
def list_all_activity(
    session: SessionDep, _: SuperAdminDep, before: uuid.UUID | None = None
) -> AuditLogPage:
    """Every company, plus account events such as sign-in."""
    return audit.list_entries(session, company_id=None, before=before)
