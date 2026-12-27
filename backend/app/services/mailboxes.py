"""The mailbox each company sends from."""

from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from sqlalchemy.orm import Session

from app.core import crypto
from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Company, EmailSettings, User
from app.schemas.email import EmailSettingsRead, EmailSettingsWrite, EmailSetup, TestResult
from app.services import audit, rate_limit
from app.services.smtp import DeliveryError, Mailbox, deliver

# In production only these, so the form cannot be used to reach other services.
MAIL_PORTS = {25, 465, 587, 2525}
# A change to one of these sends the password somewhere else.
PASSWORD_GOES_TO = ("host", "port", "security", "username")


def read(session: Session, company: Company) -> EmailSetup:
    row = session.get(EmailSettings, company.id)
    return EmailSetup(
        can_save_password=crypto.can_encrypt(),
        settings=EmailSettingsRead(
            host=row.host,
            port=row.port,
            security=row.security,
            username=row.username,
            has_password=row.password_encrypted is not None,
            from_name=row.from_name,
            from_address=row.from_address,
        )
        if row
        else None,
    )


def update(
    session: Session, company: Company, data: EmailSettingsWrite, actor: User, ip: str
) -> EmailSetup:
    if get_settings().is_production and data.port not in MAIL_PORTS:
        raise AppError(422, "invalid_port", "Use port 25, 465, 587 or 2525.")
    if data.username and data.security == "none":
        raise AppError(
            422, "insecure", "Choose STARTTLS or SSL, so that the password is sent encrypted."
        )
    row = session.get(EmailSettings, company.id, with_for_update=True)
    is_new = row is None
    if row is None:
        row = EmailSettings(company_id=company.id)
        session.add(row)

    values = data.model_dump(exclude={"password"})
    moved = any(getattr(row, field) != values[field] for field in PASSWORD_GOES_TO)
    changes = audit.apply_changes(row, values)
    if not data.username:
        row.password_encrypted = None
    elif data.password is not None:
        if not crypto.can_encrypt():
            raise AppError(
                409, "no_encryption_key", "Set ENCRYPTION_KEY on the server first (see the README)."
            )
        row.password_encrypted = crypto.encrypt(data.password.get_secret_value())
        changes |= {"password": "changed"}
    elif row.password_encrypted is None or moved:
        # Otherwise someone could point a saved password at a server of their own.
        raise AppError(422, "password_needed", "Enter the mailbox's password.")
    if changes:
        action = "email_settings.added" if is_new else "email_settings.updated"
        _record(session, action, company, actor, ip, changes)
    session.commit()
    return read(session, company)


def remove(session: Session, company: Company, actor: User, ip: str) -> None:
    row = session.get(EmailSettings, company.id)
    if row is not None:
        session.delete(row)
        _record(session, "email_settings.removed", company, actor, ip, {})
        session.commit()


def _record(
    session: Session, action: str, company: Company, actor: User, ip: str, details: dict
) -> None:
    audit.record(
        session,
        action,
        subject=company.name,
        actor=actor,
        ip=ip,
        company_id=company.id,
        details=details,
    )


def send_test(session: Session, company: Company, actor: User) -> TestResult:
    """Send a short email to the person who asked, never to anyone else."""
    rate_limit.check(session, f"email-test:{actor.id}", limit=10, minutes=15)
    subject = f"Test email from {company.name}"
    body = "This is a test. The email settings in BizLedger work."
    try:
        deliver_from(session, company, [actor.email], subject, body)
    except DeliveryError as exc:
        return TestResult(ok=False, sent_to=actor.email, error=exc.text)
    return TestResult(ok=True, sent_to=actor.email)


def deliver_from(
    session: Session,
    company: Company,
    to: list[str],
    subject: str,
    body: str,
    attachment: tuple[str, bytes] | None = None,
) -> list[str]:
    """Send now from the company's mailbox. The attachment is a file name and a PDF."""
    row = session.get(EmailSettings, company.id, populate_existing=True)
    if row is None:
        raise DeliveryError("Email is not set up for this company.")
    password = crypto.decrypt(row.password_encrypted) if row.password_encrypted else ""
    if password is None:
        raise DeliveryError("The saved password can no longer be read. Enter it again in Settings.")

    message = EmailMessage()
    message["From"] = formataddr((row.from_name, row.from_address))
    message["To"] = ", ".join(to)
    message["Subject"] = subject
    message["Date"] = formatdate()
    message["Message-ID"] = make_msgid(domain=row.from_address.rpartition("@")[2])
    message.set_content(body)
    if attachment is not None:
        name, content = attachment
        message.add_attachment(content, maintype="application", subtype="pdf", filename=name)
    settings = get_settings()
    mailbox = Mailbox(
        row.host,
        row.port,
        row.security,
        row.username or "",
        password,
        public_only=settings.is_production and not settings.allow_private_mail_servers,
    )
    # No transaction stays open while a slow mail server answers.
    session.commit()
    return deliver(mailbox, message)
