"""Company membership and permissions. The one place that decides access."""

import uuid
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import Perm
from app.models import Company, CompanyMember, Role, RolePermission, User

ALL_PERMISSIONS = frozenset(Perm)


def find_company_access(
    session: Session, user: User, company_id: uuid.UUID
) -> tuple[Company, frozenset[Perm]] | None:
    """Return the company and what the user may do there, or None for no access."""
    company = session.get(Company, company_id)
    if company is None:
        return None
    if user.is_super_admin:
        return company, ALL_PERMISSIONS
    if not company.is_active:
        return None
    role_code = session.scalar(
        select(CompanyMember.role_code).where(
            CompanyMember.company_id == company_id,
            CompanyMember.user_id == user.id,
            CompanyMember.is_active,
        )
    )
    if role_code is None:
        return None
    return company, _permissions_by_role(session)[role_code]


def list_company_access(session: Session, user: User) -> list[tuple[Company, str, frozenset[Perm]]]:
    """Every company the user can open, with their role name and permissions."""
    if user.is_super_admin:
        companies = session.scalars(select(Company).order_by(Company.name))
        return [(company, "Super Admin", ALL_PERMISSIONS) for company in companies]
    rows = session.execute(
        select(Company, Role)
        .join(CompanyMember, CompanyMember.company_id == Company.id)
        .join(Role, Role.code == CompanyMember.role_code)
        .where(CompanyMember.user_id == user.id, CompanyMember.is_active, Company.is_active)
        .order_by(Company.name)
    ).all()
    permissions = _permissions_by_role(session)
    return [(company, role.name, permissions[role.code]) for company, role in rows]


def controls_account(session: Session, actor: User, target: User) -> bool:
    """Whether the actor may be handed a link that sets the target's password.

    Such a link gives full use of the account, so an administrator of one company
    must not get it for someone who also works in a company they do not manage.
    """
    if actor.is_super_admin:
        return True
    if target.is_super_admin:
        return False
    company_ids = session.scalars(
        select(CompanyMember.company_id).where(CompanyMember.user_id == target.id)
    ).all()
    for company_id in company_ids:
        found = find_company_access(session, actor, company_id)
        if found is None or Perm.EMPLOYEES_MANAGE not in found[1]:
            return False
    return bool(company_ids)


def has_company(session: Session, user: User) -> bool:
    member = select(CompanyMember.id).where(CompanyMember.user_id == user.id).limit(1)
    return user.is_super_admin or session.scalar(member) is not None


def is_unclaimed(session: Session, user: User) -> bool:
    """Whether the account was only registered, and no administrator has vouched for it."""
    return user.password_hash is not None and not has_company(session, user)


def _permissions_by_role(session: Session) -> dict[str, frozenset[Perm]]:
    grouped: defaultdict[str, set[Perm]] = defaultdict(set)
    for row in session.scalars(select(RolePermission)):
        grouped[row.role_code].add(Perm(row.permission_code))
    return defaultdict(frozenset, {code: frozenset(perms) for code, perms in grouped.items()})
