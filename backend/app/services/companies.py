from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company
from app.schemas.company import CompanySummary

PROFILE_FIELDS = {
    "logo_path": "Logo",
    "address": "Address",
    "phone": "Phone",
    "email": "Email",
    "ntn": "NTN",
    "strn": "STRN",
    "bank_details": "Bank details",
}


def list_companies(session: Session) -> list[CompanySummary]:
    companies = session.scalars(
        select(Company).where(Company.is_active).order_by(Company.name)
    ).all()
    return [
        CompanySummary(
            id=company.id,
            name=company.name,
            slug=company.slug,
            missing_details=[
                label for field, label in PROFILE_FIELDS.items() if not getattr(company, field)
            ],
        )
        for company in companies
    ]
