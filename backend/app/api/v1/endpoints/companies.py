from fastapi import APIRouter, UploadFile
from fastapi.responses import FileResponse

from app.api.deps import CallerDep, CanEditCompany, CanViewCompany, SuperAdminDep
from app.core.errors import AppError
from app.db.session import SessionDep
from app.schemas.company import (
    CompanyCreate,
    CompanyRead,
    CompanyStatusUpdate,
    CompanySummary,
    CompanyUpdate,
)
from app.services import access, companies, logos

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("")
def list_companies(session: SessionDep, caller: CallerDep) -> list[CompanySummary]:
    """List only the companies the caller can open."""
    return companies.list_for_user(session, caller.user)


@router.post("", status_code=201)
def create_company(data: CompanyCreate, session: SessionDep, caller: SuperAdminDep) -> CompanyRead:
    company = companies.create(session, data.name, caller.user, caller.ip)
    return companies.read(company, access.ALL_PERMISSIONS)


@router.get("/{company_id}")
def read_company(allowed: CanViewCompany) -> CompanyRead:
    return companies.read(allowed.company, allowed.permissions)


@router.patch("/{company_id}")
def update_company(
    data: CompanyUpdate, session: SessionDep, allowed: CanEditCompany
) -> CompanyRead:
    companies.update(session, allowed.company, data, allowed.caller.user, allowed.caller.ip)
    return companies.read(allowed.company, allowed.permissions)


@router.put("/{company_id}/status")
def set_company_status(
    data: CompanyStatusUpdate, session: SessionDep, caller: SuperAdminDep, allowed: CanEditCompany
) -> CompanyRead:
    companies.set_active(session, allowed.company, data.is_active, caller.user, caller.ip)
    return companies.read(allowed.company, allowed.permissions)


@router.get("/{company_id}/logo", response_class=FileResponse)
def read_logo(allowed: CanViewCompany) -> FileResponse:
    path = logos.find(allowed.company.logo_path)
    if path is None:
        raise AppError(404, "not_found", "This company has no logo.")
    return FileResponse(path, media_type="image/png")


@router.put("/{company_id}/logo")
def upload_logo(file: UploadFile, session: SessionDep, allowed: CanEditCompany) -> CompanyRead:
    content = file.file.read(logos.MAX_BYTES + 1)
    companies.set_logo(session, allowed.company, content, allowed.caller.user, allowed.caller.ip)
    return companies.read(allowed.company, allowed.permissions)


@router.delete("/{company_id}/logo")
def delete_logo(session: SessionDep, allowed: CanEditCompany) -> CompanyRead:
    companies.remove_logo(session, allowed.company, allowed.caller.user, allowed.caller.ip)
    return companies.read(allowed.company, allowed.permissions)
