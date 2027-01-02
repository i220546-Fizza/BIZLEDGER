"""Turns invoices, credit notes, quotations and payments into printable documents."""

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.documents.layout import Column, Document, PaperSize, render
from app.documents.words import amount_in_words
from app.models import (
    Company,
    CreditNote,
    Invoice,
    InvoiceItem,
    Payment,
    Quotation,
    QuotationItem,
)
from app.services import documents, logos, payments

TAX_COLUMNS = [
    Column("Qty.", 0.095, "center"),
    Column("Description of Goods", 0.315, "left"),
    Column("Price", 0.11),
    Column("Tax Rate", 0.07),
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

RECEIPT_COLUMNS = [
    Column("Invoice / Memo No.", 0.4, "left"),
    Column("Date", 0.2),
    Column("Total", 0.2),
    Column("Paid Now", 0.2),
]


def invoice_pdf(
    session: Session, company: Company, invoice: Invoice, paper: PaperSize = "A4"
) -> bytes:
    is_taxed = invoice.kind == "sales_tax"
    footnotes = _amount_notes(invoice)
    design = documents.design_of(session, invoice, company)
    if design["invoice_note"]:
        footnotes.append(f"Note: {design['invoice_note']}")
    if invoice.payment_terms:
        footnotes.append(f"Payment terms: {invoice.payment_terms}")
    if invoice.notes:
        footnotes.append(invoice.notes)

    left = [
        ("Inv. No." if is_taxed else "Memo No.", invoice.number or "Not issued yet"),
        ("Date :", _date(invoice.issue_date)),
    ]
    if invoice.due_date:
        left.append(("Due Date :", _date(invoice.due_date)))
    if invoice.quotation:
        left.append(("Quotation :", invoice.quotation.number))
    return _render(
        session,
        company,
        invoice,
        paper,
        # Buyers need a tax invoice to claim the tax, so that name stays on taxed ones.
        title="SALES TAX INVOICE" if is_taxed else "CASH MEMO",
        left=left,
        rows=_rows(invoice),
        totals=_totals(invoice),
        total=invoice.total,
        footnotes=footnotes,
        # A draft has no mark; its number reads "Not issued yet".
        watermark="CANCELLED" if invoice.status == "cancelled" else None,
    )


def credit_note_pdf(
    session: Session, company: Company, note: CreditNote, paper: PaperSize = "A4"
) -> bytes:
    invoice = note.invoice
    is_taxed = invoice.kind == "sales_tax"
    rows = [
        [
            _quantity(item.quantity, item.invoice_item.unit),
            item.invoice_item.description,
            _money(item.invoice_item.unit_price),
            *([_rate(item.invoice_item)] if is_taxed else []),
            *_amounts((item.net_amount, item.tax_amount, item.gross_amount), is_taxed),
        ]
        for item in note.items
    ]
    return _render(
        session,
        company,
        invoice,
        paper,
        title="CREDIT NOTE",
        left=[
            ("Credit No.", note.number),
            ("Date :", _date(note.issue_date)),
            (
                "For Invoice :" if is_taxed else "Cash Memo :",
                f"{invoice.number}, {_date(invoice.issue_date)}",
            ),
        ],
        rows=rows,
        totals=_amounts((note.net_total, note.tax_total, note.total), is_taxed),
        total=note.total,
        footnotes=[f"Reason: {note.reason}"],
        watermark=None,
    )


def quotation_pdf(
    session: Session, company: Company, quotation: Quotation, paper: PaperSize = "A4"
) -> bytes:
    footnotes = _amount_notes(quotation)
    if quotation.terms:
        footnotes.append(f"Terms and conditions:\n{quotation.terms}")
    if quotation.notes:
        footnotes.append(quotation.notes)
    return _render(
        session,
        company,
        quotation,
        paper,
        title="QUOTATION",
        left=[
            ("Quotation No.", quotation.number or "Not issued yet"),
            ("Date :", _date(quotation.issue_date)),
            ("Valid Until :", _date(quotation.valid_until)),
        ],
        rows=_rows(quotation),
        totals=_totals(quotation),
        total=quotation.total,
        footnotes=footnotes,
        watermark=None if quotation.issued_at else "DRAFT",
    )


def receipt_pdf(payment: Payment, paper: PaperSize = "A4") -> bytes:
    """A receipt is always printed from the copies made when it was recorded."""
    rows = [
        [
            row.invoice.number,
            _date(row.invoice.issue_date),
            _money(row.invoice.total),
            _money(row.amount),
        ]
        for row in payment.allocations
    ]
    if payment.unapplied:
        rows.append(["Kept on account", "", "", _money(payment.unapplied)])
    left = [
        ("Receipt No.", payment.number),
        ("Date :", _date(payment.paid_on)),
        ("Method :", payments.METHOD_NAMES[payment.method]),
    ]
    if payment.reference:
        left.append(("Reference :", payment.reference))
    buyer, seller, design = payment.buyer, payment.seller, payment.design
    left.append(("Customer :", buyer["name"] or ""))
    if buyer["address"]:
        left.append(("Address :", buyer["address"]))
    footnotes = [payment.notes] if payment.notes else []
    if design["show_amount_in_words"]:
        footnotes.insert(0, amount_in_words(payment.amount))
    return _draw(
        seller,
        design,
        paper,
        title="PAYMENT RECEIPT",
        left=left,
        right=[("N.T.N. No.", seller["ntn"] or "")],
        columns=RECEIPT_COLUMNS,
        rows=rows,
        totals=[_money(payment.amount)],
        total_label="AMOUNT RECEIVED",
        footnotes=footnotes,
        watermark="VOID" if payment.voided_at else None,
    )


def _rows(document: documents.Document) -> list[list[str]]:
    rows = []
    for item in document.items:
        description = item.description
        if item.discount:
            description += f"\nLess discount: {_money(item.discount)}"
        cells = [_quantity(item.quantity, item.unit), description, _money(item.unit_price)]
        if document.kind == "sales_tax":
            cells.append(_rate(item))
        amounts = (item.net_amount, item.tax_amount, item.gross_amount)
        rows.append(cells + _amounts(amounts, document.kind == "sales_tax"))
    return rows


def _totals(document: documents.Document) -> list[str]:
    net_total = document.total - document.tax_total
    amounts = (net_total, document.tax_total, document.total)
    return _amounts(amounts, document.kind == "sales_tax")


def _amount_notes(document: documents.Document) -> list[str]:
    """What the totals row does not say about how the amounts came about."""
    notes = []
    if document.discount_total:
        subtotal, discount = _money(document.subtotal), _money(document.discount_total)
        notes.append(f"Subtotal {subtotal}, less discount {discount}.")
    if document.prices_include_tax:
        notes.append("Prices include sales tax.")
    return notes


def _render(
    session: Session,
    company: Company,
    document: documents.Document,
    paper: PaperSize,
    *,
    title: str,
    left: list[tuple[str, str]],
    rows: list[list[str]],
    totals: list[str],
    total: Decimal,
    footnotes: list[str],
    watermark: str | None,
) -> bytes:
    seller = documents.seller_of(document, company)
    buyer = documents.buyer_of(document)
    design = documents.design_of(session, document, company)
    is_taxed = document.kind == "sales_tax"

    left = [*left, ("Buyer's Name :", buyer["name"] or "")]
    if buyer["address"]:
        left.append(("Address :", buyer["address"]))
    # A buyer without an NTN is named by their CNIC, which is kept in the same field.
    left.append(("NTN / CNIC", buyer["ntn"] or ""))
    # A quotation asks for no payment, so it shows neither bank details nor a PO number.
    is_quotation = isinstance(document, Quotation)
    right = [] if is_quotation else [("PO No.", document.po_number or "")]
    if is_taxed:
        left.append(("S.T.R.N.", buyer["strn"] or ""))
        right.append(("Sales Tax No.", seller["strn"] or ""))
    right.append(("N.T.N. No.", seller["ntn"] or ""))
    if seller["cnic"] and not is_quotation:
        right.append(("C.N.I.C. No.", seller["cnic"]))
    if seller["bank_details"] and not is_quotation:
        right.append(("Bank Details", seller["bank_details"]))
    if not is_taxed:
        # A tax invoice shows what the law asks for even when it is blank. Others need not.
        left = [(label, value) for label, value in left if value]
        right = [(label, value) for label, value in right if value]
    if design["show_amount_in_words"]:
        footnotes = [amount_in_words(total), *footnotes]

    return _draw(
        seller,
        design,
        paper,
        title=title,
        left=left,
        right=right,
        columns=TAX_COLUMNS if is_taxed else PLAIN_COLUMNS,
        rows=rows,
        totals=totals,
        total_label="TOTAL AMOUNT",
        footnotes=footnotes,
        watermark=watermark,
    )


def _draw(seller: dict, design: dict, paper: PaperSize, **content) -> bytes:
    """Add the company's own heading, colours and address."""
    return render(
        Document(
            seller_name=seller["name"] or "",
            logo=logos.find(seller["logo_path"]),
            accent=design["accent_color"],
            address=seller["address"] or "",
            phones=[part.strip() for part in (seller["phone"] or "").split(",") if part.strip()],
            email=seller["email"] or "",
            **content,
        ),
        paper,
    )


def _amounts(amounts: tuple[Decimal, Decimal, Decimal], is_taxed: bool) -> list[str]:
    """Net, tax and gross; or only the amount on a non-tax document."""
    return [_money(amount) for amount in (amounts if is_taxed else amounts[2:])]


def _rate(line: InvoiceItem | QuotationItem) -> str:
    return "Exempt" if line.tax_category == "exempt" else f"{line.tax_rate.normalize():f}%"


def _money(amount: Decimal) -> str:
    return f"{amount:,.2f}"


def _quantity(quantity: Decimal, unit: str | None) -> str:
    return f"{quantity.normalize():,f}" + (f" {unit}" if unit else "")


def _date(day: date) -> str:
    return f"{day.day}-{day:%b-%Y}"
