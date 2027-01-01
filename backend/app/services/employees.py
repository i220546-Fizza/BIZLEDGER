import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.errors import AppError
from app.models import AuthSession, Company, CompanyMember, Role, User
from app.schemas.employee import (
    EmployeeCreate,
    EmployeeRead,
    EmployeeUpdate,
    PasswordLinkRead,
    UserRead,
)
from app.services import access, audit, auth, email, passwords


def read(member: CompanyMember) -> EmployeeRead:
    return EmployeeRead(
        id=member.id,
        user_id=member.user_id,
        full_name=member.user.full_name,
        email=member.user.email,
        role_code=member.role_code,
        role_name=member.role.name,
        is_active=member.is_active,
        account_status=_account_status(member.user),
    )


def list_members(session: Session, company: Company) -> list[EmployeeRead]:
    members = session.scalars(
        select(CompanyMember)
        .join(CompanyMember.user)
        .where(CompanyMember.company_id == company.id)
        .options(joinedload(CompanyMember.user), joinedload(CompanyMember.role))
        .order_by(User.full_name, User.email)
    )
    return [read(member) for member in members]


def get_member(session: Session, company: Company, member_id: uuid.UUID) -> CompanyMember:
    member = session.scalar(
        select(CompanyMember).where(
            CompanyMember.id == member_id,
            # Without this, an id from another company would work here.
            CompanyMember.company_id == company.id,
        )
    )
    if member is None:
        raise AppError(404, "not_found", "Employee not found.")
    return member


def add_member(
    session: Session,
    settings: Settings,
    company: Company,
    data: EmployeeCreate,
    actor: User,
    ip: str,
) -> tuple[CompanyMember, PasswordLinkRead | None]:
    """Give a person a role in the company, creating their account if needed."""
    role = _get_role(session, data.role_code)
    user = auth.find_user(session, data.email)
    if user is None:
        user = User(
            id=uuid.uuid4(), email=auth.normalise_email(data.email), full_name=data.full_name
        )
        session.add(user)
        session.flush()
        is_new = True
    else:
        is_new = False
        already = session.scalar(
            select(CompanyMember.id).where(
                CompanyMember.company_id == company.id, CompanyMember.user_id == user.id
            )
        )
        if already:
            raise AppError(409, "already_member", "This person already belongs to the company.")
        if user.password_hash is None and not access.controls_account(session, actor, user):
            # Someone else still holds the link that sets this account's password.
            raise AppError(
                409,
                "account_not_ready",
                "This person has not set a password yet. Add them after they have signed in once.",
            )

        if access.is_unclaimed(session, user):
            # Registering does not prove that the email address is theirs.
            if data.registered_account is None:
                raise AppError(
                    409,
                    "registered_account",
                    f"{user.full_name} registered an account with this email on "
                    f"{user.created_at:%d %B %Y}. Anyone can type any email when they "
                    "register, so ask this person whether it was them.",
                )
            if data.registered_account == "replace":
                _take_back(session, user, data.full_name)
                is_new = True

    member = CompanyMember(
        id=uuid.uuid4(), company_id=company.id, user_id=user.id, role_code=role.code
    )
    session.add(member)
    session.flush()
    audit.record(
        session,
        "employee.added",
        subject=user.email,
        actor=actor,
        ip=ip,
        company_id=company.id,
        details={"role": role.name},
    )
    if not is_new:
        session.commit()
        return member, None
    return member, _issue_link(session, settings, user, may_see_link=True)


def _take_back(session: Session, user: User, full_name: str) -> None:
    """Shut out whoever registered the account, so that it can be invited afresh."""
    user.full_name = full_name
    user.password_hash = None
    user.recovery_code_hash = None
    session.execute(delete(AuthSession).where(AuthSession.user_id == user.id))


def update_member(
    session: Session,
    company: Company,
    member_id: uuid.UUID,
    data: EmployeeUpdate,
    actor: User,
    ip: str,
) -> CompanyMember:
    member = get_member(session, company, member_id)
    if member.user_id == actor.id:
        # Keeps a company from losing its last administrator by accident.
        raise AppError(409, "own_access", "You cannot change your own role or access.")
    if data.role_code is not None and data.role_code != member.role_code:
        old, new = member.role, _get_role(session, data.role_code)
        member.role = new
        audit.record(
            session,
            "employee.role_changed",
            subject=member.user.email,
            actor=actor,
            ip=ip,
            company_id=company.id,
            details={"role": {"from": old.name, "to": new.name}},
        )
    if data.is_active is not None and data.is_active != member.is_active:
        member.is_active = data.is_active
        audit.record(
            session,
            "employee.activated" if data.is_active else "employee.deactivated",
            subject=member.user.email,
            actor=actor,
            ip=ip,
            company_id=company.id,
        )
    session.commit()
    return member


def create_password_link(
    session: Session,
    settings: Settings,
    company: Company,
    member_id: uuid.UUID,
    actor: User,
    ip: str,
) -> PasswordLinkRead:
    user = get_member(session, company, member_id).user
    if not user.is_active:
        raise AppError(409, "account_inactive", "This account is deactivated.")
    may_see_link = access.controls_account(session, actor, user)
    if not may_see_link and not email.is_configured(settings):
        raise AppError(
            403,
            "account_shared",
            "This person also works in a company you do not manage. "
            "Ask a super admin to create the link.",
        )
    audit.record(
        session,
        "employee.password_link_created",
        subject=user.email,
        actor=actor,
        ip=ip,
        company_id=company.id,
    )
    return _issue_link(session, settings, user, may_see_link=may_see_link)


def list_users(session: Session) -> list[UserRead]:
    return [
        read_user(session, user) for user in session.scalars(select(User).order_by(User.full_name))
    ]


def read_user(session: Session, user: User) -> UserRead:
    return UserRead(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        is_super_admin=user.is_super_admin,
        status=_account_status(user),
        has_company=access.has_company(session, user),
    )


def set_user_active(
    session: Session, user_id: uuid.UUID, is_active: bool, actor: User, ip: str
) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise AppError(404, "not_found", "Account not found.")
    if user.id == actor.id:
        raise AppError(409, "own_access", "You cannot deactivate your own account.")
    if user.is_active != is_active:
        user.is_active = is_active
        if not is_active:
            # Otherwise old sessions would work again after reactivation.
            for row in session.scalars(select(AuthSession).where(AuthSession.user_id == user.id)):
                session.delete(row)
        audit.record(
            session,
            "account.activated" if is_active else "account.deactivated",
            subject=user.email,
            actor=actor,
            ip=ip,
        )
        session.commit()
    return user


def _issue_link(
    session: Session, settings: Settings, user: User, *, may_see_link: bool
) -> PasswordLinkRead:
    """Email the link. Show it to the administrator only when it was not emailed."""
    link = passwords.create_link(session, settings, user)
    session.commit()
    if email.is_configured(settings) and passwords.email_link(settings, user, link):
        return PasswordLinkRead(emailed=True, link=None)
    if not may_see_link:
        raise AppError(502, "email_failed", "The email could not be sent. Try again later.")
    return PasswordLinkRead(emailed=False, link=link)


def _get_role(session: Session, code: str) -> Role:
    role = session.get(Role, code)
    if role is None:
        raise AppError(400, "unknown_role", "Choose a role from the list.")
    return role


def _account_status(user: User) -> str:
    if not user.is_active:
        return "deactivated"
    return "active" if user.password_hash else "invited"
