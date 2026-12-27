import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, Field, model_validator

from app.schemas.audit import AuditLogRead
from app.schemas.common import FormModel, InputModel, few_lines, text
from app.schemas.product import Price, TaxCategory

InvoiceKind = Literal["sales_tax", "non_tax"]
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
Quantity = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=3, allow_inf_nan=False)]
Reason = text(500, min_length=1)


class InvoiceItemWrite(FormModel):
    product_id: uuid.UUID | None = None
    description: text(1000, min_length=1)
    quantity: Quantity
    unit: text(30) | None = None
    unit_price: Price
    # An amount off the whole line, in the same terms as the price.
    discount: Price = Decimal("0.00")
    tax_category: TaxCategory = "standard"


class InvoiceAmounts(FormModel):
    """What the totals depend on."""

    kind: InvoiceKind
    issue_date: date
    prices_include_tax: bool = False
    items: Annotated[list[InvoiceItemWrite], Field(min_length=1, max_length=200)]


class InvoiceWrite(InvoiceAmounts):
    customer_id: uuid.UUID
    due_date: date | None = None
    po_number: text(100) | None = None
    payment_terms: text(200) | None = None
    notes: Annotated[text(1000) | None, AfterValidator(few_lines)] = None

    @model_validator(mode="after")
    def _due_after_issue(self) -> "InvoiceWrite":
        if self.due_date is not None and self.due_date < self.issue_date:
            raise ValueError("The due date cannot be before the invoice date.")
        return self


class InvoiceUpdate(InvoiceWrite):
    version: int


class VersionOnly(InputModel):
    """The version the user was looking at when they decided."""

    version: int


class ReasonOnly(VersionOnly):
    reason: Reason


class CreditItemWrite(InputModel):
    invoice_item_id: uuid.UUID
    quantity: Quantity


class CreditNoteCreate(ReasonOnly):
    items: Annotated[list[CreditItemWrite], Field(min_length=1, max_length=200)]


class AmountsRead(BaseModel):
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    total: Decimal


class LineAmountsRead(BaseModel):
    tax_rate: Decimal
    net_amount: Decimal
    tax_amount: Decimal
    gross_amount: Decimal


class CalculationRead(AmountsRead):
    items: list[LineAmountsRead]


class InvoiceItemRead(LineAmountsRead):
    id: uuid.UUID
    product_id: uuid.UUID | None
    description: str
    quantity: Decimal
    unit: str | None
    unit_price: Decimal
    discount: Decimal
    tax_category: TaxCategory | None
    quantity_credited: Decimal


class CreditNoteRead(BaseModel):
    id: uuid.UUID
    number: str
    issue_date: date
    reason: str
    total: Decimal


class LinkedInvoice(BaseModel):
    id: uuid.UUID
    number: str | None


class InvoiceSummary(BaseModel):
    id: uuid.UUID
    kind: InvoiceKind
    status: InvoiceStatus
    number: str | None
    customer_id: uuid.UUID
    customer_name: str
    issue_date: date
    due_date: date | None
    po_number: str | None
    total: Decimal
    balance: Decimal


class InvoiceRead(InvoiceSummary, AmountsRead):
    version: int
    is_final: bool
    was_sent: bool
    payment_terms: str | None
    notes: str | None
    prices_include_tax: bool
    amount_credited: Decimal
    amount_paid: Decimal
    buyer: dict[str, Any]
    items: list[InvoiceItemRead]
    credit_notes: list[CreditNoteRead]
    corrects: LinkedInvoice | None
    corrected_by: list[LinkedInvoice]
    cancel_reason: str | None
    created_at: datetime
    # What stops approval right now, in words for the user.
    blockers: list[str]


class InvoiceHistory(BaseModel):
    entries: list[AuditLogRead]
