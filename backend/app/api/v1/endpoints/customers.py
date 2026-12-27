import uuid

from fastapi import APIRouter

from app.api.deps import CanManageCustomers, CanViewCustomers
from app.db.session import SessionDep
from app.models import Customer
from app.schemas.common import Page
from app.schemas.customer import CustomerCreate, CustomerRead, CustomerUpdate
from app.schemas.query import PageNumber, SearchText
from app.services import customers
from app.services.listing import Status

router = APIRouter(prefix="/companies/{company_id}/customers", tags=["customers"])


def _read(customer: Customer) -> CustomerRead:
    return CustomerRead.model_validate(customer, from_attributes=True)


@router.get("")
def list_customers(
    session: SessionDep,
    allowed: CanViewCustomers,
    search: SearchText = "",
    status: Status = "active",
    page: PageNumber = 1,
) -> Page[CustomerRead]:
    rows, total = customers.search(session, allowed.company, text=search, status=status, page=page)
    return Page(items=[_read(row) for row in rows], total=total)


@router.post("", status_code=201)
def create_customer(
    data: CustomerCreate, session: SessionDep, allowed: CanManageCustomers
) -> CustomerRead:
    caller = allowed.caller
    return _read(customers.create(session, allowed.company, data, caller.user, caller.ip))


@router.get("/{customer_id}")
def read_customer(
    customer_id: uuid.UUID, session: SessionDep, allowed: CanViewCustomers
) -> CustomerRead:
    return _read(customers.get(session, allowed.company, customer_id))


@router.patch("/{customer_id}")
def update_customer(
    customer_id: uuid.UUID, data: CustomerUpdate, session: SessionDep, allowed: CanManageCustomers
) -> CustomerRead:
    """Change details, or deactivate with is_active false. Customers are never deleted."""
    caller = allowed.caller
    return _read(
        customers.update(session, allowed.company, customer_id, data, caller.user, caller.ip)
    )
