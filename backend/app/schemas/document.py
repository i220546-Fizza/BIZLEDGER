"""Shapes that invoices and quotations share."""

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from app.schemas.audit import AuditLogRead
from app.schemas.common import FormModel, InputModel, text
from app.schemas.product import Price, TaxCategory

DocumentKind = Literal["sales_tax", "non_tax"]
Quantity = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=3, allow_inf_nan=False)]
Reason = text(500, min_length=1)


class LineWrite(FormModel):
    product_id: uuid.UUID | None = None
    description: text(1000, min_length=1)
    quantity: Quantity
    unit: text(30) | None = None
    unit_price: Price
    # An amount off the whole line, in the same terms as the price.
    discount: Price = Decimal("0.00")
    tax_category: TaxCategory = "standard"


class DocumentAmounts(FormModel):
    """What the totals depend on."""

    kind: DocumentKind
    issue_date: date
    prices_include_tax: bool = False
    items: Annotated[list[LineWrite], Field(min_length=1, max_length=200)]


class VersionOnly(InputModel):
    """The version the user was looking at when they decided."""

    version: int


class ReasonOnly(VersionOnly):
    reason: Reason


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


class LineRead(LineAmountsRead):
    id: uuid.UUID
    product_id: uuid.UUID | None
    description: str
    quantity: Decimal
    unit: str | None
    unit_price: Decimal
    discount: Decimal
    tax_category: TaxCategory | None


class DocumentRead(AmountsRead):
    version: int
    is_final: bool
    prices_include_tax: bool
    notes: str | None
    buyer: dict[str, Any]


class LinkedDocument(BaseModel):
    id: uuid.UUID
    number: str | None


class DocumentHistory(BaseModel):
    entries: list[AuditLogRead]
