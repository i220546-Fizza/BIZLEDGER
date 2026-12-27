"""One shape for every report, so the screen, CSV and PDF need no code for each."""

import uuid
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

ReportName = Literal[
    "daily-sales",
    "monthly-sales",
    "annual-sales",
    "customer-sales",
    "tax",
    "paid-invoices",
    "unpaid-invoices",
    "overdue-invoices",
    "receivables",
    "payments",
    "quotation-conversion",
]
Format = Literal["json", "csv", "pdf"]
CellKind = Literal["text", "date", "month", "year", "count", "money", "percent"]
Cell = Decimal | date | int | str | None


class Column(BaseModel):
    label: str
    kind: CellKind


class Record(BaseModel):
    """What a row is about, so that a client can link to it."""

    type: Literal["invoice", "payment", "customer"]
    id: uuid.UUID


class Row(BaseModel):
    cells: list[Cell]
    record: Record | None = None


class Report(BaseModel):
    title: str
    # Whose figures these are, and for a ledger, which customer's.
    subject: str
    date_from: date | None
    date_to: date | None
    columns: list[Column]
    rows: list[Row]
    # In the same order as the columns. None where a total makes no sense.
    totals: list[Cell] | None = None
    note: str
