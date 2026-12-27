import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, SecretStr

from app.schemas.common import FormModel, InputModel, text

Security = Literal["starttls", "ssl", "none"]
DocumentType = Literal["invoice", "quotation", "receipt"]
EmailStatus = Literal["queued", "sending", "sent", "failed"]


def _one_line(value: str) -> str:
    if len(value.splitlines()) > 1:
        raise ValueError("Use one line.")
    return value


def _host_name(value: str) -> str:
    if any(char.isspace() or char in "/:@" for char in value):
        raise ValueError("Enter only the server's name, such as smtp.example.com.")
    return value


class EmailSettingsWrite(FormModel):
    host: Annotated[text(255, min_length=1), AfterValidator(_host_name)]
    port: Annotated[int, Field(ge=1, le=65535)]
    security: Security
    username: Annotated[text(320), AfterValidator(_one_line)] | None = None
    # Blank keeps the saved one. It is never sent back to anyone.
    password: Annotated[SecretStr, Field(max_length=500)] | None = None
    from_name: Annotated[text(200, min_length=1), AfterValidator(_one_line)]
    from_address: EmailStr


class EmailSettingsRead(BaseModel):
    host: str
    port: int
    security: Security
    username: str | None
    has_password: bool
    from_name: str
    from_address: str


class EmailSetup(BaseModel):
    # False when the server has no ENCRYPTION_KEY.
    can_save_password: bool
    # None until the company's mailbox is set up.
    settings: EmailSettingsRead | None


class TestResult(BaseModel):
    ok: bool
    sent_to: str
    error: str | None = None


class EmailDraft(BaseModel):
    """What the send form starts with."""

    is_set_up: bool
    to: str
    subject: str
    message: str


class EmailWrite(InputModel):
    # Made by the client once for each email, so a repeated request sends one.
    request_id: uuid.UUID
    document_type: DocumentType
    document_id: uuid.UUID
    to: Annotated[list[EmailStr], Field(min_length=1, max_length=5)]
    subject: Annotated[text(200, min_length=1), AfterValidator(_one_line)]
    message: text(5000, min_length=1)


class EmailRead(BaseModel):
    id: uuid.UUID
    document_type: DocumentType
    document_id: uuid.UUID
    document_number: str
    to: list[str]
    subject: str
    message: str
    status: EmailStatus
    attempts: int
    last_error: str | None
    sender_name: str
    created_at: datetime
    # While queued after a failed attempt: when it is tried again.
    next_attempt_at: datetime | None
    sent_at: datetime | None
