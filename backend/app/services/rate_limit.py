from datetime import UTC, datetime, timedelta

from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_token
from app.models import RateLimit


def check(session: Session, name: str, limit: int, minutes: int) -> None:
    """Count one attempt and raise 429 above the limit.

    Commits at once, so a failure later in the request still counts.
    """
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=minutes)
    session.execute(delete(RateLimit).where(RateLimit.expires_at < now - timedelta(days=1)))
    expired = RateLimit.expires_at <= now
    count = session.scalar(
        insert(RateLimit)
        .values(key=hash_token(name), count=1, expires_at=expires_at)
        .on_conflict_do_update(
            index_elements=[RateLimit.key],
            set_={
                "count": case((expired, 1), else_=RateLimit.count + 1),
                "expires_at": case((expired, expires_at), else_=RateLimit.expires_at),
            },
        )
        .returning(RateLimit.count)
    )
    session.commit()
    if count > limit:
        raise AppError(429, "too_many_attempts", "Too many attempts. Try again in a while.")


def clear(session: Session, name: str) -> None:
    session.execute(delete(RateLimit).where(RateLimit.key == hash_token(name)))
