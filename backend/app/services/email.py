"""System email, for password links. Company mailboxes are in mailboxes.py."""

import logging
from email.message import EmailMessage

from app.core.config import Settings
from app.services.smtp import DeliveryError, Mailbox, deliver

logger = logging.getLogger("bizledger")


def is_configured(settings: Settings) -> bool:
    return bool(settings.smtp_host)


def send(settings: Settings, to: str, subject: str, body: str) -> bool:
    """Send a plain text email. Returns False, after logging, when it fails."""
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    mailbox = Mailbox(
        host=settings.smtp_host,
        port=settings.smtp_port,
        security=settings.smtp_security,
        username=settings.smtp_username,
        password=settings.smtp_password.get_secret_value(),
    )
    try:
        deliver(mailbox, message)
    except DeliveryError as exc:
        # Not the message: its body holds a password link.
        logger.error("Email could not be sent: %s", exc.text)
        return False
    return True
