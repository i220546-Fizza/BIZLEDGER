"""Quotation drafts, issuing, the customer's answer, conversion and PDFs."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from pypdf import PdfReader
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core.config import get_settings
from tests.office import LINE, Office, error


class Desk:
    """Quotation calls on top of the office."""

    def __init__(self, office: Office):
        self.office = office
        self.today = office.today

    def content(self, **fields):
        return self.office.content(valid_until=str(self.today + timedelta(days=15))) | fields

    def draft(self, **fields):
        return self.office.post("quotations", self.content(**fields))

    def act(self, quotation, action, status=200, headers=None, **body):
        path = f"quotations/{quotation['id']}/{action}"
        body = {"version": quotation["version"]} | body
        return self.office.post(path, body, status, headers=headers)

    def issued(self, **fields):
        return self.act(self.draft(**fields), "issue")

    def accept(self, quotation, **fields):
        return self.act(quotation, "accept", **({"accepted_on": str(self.today)} | fields))

    def accepted(self, **fields):
        return self.accept(self.issued(**fields))

    def read(self, quotation):
        return self.office.get(f"quotations/{quotation['id']}")


@pytest.fixture
def desk(office):
    return Desk(office)


@pytest.fixture
def later(desk, monkeypatch):
    """Move the business date forward."""

    def move(days):
        date = desk.today + timedelta(days=days)
        monkeypatch.setattr(type(get_settings()), "today", lambda self: date)
        return date

    return move


# --- Drafts and issuing ------------------------------------------------------


def test_draft_totals_match_the_preview(desk, office):
    items = [LINE | {"discount": "100"}, LINE | {"tax_category": "exempt"}]
    draft = desk.draft(items=items, terms="Half in advance", notes="Two colours")
    amounts = {"kind": "sales_tax", "issue_date": str(desk.today), "items": items}
    preview = office.post("quotations/calculate", amounts, 200)

    assert (draft["status"], draft["number"], draft["is_final"]) == ("draft", None, False)
    assert (draft["terms"], draft["notes"]) == ("Half in advance", "Two colours")
    assert (draft["tax_total"], draft["total"]) == ("90.00", "1990.00")
    assert (preview["tax_total"], preview["total"]) == ("90.00", "1990.00")


@pytest.mark.parametrize(
    "fields",
    [
        {"items": []},
        {"valid_until": "2001-01-01"},
        {"valid_until": None},
        {"total": "1"},
        {"status": "accepted"},
        {"notes": "line\n" * 30},
        {"terms": "x" * 2001},
    ],
)
def test_invalid_content_is_refused(desk, office, fields):
    office.post("quotations", desk.content() | fields, 422)


def test_edit_and_delete_only_while_a_draft(desk, office):
    draft = desk.draft()
    path = f"quotations/{draft['id']}"
    body = desk.content(kind="non_tax", version=1)
    changed = office.request("PUT", path, body).json()
    assert (changed["total"], changed["version"]) == ("1000.00", 2)
    assert error(office.request("PUT", path, body, status=409).json()) == "version_conflict"

    issued = desk.act(changed, "issue")
    body["version"] = issued["version"]
    assert error(office.request("PUT", path, body, status=409).json()) == "wrong_status"
    office.request("DELETE", path, status=409)

    other = desk.draft()
    office.request("DELETE", f"quotations/{other['id']}", status=204)
    office.request("GET", f"quotations/{other['id']}", status=404)


def test_issued_quotation_has_its_own_number_and_keeps_its_details(desk, office):
    office.approved()
    first, second = desk.issued(), desk.issued()
    assert (first["status"], first["number"], second["number"]) == ("sent", "QT-1", "QT-2")

    session = office.world.session
    session.execute(text("UPDATE customers SET business_name = 'Renamed'"))
    session.commit()
    assert desk.read(first)["buyer"]["name"] == "Buyer Ltd"


def test_expired_draft_and_changed_tax_cannot_be_issued(desk, office, later):
    draft = desk.draft()
    office.add_rate("20", str(desk.today))
    assert error(desk.act(draft, "issue", 409)) == "totals_changed"
    shown = desk.read(draft)
    assert (shown["status"], shown["total"]) == ("draft", "1200.00")

    later(16)
    assert error(desk.act(shown, "issue", 409)) == "already_expired"
    assert desk.read(draft)["number"] is None


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE quotations SET total = total + 1, subtotal = subtotal + 1",
        "UPDATE quotations SET valid_until = valid_until + 1",
        "UPDATE quotation_items SET description = 'Other'",
        "DELETE FROM quotation_items",
        "DELETE FROM quotations",
    ],
)
def test_database_protects_issued_quotations(desk, office, statement):
    desk.issued()
    with pytest.raises(DBAPIError, match="issued quotation"):
        office.world.session.execute(text(statement))
    office.world.session.rollback()


# --- The customer's answer ---------------------------------------------------


def test_accept_reopen_and_reject(desk, office):
    quotation = desk.accepted(kind="non_tax")
    quotation = desk.act(quotation, "reopen")
    assert (quotation["status"], quotation["accepted_on"]) == ("sent", None)

    office.post(f"quotations/{quotation['id']}/reject", {"version": quotation["version"]}, 422)
    quotation = desk.act(quotation, "reject", reason="Too expensive")
    assert (quotation["status"], quotation["reject_reason"]) == ("rejected", "Too expensive")
    assert error(desk.act(quotation, "convert", 409)) == "wrong_status"

    history = office.get(f"quotations/{quotation['id']}/history")["entries"]
    assert [entry["action"] for entry in history] == [
        "quotation.rejected",
        "quotation.reopened",
        "quotation.accepted",
        "quotation.issued",
        "quotation.created",
    ]


def test_expiry(desk, office, later):
    quotation, last_day = desk.issued(), str(desk.today + timedelta(days=15))
    later(15)
    assert desk.read(quotation)["status"] == "sent"

    now = later(16)
    assert desk.read(quotation)["status"] == "expired"
    assert office.get("quotations?status=expired")["total"] == 1
    assert office.get("quotations?status=sent")["total"] == 0
    assert error(desk.act(quotation, "accept", 409, accepted_on=str(now))) == "expired"
    # The customer agreed in time and it is only entered late.
    assert desk.accept(quotation, accepted_on=last_day)["status"] == "accepted"


def test_acceptance_date_must_be_possible(desk):
    quotation = desk.issued()
    for days in (-1, 1):
        date = str(desk.today + timedelta(days=days))
        assert error(desk.act(quotation, "accept", 422, accepted_on=date)) == "invalid_date"


def test_duplicate_is_a_draft_for_today_with_the_same_validity(desk, later):
    source = desk.accepted(terms="Our terms", notes="A note")
    now = later(100)

    copy = desk.act(source, "duplicate", 201)

    assert (copy["status"], copy["number"], copy["accepted_on"]) == ("draft", None, None)
    assert copy["issue_date"] == str(now)
    assert copy["valid_until"] == str(now + timedelta(days=15))
    assert (copy["terms"], copy["notes"]) == ("Our terms", "A note")
    assert copy["total"] == source["total"]


# --- Conversion --------------------------------------------------------------


def test_convert_copies_the_content_and_keeps_the_reference(desk, office):
    items = [LINE | {"discount": "50"}, LINE | {"tax_category": "exempt", "quantity": "2.5"}]
    quotation = desk.accept(desk.issued(items=items, notes="Two colours"), po_number="PO-7")

    invoice = desk.act(quotation, "convert", 201)

    assert (invoice["status"], invoice["number"]) == ("draft", None)
    assert (invoice["po_number"], invoice["notes"]) == ("PO-7", "Two colours")
    assert invoice["issue_date"] == str(desk.today)
    assert invoice["quotation"]["number"] == quotation["number"]
    ignored = {"id", "quantity_credited"}
    for ours, theirs in zip(invoice["items"], quotation["items"], strict=True):
        assert {k: v for k, v in ours.items() if k not in ignored} == {
            k: v for k, v in theirs.items() if k not in ignored
        }
    converted = desk.read(quotation)
    assert (converted["status"], converted["invoice"]["id"]) == ("converted", invoice["id"])
    assert converted["total"] == invoice["total"]

    final = office.act(invoice, "approve")
    assert desk.read(quotation)["invoice"]["number"] == final["number"]
    assert quotation["number"] in office.pdf_text(f"invoices/{invoice['id']}")


def test_convert_only_once(desk, office):
    quotation = desk.accepted()
    desk.act(quotation, "convert", 201)

    again = desk.act(quotation, "convert", 409)
    fresh = desk.act(desk.read(quotation), "convert", 409)
    desk.act(desk.read(quotation), "reopen", 409)

    assert (error(again), error(fresh)) == ("wrong_status", "wrong_status")
    assert office.get("invoices")["total"] == 1


def test_simultaneous_conversions_make_one_invoice(desk, office):
    quotation = desk.accepted()
    path = f"{office.base}/quotations/{quotation['id']}/convert"
    body = {"version": quotation["version"]}

    def convert(_):
        return office.world.client.post(path, headers=office.headers, json=body).status_code

    with ThreadPoolExecutor(6) as pool:
        codes = sorted(pool.map(convert, range(6)))

    assert codes == [201] + [409] * 5
    assert office.get("invoices")["total"] == 1


def test_database_refuses_a_second_invoice(desk, office):
    quotation = desk.accepted()
    desk.act(quotation, "convert", 201)
    office.draft()
    statement = "UPDATE invoices SET quotation_id = :id"
    with pytest.raises(IntegrityError, match="uq_invoices_company_id_quotation_id"):
        office.world.session.execute(text(statement), {"id": quotation["id"]})
    office.world.session.rollback()


def test_quotation_can_be_converted_again_once_its_invoice_is_gone(desk, office):
    quotation = desk.accepted()
    first = desk.act(quotation, "convert", 201)
    office.request("DELETE", f"invoices/{first['id']}", status=204)
    quotation = desk.read(quotation)
    assert (quotation["status"], quotation["invoice"]) == ("accepted", None)

    second = office.act(desk.act(quotation, "convert", 201), "approve")
    cancelled = office.act(second, "cancel", reason="Wrong customer")
    assert cancelled["quotation"]["number"] == quotation["number"]
    quotation = desk.read(quotation)
    assert quotation["status"] == "accepted"

    third = desk.act(quotation, "convert", 201)
    assert desk.read(quotation)["invoice"]["id"] == third["id"]


def test_duplicate_of_a_converted_invoice_is_not_linked(desk, office):
    invoice = desk.act(desk.accepted(), "convert", 201)
    copy = office.act(invoice, "duplicate", 201)
    assert copy["quotation"] is None


def test_tax_follows_the_invoice_date(desk, office, later):
    quotation = desk.accepted()
    office.add_rate("20", str(desk.today + timedelta(days=5)))
    later(5)

    invoice = desk.act(quotation, "convert", 201)

    assert (quotation["total"], invoice["total"]) == ("1100.00", "1200.00")
    assert invoice["quotation"]["total"] == "1100.00"


def test_failed_conversion_changes_nothing(desk, office, monkeypatch):
    quotation = desk.accepted()

    def fail(*_args, **_kwargs):
        raise RuntimeError

    monkeypatch.setattr("app.services.quotations._move", fail)
    desk.act(quotation, "convert", 500)
    assert desk.read(quotation) == quotation
    assert office.get("invoices")["total"] == 0


# --- Roles, lists and the dashboard ------------------------------------------


@pytest.mark.parametrize("role", ["manager", "accountant", "sales", "viewer"])
def test_what_each_role_can_do(desk, office, role):
    headers = office.world.person(f"{role}@example.com", office.company, role)
    quotation, manages = desk.accepted(), role != "viewer"

    office.get(f"quotations/{quotation['id']}", headers=headers)
    office.request("GET", f"quotations/{quotation['id']}/pdf", headers=headers)
    office.post("quotations", desk.content(), 201 if manages else 403, headers=headers)
    desk.act(quotation, "convert", 201 if manages else 403, headers=headers)


def test_converting_also_needs_the_right_to_create_invoices(desk, office):
    headers = office.world.person("sales@example.com", office.company, "sales")
    quotation, session = desk.accepted(), office.world.session
    row = {"role": "sales", "code": "invoices.create"}
    remove = "DELETE FROM role_permissions WHERE role_code = :role AND permission_code = :code"
    session.execute(text(remove), row)
    session.commit()
    try:
        desk.act(quotation, "convert", 403, headers=headers)
    finally:
        add = "INSERT INTO role_permissions (role_code, permission_code) VALUES (:role, :code)"
        session.execute(text(add), row)
        session.commit()
    assert desk.read(quotation)["status"] == "accepted"


def test_search_filters_and_dashboard(desk, office):
    desk.draft()
    desk.issued()
    desk.act(desk.issued(), "reject", reason="No")
    desk.accept(desk.issued(), po_number="PO-55")
    desk.act(desk.accepted(), "convert", 201)

    def total(query):
        return office.get(f"quotations?{query}")["total"]

    assert total("") == 5
    assert (total("search=buyer QT-1"), total("search=PO-55"), total("search=zzz")) == (1, 1, 0)
    for status in ("draft", "sent", "rejected", "accepted", "converted"):
        assert total(f"status={status}") == 1
    assert total(f"customer_id={office.customer['id']}") == 5
    assert total(f"date_to={desk.today - timedelta(days=1)}") == 0

    client, headers = office.world.client, office.headers
    figures = client.get("/api/v1/dashboard", headers=headers).json()["quotations"]
    assert figures == {"issued": 4, "open": 1, "accepted": 2, "rejected": 1, "expired": 0}


def test_default_terms_and_validity_are_settings(office):
    settings = office.get("settings/documents")
    assert settings["quotation_terms"] is None
    changed = settings | {"quotation_terms": "50% in advance", "quotation_valid_days": 30}
    saved = office.request("PUT", "settings/documents", changed).json()
    assert (saved["quotation_terms"], saved["quotation_valid_days"]) == ("50% in advance", 30)


# --- PDF ---------------------------------------------------------------------


def test_pdf_shows_the_quotation(desk, office):
    office.request(
        "PUT",
        "settings/documents",
        office.get("settings/documents") | {"invoice_note": "CASH MEMO-ONLY"},
    )
    draft = desk.draft(terms="Half in advance", notes="Two colours")
    assert "DRAFT" in office.pdf_text(f"quotations/{draft['id']}")

    issued = desk.act(draft, "issue")
    printed = office.pdf_text(f"quotations/{issued['id']}")

    expected = ("QUOTATION", "QT-1", "Valid Until", "Buyer Ltd", "Tote bag", "1,100.00")
    for value in (*expected, "Terms and conditions", "Half in advance", "Two colours"):
        assert value in printed, value
    assert "DRAFT" not in printed and "PO No." not in printed
    assert "Everfine Printers" not in printed


def test_long_terms_move_to_a_page_of_their_own(desk, office):
    terms = "\n".join(f"Term number {n} of the offer." for n in range(1, 61))
    quotation = desk.issued(terms=terms)

    pdf: PdfReader = office.pdf(f"quotations/{quotation['id']}")
    pages = [page.extract_text() for page in pdf.pages]

    assert "next page" in pages[0] and "Term number 1 " not in pages[0]
    for n in range(1, 61):
        assert sum(f"Term number {n} of" in page for page in pages[1:]) == 1
    for number, page in enumerate(pages, start=1):
        assert f"Page {number} of {len(pages)}" in page
