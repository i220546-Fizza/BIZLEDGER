import uuid

from fastapi import APIRouter

from app.api.deps import CanManageProducts, CanViewProducts
from app.db.session import SessionDep
from app.models import Category, Product
from app.schemas.common import Page
from app.schemas.product import (
    CategoryRead,
    CategoryWrite,
    ProductCreate,
    ProductRead,
    ProductUpdate,
)
from app.schemas.query import PageNumber, SearchText
from app.services import products
from app.services.listing import Status

router = APIRouter(prefix="/companies/{company_id}", tags=["products"])


def _read(product: Product) -> ProductRead:
    return ProductRead.model_validate(product, from_attributes=True)


def _read_category(category: Category) -> CategoryRead:
    return CategoryRead.model_validate(category, from_attributes=True)


@router.get("/products")
def list_products(
    session: SessionDep,
    allowed: CanViewProducts,
    search: SearchText = "",
    status: Status = "active",
    category_id: uuid.UUID | None = None,
    page: PageNumber = 1,
) -> Page[ProductRead]:
    rows, total = products.search(
        session,
        allowed.company,
        text=search,
        status=status,
        category_id=category_id,
        page=page,
    )
    return Page(items=[_read(row) for row in rows], total=total)


@router.post("/products", status_code=201)
def create_product(
    data: ProductCreate, session: SessionDep, allowed: CanManageProducts
) -> ProductRead:
    caller = allowed.caller
    return _read(products.create(session, allowed.company, data, caller.user, caller.ip))


@router.get("/products/{product_id}")
def read_product(
    product_id: uuid.UUID, session: SessionDep, allowed: CanViewProducts
) -> ProductRead:
    return _read(products.get(session, allowed.company, product_id))


@router.patch("/products/{product_id}")
def update_product(
    product_id: uuid.UUID, data: ProductUpdate, session: SessionDep, allowed: CanManageProducts
) -> ProductRead:
    """Change details, or deactivate with is_active false. Products are never deleted."""
    caller = allowed.caller
    return _read(
        products.update(session, allowed.company, product_id, data, caller.user, caller.ip)
    )


@router.get("/categories")
def list_categories(session: SessionDep, allowed: CanViewProducts) -> list[CategoryRead]:
    return [_read_category(row) for row in products.list_categories(session, allowed.company)]


@router.post("/categories", status_code=201)
def create_category(
    data: CategoryWrite, session: SessionDep, allowed: CanManageProducts
) -> CategoryRead:
    caller = allowed.caller
    return _read_category(
        products.create_category(session, allowed.company, data.name, caller.user, caller.ip)
    )


@router.patch("/categories/{category_id}")
def rename_category(
    category_id: uuid.UUID, data: CategoryWrite, session: SessionDep, allowed: CanManageProducts
) -> CategoryRead:
    caller = allowed.caller
    return _read_category(
        products.rename_category(
            session, allowed.company, category_id, data.name, caller.user, caller.ip
        )
    )


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(
    category_id: uuid.UUID, session: SessionDep, allowed: CanManageProducts
) -> None:
    """Delete a category that no product uses."""
    caller = allowed.caller
    products.delete_category(session, allowed.company, category_id, caller.user, caller.ip)
