import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, StringConstraints

from app.schemas.common import InputModel, Name

NewPassword = Annotated[str, StringConstraints(min_length=10, max_length=128)]
# Checked against a hash, so only its size matters here.
AnyPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class LoginRequest(InputModel):
    email: EmailStr
    password: AnyPassword


class RegisterRequest(InputModel):
    email: EmailStr
    full_name: Name
    password: NewPassword


class SignInOptions(BaseModel):
    """What the screens before sign-in can offer."""

    registration_open: bool
    # The next account to register becomes the owner.
    first_account: bool
    email_reset: bool


class RecoveryCodeRequest(InputModel):
    current_password: AnyPassword


class RecoveryCodeRead(BaseModel):
    # Shown once. Only its hash is stored.
    recovery_code: str


class ResetWithCodeRequest(InputModel):
    email: EmailStr
    recovery_code: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    password: NewPassword


class ForgotPasswordRequest(InputModel):
    email: EmailStr


class SetPasswordRequest(InputModel):
    token: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    password: NewPassword


class ChangePasswordRequest(InputModel):
    current_password: AnyPassword
    new_password: NewPassword


class CurrentUser(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    is_super_admin: bool
    has_recovery_code: bool


class SignInRead(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int
    user: CurrentUser


class RegisteredRead(SignInRead):
    recovery_code: str
