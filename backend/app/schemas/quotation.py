import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, model_validator

from app.schemas.common import FormModel, few_lines, text
from app.schemas.document import (
    DocumentAmounts,
    DocumentKind,
    DocumentRead,
    LineRead,
    LinkedDocument,
)

# "expired" is worked out from the valid-until date; the rest are stored.
QuotationStatus = Literal["draft", "sent", "accepted", "rejected", "expired", "converted"]


class QuotationWrite(DocumentAmounts):
    customer_id: uuid.UUID
    valid_until: date
    terms: text(2000) | None = None
    notes: Annotated[text(1000) | None, AfterValidator(few_lines)] = None

    @model_validator(mode="after")
    def _valid_after_issue(self) -> "QuotationWrite":
        if self.valid_until < self.issue_date:
            raise ValueError("The valid-until date cannot be before the quotation date.")
        return self


class QuotationUpdate(QuotationWrite):
    version: int


class QuotationAccept(FormModel):
    version: int
    accepted_on: date
    po_number: text(100) | None = None


class QuotationSummary(BaseModel):
    id: uuid.UUID
    kind: DocumentKind
    status: QuotationStatus
    number: str | None
    customer_id: uuid.UUID
    customer_name: str
    issue_date: date
    valid_until: date
    total: Decimal


class QuotationRead(QuotationSummary, DocumentRead):
    terms: str | None
    accepted_on: date | None
    po_number: str | None
    reject_reason: str | None
    items: list[LineRead]
    # The invoice this became. None unless the status is "converted".
    invoice: LinkedDocument | None
