"""Who is calling, and what they may do in the company named in the URL."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.permissions import Perm
from app.core.security import read_access_token
from app.db.session import SessionDep
from app.models import Company, User
from app.services import access, auth

_bearer = HTTPBearer(auto_error=False)


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


ClientIP = Annotated[str, Depends(client_ip)]


@dataclass(frozen=True)
class Caller:
    user: User
    session_id: uuid.UUID
    ip: str


def get_caller(
    session: SessionDep,
    ip: ClientIP,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Caller:
    ids = read_access_token(get_settings(), credentials.credentials) if credentials else None
    # Checked against the database each time, so signing out or deactivating
    # an account takes effect at once instead of when the token expires.
    user = auth.find_signed_in_user(session, *ids) if ids else None
    if ids is None or user is None:
        raise AppError(401, "not_authenticated", "Sign in to continue.")
    return Caller(user=user, session_id=ids[1], ip=ip)


CallerDep = Annotated[Caller, Depends(get_caller)]


def get_super_admin(caller: CallerDep) -> Caller:
    if not caller.user.is_super_admin:
        raise AppError(403, "forbidden", "Only a super admin can do this.")
    return caller


SuperAdminDep = Annotated[Caller, Depends(get_super_admin)]


@dataclass(frozen=True)
class CompanyAccess:
    company: Company
    caller: Caller
    permissions: frozenset[Perm]


def requires(permission: Perm) -> Callable[..., CompanyAccess]:
    """Guard a route under /companies/{company_id}.

    Someone outside the company gets the same 404 as for a company that does not
    exist. A member without the permission gets 403.
    """

    def check(company_id: uuid.UUID, caller: CallerDep, session: SessionDep) -> CompanyAccess:
        found = access.find_company_access(session, caller.user, company_id)
        if found is None:
            raise AppError(404, "not_found", "Company not found.")
        company, permissions = found
        if permission not in permissions:
            raise AppError(403, "forbidden", "Your role does not allow this.")
        return CompanyAccess(company=company, caller=caller, permissions=permissions)

    return check


CanViewCompany = Annotated[CompanyAccess, Depends(requires(Perm.COMPANY_VIEW))]
CanEditCompany = Annotated[CompanyAccess, Depends(requires(Perm.COMPANY_EDIT))]
CanViewEmployees = Annotated[CompanyAccess, Depends(requires(Perm.EMPLOYEES_VIEW))]
CanManageEmployees = Annotated[CompanyAccess, Depends(requires(Perm.EMPLOYEES_MANAGE))]
CanViewAudit = Annotated[CompanyAccess, Depends(requires(Perm.AUDIT_VIEW))]
CanViewCustomers = Annotated[CompanyAccess, Depends(requires(Perm.CUSTOMERS_VIEW))]
CanManageCustomers = Annotated[CompanyAccess, Depends(requires(Perm.CUSTOMERS_MANAGE))]
CanViewProducts = Annotated[CompanyAccess, Depends(requires(Perm.PRODUCTS_VIEW))]
CanManageProducts = Annotated[CompanyAccess, Depends(requires(Perm.PRODUCTS_MANAGE))]
CanViewInvoices = Annotated[CompanyAccess, Depends(requires(Perm.INVOICES_VIEW))]
CanCreateInvoices = Annotated[CompanyAccess, Depends(requires(Perm.INVOICES_CREATE))]
CanApproveInvoices = Annotated[CompanyAccess, Depends(requires(Perm.INVOICES_APPROVE))]
CanManageSettings = Annotated[CompanyAccess, Depends(requires(Perm.SETTINGS_MANAGE))]
CanViewQuotations = Annotated[CompanyAccess, Depends(requires(Perm.QUOTATIONS_VIEW))]
CanManageQuotations = Annotated[CompanyAccess, Depends(requires(Perm.QUOTATIONS_MANAGE))]
CanViewPayments = Annotated[CompanyAccess, Depends(requires(Perm.PAYMENTS_VIEW))]
CanManagePayments = Annotated[CompanyAccess, Depends(requires(Perm.PAYMENTS_MANAGE))]
CanSendEmails = Annotated[CompanyAccess, Depends(requires(Perm.EMAILS_SEND))]
CanViewReports = Annotated[CompanyAccess, Depends(requires(Perm.REPORTS_VIEW))]
