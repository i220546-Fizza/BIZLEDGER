"""Every report, its dates and its files."""

import csv
import io
import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import text

from app.documents.report import to_csv, to_pdf
from app.schemas.report import Column, Report, Row
from tests.office import LINE, error


def report(office, name, status=200, **params):
    query = "&".join(f"{key}={value}" for key, value in params.items())
    return office.get(f"reports/{name}?{query}", status=status)


def cells(found):
    return [row["cells"] for row in found["rows"]]


def pay(office, amount, invoice=None, **fields):
    applied = [{"invoice_id": invoice["id"], "amount": amount}] if invoice else []
    body = {
        "request_id": str(uuid.uuid4()),
        "customer_id": office.customer["id"],
        "paid_on": str(office.today),
        "method": "cash",
        "amount": amount,
        "allocations": applied,
        "allow_similar": True,
    }
    return office.post("payments", body | fields)


@pytest.fixture
def busy(office):
    """January: 1,100 with 110 credited. February: 1,100 and a non-tax 1,000. One cancelled."""
    first = office.approved(issue_date="2026-01-10")
    line = {"invoice_item_id": first["items"][0]["id"], "quantity": "1"}
    office.act(first, "credit-notes", 201, reason="Returned", items=[line])
    office.approved(issue_date="2026-02-01")
    office.approved(issue_date="2026-02-01", kind="non_tax")
    office.act(office.approved(issue_date="2026-02-02"), "cancel", reason="Mistake")
    office.draft(issue_date="2026-02-03")
    return office


def test_sales_by_day_month_and_year(busy):
    daily = report(busy, "daily-sales")
    assert cells(daily) == [
        ["2026-01-10", 1, "900.00", "90.00", "990.00"],
        ["2026-02-01", 2, "2000.00", "100.00", "2100.00"],
    ]
    assert daily["totals"] == ["Total", 3, "2900.00", "190.00", "3090.00"]
    assert [row[0] for row in cells(report(busy, "monthly-sales"))] == ["2026-01-01", "2026-02-01"]
    assert cells(report(busy, "annual-sales")) == [
        ["2026-01-01", 3, "2900.00", "190.00", "3090.00"]
    ]


def test_dates_are_inclusive_and_checked(busy):
    only = report(busy, "daily-sales", date_from="2026-02-01", date_to="2026-02-01")
    assert only["totals"][1] == 2
    empty = report(busy, "daily-sales", date_from="2026-03-01")
    assert (empty["rows"], empty["totals"]) == ([], None)
    wrong = report(busy, "daily-sales", 422, date_from="2026-03-01", date_to="2026-02-01")
    assert error(wrong) == "invalid_dates"
    report(busy, "daily-sales", 422, date_from="yesterday")
    report(busy, "secrets", 422)


def test_sales_by_customer_and_company(busy):
    assert cells(report(busy, "customer-sales")) == [
        ["Buyer Ltd", 3, "2900.00", "190.00", "3090.00"]
    ]
    read = busy.world.client.get
    mine = read("/api/v1/reports/company-sales", headers=busy.headers).json()
    assert [row["cells"][:2] for row in mine["rows"]] == [[busy.company.name, 3]]
    everything = read("/api/v1/reports/company-sales", headers=busy.world.super_admin()).json()
    assert [row["cells"][1] for row in everything["rows"]] == [3, 0]
    sales = busy.world.person("s@example.com", busy.company, "sales")
    assert read("/api/v1/reports/company-sales", headers=sales).status_code == 403


def test_tax_by_month_and_rate(busy):
    items = [LINE, LINE | {"tax_category": "zero_rated"}]
    busy.approved(issue_date="2026-02-10", items=items)
    assert cells(report(busy, "tax")) == [
        ["2026-01-01", "Standard rate", "10.000", "900.00", "90.00"],
        ["2026-02-01", "Standard rate", "10.000", "2000.00", "200.00"],
        ["2026-02-01", "Zero-rated", "0.000", "1000.00", "0.00"],
    ]


def test_paid_unpaid_overdue_and_receivables(office):
    start = office.today - timedelta(days=100)

    def due(days):
        dates = {"issue_date": str(start), "due_date": str(office.today - timedelta(days=days))}
        return office.approved(**dates)

    paid, late, very_late, today = due(5), due(30), due(91), due(0)
    pay(office, "1100", paid)
    pay(office, "100", late)
    pay(office, "70")

    def numbers(name):
        return [row[0] for row in cells(report(office, name))]

    assert numbers("paid-invoices") == [paid["number"]]
    assert numbers("unpaid-invoices") == [i["number"] for i in (late, very_late, today)]
    assert numbers("overdue-invoices") == [late["number"], very_late["number"]]
    owed = ["1100.00", "1000.00", "0.00", "0.00", "1100.00", "3200.00", "70.00"]
    found = report(office, "receivables")
    assert cells(found) == [["Buyer Ltd", *owed]]
    figures = office.world.client.get("/api/v1/dashboard", headers=office.headers).json()
    assert figures["outstanding"] == found["totals"][6]


def test_payments_report_leaves_out_voided_ones(office):
    pay(office, "70", method="cheque", reference="C-1")
    voided = pay(office, "5")
    office.post(f"payments/{voided['id']}/void", {"version": 1, "reason": "X"}, 200)
    found = report(office, "payments")
    assert cells(found) == [[str(office.today), "RC-1", "Buyer Ltd", "Cheque", "C-1", "70.00"]]


def test_quotation_conversion_rate(office):
    def issued():
        body = office.content(valid_until=str(office.today))
        made = office.post("quotations", body)
        return office.post(f"quotations/{made['id']}/issue", {"version": 1}, 200)

    def act(quotation, action, status, **fields):
        path = f"quotations/{quotation['id']}/{action}"
        return office.post(path, {"version": quotation["version"]} | fields, status)

    first, second, _ = issued(), issued(), issued()
    office.post("quotations", office.content(valid_until=str(office.today)))
    act(act(first, "accept", 200, accepted_on=str(office.today)), "convert", 201)
    act(second, "reject", 200, reason="Price")
    month = str(office.today.replace(day=1))
    found = report(office, "quotation-conversion")
    assert cells(found) == [[month, 3, 1, 1, 1, 0, 1, "33.3"]]


def test_csv_and_pdf_files(busy):
    answer = busy.request("GET", "reports/daily-sales?format=csv")
    assert 'filename="daily-sales.csv"' in answer.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(answer.content.decode("utf-8-sig"))))
    assert rows[0][0] == "Day"
    assert rows[1] == ["2026-01-10", "1", "900.00", "90.00", "990.00"]
    assert rows[-1][-1] == "3090.00"
    printed = busy.pdf_text_at("reports/daily-sales?format=pdf")
    for value in ("Daily sales", busy.company.name, "10 Jan 2026", "3,090.00"):
        assert value in printed
    path = f"customers/{busy.customer['id']}/ledger"
    assert "Customer ledger" in busy.pdf_text_at(f"{path}?format=pdf")


def test_csv_cannot_run_formulas(office):
    session = office.world.session
    session.execute(text("UPDATE customers SET business_name = '=HYPERLINK(\"http://x\")'"))
    session.commit()
    office.approved()
    content = office.request("GET", "reports/customer-sales?format=csv").content.decode()
    assert "'=HYPERLINK" in content


def test_long_report_runs_over_pages():
    rows = [Row(cells=[date(2026, 1, 1), f"<b>Customer & {n}</b> " * 6, None]) for n in range(300)]
    long = Report(
        title="Long",
        subject="X",
        date_from=None,
        date_to=None,
        columns=[
            Column(label="Day", kind="date"),
            Column(label="Name", kind="text"),
            Column(label="Sum", kind="money"),
        ],
        rows=rows,
        totals=None,
        note="",
    )
    assert to_pdf(long, "#556b2f").startswith(b"%PDF")
    assert len(to_csv(long).splitlines()) == 301
