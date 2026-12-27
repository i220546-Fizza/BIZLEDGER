import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import AppError
from app.models import Category, Company, Product, User
from app.schemas.product import ProductCreate, ProductUpdate
from app.services import audit
from app.services.listing import Status, fetch_page, filter_status, filter_words


def search(
    session: Session,
    company: Company,
    *,
    text: str,
    status: Status,
    category_id: uuid.UUID | None,
    page: int,
) -> tuple[list[Product], int]:
    query = select(Product).where(Product.company_id == company.id)
    query = filter_status(query, Product.is_active, status)
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    query = filter_words(query, text, Product.name, Product.sku, Product.description)
    query = query.options(joinedload(Product.category))
    return fetch_page(session, query.order_by(func.lower(Product.name), Product.id), page)


def get(session: Session, company: Company, product_id: uuid.UUID) -> Product:
    product = session.scalar(
        select(Product).where(Product.id == product_id, Product.company_id == company.id)
    )
    if product is None:
        raise AppError(404, "not_found", "Product not found in this company.")
    return product


def create(
    session: Session, company: Company, data: ProductCreate, actor: User, ip: str
) -> Product:
    values = data.model_dump()
    _check(session, company, values, own_id=None)
    product = Product(id=uuid.uuid4(), company_id=company.id, **values)
    session.add(product)
    audit.record(
        session, "product.created", subject=product.name, actor=actor, ip=ip, company_id=company.id
    )
    session.commit()
    return product


def update(
    session: Session,
    company: Company,
    product_id: uuid.UUID,
    data: ProductUpdate,
    actor: User,
    ip: str,
) -> Product:
    product = get(session, company, product_id)
    values = data.model_dump(exclude_unset=True)
    _check(session, company, values, own_id=product.id)
    old_category = product.category
    changes = audit.apply_changes(product, values)
    if changes:
        if "category_id" in changes:
            new = session.get(Category, product.category_id) if product.category_id else None
            del changes["category_id"]
            changes["category"] = {
                "from": old_category.name if old_category else None,
                "to": new.name if new else None,
            }
        audit.record(
            session,
            "product.updated",
            subject=product.name,
            actor=actor,
            ip=ip,
            company_id=company.id,
            details=changes,
        )
        session.commit()
        session.refresh(product, ["category"])
    return product


def _check(
    session: Session, company: Company, values: dict[str, Any], own_id: uuid.UUID | None
) -> None:
    if values.get("category_id") is not None:
        get_category(session, company, values["category_id"])
    if values.get("sku") is not None:
        taken = select(Product.id).where(
            Product.company_id == company.id,
            func.lower(Product.sku) == func.lower(values["sku"]),
            Product.id.is_distinct_from(own_id),
        )
        if session.scalar(taken):
            raise AppError(409, "duplicate_sku", "Another product already uses this SKU.")


def list_categories(session: Session, company: Company) -> list[Category]:
    query = select(Category).where(Category.company_id == company.id)
    return list(session.scalars(query.order_by(func.lower(Category.name))))


def get_category(session: Session, company: Company, category_id: uuid.UUID) -> Category:
    category = session.scalar(
        select(Category).where(Category.id == category_id, Category.company_id == company.id)
    )
    if category is None:
        raise AppError(404, "not_found", "Category not found in this company.")
    return category


def create_category(
    session: Session, company: Company, name: str, actor: User, ip: str
) -> Category:
    _check_category_name(session, company, name, own_id=None)
    category = Category(id=uuid.uuid4(), company_id=company.id, name=name)
    session.add(category)
    audit.record(
        session, "category.created", subject=name, actor=actor, ip=ip, company_id=company.id
    )
    session.commit()
    return category


def rename_category(
    session: Session, company: Company, category_id: uuid.UUID, name: str, actor: User, ip: str
) -> Category:
    category = get_category(session, company, category_id)
    _check_category_name(session, company, name, own_id=category.id)
    changes = audit.apply_changes(category, {"name": name})
    if changes:
        audit.record(
            session,
            "category.renamed",
            subject=name,
            actor=actor,
            ip=ip,
            company_id=company.id,
            details=changes,
        )
        session.commit()
    return category


def delete_category(
    session: Session, company: Company, category_id: uuid.UUID, actor: User, ip: str
) -> None:
    category = get_category(session, company, category_id)
    if session.scalar(select(Product.id).where(Product.category_id == category.id).limit(1)):
        raise AppError(409, "category_in_use", "Products still use this category. Move them first.")
    session.delete(category)
    audit.record(
        session,
        "category.deleted",
        subject=category.name,
        actor=actor,
        ip=ip,
        company_id=company.id,
    )
    session.commit()


def _check_category_name(
    session: Session, company: Company, name: str, own_id: uuid.UUID | None
) -> None:
    taken = select(Category.id).where(
        Category.company_id == company.id,
        func.lower(Category.name) == func.lower(name),
        Category.id.is_distinct_from(own_id),
    )
    if session.scalar(taken):
        raise AppError(409, "duplicate_category", "This category already exists.")
