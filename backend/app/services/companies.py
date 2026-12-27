import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.permissions import Perm
from app.models import Company, Invoice, User
from app.schemas.company import CompanyRead, CompanySummary, CompanyUpdate
from app.services import access, audit, logos

# CNIC is left out: it is on Everfine's invoice but not every company needs it.
EXPECTED_DETAILS = {
    "logo_path": "Logo",
    "address": "Address",
    "phone": "Phone",
    "email": "Email",
    "ntn": "NTN",
    "strn": "STRN",
    "bank_details": "Bank details",
}


def list_for_user(session: Session, user: User) -> list[CompanySummary]:
    return [
        CompanySummary(
            id=company.id,
            name=company.name,
            slug=company.slug,
            is_active=company.is_active,
            role=role,
            permissions=sorted(permissions),
            missing_details=[
                label for field, label in EXPECTED_DETAILS.items() if not getattr(company, field)
            ],
        )
        for company, role, permissions in access.list_company_access(session, user)
    ]


def read(company: Company, permissions: frozenset[Perm]) -> CompanyRead:
    return CompanyRead(
        **{name: getattr(company, name) for name in CompanyUpdate.model_fields},
        id=company.id,
        slug=company.slug,
        is_active=company.is_active,
        # Changes with every upload, so a browser never shows an old logo.
        logo_version=company.logo_path and company.logo_path.rsplit("/", 1)[-1],
        permissions=sorted(permissions),
    )


def create(session: Session, name: str, actor: User, ip: str) -> Company:
    if session.scalar(select(Company.id).where(Company.name == name)):
        raise AppError(409, "duplicate_name", "A company with this name already exists.")
    company = Company(id=uuid.uuid4(), name=name, slug=_unique_slug(session, name))
    session.add(company)
    session.flush()
    audit.record(
        session, "company.created", subject=name, actor=actor, ip=ip, company_id=company.id
    )
    session.commit()
    return company


def update(session: Session, company: Company, data: CompanyUpdate, actor: User, ip: str) -> None:
    changes = audit.apply_changes(company, data.model_dump(exclude_unset=True))
    if not changes:
        return
    audit.record(
        session,
        "company.updated",
        subject=company.name,
        actor=actor,
        ip=ip,
        company_id=company.id,
        details=changes,
    )
    session.commit()


def set_active(session: Session, company: Company, is_active: bool, actor: User, ip: str) -> None:
    if company.is_active == is_active:
        return
    company.is_active = is_active
    audit.record(
        session,
        "company.activated" if is_active else "company.deactivated",
        subject=company.name,
        actor=actor,
        ip=ip,
        company_id=company.id,
    )
    session.commit()


def set_logo(session: Session, company: Company, content: bytes, actor: User, ip: str) -> None:
    old_path, company.logo_path = company.logo_path, logos.save(company.id, content)
    audit.record(
        session,
        "company.logo_changed",
        subject=company.name,
        actor=actor,
        ip=ip,
        company_id=company.id,
    )
    try:
        session.commit()
    except Exception:
        logos.remove(company.logo_path)
        raise
    _discard_logo(session, company, old_path)


def remove_logo(session: Session, company: Company, actor: User, ip: str) -> None:
    if company.logo_path is None:
        return
    old_path, company.logo_path = company.logo_path, None
    audit.record(
        session,
        "company.logo_removed",
        subject=company.name,
        actor=actor,
        ip=ip,
        company_id=company.id,
    )
    session.commit()
    _discard_logo(session, company, old_path)


def _discard_logo(session: Session, company: Company, path: str | None) -> None:
    """Delete an old logo file, unless an approved invoice still prints it."""
    used = select(Invoice.id).where(
        Invoice.company_id == company.id, Invoice.seller["logo_path"].astext == path
    )
    if path is not None and not session.scalar(used.limit(1)):
        logos.remove(path)


def _unique_slug(session: Session, name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "company"
    slug, number = base, 2
    while session.scalar(select(Company.id).where(Company.slug == slug)):
        slug, number = f"{base}-{number}", number + 1
    return slug
