import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.schemas.common import FormModel, InputModel, few_lines, text

SequenceKind = Literal["sales_tax", "non_tax", "credit_note", "quotation", "receipt"]
RatedCategory = Literal["standard", "reduced"]


class DocumentSettings(FormModel):
    accent_color: Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
    show_side_strip: bool
    show_amount_in_words: bool
    invoice_note: Annotated[text(500) | None, AfterValidator(few_lines)]
    prices_include_tax: bool
    payment_terms: text(200) | None
    due_days: Annotated[int, Field(ge=0, le=365)] | None
    quotation_terms: text(2000) | None
    quotation_valid_days: Annotated[int, Field(ge=0, le=365)] | None


class TaxRateCreate(InputModel):
    tax_category: RatedCategory
    rate: Annotated[Decimal, Field(ge=0, le=100, decimal_places=3, allow_inf_nan=False)]
    effective_from: date


class TaxRateRead(BaseModel):
    id: uuid.UUID
    tax_category: RatedCategory
    rate: Decimal
    effective_from: date


class SequenceUpdate(InputModel):
    prefix: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9/_-]{0,20}$")]
    next_number: Annotated[int, Field(ge=1, le=999_999_999)]


class SequenceRead(BaseModel):
    kind: SequenceKind
    prefix: str
    next_number: int
