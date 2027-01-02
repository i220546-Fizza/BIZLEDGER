import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, model_validator

from app.schemas.common import InputModel, few_lines, text
from app.schemas.document import (
    DocumentAmounts,
    DocumentKind,
    DocumentRead,
    LineRead,
    LinkedDocument,
    Quantity,
    ReasonOnly,
)

# "overdue" is worked out from the due date and balance; the rest are stored.
InvoiceStatus = Literal[
    "draft",
    "pending_approval",
    "approved",
    "sent",
    "partially_paid",
    "paid",
    "overdue",
    "cancelled",
]


class InvoiceWrite(DocumentAmounts):
    customer_id: uuid.UUID
    due_date: date | None = None
    po_number: text(100) | None = None
    payment_terms: text(200) | None = None
    notes: Annotated[text(1000) | None, AfterValidator(few_lines)] = None

    @model_validator(mode="after")
    def _due_after_issue(self) -> "InvoiceWrite":
        if self.due_date is not None and self.due_date < self.issue_date:
            raise ValueError("The due date cannot be before the document's date.")
        return self


class InvoiceUpdate(InvoiceWrite):
    version: int


class CreditItemWrite(InputModel):
    invoice_item_id: uuid.UUID
    quantity: Quantity


class CreditNoteCreate(ReasonOnly):
    items: Annotated[list[CreditItemWrite], Field(min_length=1, max_length=200)]


class InvoiceItemRead(LineRead):
    quantity_credited: Decimal


class CreditNoteRead(BaseModel):
    id: uuid.UUID
    number: str
    issue_date: date
    reason: str
    total: Decimal


class InvoiceSummary(BaseModel):
    id: uuid.UUID
    kind: DocumentKind
    status: InvoiceStatus
    number: str | None
    customer_id: uuid.UUID
    customer_name: str
    issue_date: date
    due_date: date | None
    po_number: str | None
    total: Decimal
    balance: Decimal


class SourceQuotation(LinkedDocument):
    # To show when the invoice comes to a different amount than was quoted.
    total: Decimal


class InvoiceRead(InvoiceSummary, DocumentRead):
    was_sent: bool
    payment_terms: str | None
    amount_credited: Decimal
    amount_paid: Decimal
    items: list[InvoiceItemRead]
    credit_notes: list[CreditNoteRead]
    quotation: SourceQuotation | None
    corrects: LinkedDocument | None
    corrected_by: list[LinkedDocument]
    cancel_reason: str | None
    created_at: datetime
    # What stops approval right now, in words for the user.
    blockers: list[str]
    # What should be filled in first, though approval is still possible.
    reminders: list[str]
