"""Drafts, approval, locking, credit notes, numbering, tax rates and PDFs."""

import io
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
from PIL import Image
from pypdf import PdfReader
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.config import get_settings
from app.models import Invoice
from tests.office import LINE, error

# --- Drafts and totals -------------------------------------------------------


def test_draft_has_totals_but_no_number(office):
    draft = office.draft(items=[LINE | {"discount": "100"}, LINE | {"tax_category": "exempt"}])

    assert (draft["status"], draft["number"]) == ("draft", None)
    assert (draft["subtotal"], draft["discount_total"]) == ("2000.00", "100.00")
    assert (draft["tax_total"], draft["total"]) == ("90.00", "1990.00")
    assert draft["buyer"]["name"] == "Buyer Ltd"


def test_preview_matches_what_is_saved(office):
    content = office.content(prices_include_tax=True, items=[LINE | {"unit_price": "33.33"}])
    amounts = {key: content[key] for key in ("kind", "issue_date", "prices_include_tax", "items")}

    preview = office.post("invoices/calculate", amounts, 200)
    saved = office.post("invoices", content)

    for field in ("subtotal", "discount_total", "tax_total", "total"):
        assert preview[field] == saved[field]
    assert office.get("invoices")["total"] == 1


def test_client_cannot_send_amounts_or_status(office):
    for extra in ({"total": "1"}, {"status": "approved"}, {"number": "X"}):
        office.post("invoices", office.content(**extra), 422)
    office.post("invoices", office.content(items=[LINE | {"tax_rate": "0"}]), 422)


@pytest.mark.parametrize(
    "fields",
    [
        {"items": []},
        {"items": [LINE | {"quantity": "0"}]},
        {"items": [LINE | {"quantity": "-1"}]},
        {"items": [LINE | {"quantity": "NaN"}]},
        {"items": [LINE | {"unit_price": "-1"}]},
        {"items": [LINE | {"unit_price": "1.001"}]},
        {"items": [LINE | {"description": "  "}]},
        {"items": [LINE | {"discount": "1000.01"}]},
        {"due_date": "2001-01-01"},
        {"kind": "other"},
    ],
)
def test_invalid_content_is_refused(office, fields):
    office.post("invoices", office.content(**fields), 422)


def test_non_tax_invoice_never_has_tax(office):
    invoice = office.approved(
        kind="non_tax", prices_include_tax=True, items=[LINE | {"tax_category": "standard"}]
    )

    assert (invoice["tax_total"], invoice["total"]) == ("0.00", "1000.00")
    assert invoice["prices_include_tax"] is False
    assert invoice["items"][0]["tax_category"] is None
    printed = office.pdf_text(f"invoices/{invoice['id']}")
    assert "CASH MEMO" in printed and "Memo No." in printed and "INVOICE" not in printed
    assert "NTN / CNIC" not in printed and "PO No." not in printed
    assert "Sales Tax" not in printed and "SALES TAX" not in printed


def test_switching_a_draft_to_non_tax_removes_the_tax(office):
    draft = office.draft()
    assert draft["tax_total"] == "100.00"

    body = office.content(kind="non_tax", version=draft["version"])
    changed = office.request("PUT", f"invoices/{draft['id']}", body).json()

    assert (changed["tax_total"], changed["total"]) == ("0.00", "1000.00")


def test_two_people_cannot_overwrite_each_other(office):
    draft = office.draft()
    path = f"invoices/{draft['id']}"
    office.request("PUT", path, office.content(notes="First", version=1))

    second = office.request("PUT", path, office.content(notes="Second", version=1), status=409)

    assert error(second.json()) == "version_conflict"
    assert error(office.act(draft, "approve", 409)) == "version_conflict"
    assert office.get(path)["notes"] == "First"


def test_only_drafts_can_be_deleted(office):
    draft, final = office.draft(), office.approved()

    office.request("DELETE", f"invoices/{draft['id']}", status=204)
    office.request("GET", f"invoices/{draft['id']}", status=404)
    office.request("DELETE", f"invoices/{final['id']}", status=409)


# --- Tax rates ---------------------------------------------------------------


def test_rate_depends_on_the_invoice_date(office):
    office.add_rate("20", "2025-07-01")

    def tax_on(day):
        return office.draft(issue_date=day)["tax_total"]

    assert tax_on("2025-06-30") == "100.00"
    assert tax_on("2025-07-01") == "200.00"


def test_missing_rate_is_an_error_and_not_zero(office):
    before = office.post("invoices", office.content(issue_date="2019-12-31"), 409)
    reduced = office.content(items=[LINE | {"tax_category": "reduced"}])

    assert error(before) == "no_tax_rate"
    assert error(office.post("invoices", reduced, 409)) == "no_tax_rate"


def test_rate_change_after_saving_is_shown_before_approval(office):
    draft = office.draft()
    office.add_rate("20", str(office.today))

    refused = office.act(draft, "approve", 409)

    assert error(refused) == "totals_changed"
    fresh = office.get(f"invoices/{draft['id']}")
    assert (fresh["status"], fresh["tax_total"]) == ("draft", "200.00")
    assert office.act(fresh, "approve")["tax_total"] == "200.00"


def test_tax_rate_rules(office):
    body = {"tax_category": "standard", "rate": "12", "effective_from": "2020-01-01"}
    assert error(office.post("settings/tax-rates", body, 409)) == "duplicate_rate"
    for bad in ({"rate": "101"}, {"rate": "-1"}, {"tax_category": "exempt"}):
        office.post("settings/tax-rates", body | bad, 422)

    invoice = office.approved()
    rate = office.get("settings/tax-rates")[0]
    office.request("DELETE", f"settings/tax-rates/{rate['id']}", status=204)

    assert office.get(f"invoices/{invoice['id']}")["tax_total"] == "100.00"
    assert {"tax_rate.added", "tax_rate.deleted"} <= set(office.world.actions())


# --- Approval ----------------------------------------------------------------


def test_submit_send_back_and_approve(office):
    submitted = office.act(office.draft(), "submit")
    assert submitted["status"] == "pending_approval"
    body = office.content(version=submitted["version"])
    office.request("PUT", f"invoices/{submitted['id']}", body, status=409)

    returned = office.act(submitted, "send-back", reason="Wrong price")
    assert returned["status"] == "draft"

    final = office.act(office.act(returned, "submit"), "approve")
    assert (final["status"], final["number"]) == ("approved", "ST-1")
    history = office.get(f"invoices/{final['id']}/history")["entries"]
    assert [entry["action"] for entry in reversed(history)] == [
        "invoice.created",
        "invoice.submitted",
        "invoice.sent_back",
        "invoice.submitted",
        "invoice.approved",
    ]
    assert history[2]["details"] == {"reason": "Wrong price"}


def test_sales_tax_invoice_needs_the_sellers_tax_numbers(office):
    office.company.strn = None
    office.world.session.commit()
    draft = office.draft()

    assert "STRN" in draft["blockers"][0]
    assert error(office.act(draft, "approve", 409)) == "not_ready"
    assert office.approved(kind="non_tax")["number"] == "NT-1"


def test_approved_invoice_keeps_its_original_details(office):
    invoice = office.approved()
    path = f"invoices/{invoice['id']}"
    before = office.pdf_text(path)

    changes = {"address": "New Place", "ntn": "NEW"}
    office.world.client.patch(office.base, headers=office.headers, json=changes)
    office.request("PATCH", f"customers/{office.customer['id']}", {"business_name": "Renamed"})
    settings = office.get("settings/documents") | {"invoice_note": "New note"}
    office.request("PUT", "settings/documents", settings)

    assert office.get(path)["customer_name"] == "Buyer Ltd"
    assert office.pdf_text(path) == before
    assert "New note" in office.pdf_text(f"invoices/{office.approved()['id']}")


def test_approved_invoice_keeps_its_logo_file(office):
    url = f"{office.base}/logo"

    def upload(color):
        buffer = io.BytesIO()
        Image.new("RGB", (40, 20), color).save(buffer, "PNG")
        response = office.world.client.put(
            url, headers=office.headers, files={"file": ("logo.png", buffer.getvalue())}
        )
        assert response.status_code == 200

    def files():
        return len(list(get_settings().storage_dir.rglob("logo-*.png")))

    upload("red")
    upload("green")
    assert files() == 1
    invoice = office.approved()
    upload("blue")
    assert files() == 2
    assert len(office.pdf(f"invoices/{invoice['id']}").pages[0].images) == 1


def test_approved_content_cannot_be_changed(office):
    invoice = office.approved()
    path = f"invoices/{invoice['id']}"

    office.request("PUT", path, office.content(version=invoice["version"]), status=409)
    office.act(invoice, "approve", 409)
    office.act(invoice, "submit", 409)
    assert office.get(path) == invoice


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE invoices SET notes = 'x'",
        "UPDATE invoices SET finalized_at = NULL, number = NULL, status = 'draft'",
        "UPDATE invoices SET subtotal = 1, tax_total = 0, total = 1",
        "DELETE FROM invoice_items",
        "UPDATE invoice_items SET quantity = 1",
        "DELETE FROM invoices",
        "UPDATE credit_notes SET reason = 'x'",
        "DELETE FROM credit_note_items",
    ],
)
def test_database_protects_approved_documents(office, statement):
    invoice = office.approved()
    line = {"invoice_item_id": invoice["items"][0]["id"], "quantity": "1"}
    office.act(invoice, "credit-notes", 201, reason="x", items=[line])

    with pytest.raises(DBAPIError, match="cannot be"):
        office.world.session.execute(text(statement))
    office.world.session.rollback()


def test_mark_sent_and_cancel(office):
    sent = office.act(office.approved(), "mark-sent")
    assert sent["status"] == "sent"

    office.act(sent, "cancel", 422, reason="  ")
    cancelled = office.act(sent, "cancel", reason="Ordered twice")

    assert (cancelled["status"], cancelled["number"]) == ("cancelled", "ST-1")
    assert "CANCELLED" in office.pdf_text(f"invoices/{sent['id']}")
    office.act(cancelled, "cancel", 409, reason="Again")
    office.act(
        cancelled,
        "credit-notes",
        409,
        reason="x",
        items=[{"invoice_item_id": cancelled["items"][0]["id"], "quantity": "1"}],
    )


def test_duplicate_is_a_new_draft_for_today(office):
    old = office.today - timedelta(days=40)
    source = office.approved(
        issue_date=str(old), due_date=str(old + timedelta(days=30)), po_number="PO-7"
    )

    copy = office.post(f"invoices/{source['id']}/duplicate")

    assert copy["id"] != source["id"]
    assert (copy["status"], copy["number"], copy["po_number"]) == ("draft", None, "PO-7")
    assert copy["issue_date"] == str(office.today)
    assert copy["due_date"] == str(office.today + timedelta(days=30))
    assert copy["total"] == source["total"]


@pytest.mark.parametrize(
    ("role", "create", "approve", "settings"),
    [
        ("company_admin", True, True, True),
        ("manager", True, True, False),
        ("accountant", True, False, False),
        ("sales", True, False, False),
        ("viewer", False, False, False),
    ],
)
def test_what_each_role_can_do(office, role, create, approve, settings):
    headers = office.world.person("someone@example.com", office.company, role)

    def allowed(method, path, body=None):
        url = f"{office.base}/{path}"
        response = office.world.client.request(method, url, headers=headers, json=body)
        assert response.status_code in (200, 201, 204, 403), response.text
        return response.status_code != 403

    draft = office.draft()
    path = f"invoices/{draft['id']}"
    assert allowed("GET", "invoices") and allowed("GET", path) and allowed("GET", f"{path}/pdf")
    assert allowed("POST", "invoices", office.content()) == create
    assert allowed("PUT", path, office.content(version=1)) == create
    assert allowed("POST", f"{path}/duplicate") == create
    version = office.get(path)["version"]
    assert allowed("POST", f"{path}/approve", {"version": version}) == approve

    final = office.approved()
    path = f"invoices/{final['id']}"
    line = {"invoice_item_id": final["items"][0]["id"], "quantity": "1"}
    reason = {"version": final["version"], "reason": "x"}
    assert allowed("POST", f"{path}/credit-notes", reason | {"items": [line]}) == approve
    reason["version"] = office.get(path)["version"]
    assert allowed("POST", f"{path}/correct", reason) == approve
    other = office.approved()
    reason["version"] = other["version"]
    assert allowed("POST", f"invoices/{other['id']}/cancel", reason) == approve

    documents = office.get("settings/documents")
    assert allowed("GET", "settings/documents")
    assert allowed("PUT", "settings/documents", documents) == settings
    rate = {"tax_category": "reduced", "rate": "1", "effective_from": "2026-01-01"}
    assert allowed("POST", "settings/tax-rates", rate) == settings
    numbering = {"prefix": "Z-", "next_number": 5}
    assert allowed("PUT", "settings/numbering/credit_note", numbering) == settings


# --- Numbering ---------------------------------------------------------------


def test_numbers_are_separate_by_kind_and_can_be_set(office):
    assert office.approved()["number"] == "ST-1"
    office.request("PUT", "settings/numbering/sales_tax", {"prefix": "EP/26-", "next_number": 405})

    assert office.approved()["number"] == "EP/26-405"
    assert office.approved()["number"] == "EP/26-406"
    assert office.approved(kind="non_tax")["number"] == "NT-1"
    back = {"prefix": "EP/26-", "next_number": 406}
    refused = office.request("PUT", "settings/numbering/sales_tax", back, status=409)
    assert error(refused.json()) == "number_used"


def test_simultaneous_approvals_get_different_numbers(office):
    drafts = [office.draft() for _ in range(12)]

    with ThreadPoolExecutor(8) as pool:
        done = list(pool.map(lambda draft: office.act(draft, "approve"), drafts))

    assert {invoice["number"] for invoice in done} == {f"ST-{n}" for n in range(1, 13)}


def test_one_draft_approved_twice_at_once_gets_one_number(office):
    draft = office.draft()

    def approve(_):
        url = f"{office.base}/invoices/{draft['id']}/approve"
        body = {"version": draft["version"]}
        return office.world.client.post(url, headers=office.headers, json=body).status_code

    with ThreadPoolExecutor(6) as pool:
        codes = sorted(pool.map(approve, range(6)))

    assert codes == [200, 409, 409, 409, 409, 409]
    assert office.approved()["number"] == "ST-2"


# --- Credit notes ------------------------------------------------------------


def test_partial_credits_end_at_exactly_zero(office):
    invoice = office.approved(items=[LINE | {"quantity": "3", "unit_price": "33.33"}])
    assert invoice["total"] == "109.99"

    for number in (1, 2, 3):
        line = {"invoice_item_id": invoice["items"][0]["id"], "quantity": "1"}
        invoice = office.act(invoice, "credit-notes", 201, reason="Returned", items=[line])
        assert invoice["credit_notes"][-1]["number"] == f"CN-{number}"

    assert (invoice["balance"], invoice["amount_credited"]) == ("0.00", "109.99")
    assert invoice["total"] == "109.99"
    line = {"invoice_item_id": invoice["items"][0]["id"], "quantity": "0.001"}
    refused = office.act(invoice, "credit-notes", 409, reason="More", items=[line])
    assert error(refused) == "over_credit"


def test_credit_rules(office):
    draft, invoice = office.draft(), office.approved()
    line = {"invoice_item_id": invoice["items"][0]["id"], "quantity": "11"}
    small = line | {"quantity": "1"}
    foreign = {"invoice_item_id": str(uuid.uuid4()), "quantity": "1"}

    def credit(target, status, *items):
        return error(office.act(target, "credit-notes", status, reason="x", items=list(items)))

    assert credit(invoice, 409, line) == "over_credit"
    assert credit(invoice, 422, small, small) == "duplicate_line"
    assert credit(invoice, 404, foreign) == "not_found"
    assert credit(draft, 409, small) == "wrong_status"
    done = office.act(invoice, "credit-notes", 201, reason="x", items=[small])
    assert error(office.act(done, "cancel", 409, reason="x")) == "has_transactions"
    assert office.get("settings/numbering")[2]["next_number"] == 2


def test_simultaneous_credits_cannot_exceed_the_invoice(office):
    invoice = office.approved()
    line = {"invoice_item_id": invoice["items"][0]["id"], "quantity": "6"}
    body = {"version": invoice["version"], "reason": "x", "items": [line]}

    def credit(_):
        url = f"{office.base}/invoices/{invoice['id']}/credit-notes"
        return office.world.client.post(url, headers=office.headers, json=body).status_code

    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(credit, range(4)))

    assert codes == [201, 409, 409, 409]


def test_correction_credits_the_original_and_opens_a_draft(office):
    invoice = office.approved(po_number="PO-1")

    draft = office.act(invoice, "correct", 201, reason="Wrong quantity")

    assert (draft["status"], draft["po_number"]) == ("draft", "PO-1")
    assert draft["corrects"] == {"id": invoice["id"], "number": "ST-1"}
    original = office.get(f"invoices/{invoice['id']}")
    assert (original["total"], original["balance"]) == (invoice["total"], "0.00")
    assert original["items"][0] == invoice["items"][0] | {"quantity_credited": "10.000"}
    assert original["corrected_by"][0]["id"] == draft["id"]
    printed = office.pdf_text(f"credit-notes/{original['credit_notes'][0]['id']}")
    assert "CREDIT NOTE" in printed and "ST-1" in printed and "Wrong quantity" in printed
    assert "Everfine Printers" not in printed
    assert error(office.act(original, "correct", 409, reason="Again")) == "nothing_to_credit"


# --- Lists, dashboard, PDF ---------------------------------------------------


def test_search_and_filters(office):
    past = office.today - timedelta(days=30)
    late = office.approved(issue_date=str(past), due_date=str(past))
    office.approved(po_number="PO-99", due_date=str(office.today))
    office.approved(kind="non_tax")
    office.draft()

    def count(**params):
        url = f"{office.base}/invoices"
        response = office.world.client.get(url, headers=office.headers, params=params)
        assert response.status_code == 200, response.text
        return response.json()["total"]

    assert count() == 4
    assert count(search="po-99") == 1
    assert count(search="buyer st-1") == 1
    assert count(search="100%") == 0
    assert count(status="overdue") == 1
    assert count(status="approved") == 2
    assert count(status="draft") == 1
    assert count(kind="non_tax") == 1
    assert count(date_to=str(past)) == 1
    assert count(date_from=str(office.today)) == 3
    assert count(customer_id=str(uuid.uuid4())) == 0
    assert office.get(f"invoices/{late['id']}")["status"] == "overdue"


def test_dashboard_counts_only_real_sales(office):
    url = "/api/v1/dashboard"

    def read():
        return office.world.client.get(url, headers=office.headers).json()

    empty = read()
    assert (empty["total_sales"], empty["outstanding"], empty["invoices"]) == ("0.00", "0.00", 0)
    assert len(empty["months"]) == 12

    past = str(office.today - timedelta(days=1))
    office.draft()
    office.act(office.approved(), "cancel", reason="x")
    invoice = office.approved(issue_date=past, due_date=past)
    office.approved()
    line = {"invoice_item_id": invoice["items"][0]["id"], "quantity": "4"}
    office.act(invoice, "credit-notes", 201, reason="x", items=[line])

    figures = read()
    assert (figures["invoices"], figures["unpaid"], figures["overdue"]) == (2, 2, 1)
    # Two sales of 1,000 less a credit of 400, and the same with 10% tax.
    assert (figures["total_sales"], figures["outstanding"]) == ("1600.00", "1760.00")
    assert sum(Decimal(month["amount"]) for month in figures["months"]) == 1600
    assert figures["top_customers"][0]["amount"] == "1600.00"
    assert len(figures["recent_invoices"]) == 4

    office.act(office.approved(), "correct", 201, reason="x")
    after = read()
    assert (after["invoices"], after["unpaid"], after["credited"]) == (3, 2, 1)
    assert after["total_sales"] == "1600.00"


def test_pdf_shows_the_whole_document(office):
    invoice = office.draft(
        due_date=str(office.today),
        po_number="PO-55",
        payment_terms="30 days",
        items=[LINE | {"description": "Printed <b>bag</b> & box", "discount": "50"}],
    )
    path = f"invoices/{invoice['id']}"
    draft = office.pdf_text(path)
    assert "Not issued yet" in draft
    assert "DRAFT" not in draft and "Everfine Printers" not in draft

    office.act(invoice, "approve")
    printed = office.pdf_text(path)

    for expected in (
        "SALES TAX INVOICE",
        "Inv. No.",
        "ST-1",
        "PO-55",
        "SELLER-NTN",
        "SELLER-STRN",
        "Buyer Ltd",
        "9 Old Street",
        "Printed <b>bag</b> & box",
        "Less discount: 50.00",
        "10 pcs",
        "950.00",
        "95.00",
        "1,045.00",
        "30 days",
        "TOTAL AMOUNT",
        "Signature",
        "Test City",
        "0301",
    ):
        assert expected in printed, expected
    assert "DRAFT" not in printed and "Everfine Printers" not in printed


def test_long_invoice_prints_every_line_on_numbered_pages(office):
    items = [LINE | {"description": f"Item number {n}\nsecond line"} for n in range(1, 91)]
    items.append(LINE | {"description": "word " * 199})
    invoice = office.approved(items=items)

    reader = office.pdf(f"invoices/{invoice['id']}")
    printed = [page.extract_text() for page in reader.pages]

    assert len(printed) > 3
    whole = "\n".join(printed)
    assert all(re.search(rf"Item number {n}\b", whole) for n in range(1, 91))
    assert sum("TOTAL AMOUNT" in page for page in printed) == 1
    assert f"Page 1 of {len(printed)}" in printed[0]
    assert all("ST-1" in page for page in printed)


def _read(office, path) -> PdfReader:
    return PdfReader(io.BytesIO(office.request("GET", path).content))


def test_sales_tax_invoice_prints_what_the_law_asks_for(office):
    """Names, addresses and registrations of both, and the tax on every line."""
    buyer = {"ntn": "BUYER-NTN", "strn": "BUYER-STRN"}
    office.request("PATCH", f"customers/{office.customer['id']}", buyer)
    exempt = LINE | {"description": "Books", "tax_category": "exempt"}
    invoice = office.approved(items=[LINE, exempt])

    printed = office.pdf_text(f"invoices/{invoice['id']}")

    for expected in ("SELLER-NTN", "SELLER-STRN", "1 Test Road", "Buyer Ltd", "9 Old Street"):
        assert expected in printed, expected
    for expected in ("BUYER-NTN", "BUYER-STRN", "10%", "Exempt", "1,000.00", "100.00", "1,100.00"):
        assert expected in printed, expected


def test_missing_buyer_details_are_pointed_out_on_a_sales_tax_invoice_only(office):
    [reminder] = office.draft()["reminders"]
    assert "no NTN, STRN or CNIC" in reminder
    assert office.draft(kind="non_tax")["reminders"] == []
    assert office.approved()["reminders"] == []

    office.request("PATCH", f"customers/{office.customer['id']}", {"ntn": "35202-1234567-1"})
    assert office.draft()["reminders"] == []


def test_every_document_prints_on_a4_and_a5(office):
    invoice = office.approved(due_date=str(office.today), payment_terms="30 days")
    line = {"invoice_item_id": invoice["items"][0]["id"], "quantity": "1"}
    invoice = office.act(invoice, "credit-notes", 201, reason="Returned", items=[line])
    quotation = office.post(
        "quotations",
        office.content(valid_until=str(office.today)),
    )
    payment = office.post(
        "payments",
        {
            "request_id": str(uuid.uuid4()),
            "customer_id": office.customer["id"],
            "amount": "100",
            "paid_on": str(office.today),
            "method": "cash",
            "allocations": [{"invoice_id": invoice["id"], "amount": "100"}],
        },
    )
    paths = [
        f"invoices/{invoice['id']}/pdf",
        f"credit-notes/{invoice['credit_notes'][0]['id']}/pdf",
        f"quotations/{quotation['id']}/pdf",
        f"payments/{payment['id']}/receipt",
    ]
    for path in paths:
        words = {}
        for query, size in (("", (595, 842)), ("?paper=A4", (595, 842)), ("?paper=A5", (420, 595))):
            pages = _read(office, path + query).pages
            assert len(pages) == 1
            assert tuple(round(float(side)) for side in pages[0].mediabox[2:]) == size
            words[query] = sorted(pages[0].extract_text().split())
        # The smaller sheet may break lines elsewhere, but loses nothing.
        assert words["?paper=A5"] == words["?paper=A4"] == words[""]
        office.request("GET", f"{path}?paper=A3", status=422)


def test_long_document_continues_on_a5(office):
    items = [LINE | {"description": f"Item number {n}\nsecond line"} for n in range(1, 41)]
    invoice = office.approved(items=items, notes=" ".join(f"note{n}" for n in range(120)))

    pages = _read(office, f"invoices/{invoice['id']}/pdf?paper=A5").pages
    whole = "\n".join(page.extract_text() for page in pages)

    assert all(re.search(rf"Item number {n}\b", whole) for n in range(1, 41))
    assert all(re.search(rf"note{n}\b", whole) for n in range(120))
    assert whole.count("TOTAL AMOUNT") == 1
    assert f"Page {len(pages)} of {len(pages)}" in whole


def test_company_design_is_used_and_checked(office):
    settings = {
        "accent_color": "#4b5320",
        "show_amount_in_words": True,
        "invoice_note": "Our note",
        "prices_include_tax": True,
        "payment_terms": "15 days",
        "due_days": 15,
        "quotation_terms": "Our terms",
        "quotation_valid_days": 14,
    }
    assert office.request("PUT", "settings/documents", settings).json() == settings
    assert office.get("settings/documents") == settings
    bad = settings | {"accent_color": "red"}
    office.request("PUT", "settings/documents", bad, status=422)

    printed = office.pdf_text(f"invoices/{office.approved()['id']}")

    assert "Rupees One Thousand One Hundred Only" in printed
    assert "Our note" in printed
    assert "1 Test Road, Test City" in printed


def test_failed_approval_does_not_use_up_a_number(office, monkeypatch):
    draft = office.draft()

    def broken(*args, **kwargs):
        raise RuntimeError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr("app.services.audit.record", broken)
        url = f"{office.base}/invoices/{draft['id']}/approve"
        response = office.world.client.post(url, headers=office.headers, json={"version": 1})
        assert response.status_code == 500

    office.world.session.expire_all()
    assert office.world.session.get(Invoice, uuid.UUID(draft["id"])).number is None
    assert office.act(draft, "approve")["number"] == "ST-1"


def test_long_texts_are_printed_in_full(office):
    """Texts at their maximum length shrink or push the table up. Nothing is cut off."""
    address = "\n".join(f"Line{n} of a long address" for n in range(36))
    customer = office.post("customers", {"name": "Long", "billing_address": address})
    note = " ".join(f"note{n}" for n in range(60))
    settings = office.get("settings/documents") | {
        "invoice_note": note,
        "show_amount_in_words": True,
    }
    office.request("PUT", "settings/documents", settings)
    fields = {
        "customer_id": customer["id"],
        "notes": "\n".join(f"Remark{n}" for n in range(12)),
        "items": [LINE | {"description": "x" * 1000, "unit_price": "99999999.99"}],
    }
    office.post("invoices", office.content(**fields | {"notes": "a\n" * 13 + "a"}), 422)

    printed = office.pdf_text(f"invoices/{office.approved(**fields)['id']}")

    assert all(f"Line{n} " in printed for n in range(36))
    assert all(f"note{n}" in printed for n in range(60))
    assert all(f"Remark{n}" in printed for n in range(12))
    assert printed.count("x") >= 1000
    assert "TOTAL AMOUNT" in printed
