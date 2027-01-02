"""What invoices and quotations do the same way: lines, totals and printed copies."""

import uuid
from dataclasses import asdict
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    Company,
    Customer,
    Invoice,
    InvoiceItem,
    Payment,
    Product,
    Quotation,
    QuotationItem,
)
from app.schemas.document import CalculationRead, DocumentAmounts
from app.services import doc_settings
from app.services.amounts import LineAmounts, add_up, calculate_line

type Document = Invoice | Quotation
# Everything that keeps copies of the seller, buyer and design it was printed with.
type Printed = Document | Payment

SELLER_FIELDS = (
    "name",
    "address",
    "phone",
    "email",
    "ntn",
    "strn",
    "cnic",
    "bank_details",
    "logo_path",
)


def name_of(invoice: Invoice) -> str:
    """What people call it. Both are stored as invoices."""
    return "sales tax invoice" if invoice.kind == "sales_tax" else "cash memo"


# --- Printed copies ----------------------------------------------------------


def buyer_of(document: Printed) -> dict[str, str | None]:
    """The buyer as printed: the issued copy, or the customer's current details."""
    if document.buyer is not None:
        return document.buyer
    customer = document.customer
    return {
        "name": customer.business_name or customer.name,
        "address": customer.billing_address,
        "ntn": customer.ntn,
        "strn": customer.strn,
    }


def seller_of(document: Printed, company: Company) -> dict[str, str | None]:
    return document.seller or {field: getattr(company, field) for field in SELLER_FIELDS}


def design_of(session: Session, document: Printed, company: Company) -> dict:
    fields = {"accent_color", "show_amount_in_words", "invoice_note"}
    return document.design or doc_settings.read(session, company).model_dump(include=fields)


def freeze(session: Session, company: Company, document: Printed) -> None:
    """Store copies of everything printed that lives outside the document."""
    document.seller = seller_of(document, company)
    document.buyer = buyer_of(document)
    document.design = design_of(session, document, company)


# --- Lines and totals --------------------------------------------------------


def calculate(session: Session, company: Company, data: DocumentAmounts) -> CalculationRead:
    lines = calculate_lines(session, company, data)
    return CalculationRead(items=[asdict(line) for line in lines], **asdict(add_up(lines)))


def calculate_lines(session: Session, company: Company, data: DocumentAmounts) -> list[LineAmounts]:
    is_taxed = data.kind == "sales_tax"
    rates = {
        category: doc_settings.find_rate(session, company.id, category, data.issue_date)
        for category in ({item.tax_category for item in data.items} if is_taxed else ())
    }
    return [
        calculate_line(
            item.quantity,
            item.unit_price,
            item.discount,
            # The kind decides, so a non-tax document cannot pick up tax from a line.
            rates[item.tax_category] if is_taxed else Decimal(0),
            includes_tax=is_taxed and data.prices_include_tax,
        )
        for item in data.items
    ]


def write_content(
    session: Session,
    company: Company,
    document: Document,
    data: DocumentAmounts,
    line_type: type[InvoiceItem] | type[QuotationItem],
) -> None:
    """Put submitted content on a draft and work out its amounts."""
    _check_customer(session, company, document, data.customer_id)
    _check_products(session, company, data)
    lines = calculate_lines(session, company, data)
    totals = add_up(lines)
    is_taxed = data.kind == "sales_tax"

    for field, value in data:
        if field not in ("items", "prices_include_tax", "version"):
            setattr(document, field, value)
    document.prices_include_tax = is_taxed and data.prices_include_tax
    for field, value in asdict(totals).items():
        setattr(document, field, value)
    document.items = [
        line_type(
            id=uuid.uuid4(),
            company_id=company.id,
            position=position,
            product_id=item.product_id,
            description=item.description,
            quantity=item.quantity,
            unit=item.unit,
            unit_price=item.unit_price,
            discount=item.discount,
            tax_category=item.tax_category if is_taxed else None,
            tax_rate=line.tax_rate,
            net_amount=line.net_amount,
            tax_amount=line.tax_amount,
            gross_amount=line.gross_amount,
        )
        for position, (item, line) in enumerate(zip(data.items, lines, strict=True), start=1)
    ]


def totals_of(document: Document) -> tuple[Decimal, ...]:
    return (document.subtotal, document.discount_total, document.tax_total, document.total)


def content_of(document: Document) -> dict:
    """The content both kinds of document have, ready to be submitted again."""
    return {
        "kind": document.kind,
        "customer_id": document.customer_id,
        "prices_include_tax": document.prices_include_tax,
        "notes": document.notes,
        "items": [
            {
                "product_id": item.product_id,
                "description": item.description,
                "quantity": item.quantity,
                "unit": item.unit,
                "unit_price": item.unit_price,
                "discount": item.discount,
                "tax_category": item.tax_category or "standard",
            }
            for item in document.items
        ],
    }


# --- Checks ------------------------------------------------------------------


def _check_customer(
    session: Session, company: Company, document: Document, customer_id: uuid.UUID
) -> None:
    customer = session.scalar(
        select(Customer).where(Customer.id == customer_id, Customer.company_id == company.id)
    )
    if customer is None:
        raise AppError(404, "not_found", "Customer not found in this company.")
    if not customer.is_active and document.customer_id != customer_id:
        raise AppError(409, "customer_inactive", "This customer is inactive.")


def _check_products(session: Session, company: Company, data: DocumentAmounts) -> None:
    wanted = {item.product_id for item in data.items if item.product_id is not None}
    found = session.scalar(
        select(func.count())
        .select_from(Product)
        .where(Product.company_id == company.id, Product.id.in_(wanted))
    )
    if found != len(wanted):
        raise AppError(404, "not_found", "Product not found in this company.")


def check_open(
    document: Document, version: int, statuses: tuple[str, ...], action: str, name: str
) -> None:
    """Check that a locked document is still what the user was looking at."""
    if document.status not in statuses:
        status = document.status.replace("_", " ")
        raise AppError(
            409, "wrong_status", f"This {name} cannot be {action} because it is {status}."
        )
    if document.version != version:
        raise AppError(
            409, "version_conflict", f"Someone changed this {name}. Reload it and check again."
        )


def totals_changed() -> AppError:
    return AppError(
        409,
        "totals_changed",
        "The tax rate has changed since this was saved, so the totals are now different. "
        "Check them and try again.",
    )
