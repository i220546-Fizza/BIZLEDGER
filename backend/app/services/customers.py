import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Company, Customer, User
from app.schemas.customer import CustomerCreate, CustomerUpdate
from app.services import audit
from app.services.listing import Status, fetch_page, filter_status, filter_words


def search(
    session: Session, company: Company, *, text: str, status: Status, page: int
) -> tuple[list[Customer], int]:
    query = select(Customer).where(Customer.company_id == company.id)
    query = filter_status(query, Customer.is_active, status)
    query = filter_words(
        query,
        text,
        Customer.name,
        Customer.business_name,
        Customer.contact_person,
        Customer.email,
        Customer.phone,
        Customer.ntn,
        Customer.strn,
    )
    return fetch_page(session, query.order_by(func.lower(Customer.name), Customer.id), page)


def get(session: Session, company: Company, customer_id: uuid.UUID) -> Customer:
    customer = session.scalar(
        select(Customer).where(Customer.id == customer_id, Customer.company_id == company.id)
    )
    if customer is None:
        raise AppError(404, "not_found", "Customer not found in this company.")
    return customer


def create(
    session: Session, company: Company, data: CustomerCreate, actor: User, ip: str
) -> Customer:
    customer = Customer(id=uuid.uuid4(), company_id=company.id, **data.model_dump())
    session.add(customer)
    audit.record(
        session,
        "customer.created",
        subject=customer.name,
        actor=actor,
        ip=ip,
        company_id=company.id,
    )
    session.commit()
    session.refresh(customer)
    return customer


def update(
    session: Session,
    company: Company,
    customer_id: uuid.UUID,
    data: CustomerUpdate,
    actor: User,
    ip: str,
) -> Customer:
    customer = get(session, company, customer_id)
    changes = audit.apply_changes(customer, data.model_dump(exclude_unset=True))
    if changes:
        audit.record(
            session,
            "customer.updated",
            subject=customer.name,
            actor=actor,
            ip=ip,
            company_id=company.id,
            details=changes,
        )
        session.commit()
    return customer
