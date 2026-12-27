"""The email settings, queue and worker, against a mail server inside the test."""

import io
import socket
import ssl
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from email import message_from_bytes, policy
from email.message import EmailMessage
from ipaddress import ip_address

import pytest
from aiosmtpd.controller import Controller
from aiosmtpd.smtp import AuthResult
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from pydantic import SecretStr
from pypdf import PdfReader
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import EmailLog, EmailSettings
from app.services import emails
from app.services.smtp import DeliveryError, Mailbox, deliver
from tests.office import error

PASSWORD = "mailbox-password-1"


class MailServer:
    """Listens on this computer only, keeps what it gets, and answers as it is told."""

    def __init__(self, **options):
        self.messages, self.recipients, self.logins = [], [], []
        self.answer, self.refuse = "250 OK", {}
        with socket.create_server(("127.0.0.1", 0)) as free:
            self.port = free.getsockname()[1]
        self.controller = Controller(
            self, hostname="127.0.0.1", port=self.port, authenticator=self._login, **options
        )

    def _login(self, server, session, envelope, mechanism, data):
        self.logins.append((data.login.decode(), data.password.decode()))
        return AuthResult(success=data.password == PASSWORD.encode(), handled=False)

    async def handle_RCPT(self, server, session, envelope, address, options):
        if address in self.refuse:
            return self.refuse[address]
        envelope.rcpt_tos.append(address)
        return "250 OK"

    async def handle_DATA(self, server, session, envelope):
        if self.answer.startswith("250"):
            self.messages.append(message_from_bytes(envelope.content, policy=policy.default))
            self.recipients.append(envelope.rcpt_tos)
        return self.answer


@pytest.fixture
def mail():
    server = MailServer()
    server.controller.start()
    yield server
    server.controller.stop()


@pytest.fixture
def secure_mail(tmp_path, monkeypatch):
    """The same with STARTTLS, and a certificate that this process trusts."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ip_address("127.0.0.1"))]), critical=False
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    path = tmp_path / "mail.pem"
    path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        + certificate.public_bytes(serialization.Encoding.PEM)
    )
    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.load_cert_chain(path)
    monkeypatch.setenv("SSL_CERT_FILE", str(path))
    server = MailServer(tls_context=context, require_starttls=True)
    server.controller.start()
    yield server
    server.controller.stop()


def setup(server, **fields):
    return {
        "host": "127.0.0.1",
        "port": server.port,
        "security": "none",
        "from_name": "Everfine, Printers",
        "from_address": "billing@example.com",
    } | fields


def secure(server, **fields):
    return setup(server, security="starttls", username="billing", password=PASSWORD) | fields


def configure(office, content, status=200, **kwargs):
    return office.request("PUT", "settings/email", content, status=status, **kwargs).json()


def content(kind, record, **fields):
    return {
        "request_id": str(uuid.uuid4()),
        "document_type": kind,
        "document_id": record["id"],
        "to": ["buyer@example.com"],
        "subject": "Your document",
        "message": "Dear buyer,\nplease see the attached file. شکریہ",
    } | fields


def send(office, kind, record, status=202, headers=None, **fields):
    return office.post("emails", content(kind, record, **fields), status, headers=headers)


def work(office) -> int:
    """What the worker does until nothing is due."""
    done = 0
    while emails.send_next(office.world.session):
        done += 1
    return done


def make_due(office):
    session = office.world.session
    session.execute(text("UPDATE email_logs SET next_attempt_at = now() - interval '1 second'"))
    session.commit()


def log(office, email):
    return next(row for row in office.get("emails")["items"] if row["id"] == email["id"])


def test_sends_an_invoice_with_its_pdf(office, mail):
    configure(office, setup(mail))
    invoice = office.approved()
    draft = office.get(f"emails/draft?document_type=invoice&document_id={invoice['id']}")
    assert draft["is_set_up"] and invoice["number"] in draft["subject"]
    assert "Buyer Ltd" in draft["message"]

    email = send(office, "invoice", invoice, to=["buyer@example.com", "second@example.com"])
    assert (email["status"], mail.messages) == ("queued", [])
    assert work(office) == 1

    message = mail.messages[0]
    assert mail.recipients == [["buyer@example.com", "second@example.com"]]
    assert message["From"].addresses[0].display_name == "Everfine, Printers"
    assert message["Subject"] == "Your document"
    assert "شکریہ" in message.get_body().get_content()
    (attachment,) = message.iter_attachments()
    assert attachment.get_filename() == f"{invoice['number']}.pdf"
    pages = PdfReader(io.BytesIO(attachment.get_content())).pages
    assert invoice["number"] in pages[0].extract_text()
    sent = log(office, email)
    assert (sent["status"], sent["attempts"], sent["last_error"]) == ("sent", 1, None)
    invoice = office.get(f"invoices/{invoice['id']}")
    assert (invoice["status"], invoice["was_sent"]) == ("sent", True)


def test_sends_quotations_and_receipts(office, mail):
    configure(office, setup(mail))
    quoted = office.content(valid_until=str(office.today))
    quotation = office.post("quotations", quoted)
    send(office, "quotation", quotation, 409)
    quotation = office.post(f"quotations/{quotation['id']}/issue", {"version": 1}, 200)
    received = {
        "request_id": str(uuid.uuid4()),
        "customer_id": office.customer["id"],
        "paid_on": str(office.today),
        "method": "cash",
        "amount": "5",
        "allocations": [],
    }
    payment = office.post("payments", received)

    send(office, "quotation", quotation)
    send(office, "receipt", payment)
    assert work(office) == 2
    names = [next(m.iter_attachments()).get_filename() for m in mail.messages]
    assert names == ["QT-1.pdf", "RC-1.pdf"]


def test_the_same_request_sends_one_email(office, mail):
    configure(office, setup(mail))
    body = content("invoice", office.approved())
    assert office.post("emails", body, 202)["id"] == office.post("emails", body, 202)["id"]
    assert work(office) == 1


def test_needs_settings_and_a_final_document(office, mail):
    assert error(send(office, "invoice", office.approved(), 409)) == "email_not_set_up"
    configure(office, setup(mail))
    send(office, "invoice", office.draft(), 409)
    send(office, "receipt", office.approved(), 404)


@pytest.mark.parametrize(
    "fields",
    [
        {"to": []},
        {"to": ["not an address"]},
        {"to": ["a@example.com\nBcc: b@example.com"]},
        {"to": [f"a{n}@example.com" for n in range(6)]},
        {"subject": "Hello\r\nBcc: b@example.com"},
        {"subject": "  "},
        {"message": ""},
    ],
)
def test_invalid_emails_are_refused(office, mail, fields):
    configure(office, setup(mail))
    send(office, "invoice", office.approved(), 422, **fields)


def test_temporary_failures_are_retried_and_then_stop(office, mail):
    configure(office, setup(mail))
    invoice = office.approved()
    email = send(office, "invoice", invoice)
    mail.answer = "451 Try later"

    for attempt, minutes in enumerate(emails.RETRY_MINUTES, start=1):
        assert work(office) == 1
        waiting = log(office, email)
        assert (waiting["status"], waiting["attempts"]) == ("queued", attempt)
        wait = datetime.fromisoformat(waiting["next_attempt_at"]) - datetime.now(UTC)
        assert timedelta(minutes=minutes - 0.5) < wait <= timedelta(minutes=minutes)
        make_due(office)
    assert work(office) == 1
    failed = log(office, email)
    assert (failed["status"], failed["attempts"]) == ("failed", 4)
    assert "451" in failed["last_error"]
    assert office.get(f"invoices/{invoice['id']}")["was_sent"] is False

    mail.answer = "250 OK"
    assert office.post(f"emails/{email['id']}/retry", status=202)["status"] == "queued"
    office.post(f"emails/{email['id']}/retry", status=409)
    assert work(office) == 1
    assert log(office, email)["status"] == "sent"


def test_permanent_failures_wait_for_a_person(office, mail):
    configure(office, setup(mail))
    email = send(office, "invoice", office.approved())
    mail.refuse = {"buyer@example.com": "550 No such user"}
    work(office)
    failed = log(office, email)
    assert (failed["status"], failed["attempts"]) == ("failed", 1)
    assert "refused the recipient" in failed["last_error"]


def test_one_refused_address_is_named(office, mail):
    configure(office, setup(mail))
    mail.refuse = {"gone@example.com": "550 No such user"}
    to = ["buyer@example.com", "gone@example.com"]
    email = send(office, "invoice", office.approved(), to=to)
    work(office)
    sent = log(office, email)
    assert (sent["status"], sent["last_error"]) == ("sent", "Refused for: gone@example.com")


def test_unreachable_server_is_a_temporary_failure(office):
    # This server is never started.
    configure(office, setup(MailServer()))
    email = send(office, "invoice", office.approved())
    work(office)
    assert log(office, email)["last_error"] == "The mail server could not be reached."
    assert log(office, email)["status"] == "queued"


def test_interrupted_sending_is_not_repeated(office, mail):
    configure(office, setup(mail))
    email = send(office, "invoice", office.approved())
    session = office.world.session
    session.execute(text("UPDATE email_logs SET status = 'sending', attempts = 1"))
    session.commit()
    make_due(office)
    assert work(office) == 0
    assert log(office, email)["status"] == "failed"
    assert "may have arrived" in log(office, email)["last_error"]
    assert mail.messages == []


def test_document_cancelled_while_waiting_is_not_sent(office, mail):
    configure(office, setup(mail))
    invoice = office.approved()
    email = send(office, "invoice", invoice)
    office.act(invoice, "cancel", reason="Mistake")
    work(office)
    assert (log(office, email)["status"], mail.messages) == ("failed", [])


def test_password_is_encrypted_and_never_returned(office, secure_mail):
    answer = configure(office, secure(secure_mail))
    assert answer["settings"]["has_password"] is True
    assert PASSWORD not in str(answer) + str(office.get("settings/email"))
    assert PASSWORD not in str(office.get("audit-logs"))
    row = office.world.session.scalars(select(EmailSettings)).one()
    assert PASSWORD not in row.password_encrypted

    # A blank password keeps the saved one, which then works over STARTTLS.
    configure(office, secure(secure_mail, password=None, from_name="New name"))
    result = office.post("settings/email/test", status=200)
    assert result == {"ok": True, "sent_to": "admin@example.com", "error": None}
    assert secure_mail.logins == [("billing", PASSWORD)]


def test_wrong_password_is_explained(office, secure_mail):
    configure(office, secure(secure_mail, password="wrong"))
    result = office.post("settings/email/test", status=200)
    assert result["ok"] is False and "username and password" in result["error"]


def test_untrusted_certificate_gets_no_password(office, secure_mail, monkeypatch):
    monkeypatch.delenv("SSL_CERT_FILE")
    configure(office, secure(secure_mail))
    assert "certificate" in office.post("settings/email/test", status=200)["error"]
    assert secure_mail.logins == []


@pytest.mark.parametrize(
    "change", [{"host": "evil.example.com"}, {"port": 2525}, {"username": "x"}, {"security": "ssl"}]
)
def test_saved_password_cannot_be_sent_elsewhere(office, secure_mail, change):
    configure(office, secure(secure_mail))
    moved = secure(secure_mail, password=None) | change
    assert error(configure(office, moved, 422)) == "password_needed"


def test_settings_are_checked(office, mail, monkeypatch):
    assert error(configure(office, secure(mail, security="none"), 422)) == "insecure"
    configure(office, setup(mail, host="https://smtp.example.com"), 422)
    configure(office, setup(mail, from_name="A\nBcc: x@example.com"), 422)
    monkeypatch.setattr(get_settings(), "environment", "production")
    assert error(configure(office, setup(mail), 422)) == "invalid_port"
    monkeypatch.undo()
    monkeypatch.setattr(get_settings(), "encryption_key", SecretStr(""))
    assert error(configure(office, secure(mail), 409)) == "no_encryption_key"
    assert office.get("settings/email") == {"can_save_password": False, "settings": None}


def test_production_does_not_reach_into_its_own_network(office, mail, monkeypatch):
    """Otherwise the form could be used to look for other machines beside the server."""
    configure(office, setup(mail, host="localhost"))
    monkeypatch.setattr(get_settings(), "environment", "production")
    result = office.post("settings/email/test", status=200)
    assert "private address" in result["error"]
    assert mail.messages == []

    monkeypatch.setattr(get_settings(), "allow_private_mail_servers", True)
    assert office.post("settings/email/test", status=200)["ok"]


@pytest.mark.parametrize(
    "addresses",
    [
        ["10.0.0.5"],
        ["172.18.0.2"],
        ["192.168.1.1"],
        ["169.254.169.254"],
        ["::1"],
        ["::ffff:127.0.0.1"],
        ["fd00::1"],
        ["93.184.215.14", "127.0.0.1"],
    ],
)
def test_private_addresses_are_never_connected_to(addresses, monkeypatch):
    found = [(None, None, None, "", (address, 587)) for address in addresses]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: found)
    monkeypatch.setattr(socket, "create_connection", lambda *args: pytest.fail("Connected"))
    for security in ("ssl", "starttls"):
        with pytest.raises(DeliveryError, match="private address"):
            deliver(Mailbox("mail.example.com", 587, security, public_only=True), EmailMessage())


def test_public_server_is_reached_at_the_address_that_was_checked(secure_mail, monkeypatch):
    used = []
    public = [(None, None, None, "", ("93.184.215.14", 587))]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: public)

    def to_test_server(address, timeout):
        used.append(address[0])
        connection = socket.socket()
        connection.settimeout(timeout)
        connection.connect(("127.0.0.1", secure_mail.port))
        return connection

    monkeypatch.setattr(socket, "create_connection", to_test_server)
    message = EmailMessage()
    message["From"], message["To"] = "a@example.com", "b@example.com"
    mailbox = Mailbox("localhost", 587, "starttls", "billing", PASSWORD, public_only=True)
    deliver(mailbox, message)
    assert used == ["93.184.215.14"]
    assert len(secure_mail.messages) == 1

    # The certificate is for "localhost", so any other name is refused.
    with pytest.raises(DeliveryError):
        deliver(replace(mailbox, host="mail.example.com"), message)


def test_changed_encryption_key_is_explained(office, secure_mail, monkeypatch):
    configure(office, secure(secure_mail))
    monkeypatch.setattr(get_settings(), "encryption_key", SecretStr("another-key-" * 4))
    assert "Enter it again" in office.post("settings/email/test", status=200)["error"]


def test_removing_the_settings_stops_sending(office, mail):
    configure(office, setup(mail))
    email = send(office, "invoice", office.approved())
    office.request("DELETE", "settings/email", status=204)
    work(office)
    assert log(office, email)["last_error"] == "Email is not set up for this company."


def test_each_company_uses_its_own_mailbox(office, mail):
    configure(office, setup(mail))
    owner = office.world.super_admin()
    other = f"/api/v1/companies/{office.world.hashir.id}"
    response = office.world.client.get(f"{other}/settings/email", headers=owner)
    assert response.json()["settings"] is None


@pytest.mark.parametrize("role", ["manager", "accountant", "sales", "viewer"])
def test_what_each_role_can_do(office, mail, role):
    headers = office.world.person(f"{role}@example.com", office.company, role)
    configure(office, setup(mail), 403, headers=headers)
    office.request("GET", "settings/email", status=403, headers=headers)
    configure(office, setup(mail))
    may_send = 202 if role != "viewer" else 403
    send(office, "invoice", office.approved(), may_send, headers=headers)


def test_waiting_email_is_locked_while_another_worker_has_it(office, mail):
    configure(office, setup(mail))
    first, second = (send(office, "invoice", office.approved()) for _ in range(2))
    with Session(office.world.session.get_bind()) as other:
        other.scalar(
            select(EmailLog).where(EmailLog.id == uuid.UUID(first["id"])).with_for_update()
        )
        assert work(office) == 1
    assert log(office, second)["status"] == "sent"
    assert log(office, first)["status"] == "queued"
