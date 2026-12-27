import uuid
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

from app.schemas.common import FormModel, Name, text

Kind = Literal["product", "service"]
TaxCategory = Literal["standard", "reduced", "zero_rated", "exempt"]
# At most 12 digits before the point and 2 after it, as in the column.
Price = Annotated[
    Decimal,
    Field(ge=0, max_digits=14, decimal_places=2, allow_inf_nan=False),
    # 10.5 becomes 10.50, as the database would return it.
    AfterValidator(lambda price: price.quantize(Decimal("0.01"))),
]


class CategoryWrite(FormModel):
    name: text(100, min_length=1)


class CategoryRead(BaseModel):
    id: uuid.UUID
    name: str


class ProductCreate(FormModel):
    kind: Kind
    name: Name
    tax_category: TaxCategory
    sku: text(50) | None = None
    description: text(2000) | None = None
    category_id: uuid.UUID | None = None
    unit: text(30) | None = None
    default_price: Price | None = None


class ProductUpdate(ProductCreate):
    """Only the fields that are sent change."""

    kind: Kind = "product"
    name: Name = ""
    tax_category: TaxCategory = "standard"
    is_active: bool = True


class ProductRead(BaseModel):
    id: uuid.UUID
    kind: Kind
    name: str
    sku: str | None
    description: str | None
    category: CategoryRead | None
    unit: str | None
    # Sent as text, so no reader turns money into a rounded float.
    default_price: Decimal | None
    tax_category: TaxCategory
    is_active: bool
