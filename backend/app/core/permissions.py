from enum import StrEnum


class Perm(StrEnum):
    """What a role can allow inside one company.

    Which role has which permission is data, in role_permissions. A module that
    needs a new permission adds it here and in its migration.
    """

    COMPANY_VIEW = "company.view"
    COMPANY_EDIT = "company.edit"
    EMPLOYEES_VIEW = "employees.view"
    EMPLOYEES_MANAGE = "employees.manage"
    AUDIT_VIEW = "audit.view"
    CUSTOMERS_VIEW = "customers.view"
    CUSTOMERS_MANAGE = "customers.manage"
    PRODUCTS_VIEW = "products.view"
    PRODUCTS_MANAGE = "products.manage"
    INVOICES_VIEW = "invoices.view"
    INVOICES_CREATE = "invoices.create"
    INVOICES_APPROVE = "invoices.approve"
    SETTINGS_MANAGE = "settings.manage"
    QUOTATIONS_VIEW = "quotations.view"
    QUOTATIONS_MANAGE = "quotations.manage"
    PAYMENTS_VIEW = "payments.view"
    PAYMENTS_MANAGE = "payments.manage"
    EMAILS_SEND = "emails.send"
    REPORTS_VIEW = "reports.view"
