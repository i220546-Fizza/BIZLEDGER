import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr

from app.schemas.common import FormModel, Name, text


class CustomerCreate(FormModel):
    name: Name
    business_name: text(200) | None = None
    contact_person: text(200) | None = None
    email: EmailStr | None = None
    phone: text(50) | None = None
    billing_address: text(1000) | None = None
    shipping_address: text(1000) | None = None
    ntn: text(50) | None = None
    strn: text(50) | None = None
    notes: text(2000) | None = None


class CustomerUpdate(CustomerCreate):
    """Only the fields that are sent change."""

    name: Name = ""
    is_active: bool = True


class CustomerRead(BaseModel):
    id: uuid.UUID
    name: str
    business_name: str | None
    contact_person: str | None
    email: str | None
    phone: str | None
    billing_address: str | None
    shipping_address: str | None
    ntn: str | None
    strn: str | None
    notes: str | None
    is_active: bool
    created_at: datetime
