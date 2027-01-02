"""Builds every report as a table. See app.schemas.report for the shape."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, and_, cast, func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import (
    Company,
    CreditNote,
    CreditNoteItem,
    Customer,
    Invoice,
    InvoiceItem,
    Payment,
    Quotation,
)
from app.schemas.report import Cell, Column, Record, Report, Row
from app.services import customers, documents, invoices, payments, quotations, sales
from app.services.amounts import ZERO

MOST_ROWS = 5000
SALES_NOTE = (
    "Approved invoices and cash memos, without cancelled ones. "
    "A credit note is taken off on the date of the sale it belongs to."
)
CATEGORY_NAMES = {
    "standard": "Standard rate",
    "reduced": "Reduced rate",
    "zero_rated": "Zero-rated",
    "exempt": "Exempt",
}


@dataclass(frozen=True)
class Period:
    start: date | None
    end: date | None

    def __post_init__(self) -> None:
        if self.start and self.end and self.start > self.end:
            raise AppError(422, "invalid_dates", "The first date is after the last date.")


def build(session: Session, company: Company, name: str, period: Period) -> Report:
    return _BUILDERS[name](session, company, period)


def _report(
    title: str,
    subject: str,
    period: Period,
    columns: list[tuple[str, str]],
    rows: list[Row],
    note: str,
    *,
    totals: list[Cell] | None = None,
) -> Report:
    if len(rows) > MOST_ROWS:
        raise AppError(
            422, "too_many_rows", f"This report has over {MOST_ROWS:,} rows. Choose fewer days."
        )
    return Report(
        title=title,
        subject=subject,
        date_from=period.start,
        date_to=period.end,
        columns=[Column(label=label, kind=kind) for label, kind in columns],
        rows=rows,
        totals=totals if rows else None,
        note=note,
    )


def _add(rows: list[Row], *columns: int) -> list[Cell]:
    """A totals line with the sum of the given columns."""
    line: list[Cell] = ["Total"] + [None] * (len(rows[0].cells) - 1 if rows else 0)
    for index in columns if rows else ():
        line[index] = sum(row.cells[index] for row in rows)
    return line


# --- Sales -------------------------------------------------------------------

SALES_COLUMNS = [
    ("Sales", "count"),
    ("Sales excluding tax", "money"),
    ("Sales tax", "money"),
    ("Sales including tax", "money"),
]
SALES_SUMS = (func.count(), sales.NET, sales.TAX, sales.GROSS)


def _sales_by(unit: str, title: str, label: str) -> Callable[..., Report]:
    def report(session: Session, company: Company, period: Period) -> Report:
        start = cast(func.date_trunc(unit, Invoice.issue_date), Date)
        query = sales.from_invoices([company.id], start, *SALES_SUMS)
        query = sales.between(query, Invoice.issue_date, period.start, period.end)
        rows = [
            Row(cells=list(row))
            for row in session.execute(query.group_by(start).order_by(start).limit(MOST_ROWS + 1))
        ]
        columns = [(label, {"day": "date"}.get(unit, unit)), *SALES_COLUMNS]
        totals = _add(rows, 1, 2, 3, 4)
        return _report(title, company.name, period, columns, rows, SALES_NOTE, totals=totals)

    return report


def _customer_sales(session: Session, company: Company, period: Period) -> Report:
    name = func.coalesce(Customer.business_name, Customer.name)
    query = sales.from_invoices([company.id], Customer.id, name, *SALES_SUMS)
    query = query.join(Customer, Customer.id == Invoice.customer_id)
    query = sales.between(query, Invoice.issue_date, period.start, period.end)
    query = query.group_by(Customer.id, name).order_by(sales.NET.desc(), name)
    rows = [
        Row(cells=cells, record=Record(type="customer", id=customer_id))
        for customer_id, *cells in session.execute(query.limit(MOST_ROWS + 1))
    ]
    return _report(
        "Sales by customer",
        company.name,
        period,
        [("Customer", "text"), *SALES_COLUMNS],
        rows,
        SALES_NOTE,
        totals=_add(rows, 1, 2, 3, 4),
    )


def by_company(session: Session, companies: list[Company], period: Period) -> Report:
    """The caller has checked that the user may see the reports of each company."""
    query = sales.from_invoices([c.id for c in companies], Invoice.company_id, *SALES_SUMS)
    query = sales.between(query, Invoice.issue_date, period.start, period.end)
    found = {row[0]: list(row[1:]) for row in session.execute(query.group_by(Invoice.company_id))}
    rows = [
        Row(cells=[company.name, *found.get(company.id, [0, ZERO, ZERO, ZERO])])
        for company in companies
    ]
    return _report(
        "Sales by company",
        "All your companies",
        period,
        [("Company", "text"), *SALES_COLUMNS],
        rows,
        SALES_NOTE,
        totals=_add(rows, 1, 2, 3, 4),
    )


def _tax(session: Session, company: Company, period: Period) -> Report:
    credited = (
        select(
            CreditNoteItem.invoice_item_id,
            func.sum(CreditNoteItem.net_amount).label("net"),
            func.sum(CreditNoteItem.tax_amount).label("tax"),
        )
        .where(CreditNoteItem.company_id == company.id)
        .group_by(CreditNoteItem.invoice_item_id)
        .subquery()
    )
    month = cast(func.date_trunc("month", Invoice.issue_date), Date)
    group = (month, InvoiceItem.tax_category, InvoiceItem.tax_rate)
    query = (
        select(
            *group,
            func.sum(InvoiceItem.net_amount - func.coalesce(credited.c.net, 0)),
            func.sum(InvoiceItem.tax_amount - func.coalesce(credited.c.tax, 0)),
        )
        .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
        .outerjoin(credited, credited.c.invoice_item_id == InvoiceItem.id)
        .where(
            Invoice.company_id == company.id,
            Invoice.kind == "sales_tax",
            Invoice.finalized_at.is_not(None),
            Invoice.status != "cancelled",
        )
        .group_by(*group)
        .order_by(month, InvoiceItem.tax_rate.desc(), InvoiceItem.tax_category)
    )
    query = sales.between(query, Invoice.issue_date, period.start, period.end)
    rows = [
        Row(cells=[start, CATEGORY_NAMES[category], rate, net, tax])
        for start, category, rate, net, tax in session.execute(query.limit(MOST_ROWS + 1))
    ]
    return _report(
        "Sales tax",
        company.name,
        period,
        [
            ("Month", "month"),
            ("Category", "text"),
            ("Rate", "percent"),
            ("Value excluding tax", "money"),
            ("Sales tax", "money"),
        ],
        rows,
        "Tax charged on approved sales tax invoices, by invoice date, whether or not the "
        "customer has paid. Credit notes are taken off on the date of their invoice. "
        "Check with your tax adviser before you use it for a return.",
        totals=_add(rows, 3, 4),
    )


# --- Invoices ----------------------------------------------------------------


def _invoice_list(title: str, note: str, wanted: Callable[[], object]) -> Callable[..., Report]:
    def report(session: Session, company: Company, period: Period) -> Report:
        query = (
            select(Invoice)
            .where(Invoice.company_id == company.id, wanted())
            .options(joinedload(Invoice.customer))
            .order_by(Invoice.issue_date, Invoice.created_at)
            .limit(MOST_ROWS + 1)
        )
        query = sales.between(query, Invoice.issue_date, period.start, period.end)
        rows = [
            Row(
                cells=[
                    invoice.number,
                    documents.name_of(invoice).capitalize(),
                    documents.buyer_of(invoice)["name"],
                    invoice.issue_date,
                    invoice.due_date,
                    invoice.total,
                    invoice.amount_credited,
                    invoice.amount_paid,
                    invoice.balance,
                ],
                record=Record(type="invoice", id=invoice.id),
            )
            for invoice in session.scalars(query)
        ]
        columns = [
            ("Number", "text"),
            ("Type", "text"),
            ("Customer", "text"),
            ("Date", "date"),
            ("Due", "date"),
            ("Total", "money"),
            ("Credited", "money"),
            ("Paid", "money"),
            ("Balance", "money"),
        ]
        totals = _add(rows, 5, 6, 7, 8)
        return _report(title, company.name, period, columns, rows, note, totals=totals)

    return report


def _is_unpaid():
    return and_(Invoice.status.in_(invoices.OPEN), invoices.BALANCE > 0)


def _receivables(session: Session, company: Company, period: Period) -> Report:
    today = get_settings().today()
    # An invoice without a due date is never late.
    late = func.coalesce(today - Invoice.due_date, 0)

    def owed(*conditions):
        return func.coalesce(func.sum(invoices.BALANCE).filter(*conditions), ZERO)

    name = func.coalesce(Customer.business_name, Customer.name)
    query = (
        select(
            Customer.id,
            name,
            owed(late <= 0),
            owed(late.between(1, 30)),
            owed(late.between(31, 60)),
            owed(late.between(61, 90)),
            owed(late > 90),
            func.sum(invoices.BALANCE),
        )
        .join(Invoice, Invoice.customer_id == Customer.id)
        .where(Invoice.company_id == company.id, _is_unpaid())
        .group_by(Customer.id, name)
        .order_by(func.sum(invoices.BALANCE).desc(), name)
        .limit(MOST_ROWS + 1)
    )
    query = sales.between(query, Invoice.issue_date, period.start, period.end)
    on_account = payments.unapplied_by_customer(session, company)
    rows = [
        Row(
            cells=[*cells, on_account.get(customer_id, ZERO)],
            record=Record(type="customer", id=customer_id),
        )
        for customer_id, *cells in session.execute(query)
    ]
    return _report(
        "Outstanding receivables",
        company.name,
        period,
        [
            ("Customer", "text"),
            ("Not due", "money"),
            ("1 to 30 days late", "money"),
            ("31 to 60", "money"),
            ("61 to 90", "money"),
            ("Over 90", "money"),
            ("Total owed", "money"),
            ("On account", "money"),
        ],
        rows,
        f"What customers owe as of {today:%d %b %Y}, including sales tax. The dates choose by "
        "date of sale. On account is money received but not yet applied to a sale. "
        "It is not taken off the total owed.",
        totals=_add(rows, 1, 2, 3, 4, 5, 6, 7),
    )


# --- Payments and quotations -------------------------------------------------


def _payments(session: Session, company: Company, period: Period) -> Report:
    query = (
        select(Payment)
        .where(Payment.company_id == company.id, Payment.voided_at.is_(None))
        .order_by(Payment.paid_on, Payment.created_at)
        .limit(MOST_ROWS + 1)
    )
    query = sales.between(query, Payment.paid_on, period.start, period.end)
    rows = [
        Row(
            cells=[
                payment.paid_on,
                payment.number,
                payment.buyer["name"],
                payments.METHOD_NAMES[payment.method],
                payment.reference,
                payment.amount,
            ],
            record=Record(type="payment", id=payment.id),
        )
        for payment in session.scalars(query)
    ]
    return _report(
        "Payments received",
        company.name,
        period,
        [
            ("Date", "date"),
            ("Receipt", "text"),
            ("Customer", "text"),
            ("Method", "text"),
            ("Reference", "text"),
            ("Amount", "money"),
        ],
        rows,
        "By payment date, without voided payments. Tax withheld by a customer settles an "
        "sale but is not money you received.",
        totals=_add(rows, 5),
    )


def _quotation_conversion(session: Session, company: Company, period: Period) -> Report:
    month = cast(func.date_trunc("month", Quotation.issue_date), Date)
    expired = quotations.is_expired(get_settings().today())

    def count(*conditions):
        return func.count().filter(*conditions)

    query = (
        select(
            month,
            func.count(),
            count(Quotation.status == "sent", ~expired),
            count(Quotation.status.in_(("accepted", "converted"))),
            count(Quotation.status == "rejected"),
            count(expired),
            count(Quotation.status == "converted"),
        )
        .where(Quotation.company_id == company.id, Quotation.issued_at.is_not(None))
        .group_by(month)
        .order_by(month)
    )
    query = sales.between(query, Quotation.issue_date, period.start, period.end)
    rows = [
        Row(cells=[*counts, _percent(counts[6], counts[1])]) for counts in session.execute(query)
    ]
    totals = _add(rows, 1, 2, 3, 4, 5, 6)
    if rows:
        totals[7] = _percent(totals[6], totals[1])
    return _report(
        "Quotation conversion",
        company.name,
        period,
        [
            ("Month", "month"),
            ("Issued", "count"),
            ("Waiting", "count"),
            ("Accepted", "count"),
            ("Rejected", "count"),
            ("Expired", "count"),
            ("Converted", "count"),
            ("Conversion rate", "percent"),
        ],
        rows,
        "By quotation date, without drafts. Accepted includes the converted ones. "
        "The rate is converted quotations out of all issued.",
        totals=totals,
    )


def _percent(part: int, whole: int) -> Decimal:
    return (Decimal(100) * part / whole).quantize(Decimal("0.1"))


# --- Customer ledger ---------------------------------------------------------


def ledger(session: Session, company: Company, customer_id: uuid.UUID, period: Period) -> Report:
    """Every invoice, credit note and payment of one customer, with a running balance."""
    customer = customers.get(session, company, customer_id)
    entries = _ledger_entries(session, company, customer)
    before = [entry for entry in entries if period.start and entry[0] < period.start]
    shown = [
        entry
        for entry in entries
        if not (period.start and entry[0] < period.start)
        and not (period.end and entry[0] > period.end)
    ]
    balance = sum((debit - credit for *_, debit, credit in before), ZERO)
    rows = []
    if period.start:
        rows.append(Row(cells=[period.start, None, "Opening balance", None, None, balance]))
    total_debit = total_credit = ZERO
    for day, _, _, record, number, text, debit, credit in shown:
        balance += debit - credit
        total_debit, total_credit = total_debit + debit, total_credit + credit
        rows.append(
            Row(
                cells=[day, number, text, debit or None, credit or None, balance],
                record=record,
            )
        )
    return _report(
        "Customer ledger",
        f"{customer.business_name or customer.name}, with {company.name}",
        period,
        [
            ("Date", "date"),
            ("Document", "text"),
            ("Details", "text"),
            ("Billed", "money"),
            ("Paid or credited", "money"),
            ("Balance", "money"),
        ],
        rows,
        "A positive balance is what the customer owes. A negative one is money on account. "
        "Cancelled sales and voided payments are left out.",
        totals=["Total", None, None, total_debit, total_credit, balance],
    )


def _ledger_entries(session: Session, company: Company, customer: Customer) -> list[tuple]:
    """(day, order within the day, time, record, number, text, debit, credit), in order."""
    mine = (Invoice.company_id == company.id, Invoice.customer_id == customer.id)
    counted = (*mine, Invoice.finalized_at.is_not(None), Invoice.status != "cancelled")
    entries = []
    for invoice in session.scalars(select(Invoice).where(*counted)):
        record = Record(type="invoice", id=invoice.id)
        text = documents.name_of(invoice).capitalize()
        if invoice.po_number:
            text += f", PO {invoice.po_number}"
        when = (invoice.issue_date, 0, invoice.finalized_at)
        entries.append((*when, record, invoice.number, text, invoice.total, ZERO))
    notes = select(CreditNote).join(CreditNote.invoice).where(*counted)
    for note in session.scalars(notes.options(joinedload(CreditNote.invoice))):
        record = Record(type="invoice", id=note.invoice_id)
        text = f"Credit note for {note.invoice.number}"
        when = (note.issue_date, 1, note.created_at)
        entries.append((*when, record, note.number, text, ZERO, note.total))
    received = select(Payment).where(
        Payment.company_id == company.id,
        Payment.customer_id == customer.id,
        Payment.voided_at.is_(None),
    )
    for payment in session.scalars(received):
        record = Record(type="payment", id=payment.id)
        text = payments.METHOD_NAMES[payment.method]
        if payment.reference:
            text += f", {payment.reference}"
        when = (payment.paid_on, 2, payment.created_at)
        entries.append((*when, record, payment.number, text, ZERO, payment.amount))
    return sorted(entries, key=lambda entry: entry[:3])


_BUILDERS: dict[str, Callable[[Session, Company, Period], Report]] = {
    "daily-sales": _sales_by("day", "Daily sales", "Day"),
    "monthly-sales": _sales_by("month", "Monthly sales", "Month"),
    "annual-sales": _sales_by("year", "Annual sales", "Year"),
    "customer-sales": _customer_sales,
    "tax": _tax,
    "paid-invoices": _invoice_list(
        "Paid invoices and cash memos",
        "Invoices and cash memos with nothing left to pay, by date. Those settled only by "
        "credit notes are left out.",
        lambda: Invoice.status == "paid",
    ),
    "unpaid-invoices": _invoice_list(
        "Unpaid invoices and cash memos",
        "Approved invoices and cash memos with something left to pay, including partially "
        "paid ones, by date.",
        _is_unpaid,
    ),
    "overdue-invoices": _invoice_list(
        "Overdue invoices and cash memos",
        "Invoices and cash memos past their due date with something left to pay. The dates "
        "choose by date of sale.",
        lambda: invoices.is_overdue(get_settings().today()),
    ),
    "receivables": _receivables,
    "payments": _payments,
    "quotation-conversion": _quotation_conversion,
}
