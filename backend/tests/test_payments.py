"""Recording, applying and voiding payments, balances, receipts and the ledger."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tests.office import Office, error


class Till:
    """Payment calls on top of the office."""

    def __init__(self, office: Office):
        self.office = office

    def content(self, amount, *applied, **fields):
        return {
            "request_id": str(uuid.uuid4()),
            "customer_id": self.office.customer["id"],
            "paid_on": str(self.office.today),
            "method": "bank_transfer",
            "amount": amount,
            "allocations": self.allocations(applied),
        } | fields

    @staticmethod
    def allocations(applied):
        return [{"invoice_id": invoice["id"], "amount": amount} for invoice, amount in applied]

    def pay(self, amount, *applied, status=201, headers=None, **fields):
        fields = {"allow_similar": True} | fields
        body = self.content(amount, *applied, **fields)
        return self.office.post("payments", body, status, headers=headers)

    def apply(self, payment, *applied, status=200):
        body = {"version": payment["version"], "allocations": self.allocations(applied)}
        path = f"payments/{payment['id']}/allocations"
        return self.office.request("PUT", path, body, status=status).json()

    def void(self, payment, status=200):
        body = {"version": payment["version"], "reason": "Mistake"}
        return self.office.post(f"payments/{payment['id']}/void", body, status)

    def invoice(self, invoice):
        return self.office.get(f"invoices/{invoice['id']}")

    def balance(self):
        return self.office.get(f"customers/{self.office.customer['id']}/balance")


@pytest.fixture
def till(office):
    return Till(office)


def state(invoice):
    return invoice["status"], invoice["amount_paid"], invoice["balance"]


def test_partial_then_full_payment(till, office):
    invoice = office.approved()

    first = till.pay("400", (invoice, "400"), reference="TRX-1")
    assert (first["number"], first["unapplied"]) == ("RC-1", "0.00")
    assert state(till.invoice(invoice)) == ("partially_paid", "400.00", "700.00")

    till.pay("700", (invoice, "700"))
    assert state(till.invoice(invoice)) == ("paid", "1100.00", "0.00")
    listed = office.get(f"payments?invoice_id={invoice['id']}")
    assert [row["number"] for row in listed["items"]] == ["RC-2", "RC-1"]
    actions = [e["action"] for e in office.get(f"invoices/{invoice['id']}/history")["entries"]]
    assert actions[:2] == ["invoice.payment_applied"] * 2


def test_one_payment_for_several_invoices_with_money_left(till, office):
    first, second = office.approved(), office.approved()

    payment = till.pay("2000", (first, "1100"), (second, "500"))

    assert payment["unapplied"] == "400.00"
    assert till.invoice(first)["status"] == "paid"
    assert till.invoice(second)["balance"] == "600.00"
    assert till.balance() == {"outstanding": "600.00", "overdue": "0.00", "unapplied": "400.00"}

    payment = till.apply(payment, (first, "1100"), (second, "900"))
    assert payment["unapplied"] == "0.00"
    assert till.invoice(second)["balance"] == "200.00"
    opened = office.get(f"payments/open-invoices?customer_id={office.customer['id']}")
    assert [row["id"] for row in opened] == [second["id"]]


@pytest.mark.parametrize(
    ("amount", "applied", "code"),
    [("2000", "1100.01", "over_allocated"), ("100", "100.01", "over_allocated")],
)
def test_never_applies_more_than_is_owed_or_paid(till, office, amount, applied, code):
    invoice = office.approved()
    assert error(till.pay(amount, (invoice, applied), status=409)) == code
    assert state(till.invoice(invoice)) == ("approved", "0.00", "1100.00")
    assert office.get("payments")["total"] == 0
    # The refused payment gave its number back.
    assert till.pay("1")["number"] == "RC-1"


@pytest.mark.parametrize(
    "fields",
    [
        {"amount": "0"},
        {"amount": "-5"},
        {"amount": "1.001"},
        {"amount": "NaN"},
        {"method": "barter"},
        {"request_id": None},
        {"number": "X"},
    ],
)
def test_invalid_payments_are_refused(till, office, fields):
    office.post("payments", till.content("100") | fields, 422)


def test_wrong_targets_are_refused(till, office):
    invoice, draft = office.approved(), office.draft()
    other = office.post("customers", {"name": "Someone else"})
    tomorrow = str(office.today + timedelta(days=1))

    till.pay("10", (draft, "10"), status=409)
    till.pay("10", (invoice, "10"), status=404, customer_id=other["id"])
    till.pay("20", (invoice, "10"), (invoice, "10"), status=422)
    assert error(till.pay("10", status=422, paid_on=tomorrow)) == "invalid_date"


def test_the_same_request_records_one_payment(till, office):
    invoice = office.approved()
    body = till.content("100", (invoice, "100"))

    with ThreadPoolExecutor(6) as pool:
        made = list(pool.map(lambda _: office.post("payments", body), range(6)))

    assert {payment["id"] for payment in made} == {made[0]["id"]}
    assert till.invoice(invoice)["amount_paid"] == "100.00"
    changed = body | {"amount": "200"}
    assert error(office.post("payments", changed, 409)) == "request_reused"


def test_similar_payments_need_a_second_look(till, office):
    till.pay("100", reference="CHQ-9")

    def again(status, **fields):
        return till.pay("100", status=status, **({"allow_similar": False} | fields))

    answer = again(409, reference="chq-9")
    assert error(answer) == "similar_payment" and "RC-1" in answer["error"]["message"]
    assert error(again(409)) == "similar_payment"
    again(201, reference="CHQ-10")
    again(201, reference="CHQ-9", allow_similar=True)


def test_simultaneous_payments_cannot_overpay(till, office):
    invoice = office.approved()
    bodies = [till.content("700", (invoice, "700"), allow_similar=True) for _ in range(4)]
    url = f"{office.base}/payments"

    def send(body):
        return office.world.client.post(url, headers=office.headers, json=body).status_code

    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(send, bodies))

    assert codes == [201, 409, 409, 409]
    assert state(till.invoice(invoice)) == ("partially_paid", "700.00", "400.00")


def test_payments_crossing_over_invoices_do_not_block_each_other(till, office):
    first, second = office.approved(), office.approved()
    bodies = []
    for turn in range(8):
        pair = ((first, "10"), (second, "10"))
        applied = pair if turn % 2 else pair[::-1]
        bodies.append(till.content("20", *applied, allow_similar=True))
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda body: office.post("payments", body), bodies))
    assert till.invoice(first)["amount_paid"] == till.invoice(second)["amount_paid"] == "80.00"


def test_void_gives_the_balance_back(till, office):
    invoice = office.act(office.approved(), "mark-sent")
    payment = till.pay("1100", (invoice, "1100"))

    voided = till.void(payment)

    assert (voided["is_void"], voided["allocations"]) == (True, [])
    assert (voided["void_reason"], voided["unapplied"]) == ("Mistake", "0.00")
    assert state(till.invoice(invoice)) == ("sent", "0.00", "1100.00")
    assert error(till.void(voided, 409)) == "wrong_status"
    till.apply(voided, (invoice, "1"), status=409)
    assert "VOID" in office.pdf_text_at(f"payments/{payment['id']}/receipt")
    assert till.balance()["unapplied"] == "0.00"


def test_stale_version_is_refused(till, office):
    invoice = office.approved()
    payment = till.pay("100")
    till.apply(payment, (invoice, "50"))
    assert error(till.apply(payment, (invoice, "100"), status=409)) == "version_conflict"


def test_paid_invoices_and_credit_notes(till, office):
    invoice = office.approved()
    payment = till.pay("550", (invoice, "550"))
    invoice = till.invoice(invoice)
    office.act(invoice, "cancel", 409, reason="X")

    # Half the goods came back, so the half already paid settles it.
    line = {"invoice_item_id": invoice["items"][0]["id"], "quantity": "5"}
    invoice = office.act(invoice, "credit-notes", 201, reason="Returned", items=[line])
    assert state(invoice) == ("paid", "550.00", "0.00")

    # A paid invoice is corrected by taking the payment off first.
    office.act(invoice, "correct", 409, reason="X")
    till.apply(payment)
    invoice = till.invoice(invoice)
    assert state(invoice) == ("approved", "0.00", "550.00")
    office.act(invoice, "correct", 201, reason="Wrong")


def test_paid_invoice_can_still_be_marked_as_sent(till, office):
    invoice = office.approved()
    till.pay("1100", (invoice, "1100"))
    marked = office.act(till.invoice(invoice), "mark-sent")
    assert (marked["status"], marked["was_sent"]) == ("paid", True)
    office.act(marked, "mark-sent", 409)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE payments SET amount = amount + 1",
        "UPDATE payments SET paid_on = paid_on - 1",
        "DELETE FROM payments",
        "UPDATE invoices SET amount_paid = amount_paid - 1",
        "UPDATE payment_allocations SET amount = amount + 1",
        "DELETE FROM payment_allocations",
    ],
)
def test_database_protects_payments(till, office, statement):
    till.pay("100", (office.approved(), "100"))
    session = office.world.session
    with pytest.raises(DBAPIError, match=r"payment"):
        session.execute(text(statement))
        session.commit()
    session.rollback()


@pytest.mark.parametrize("role", ["manager", "accountant", "sales", "viewer"])
def test_what_each_role_can_do(till, office, role):
    headers = office.world.person(f"{role}@example.com", office.company, role)
    payment, manages = till.pay("10"), role in ("manager", "accountant")

    office.get(f"payments/{payment['id']}", headers=headers)
    office.get(f"customers/{office.customer['id']}/ledger", headers=headers)
    till.pay("20", status=201 if manages else 403, headers=headers)
    may_report = 200 if role != "sales" else 403
    office.request("GET", "reports/daily-sales", status=may_report, headers=headers)


def test_receipt_shows_what_was_paid(till, office):
    invoice = office.approved()
    payment = till.pay("1500", (invoice, "1100"), reference="TRX-77", notes="Thank you")
    session = office.world.session
    session.execute(text("UPDATE customers SET business_name = 'Renamed'"))
    session.commit()

    printed = office.pdf_text_at(f"payments/{payment['id']}/receipt")

    expected = ("PAYMENT RECEIPT", "RC-1", "Bank transfer", "TRX-77", "Buyer Ltd")
    for value in (*expected, invoice["number"], "1,500.00", "Kept on account", "400.00"):
        assert value in printed, value
    assert "Renamed" not in printed and "Everfine Printers" not in printed


def test_search_and_dashboard(till, office):
    invoice = office.approved()
    till.pay("100", (invoice, "100"), reference="TRX-1")
    till.pay("50", method="cash")
    till.void(till.pay("25"))

    assert office.get("payments")["total"] == 3
    assert office.get("payments?search=trx-1")["total"] == 1
    assert office.get("payments?method=cash")["total"] == 1
    figures = office.world.client.get("/api/v1/dashboard", headers=office.headers).json()
    assert [row["amount"] for row in figures["recent_payments"]] == ["50.00", "100.00"]
    assert (figures["partially_paid"], figures["unpaid"]) == (1, 0)
    assert figures["outstanding"] == "1000.00"


def test_ledger_runs_from_the_opening_balance(till, office):
    old = str(office.today - timedelta(days=40))
    earlier = office.approved(issue_date=old)
    till.pay("100", (earlier, "100"), paid_on=old)
    invoice = office.approved(po_number="PO-1")
    line = {"invoice_item_id": invoice["items"][0]["id"], "quantity": "1"}
    office.act(invoice, "credit-notes", 201, reason="Returned", items=[line])
    till.pay("2000", (earlier, "1000"))
    till.void(till.pay("5"))
    office.act(office.approved(), "cancel", reason="Mistake")

    path = f"customers/{office.customer['id']}/ledger"
    whole = office.get(path)
    assert [row["cells"][5] for row in whole["rows"]] == [
        "1100.00",
        "1000.00",
        "2100.00",
        "1990.00",
        "-10.00",
    ]
    assert whole["totals"][3:] == ["2200.00", "2210.00", "-10.00"]

    recent = office.get(f"{path}?date_from={office.today}")
    assert recent["rows"][0]["cells"][2:] == ["Opening balance", None, None, "1000.00"]
    assert recent["totals"][3:] == ["1100.00", "2110.00", "-10.00"]
    balance = till.balance()
    assert (balance["outstanding"], balance["unapplied"]) == ("990.00", "1000.00")
