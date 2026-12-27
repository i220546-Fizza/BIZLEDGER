"""Import every model here so Alembic sees it."""

from app.models.access import CompanyMember, Permission, Role, RolePermission
from app.models.audit import AuditLog
from app.models.auth import AuthSession, PasswordToken, RateLimit
from app.models.company import Company
from app.models.customer import Customer
from app.models.email import EmailLog, EmailSettings
from app.models.invoice import CreditNote, CreditNoteItem, Invoice, InvoiceItem
from app.models.payment import Payment, PaymentAllocation
from app.models.product import Category, Product
from app.models.quotation import Quotation, QuotationItem
from app.models.settings import CompanySettings, DocumentSequence, TaxRate
from app.models.user import User

__all__ = [
    "AuditLog",
    "AuthSession",
    "Category",
    "Company",
    "CompanyMember",
    "CompanySettings",
    "CreditNote",
    "CreditNoteItem",
    "Customer",
    "DocumentSequence",
    "EmailLog",
    "EmailSettings",
    "Invoice",
    "InvoiceItem",
    "PasswordToken",
    "Payment",
    "PaymentAllocation",
    "Permission",
    "Product",
    "Quotation",
    "QuotationItem",
    "RateLimit",
    "Role",
    "RolePermission",
    "TaxRate",
    "User",
]
