import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Category(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "categories"
    # The unique pair is the target of the products foreign key below.
    __table_args__ = (UniqueConstraint("company_id", "id"),)

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"))
    name: Mapped[str] = mapped_column(String(100))


Index("uq_categories_company_id_name", Category.company_id, func.lower(Category.name), unique=True)


class Product(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A product or service of one company, used to fill in document lines."""

    __tablename__ = "products"
    __table_args__ = (
        # Includes the company, so PostgreSQL itself refuses another company's category.
        ForeignKeyConstraint(
            ["company_id", "category_id"], ["categories.company_id", "categories.id"]
        ),
        UniqueConstraint("company_id", "id"),
        CheckConstraint("kind IN ('product', 'service')", name="kind"),
        CheckConstraint(
            "tax_category IN ('standard', 'reduced', 'zero_rated', 'exempt')", name="tax_category"
        ),
        CheckConstraint("default_price >= 0", name="price_not_negative"),
        Index(None, "company_id", "name"),
        Index(None, "company_id", "category_id"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("companies.id"))
    kind: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(200))
    sku: Mapped[str | None] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(Text)
    category_id: Mapped[uuid.UUID | None]
    unit: Mapped[str | None] = mapped_column(String(30))
    # NULL means the price is agreed for each job.
    default_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    # Which tax rule applies. The rates themselves come with invoices.
    tax_category: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())

    category: Mapped[Category | None] = relationship(viewonly=True)


Index("uq_products_company_id_sku", Product.company_id, func.lower(Product.sku), unique=True)
