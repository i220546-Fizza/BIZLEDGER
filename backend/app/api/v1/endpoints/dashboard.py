import uuid

from fastapi import APIRouter

from app.api.deps import CallerDep
from app.core.errors import AppError
from app.core.permissions import Perm
from app.db.session import SessionDep
from app.models import Company
from app.schemas.dashboard import DashboardRead
from app.services import access, dashboard

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
def read_dashboard(
    session: SessionDep, caller: CallerDep, company_id: uuid.UUID | None = None
) -> DashboardRead:
    """Figures for one company, or for every company whose invoices the caller may see."""
    allowed = [
        (company, permissions)
        for company, _, permissions in access.list_company_access(session, caller.user)
        if company_id in (None, company.id)
    ]

    def companies_with(permission: Perm) -> list[Company]:
        return [company for company, permissions in allowed if permission in permissions]

    companies = companies_with(Perm.INVOICES_VIEW)
    if company_id is not None and not companies:
        raise AppError(404, "not_found", "Company not found.")
    return dashboard.read(
        session,
        companies,
        companies_with(Perm.QUOTATIONS_VIEW),
        companies_with(Perm.PAYMENTS_VIEW),
    )
