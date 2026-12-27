"""Turns invoices and credit notes into printable documents."""

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.documents.layout import Column, Document, render
from app.documents.words import amount_in_words
from app.models import Company, CreditNote, Invoice
from app.services import invoices, logos

TAX_COLUMNS = [
    Column("Qty.", 0.095, "center"),
    Column("Description of Goods", 0.385, "left"),
    Column("Price", 0.11),
    Column("Value Excluding Sales Tax", 0.14),
    Column("Total Sales Tax Payable", 0.13),
    Column("Value Including Sales Tax", 0.14),
]
PLAIN_COLUMNS = [
    Column("Qty.", 0.095, "center"),
    Column("Description of Goods", 0.525, "left"),
    Column("Price", 0.17),
    Column("Amount", 0.21),
]


def invoice_pdf(session: Session, company: Company, invoice: Invoice) -> bytes:
    is_taxed = invoice.kind == "sales_tax"
    rows = []
    for item in invoice.items:
        description = item.description
        if item.discount:
            description += f"\nLess discount: {_money(item.discount)}"
        cells = [_quantity(item.quantity, item.unit), description, _money(item.unit_price)]
        amounts = (item.net_amount, item.tax_amount, item.gross_amount)
        rows.append(cells + _amounts(amounts, is_taxed))

    net_total = invoice.total - invoice.tax_total
    footnotes = []
    if invoice.discount_total:
        footnotes.append(
            f"Subtotal {_money(invoice.subtotal)}, less discount {_money(invoice.discount_total)}."
        )
    if invoice.prices_include_tax:
        footnotes.append("Prices include sales tax.")
    design = invoices.design_of(session, invoice, company)
    if design["invoice_note"]:
        footnotes.append(f"Note: {design['invoice_note']}")
    if invoice.payment_terms:
        footnotes.append(f"Payment terms: {invoice.payment_terms}")
    if invoice.notes:
        footnotes.append(invoice.notes)

    left = [("Inv. No.", invoice.number or "Not issued yet"), ("Date :", _date(invoice.issue_date))]
    if invoice.due_date:
        left.append(("Due Date :", _date(invoice.due_date)))
    watermark = "CANCELLED" if invoice.status == "cancelled" else None
    if invoice.finalized_at is None:
        watermark = "DRAFT"
    return _render(
        session,
        company,
        invoice,
        title="SALES TAX INVOICE" if is_taxed else "NON-TAX INVOICE",
        left=left,
        rows=rows,
        totals=_amounts((net_total, invoice.tax_total, invoice.total), is_taxed),
        total=invoice.total,
        footnotes=footnotes,
        watermark=watermark,
    )


def credit_note_pdf(session: Session, company: Company, note: CreditNote) -> bytes:
    invoice = note.invoice
    is_taxed = invoice.kind == "sales_tax"
    rows = [
        [
            _quantity(item.quantity, item.invoice_item.unit),
            item.invoice_item.description,
            _money(item.invoice_item.unit_price),
            *_amounts((item.net_amount, item.tax_amount, item.gross_amount), is_taxed),
        ]
        for item in note.items
    ]
    return _render(
        session,
        company,
        invoice,
        title="CREDIT NOTE",
        left=[
            ("Credit No.", note.number),
            ("Date :", _date(note.issue_date)),
            ("For Invoice :", f"{invoice.number}, {_date(invoice.issue_date)}"),
        ],
        rows=rows,
        totals=_amounts((note.net_total, note.tax_total, note.total), is_taxed),
        total=note.total,
        footnotes=[f"Reason: {note.reason}"],
        watermark=None,
    )


def _render(
    session: Session,
    company: Company,
    invoice: Invoice,
    *,
    title: str,
    left: list[tuple[str, str]],
    rows: list[list[str]],
    totals: list[str],
    total: Decimal,
    footnotes: list[str],
    watermark: str | None,
) -> bytes:
    seller = invoices.seller_of(invoice, company)
    buyer = invoices.buyer_of(invoice)
    design = invoices.design_of(session, invoice, company)
    is_taxed = invoice.kind == "sales_tax"

    left = [*left, ("Buyer's Name :", buyer["name"] or "")]
    if buyer["address"]:
        left.append(("Address :", buyer["address"]))
    left.append(("NTN No.", buyer["ntn"] or ""))
    right = [("PO No.", invoice.po_number or "")]
    if is_taxed:
        left.append(("S.T.R.N.", buyer["strn"] or ""))
        right.append(("Sales Tax No.", seller["strn"] or ""))
    right.append(("N.T.N. No.", seller["ntn"] or ""))
    if seller["cnic"]:
        right.append(("C.N.I.C. No.", seller["cnic"]))
    if seller["bank_details"]:
        right.append(("Bank Details", seller["bank_details"]))
    if design["show_amount_in_words"]:
        footnotes = [amount_in_words(total), *footnotes]

    return render(
        Document(
            title=title,
            seller_name=seller["name"] or "",
            logo=logos.find(seller["logo_path"]),
            accent=design["accent_color"],
            side_strip=design["show_side_strip"],
            left=left,
            right=right,
            columns=TAX_COLUMNS if is_taxed else PLAIN_COLUMNS,
            rows=rows,
            totals=totals,
            total_label="TOTAL AMOUNT",
            footnotes=footnotes,
            address=seller["address"] or "",
            phones=[part.strip() for part in (seller["phone"] or "").split(",") if part.strip()],
            email=seller["email"] or "",
            watermark=watermark,
        )
    )


def _amounts(amounts: tuple[Decimal, Decimal, Decimal], is_taxed: bool) -> list[str]:
    """Net, tax and gross; or only the amount on a non-tax document."""
    return [_money(amount) for amount in (amounts if is_taxed else amounts[2:])]


def _money(amount: Decimal) -> str:
    return f"{amount:,.2f}"


def _quantity(quantity: Decimal, unit: str | None) -> str:
    return f"{quantity.normalize():,f}" + (f" {unit}" if unit else "")


def _date(day: date) -> str:
    return f"{day.day}-{day:%b-%Y}"
