"""What counts as a sale. The dashboard and the reports share these rules.

Approved invoices count, cancelled ones do not. A credit note lowers the figures of
the invoice it belongs to, on that invoice's date.
"""

import uuid
from collections.abc import Iterable
from datetime import date

from sqlalchemy import Select, func, select

from app.models import CreditNote, Invoice
from app.services.amounts import ZERO

_credited = (
    select(
        CreditNote.invoice_id,
        func.sum(CreditNote.net_total).label("net"),
        func.sum(CreditNote.tax_total).label("tax"),
    )
    .group_by(CreditNote.invoice_id)
    .subquery()
)


def _sum(amount, credited):
    return func.coalesce(func.sum(amount - func.coalesce(credited, 0)), ZERO)


# Sums over the invoices of from_invoices().
NET = _sum(Invoice.total - Invoice.tax_total, _credited.c.net)
TAX = _sum(Invoice.tax_total, _credited.c.tax)
GROSS = NET + TAX


def from_invoices(company_ids: Iterable[uuid.UUID], *columns) -> Select:
    return (
        select(*columns)
        .select_from(Invoice)
        .outerjoin(_credited, _credited.c.invoice_id == Invoice.id)
        .where(
            Invoice.company_id.in_(company_ids),
            Invoice.finalized_at.is_not(None),
            Invoice.status != "cancelled",
        )
    )


def between(query: Select, column, date_from: date | None, date_to: date | None) -> Select:
    if date_from is not None:
        query = query.where(column >= date_from)
    if date_to is not None:
        query = query.where(column <= date_to)
    return query
