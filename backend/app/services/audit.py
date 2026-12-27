import uuid
from typing import Any

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import AuditLog, Company, User
from app.schemas.audit import AuditLogPage, AuditLogRead

PAGE_SIZE = 50


def record(
    session: Session,
    action: str,
    *,
    subject: str,
    actor: User | None,
    ip: str | None,
    company_id: uuid.UUID | None = None,
    record_id: uuid.UUID | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Add an entry to the caller's transaction, so both are saved or neither is.

    Never put passwords, tokens or links in details.
    """
    session.add(
        AuditLog(
            action=action,
            subject=subject,
            actor_id=actor.id if actor else None,
            ip_address=ip,
            company_id=company_id,
            record_id=record_id,
            details=details or {},
        )
    )


def apply_changes(row: Any, values: dict[str, Any]) -> dict[str, Any]:
    """Set new values on a row and return what changed, ready for `details`."""

    def plain(value: Any) -> Any:
        return value if value is None or isinstance(value, bool | str) else str(value)

    changes = {}
    for field, value in values.items():
        old = getattr(row, field)
        if old != value:
            changes[field] = {"from": plain(old), "to": plain(value)}
            setattr(row, field, value)
    return changes


def list_entries(
    session: Session,
    *,
    company_id: uuid.UUID | None,
    before: uuid.UUID | None = None,
    record_id: uuid.UUID | None = None,
) -> AuditLogPage:
    """Newest first. company_id None means every company and account event."""
    query = (
        select(AuditLog, User.full_name, Company.name)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .outerjoin(Company, Company.id == AuditLog.company_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(PAGE_SIZE + 1)
    )
    if company_id is not None:
        query = query.where(AuditLog.company_id == company_id)
    if record_id is not None:
        query = query.where(AuditLog.record_id == record_id)
    if before is not None:
        cursor = session.get(AuditLog, before)
        if cursor is None or (company_id is not None and cursor.company_id != company_id):
            raise AppError(404, "not_found", "Activity entry not found.")
        query = query.where(
            tuple_(AuditLog.created_at, AuditLog.id) < tuple_(cursor.created_at, cursor.id)
        )
    rows = session.execute(query).all()
    entries = [
        AuditLogRead(
            id=entry.id,
            created_at=entry.created_at,
            action=entry.action,
            subject=entry.subject,
            actor_name=actor_name,
            company_name=company_name,
            details=entry.details,
        )
        for entry, actor_name, company_name in rows[:PAGE_SIZE]
    ]
    return AuditLogPage(
        entries=entries, next_before=entries[-1].id if len(rows) > PAGE_SIZE else None
    )
