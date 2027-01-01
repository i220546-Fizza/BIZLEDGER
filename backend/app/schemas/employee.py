import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, StringConstraints

from app.schemas.common import InputModel, Name

RoleCode = Annotated[str, StringConstraints(max_length=40)]
AccountStatus = Literal["active", "invited", "deactivated"]


class RoleRead(BaseModel):
    code: str
    name: str
    description: str


class EmployeeCreate(InputModel):
    full_name: Name
    email: EmailStr
    role_code: RoleCode
    # Needed when someone registered this email themselves. "keep" says that it was this
    # person. "replace" locks out whoever it was and invites the person afresh.
    registered_account: Literal["keep", "replace"] | None = None


class EmployeeUpdate(InputModel):
    role_code: RoleCode | None = None
    is_active: bool | None = None


class EmployeeRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    email: str
    role_code: str
    role_name: str
    is_active: bool
    account_status: AccountStatus


class PasswordLinkRead(BaseModel):
    emailed: bool
    # Present only when it was not emailed. It is shown once and never stored.
    link: str | None


class EmployeeCreated(BaseModel):
    employee: EmployeeRead
    # None when an existing account was added.
    password_link: PasswordLinkRead | None


class UserRead(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    is_super_admin: bool
    status: AccountStatus
    has_company: bool


class UserUpdate(InputModel):
    is_active: bool
