"""Signing in and out, and refresh token rotation."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import hash_password, hash_token, new_token, verify_password
from app.models import AuthSession, User
from app.services import audit, passwords, rate_limit

# Two tabs can refresh at the same moment with the same token. For this long the
# replaced token still answers, without being treated as stolen.
ROTATION_GRACE = timedelta(seconds=10)

# Any fixed number, as long as nothing else locks on it.
REGISTRATION_LOCK = 7_201_801


@dataclass(frozen=True)
class SignIn:
    user: User
    session_id: uuid.UUID
    # None when the browser already holds, or is about to receive, a newer one.
    refresh_token: str | None
    expires_at: datetime


def normalise_email(email: str) -> str:
    return email.strip().lower()


def find_user(session: Session, email: str) -> User | None:
    return session.scalar(select(User).where(User.email == normalise_email(email)))


def find_signed_in_user(session: Session, user_id: uuid.UUID, session_id: uuid.UUID) -> User | None:
    return session.scalar(
        select(User)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(
            User.id == user_id,
            User.is_active,
            AuthSession.id == session_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > datetime.now(UTC),
        )
    )


def sign_in(session: Session, settings: Settings, email: str, password: str, ip: str) -> SignIn:
    email = normalise_email(email)
    pair = f"login:{email}:{ip}"
    rate_limit.check(session, f"login-ip:{ip}", limit=50, minutes=15)
    rate_limit.check(session, pair, limit=10, minutes=15)
    # Guesses spread over many addresses.
    rate_limit.check(session, f"login-email:{email}", limit=100, minutes=15)

    user = find_user(session, email)
    password_ok = verify_password(password, user.password_hash if user else None)
    if user is None or not password_ok or not user.is_active:
        if user is not None:
            audit.record(session, "login.failed", subject=user.email, actor=None, ip=ip)
            session.commit()
        # One answer for every cause, so it does not reveal which accounts exist.
        raise AppError(401, "invalid_credentials", "The email or password is not correct.")

    rate_limit.clear(session, pair)
    return _start_session(session, settings, user, ip)


def is_first_account(session: Session) -> bool:
    return session.scalar(select(User.id).limit(1)) is None


def registration_open(session: Session, settings: Settings) -> bool:
    """Anyone may register, except that a public server needs its owner first.

    Otherwise a stranger could become the owner, so there app.cli creates that account.
    """
    return not (settings.is_production and is_first_account(session))


def register(
    session: Session, settings: Settings, email: str, full_name: str, password: str, ip: str
) -> tuple[SignIn, str]:
    """Create an account, sign it in and return its recovery code.

    The first account owns the installation. Every later one belongs to no company,
    so it sees no records until an administrator adds it to one.
    """
    rate_limit.check(session, f"register-ip:{ip}", limit=20, minutes=60)
    # Held until the commit, so two requests cannot both be the first.
    session.execute(select(func.pg_advisory_xact_lock(REGISTRATION_LOCK)))
    if not registration_open(session, settings):
        raise AppError(
            403,
            "registration_closed",
            "The owner's account has to be created on the server before anyone can register.",
        )
    if find_user(session, email):
        raise AppError(
            409,
            "account_exists",
            "An account with this email already exists. Sign in, or reset its password.",
        )
    user = User(
        id=uuid.uuid4(),
        email=normalise_email(email),
        full_name=full_name,
        is_super_admin=is_first_account(session),
    )
    passwords.check_strength(user, password)
    user.password_hash = hash_password(password)
    session.add(user)
    session.flush()
    code = passwords.new_recovery_code(user)
    action = "account.super_admin_registered" if user.is_super_admin else "account.registered"
    audit.record(session, action, subject=user.email, actor=user, ip=ip)
    return _start_session(session, settings, user, ip), code


def create_recovery_code(session: Session, user: User, password: str, ip: str) -> str:
    """Replace the code. Needs the password, so an unattended screen cannot give it away."""
    _check_current_password(session, user, password)
    code = passwords.new_recovery_code(user)
    audit.record(session, "account.recovery_code_created", subject=user.email, actor=user, ip=ip)
    session.commit()
    return code


def _start_session(session: Session, settings: Settings, user: User, ip: str) -> SignIn:
    secret = new_token()
    row = AuthSession(
        id=uuid.uuid4(),
        user_id=user.id,
        token_hash=hash_token(secret),
        expires_at=datetime.now(UTC) + timedelta(days=settings.session_days),
    )
    session.add(row)
    audit.record(session, "login", subject=user.email, actor=user, ip=ip)
    session.commit()
    return SignIn(user, row.id, f"{row.id}.{secret}", row.expires_at)


def refresh(session: Session, token: str | None, ip: str) -> SignIn:
    expired = AppError(401, "session_expired", "Your session has ended. Sign in again.")
    session_id, secret = _split(token)
    if session_id is None:
        raise expired

    now = datetime.now(UTC)
    row = session.scalar(select(AuthSession).where(AuthSession.id == session_id).with_for_update())
    if row is None or row.revoked_at is not None or row.expires_at <= now:
        raise expired
    user = session.get(User, row.user_id)
    if user is None or not user.is_active:
        raise expired

    presented = hash_token(secret)
    if presented == row.token_hash:
        secret = new_token()
        row.previous_token_hash = row.token_hash
        row.token_hash = hash_token(secret)
        row.rotated_at = now
        session.commit()
        return SignIn(user, row.id, f"{row.id}.{secret}", row.expires_at)

    if presented == row.previous_token_hash:
        if row.rotated_at is not None and now - row.rotated_at <= ROTATION_GRACE:
            return SignIn(user, row.id, None, row.expires_at)
        # An old token came back: a copy exists somewhere. End the session for both.
        row.revoked_at = now
        audit.record(session, "session.token_reused", subject=user.email, actor=user, ip=ip)
        session.commit()
    raise expired


def sign_out(session: Session, token: str | None, ip: str) -> None:
    session_id, secret = _split(token)
    row = session.get(AuthSession, session_id) if session_id else None
    if row is None or row.revoked_at is not None:
        return
    if hash_token(secret) not in (row.token_hash, row.previous_token_hash):
        return
    user = session.get(User, row.user_id)
    row.revoked_at = datetime.now(UTC)
    audit.record(session, "logout", subject=user.email, actor=user, ip=ip)
    session.commit()


def change_password(
    session: Session, user: User, session_id: uuid.UUID, current: str, new: str, ip: str
) -> None:
    _check_current_password(session, user, current)
    passwords.change(session, user, new, keep=session.get(AuthSession, session_id), ip=ip)


def _check_current_password(session: Session, user: User, password: str) -> None:
    rate_limit.check(session, f"change-password:{user.id}", limit=10, minutes=15)
    if not verify_password(password, user.password_hash):
        raise AppError(400, "wrong_password", "The current password is not correct.")


def request_reset(session: Session, settings: Settings, email: str, ip: str) -> None:
    """Email a reset link if the account exists. Runs after the response is sent."""
    user = find_user(session, email)
    if user is None or not user.is_active:
        return
    link = passwords.create_link(session, settings, user)
    audit.record(session, "password.reset_requested", subject=user.email, actor=None, ip=ip)
    session.commit()
    passwords.email_link(settings, user, link)


def _split(token: str | None) -> tuple[uuid.UUID | None, str]:
    session_id, _, secret = (token or "").partition(".")
    try:
        return uuid.UUID(session_id), secret
    except ValueError:
        return None, ""
