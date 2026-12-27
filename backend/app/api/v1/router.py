from fastapi import APIRouter

from app.api.v1.endpoints import (
    audit,
    auth,
    companies,
    customers,
    dashboard,
    emails,
    employees,
    health,
    invoices,
    payments,
    products,
    quotations,
    reports,
    settings,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(companies.router)
api_router.include_router(employees.router)
api_router.include_router(audit.router)
api_router.include_router(customers.router)
api_router.include_router(products.router)
api_router.include_router(settings.router)
api_router.include_router(invoices.router)
api_router.include_router(quotations.router)
api_router.include_router(payments.router)
api_router.include_router(emails.router)
api_router.include_router(reports.router)
api_router.include_router(dashboard.router)
