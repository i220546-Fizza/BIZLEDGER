"""Hands one message to a mail server, and says in plain words what went wrong."""

import ipaddress
import smtplib
import socket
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
    # For servers chosen in the app: refuse addresses inside our own network.
    public_only: bool = False


class DeliveryError(Exception):
    """The text is safe to show. It never contains what the server answered."""

    def __init__(self, text: str, *, temporary: bool = False) -> None:
        super().__init__(text)
        self.text = text
        # Trying again later may work, and cannot deliver the message twice.
        self.temporary = temporary


class _BlockedAddressError(Exception):
    pass


def _open_public(host: str, port: int, timeout: float) -> socket.socket:
    """Connect to a server on the internet, never to one inside the server's own network.

    The checked address is the one used, so a name cannot change its answer in between.
    """
    addresses = {info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    if not all(ipaddress.ip_address(address).is_global for address in addresses):
        raise _BlockedAddressError
    error: OSError | None = None
    for address in sorted(addresses, key=lambda value: ":" in value):
        try:
            return socket.create_connection((address, port), timeout)
        except OSError as exc:
            error = exc
    raise error or OSError("No address found")


class _PublicSMTP(smtplib.SMTP):
    def _get_socket(self, host, port, timeout):
        return _open_public(host, port, timeout)


class _PublicSMTPSSL(smtplib.SMTP_SSL):
    def _get_socket(self, host, port, timeout):
        # The certificate is still checked against the name, not the address.
        plain = _open_public(host, port, timeout)
        return self.context.wrap_socket(plain, server_hostname=host)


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
    plain, encrypted = (
        (_PublicSMTP, _PublicSMTPSSL) if mailbox.public_only else (smtplib.SMTP, smtplib.SMTP_SSL)
    )
    server = None
    try:
        if mailbox.security == "ssl":
            server = encrypted(mailbox.host, mailbox.port, timeout=TIMEOUT_SECONDS, context=context)
        else:
            server = plain(mailbox.host, mailbox.port, timeout=TIMEOUT_SECONDS)
        if mailbox.security == "starttls":
            server.starttls(context=context)
        if mailbox.username:
            server.login(mailbox.username, mailbox.password)
        return server
    except Exception as exc:
        if server is not None:
            server.close()
        if isinstance(exc, _BlockedAddressError):
            raise DeliveryError(
                "Use a mail server on the internet, not a private address."
            ) from None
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
