import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class AuditLogRead(BaseModel):
    id: uuid.UUID
    created_at: datetime
    action: str
    subject: str
    actor_name: str | None
    company_name: str | None
    details: dict[str, Any]


class AuditLogPage(BaseModel):
    entries: list[AuditLogRead]
    # Pass as `before` to get the next page. None on the last page.
    next_before: uuid.UUID | None
