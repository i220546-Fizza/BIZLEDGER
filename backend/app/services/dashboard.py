from datetime import date

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models import Company, CreditNote, Customer, Invoice, Quotation
from app.schemas.dashboard import (
    CustomerSales,
    DashboardRead,
    MonthSales,
    QuotationCounts,
    RecentInvoice,
)
from app.services.amounts import ZERO
from app.services.invoices import is_overdue, summarise
from app.services.quotations import is_expired

MONTHS = 12


def read(
    session: Session, companies: list[Company], quoting_companies: list[Company]
) -> DashboardRead:
    """Sales over the first companies and quotations over the second.

    The caller has checked that the user may see each of them.
    """
    ids = [company.id for company in companies]
    names = {company.id: company.name for company in companies}
    today = get_settings().today()

    credited = (
        select(CreditNote.invoice_id, func.sum(CreditNote.net_total).label("net"))
        .group_by(CreditNote.invoice_id)
        .subquery()
    )
    counted = (Invoice.company_id.in_(ids), Invoice.finalized_at.is_not(None))
    counted = (*counted, Invoice.status != "cancelled")
    # A credit note lowers the month of the invoice it belongs to.
    sales = func.coalesce(
        func.sum(Invoice.total - Invoice.tax_total - func.coalesce(credited.c.net, 0)), ZERO
    )

    def from_invoices(*columns):
        return (
            select(*columns)
            .select_from(Invoice)
            .outerjoin(credited, credited.c.invoice_id == Invoice.id)
            .where(*counted)
        )

    balance = Invoice.total - Invoice.amount_credited - Invoice.amount_paid
    totals = session.execute(
        from_invoices(
            sales.label("sales"),
            func.coalesce(func.sum(balance), ZERO).label("outstanding"),
            func.count().label("invoices"),
            func.count().filter(Invoice.status == "paid").label("paid"),
            func.count().filter(Invoice.status == "partially_paid").label("partially_paid"),
            func.count()
            .filter(Invoice.status.in_(("approved", "sent")), balance > 0)
            .label("unpaid"),
            func.count()
            .filter(Invoice.status.in_(("approved", "sent")), balance == 0)
            .label("credited"),
            func.count().filter(is_overdue(today)).label("overdue"),
        )
    ).one()

    first = _months_back(today, MONTHS - 1)
    month = cast(func.date_trunc("month", Invoice.issue_date), Date)
    by_month = dict(
        session.execute(
            from_invoices(month, sales).where(Invoice.issue_date >= first).group_by(month)
        )
        .tuples()
        .all()
    )
    months = [_months_back(today, back) for back in range(MONTHS - 1, -1, -1)]

    customer = func.coalesce(Customer.business_name, Customer.name)
    top = session.execute(
        from_invoices(Invoice.company_id, Invoice.customer_id, customer, sales.label("amount"))
        .join(Customer, Customer.id == Invoice.customer_id)
        .group_by(Invoice.company_id, Invoice.customer_id, customer)
        .having(sales > 0)
        .order_by(sales.desc(), customer)
        .limit(5)
    )
    recent = session.scalars(
        select(Invoice)
        .where(Invoice.company_id.in_(ids))
        .options(joinedload(Invoice.customer))
        .order_by(Invoice.created_at.desc())
        .limit(6)
    )
    return DashboardRead(
        total_sales=totals.sales,
        outstanding=totals.outstanding,
        invoices=totals.invoices,
        paid=totals.paid,
        partially_paid=totals.partially_paid,
        unpaid=totals.unpaid,
        credited=totals.credited,
        overdue=totals.overdue,
        quotations=_count_quotations(session, quoting_companies, today),
        months=[MonthSales(month=start, amount=by_month.get(start, ZERO)) for start in months],
        top_customers=[
            CustomerSales(company_id=company_id, customer_id=customer_id, name=name, amount=amount)
            for company_id, customer_id, name, amount in top
        ],
        recent_invoices=[
            RecentInvoice(
                **summarise(invoice).model_dump(),
                company_id=invoice.company_id,
                company_name=names[invoice.company_id],
            )
            for invoice in recent
        ],
    )


def _count_quotations(session: Session, companies: list[Company], today: date) -> QuotationCounts:
    expired = is_expired(today)

    def count(*conditions):
        return func.count().filter(*conditions)

    row = session.execute(
        select(
            func.count().label("issued"),
            count(Quotation.status == "sent", ~expired).label("open"),
            count(Quotation.status.in_(("accepted", "converted"))).label("accepted"),
            count(Quotation.status == "rejected").label("rejected"),
            count(expired).label("expired"),
        ).where(
            Quotation.company_id.in_([company.id for company in companies]),
            Quotation.issued_at.is_not(None),
        )
    ).one()
    return QuotationCounts(**row._mapping)


def _months_back(day: date, count: int) -> date:
    index = day.year * 12 + day.month - 1 - count
    return date(index // 12, index % 12 + 1, 1)
