"""Writes a report as CSV or PDF."""

import csv
import io
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

from app.documents.layout import BOLD, REGULAR
from app.schemas.report import Cell, Column, Report

MARGIN = 36
RULE = HexColor("#d9d4c5")
HEADER = HexColor("#f6f3ea")
NUMBERS = ("count", "money", "percent")


def to_csv(report: Report) -> bytes:
    """Plain values, so a spreadsheet can calculate with them."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([_safe(column.label) for column in report.columns])
    lines = [row.cells for row in report.rows]
    for cells in [*lines, report.totals] if report.totals else lines:
        writer.writerow(
            [_plain(cell, column) for cell, column in zip(cells, report.columns, strict=True)]
        )
    # The mark at the start makes Excel read the file as UTF-8.
    return buffer.getvalue().encode("utf-8-sig")


def _plain(cell: Cell, column: Column) -> str:
    if cell is None:
        return ""
    if isinstance(cell, str):
        return _safe(cell)
    if isinstance(cell, date) and column.kind in ("month", "year"):
        return cell.isoformat()[: 7 if column.kind == "month" else 4]
    return str(cell)


def _safe(value: str) -> str:
    """Stop a spreadsheet from running text such as a customer name as a formula."""
    return f"'{value}" if value.lstrip()[:1] in ("=", "+", "-", "@") else value


def to_pdf(report: Report, accent: str) -> bytes:
    wide = len(report.columns) > 6
    size = landscape(A4) if wide else A4
    style = ParagraphStyle("cell", fontName=REGULAR, fontSize=9, leading=11)
    right = ParagraphStyle("number", parent=style, alignment=TA_RIGHT)
    bold = ParagraphStyle("bold", parent=style, fontName=BOLD)
    bold_right = ParagraphStyle("bold number", parent=bold, alignment=TA_RIGHT)
    title = ParagraphStyle("title", fontName=BOLD, fontSize=18, leading=24, textColor=accent)
    muted = ParagraphStyle("muted", parent=style, textColor="#5c5c52")

    def line(cells: list[Cell], normal: ParagraphStyle, number: ParagraphStyle) -> list[Paragraph]:
        return [
            Paragraph(escape(_shown(cell, column)), number if column.kind in NUMBERS else normal)
            for cell, column in zip(cells, report.columns, strict=True)
        ]

    table = [line([column.label for column in report.columns], bold, bold_right)]
    table += [line(row.cells, style, right) for row in report.rows]
    if report.totals:
        table.append(line(report.totals, bold, bold_right))
    shares = [2.0 if column.kind == "text" else 1.2 for column in report.columns]
    width = size[0] - 2 * MARGIN
    styles = [
        ("BACKGROUND", (0, 0), (-1, 0), HEADER),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if report.totals:
        styles.append(("LINEABOVE", (0, -1), (-1, -1), 1, HexColor(accent)))
    story = [
        Paragraph(escape(report.title), title),
        Paragraph(escape(report.subject), bold),
        Paragraph(_period(report), muted),
        Spacer(1, 12),
        LongTable(
            table,
            colWidths=[width * share / sum(shares) for share in shares],
            repeatRows=1,
            style=TableStyle(styles),
        ),
    ]
    if not report.rows:
        story.append(Paragraph("Nothing to report for these dates.", style))
    story += [Spacer(1, 10), Paragraph(escape(report.note), muted)]

    buffer = io.BytesIO()
    SimpleDocTemplate(
        buffer,
        pagesize=size,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN + 10,
        title=report.title,
        author=report.subject,
    ).build(story, onFirstPage=_number_page, onLaterPages=_number_page)
    return buffer.getvalue()


def _number_page(canvas: Canvas, document: SimpleDocTemplate) -> None:
    canvas.setFont(REGULAR, 8)
    canvas.drawRightString(document.pagesize[0] - MARGIN, 24, f"Page {document.page}")


def _period(report: Report) -> str:
    match report.date_from, report.date_to:
        case None, None:
            return "All dates"
        case start, None:
            return f"From {_day(start)}"
        case None, end:
            return f"Up to {_day(end)}"
        case start, end:
            return f"{_day(start)} to {_day(end)}"


def _day(day: date) -> str:
    return f"{day.day} {day:%b %Y}"


def _shown(cell: Cell, column: Column) -> str:
    if cell is None:
        return ""
    if isinstance(cell, str):
        return cell
    match column.kind:
        case "money":
            return f"{cell:,.2f}"
        case "percent":
            return f"{cell.normalize():f}%"
        case "month":
            return f"{cell:%b %Y}"
        case "year":
            return f"{cell:%Y}"
        case "date":
            return _day(cell)
    return f"{cell:,}"
