from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Response
from sqlalchemy.orm import Session

from app.api.deps import CallerDep, ClientIP
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import create_access_token
from app.db.session import SessionDep, get_engine
from app.models import User
from app.schemas.auth import (
    ChangePasswordRequest,
    CurrentUser,
    ForgotPasswordRequest,
    LoginRequest,
    RecoveryCodeRead,
    RecoveryCodeRequest,
    RegisteredRead,
    RegisterRequest,
    ResetWithCodeRequest,
    SetPasswordRequest,
    SignInOptions,
    SignInRead,
)
from app.services import auth, email, passwords, rate_limit

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE = "bizledger_refresh"
COOKIE_PATH = "/api/v1/auth"
RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE, max_length=200)]


def _current_user(user: User) -> CurrentUser:
    return CurrentUser.model_validate(user, from_attributes=True)


def _respond(response: Response, result: auth.SignIn) -> SignInRead:
    settings = get_settings()
    if result.refresh_token:
        response.set_cookie(
            COOKIE,
            result.refresh_token,
            max_age=int((result.expires_at - datetime.now(UTC)).total_seconds()),
            path=COOKIE_PATH,
            httponly=True,
            samesite="strict",
            secure=settings.is_production,
        )
    return SignInRead(
        access_token=create_access_token(settings, result.user.id, result.session_id),
        expires_in=settings.access_token_minutes * 60,
        user=_current_user(result.user),
    )


@router.post("/login")
def login(data: LoginRequest, response: Response, session: SessionDep, ip: ClientIP) -> SignInRead:
    """Sign in. The refresh token is set as an HttpOnly cookie."""
    return _respond(response, auth.sign_in(session, get_settings(), data.email, data.password, ip))


@router.get("/options")
def read_options(session: SessionDep) -> SignInOptions:
    settings = get_settings()
    return SignInOptions(
        registration_open=auth.registration_open(session, settings),
        first_account=auth.is_first_account(session),
        email_reset=email.is_configured(settings),
    )


@router.post("/register", status_code=201)
def register(
    data: RegisterRequest, response: Response, session: SessionDep, ip: ClientIP
) -> RegisteredRead:
    """Create an account and sign in. Only the very first one has access to any company."""
    result, code = auth.register(
        session, get_settings(), data.email, data.full_name, data.password, ip
    )
    return RegisteredRead(**_respond(response, result).model_dump(), recovery_code=code)


@router.post("/recovery-code", status_code=201)
def create_recovery_code(
    data: RecoveryCodeRequest, caller: CallerDep, session: SessionDep
) -> RecoveryCodeRead:
    """Replace your own recovery code."""
    code = auth.create_recovery_code(session, caller.user, data.current_password, caller.ip)
    return RecoveryCodeRead(recovery_code=code)


@router.post("/reset-with-code")
def reset_with_code(
    data: ResetWithCodeRequest, session: SessionDep, ip: ClientIP
) -> RecoveryCodeRead:
    """Set a forgotten password. The code works once, and the answer holds the next one."""
    rate_limit.check(session, f"reset-code-ip:{ip}", limit=20, minutes=15)
    code = passwords.reset_with_code(session, data.email, data.recovery_code, data.password, ip)
    return RecoveryCodeRead(recovery_code=code)


@router.post("/refresh")
def refresh(
    response: Response, session: SessionDep, ip: ClientIP, token: RefreshCookie = None
) -> SignInRead:
    return _respond(response, auth.refresh(session, token, ip))


@router.post("/logout", status_code=204)
def logout(
    response: Response, session: SessionDep, ip: ClientIP, token: RefreshCookie = None
) -> None:
    auth.sign_out(session, token, ip)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.get("/me")
def read_me(caller: CallerDep) -> CurrentUser:
    return _current_user(caller.user)


@router.post("/forgot-password", status_code=202)
def forgot_password(
    data: ForgotPasswordRequest, tasks: BackgroundTasks, session: SessionDep, ip: ClientIP
) -> dict[str, str]:
    settings = get_settings()
    if not email.is_configured(settings):
        raise AppError(
            503,
            "email_not_configured",
            "Email is not set up. Ask your administrator for a password link.",
        )
    rate_limit.check(session, f"forgot-ip:{ip}", limit=20, minutes=60)
    rate_limit.check(session, f"forgot:{auth.normalise_email(data.email)}", limit=5, minutes=60)

    def send() -> None:
        with Session(get_engine()) as own_session:
            auth.request_reset(own_session, settings, data.email, ip)

    # In the background, so the answer takes equally long whether or not the account exists.
    tasks.add_task(send)
    return {"message": "If that account exists, a link is on its way."}


@router.post("/set-password", status_code=204)
def set_password(data: SetPasswordRequest, session: SessionDep, ip: ClientIP) -> None:
    """Set a password with a one-time link, for a new account or a reset."""
    rate_limit.check(session, f"set-password-ip:{ip}", limit=30, minutes=15)
    passwords.set_with_token(session, data.token, data.password, ip)


@router.post("/change-password", status_code=204)
def change_password(data: ChangePasswordRequest, caller: CallerDep, session: SessionDep) -> None:
    auth.change_password(
        session,
        caller.user,
        caller.session_id,
        data.current_password,
        data.new_password,
        caller.ip,
    )
