import uuid

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import CallerDep, CanManageEmployees, CanViewEmployees, SuperAdminDep
from app.core.config import get_settings
from app.db.session import SessionDep
from app.models import Role
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeCreated,
    EmployeeRead,
    EmployeeUpdate,
    PasswordLinkRead,
    RoleRead,
    UserRead,
    UserUpdate,
)
from app.services import employees

router = APIRouter(tags=["employees"])


@router.get("/roles")
def list_roles(session: SessionDep, _: CallerDep) -> list[RoleRead]:
    roles = session.scalars(select(Role).order_by(Role.position))
    return [RoleRead.model_validate(role, from_attributes=True) for role in roles]


@router.get("/companies/{company_id}/employees")
def list_employees(session: SessionDep, allowed: CanViewEmployees) -> list[EmployeeRead]:
    return employees.list_members(session, allowed.company)


@router.post("/companies/{company_id}/employees", status_code=201)
def add_employee(
    data: EmployeeCreate, session: SessionDep, allowed: CanManageEmployees
) -> EmployeeCreated:
    member, link = employees.add_member(
        session, get_settings(), allowed.company, data, allowed.caller.user, allowed.caller.ip
    )
    return EmployeeCreated(employee=employees.read(member), password_link=link)


@router.patch("/companies/{company_id}/employees/{employee_id}")
def update_employee(
    employee_id: uuid.UUID, data: EmployeeUpdate, session: SessionDep, allowed: CanManageEmployees
) -> EmployeeRead:
    member = employees.update_member(
        session, allowed.company, employee_id, data, allowed.caller.user, allowed.caller.ip
    )
    return employees.read(member)


@router.post("/companies/{company_id}/employees/{employee_id}/password-link")
def create_password_link(
    employee_id: uuid.UUID, session: SessionDep, allowed: CanManageEmployees
) -> PasswordLinkRead:
    return employees.create_password_link(
        session,
        get_settings(),
        allowed.company,
        employee_id,
        allowed.caller.user,
        allowed.caller.ip,
    )


@router.get("/users")
def list_users(session: SessionDep, _: SuperAdminDep) -> list[UserRead]:
    """List every account in the system."""
    return employees.list_users(session)


@router.patch("/users/{user_id}")
def update_user(
    user_id: uuid.UUID, data: UserUpdate, session: SessionDep, caller: SuperAdminDep
) -> UserRead:
    """Activate or deactivate an account in every company at once."""
    user = employees.set_user_active(session, user_id, data.is_active, caller.user, caller.ip)
    return employees.read_user(session, user)
