import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from app.schemas.invoice import InvoiceSummary
from app.schemas.payment import PaymentSummary


class MonthSales(BaseModel):
    month: date
    amount: Decimal


class CustomerSales(BaseModel):
    company_id: uuid.UUID
    customer_id: uuid.UUID
    name: str
    amount: Decimal


class RecentInvoice(InvoiceSummary):
    company_id: uuid.UUID
    company_name: str


class RecentPayment(PaymentSummary):
    company_id: uuid.UUID
    company_name: str


class QuotationCounts(BaseModel):
    """Drafts are left out."""

    issued: int
    # Still waiting for an answer.
    open: int
    # Including those already converted to an invoice.
    accepted: int
    rejected: int
    expired: int


class DashboardRead(BaseModel):
    """Approved invoices only. Cancelled ones are left out and credit notes taken off."""

    # Without sales tax.
    total_sales: Decimal
    # With sales tax: what customers still owe.
    outstanding: Decimal
    invoices: int
    paid: int
    partially_paid: int
    unpaid: int
    # Nothing left to pay because credit notes took it all back.
    credited: int
    # Also counted as unpaid or partially paid.
    overdue: int
    quotations: QuotationCounts
    months: list[MonthSales]
    top_customers: list[CustomerSales]
    recent_invoices: list[RecentInvoice]
    recent_payments: list[RecentPayment]
