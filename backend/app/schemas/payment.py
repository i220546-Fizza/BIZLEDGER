import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.common import FormModel, InputModel, text

PaymentMethod = Literal[
    "cash", "bank_transfer", "cheque", "card", "online", "tax_withheld", "other"
]
Amount = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2, allow_inf_nan=False)]


class AllocationWrite(InputModel):
    invoice_id: uuid.UUID
    amount: Amount


Allocations = Annotated[list[AllocationWrite], Field(max_length=200)]


class PaymentWrite(FormModel):
    # Made by the client once for each new payment, so a repeated request is recognised.
    request_id: uuid.UUID
    customer_id: uuid.UUID
    paid_on: date
    method: PaymentMethod
    reference: text(100) | None = None
    amount: Amount
    notes: text(500) | None = None
    # What is left over stays on the customer's account.
    allocations: Allocations
    # Set after the user has seen that a similar payment exists.
    allow_similar: bool = False


class AllocationsUpdate(InputModel):
    version: int
    allocations: Allocations


class Applied(BaseModel):
    invoice_id: uuid.UUID
    amount: Decimal


class PaymentSummary(BaseModel):
    id: uuid.UUID
    number: str
    customer_id: uuid.UUID
    customer_name: str
    paid_on: date
    method: PaymentMethod
    reference: str | None
    amount: Decimal
    unapplied: Decimal
    is_void: bool
    allocations: list[Applied]


class AllocationRead(Applied):
    invoice_number: str
    invoice_total: Decimal


class PaymentRead(PaymentSummary):
    version: int
    notes: str | None
    void_reason: str | None
    allocations: list[AllocationRead]


class CustomerBalance(BaseModel):
    # On approved invoices, with sales tax.
    outstanding: Decimal
    overdue: Decimal
    # Received but not used for an invoice.
    unapplied: Decimal
