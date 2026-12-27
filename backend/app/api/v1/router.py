from fastapi import APIRouter

from app.api.v1.endpoints import audit, auth, companies, customers, employees, health, products

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(companies.router)
api_router.include_router(employees.router)
api_router.include_router(audit.router)
api_router.include_router(customers.router)
api_router.include_router(products.router)
