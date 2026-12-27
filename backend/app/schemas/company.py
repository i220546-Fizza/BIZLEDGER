import uuid

from pydantic import BaseModel, EmailStr, field_validator

from app.core.permissions import Perm
from app.schemas.common import InputModel, Name, text


class CompanyCreate(InputModel):
    name: Name


class CompanyStatusUpdate(InputModel):
    is_active: bool


class CompanyUpdate(InputModel):
    """Only the fields that are sent change. An empty value clears a detail."""

    name: Name = ""
    address: text(1000) | None = None
    phone: text(50) | None = None
    email: EmailStr | None = None
    ntn: text(50) | None = None
    strn: text(50) | None = None
    cnic: text(50) | None = None
    bank_details: text(1000) | None = None

    @field_validator("*", mode="before")
    @classmethod
    def _blank_is_none(cls, value, info):
        if info.field_name != "name" and isinstance(value, str) and not value.strip():
            return None
        return value


class CompanySummary(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    is_active: bool
    role: str
    permissions: list[Perm]
    missing_details: list[str]


class CompanyRead(BaseModel):
    id: uuid.UUID
    slug: str
    is_active: bool
    name: str
    address: str | None
    phone: str | None
    email: str | None
    ntn: str | None
    strn: str | None
    cnic: str | None
    bank_details: str | None
    logo_version: str | None
    permissions: list[Perm]
