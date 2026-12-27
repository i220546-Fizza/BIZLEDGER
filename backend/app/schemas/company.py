import uuid

from pydantic import BaseModel


class CompanySummary(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    # Names of the profile details that are still blank, never their values.
    missing_details: list[str]
