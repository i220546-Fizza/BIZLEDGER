"""One-time links for setting a password."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import hash_password, hash_recovery_code, hash_token, new_token
from app.core.security import new_recovery_code as random_recovery_code
from app.models import AuthSession, PasswordToken, User
from app.services import audit, email

INVITE_LIFETIME = timedelta(hours=72)
RESET_LIFETIME = timedelta(hours=1)


def create_link(session: Session, settings: Settings, user: User) -> str:
    """Create a link and cancel the user's earlier ones. The caller commits."""
    now = datetime.now(UTC)
    session.execute(
        update(PasswordToken)
        .where(PasswordToken.user_id == user.id, PasswordToken.used_at.is_(None))
        .values(used_at=now)
    )
    token = new_token()
    lifetime = RESET_LIFETIME if user.password_hash else INVITE_LIFETIME
    session.add(
        PasswordToken(user_id=user.id, token_hash=hash_token(token), expires_at=now + lifetime)
    )
    # After '#', a browser never sends it to a server, so it stays out of logs.
    return f"{settings.public_url}/set-password#token={token}"


def email_link(settings: Settings, user: User, link: str) -> bool:
    if user.password_hash:
        subject = "Reset your BizLedger password"
        intro = "Use this link within 1 hour to choose a new password:"
        ending = "If you did not ask for this, you can ignore this email."
    else:
        subject = "Set up your BizLedger account"
        intro = "An account was created for you. Use this link within 72 hours to set a password:"
        ending = "If you did not expect this, you can ignore this email."
    body = f"Hello {user.full_name},\n\n{intro}\n\n{link}\n\n{ending}\n"
    return email.send(settings, user.email, subject, body)


def set_with_token(session: Session, token: str, password: str, ip: str) -> None:
    now = datetime.now(UTC)
    # A single UPDATE, so two requests with the same link cannot both succeed.
    user_id = session.scalar(
        update(PasswordToken)
        .where(
            PasswordToken.token_hash == hash_token(token),
            PasswordToken.used_at.is_(None),
            PasswordToken.expires_at > now,
        )
        .values(used_at=now)
        .returning(PasswordToken.user_id)
    )
    user = session.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise AppError(
            400, "invalid_link", "This link has expired or was already used. Ask for a new one."
        )
    _store(session, user, password)
    audit.record(session, "password.set", subject=user.email, actor=user, ip=ip)
    session.commit()


def new_recovery_code(user: User) -> str:
    """Give the account a new code, which replaces its last one. The caller commits."""
    code = random_recovery_code()
    user.recovery_code_hash = hash_recovery_code(code)
    return code


def reset_with_code(session: Session, email: str, code: str, password: str, ip: str) -> str:
    """Set a password with the recovery code, and return the next code."""
    # Locked, so that two requests cannot both use the same code.
    user = session.scalar(select(User).where(User.email == email.strip().lower()).with_for_update())
    if (
        user is None
        or not user.is_active
        or user.recovery_code_hash is None
        or user.recovery_code_hash != hash_recovery_code(code)
    ):
        if user is not None:
            audit.record(session, "password.reset_failed", subject=user.email, actor=None, ip=ip)
            session.commit()
        # One answer for every cause, so it does not reveal which accounts exist.
        raise AppError(400, "invalid_recovery_code", "The email or recovery code is not correct.")
    _store(session, user, password)
    next_code = new_recovery_code(user)
    audit.record(session, "password.reset_with_code", subject=user.email, actor=user, ip=ip)
    session.commit()
    return next_code


def change(session: Session, user: User, password: str, keep: AuthSession, ip: str) -> None:
    _store(session, user, password, keep=keep)
    audit.record(session, "password.changed", subject=user.email, actor=user, ip=ip)
    session.commit()


def check_strength(user: User, password: str) -> None:
    """The rule that needs the account. Length is checked in schemas.auth."""
    if password.strip().lower() == user.email:
        raise AppError(400, "weak_password", "The password must differ from the email address.")


def _store(session: Session, user: User, password: str, keep: AuthSession | None = None) -> None:
    """Save the password and sign the user out everywhere, except in `keep`."""
    check_strength(user, password)
    user.password_hash = hash_password(password)
    query = update(AuthSession).where(
        AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None)
    )
    if keep is not None:
        query = query.where(AuthSession.id != keep.id)
    session.execute(query.values(revoked_at=datetime.now(UTC)))
