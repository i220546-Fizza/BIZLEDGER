"""Hands one message to a mail server, and says in plain words what went wrong."""

import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage

TIMEOUT_SECONDS = 20


@dataclass(frozen=True)
class Mailbox:
    host: str
    port: int
    security: str
    username: str = ""
    password: str = field(default="", repr=False)


class DeliveryError(Exception):
    """The text is safe to show. It never contains what the server answered."""

    def __init__(self, text: str, *, temporary: bool = False) -> None:
        super().__init__(text)
        self.text = text
        # Trying again later may work, and cannot deliver the message twice.
        self.temporary = temporary


def deliver(mailbox: Mailbox, message: EmailMessage) -> list[str]:
    """Send, and return the addresses the server refused while accepting others."""
    server = _connect(mailbox)
    try:
        return list(server.send_message(message))
    except smtplib.SMTPRecipientsRefused as exc:
        temporary = all(code < 500 for code, _ in exc.recipients.values())
        raise DeliveryError(
            "The mail server refused the recipient's address.", temporary=temporary
        ) from None
    except smtplib.SMTPResponseException as exc:
        raise DeliveryError(
            f"The mail server refused the message (code {exc.smtp_code}).",
            temporary=400 <= exc.smtp_code < 500,
        ) from None
    except (OSError, smtplib.SMTPException):
        raise DeliveryError(
            "The connection was lost while sending. The email may have arrived, "
            "so check before you send it again."
        ) from None
    finally:
        try:
            server.quit()
        except (OSError, smtplib.SMTPException):
            server.close()


def _connect(mailbox: Mailbox) -> smtplib.SMTP:
    context = ssl.create_default_context()
    server = None
    try:
        if mailbox.security == "ssl":
            server = smtplib.SMTP_SSL(
                mailbox.host, mailbox.port, timeout=TIMEOUT_SECONDS, context=context
            )
        else:
            server = smtplib.SMTP(mailbox.host, mailbox.port, timeout=TIMEOUT_SECONDS)
        if mailbox.security == "starttls":
            server.starttls(context=context)
        if mailbox.username:
            server.login(mailbox.username, mailbox.password)
        return server
    except Exception as exc:
        if server is not None:
            server.close()
        if isinstance(exc, OSError | smtplib.SMTPException | UnicodeError):
            raise _explain_connection(exc) from None
        raise


def _explain_connection(exc: Exception) -> DeliveryError:
    match exc:
        case smtplib.SMTPAuthenticationError():
            return DeliveryError("The mail server did not accept the username and password.")
        case ssl.SSLCertVerificationError():
            return DeliveryError("The mail server's security certificate could not be verified.")
        case ssl.SSLError() | smtplib.SMTPNotSupportedError():
            return DeliveryError("The mail server does not support this port and security setting.")
        case UnicodeError():
            return DeliveryError("The mail server's name or the password has unsupported letters.")
        case smtplib.SMTPResponseException(smtp_code=code) if code >= 500:
            return DeliveryError(f"The mail server refused the connection (code {code}).")
        case _:
            return DeliveryError("The mail server could not be reached.", temporary=True)
