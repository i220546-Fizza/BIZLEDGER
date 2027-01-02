"""Draws a document on A4 or A5 in the layout of Everfine's printed sales tax invoice.

Heading in the centre, logo top right, buyer block left, seller block right, a
table whose column lines run down the page, totals under the last columns, a
signature line, and a pale strip on the right with the address.

Everything is measured in A4 points. A5 is drawn on a smaller sheet and then reduced
a little, so its letters stay larger than on an A4 page shrunk to fit.

This module only draws what it is given. app.documents.build decides the content.
"""

import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from reportlab.lib.colors import Color, HexColor, white
from reportlab.lib.pagesizes import A4, A5
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

FONTS = Path(__file__).resolve().parents[1] / "assets" / "fonts"
REGULAR, BOLD = "Carlito", "Carlito-Bold"
pdfmetrics.registerFont(TTFont(REGULAR, FONTS / "Carlito-Regular.ttf"))
pdfmetrics.registerFont(TTFont(BOLD, FONTS / "Carlito-Bold.ttf"))

PaperSize = Literal["A4", "A5"]
# The sheet, and how much the drawing is reduced on it. 10 point text is 8 point on A5.
PAPERS = {"A4": (A4, 1.0), "A5": (A5, 0.8)}
LEFT = 28
# Distances from the right edge of the page.
STRIP_LEFT, STRIP_RIGHT = 103, 29
INK = HexColor("#262626")
STRIP_COLOR = HexColor("#fafaf0")
TEXT_SIZE, LINE = 10, 12.5
ROW_GAP = 6
# Distances from the top edge of the page.
TOP = 104
TITLE_LINE = 82
TITLE_SIZE = 26
LOGO_BOTTOM = 102
FOOTNOTE_SIZE, FOOTNOTE_LINE = 8.5, 10
TOTALS_HEIGHT = 24
# The table ends here, or higher when there are many footnotes.
LOWEST_TABLE_BOTTOM = 135
FOOTNOTES_END = 80
MOST_FOOTNOTES = {"A4": 16, "A5": 8}
# The buyer and seller blocks shrink rather than reach further down than this,
# also measured from the top.
LOWEST_BLOCK_END = 322


@dataclass(frozen=True)
class Column:
    title: str
    # Share of the table's width.
    share: float
    align: str = "right"


@dataclass(frozen=True)
class Document:
    title: str
    # Kept in the file's properties, not printed on the page.
    seller_name: str
    logo: Path | None
    accent: str
    side_strip: bool
    # (label, value) pairs. A blank value still prints its label, as on the original.
    left: list[tuple[str, str]]
    right: list[tuple[str, str]]
    columns: list[Column]
    # One string for each column. Only the description column may wrap.
    rows: list[list[str]]
    totals: list[str]
    total_label: str
    # Printed below the table at the left.
    footnotes: list[str] = field(default_factory=list)
    address: str = ""
    phones: list[str] = field(default_factory=list)
    email: str = ""
    watermark: str | None = None


def render(document: Document, paper: PaperSize = "A4") -> bytes:
    """Return the PDF. Long tables continue on further pages."""
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=PAPERS[paper][0])
    canvas.setTitle(document.title)
    canvas.setAuthor(document.seller_name)
    _Page(canvas, document, paper).draw()
    canvas.save()
    return buffer.getvalue()


class _Page:
    def __init__(self, canvas: Canvas, document: Document, paper: PaperSize) -> None:
        self.canvas = canvas
        self.doc = document
        (width, height), self.scale = PAPERS[paper]
        self.width, self.height = width / self.scale, height / self.scale
        self.strip_left, self.strip_right = self.width - STRIP_LEFT, self.width - STRIP_RIGHT
        self.top = self.height - TOP
        self.most_footnotes = MOST_FOOTNOTES[paper]
        self.accent = HexColor(document.accent)
        self.right_edge = (self.strip_left - 5) if document.side_strip else self.width - LEFT
        width = self.right_edge - LEFT
        self.edges = [LEFT]
        shares = [column.share for column in document.columns]
        if paper == "A5" and document.columns[0].align == "center":
            # Quantities such as "10,000 pcs" need the room more than the description.
            shares[0] += 0.03
            shares[1] -= 0.03
        for share in shares:
            self.edges.append(self.edges[-1] + width * share)
        self.blocks = self._measure_blocks()
        self.first_total = self.edges[len(document.columns) - len(document.totals)]
        self.footnotes = self._wrap_footnotes()
        self.text_pages = self._split_text_pages()
        needed = FOOTNOTES_END + len(self.footnotes) * FOOTNOTE_LINE + 12
        self.table_bottom = max(LOWEST_TABLE_BOTTOM, needed)
        self.header_lines = [
            simpleSplit(column.title, BOLD, TEXT_SIZE, self._width(index) - 8)
            for index, column in enumerate(document.columns)
        ]
        self.header_height = max(len(lines) for lines in self.header_lines) * LINE + 8

    # Layout ------------------------------------------------------------------

    def draw(self) -> None:
        lines = self._table_lines()
        table_top = self.blocks["bottom"] - 10
        first = table_top - self.header_height
        # Every page repeats the full heading, so a loose page is still complete.
        pages = self._split_pages(lines, first - self.table_bottom - ROW_GAP)
        for number, page_lines in enumerate(pages, start=1):
            self._frame()
            self._title()
            self._blocks()
            self._table(table_top, page_lines)
            if number == len(pages):
                self._totals()
            else:
                self._text(LEFT + 4, self.table_bottom - 14, "Continued on the next page")
            self._finish_page(number, len(pages) + len(self.text_pages))
        for number, text in enumerate(self.text_pages, start=len(pages) + 1):
            self._frame()
            self._title()
            y = self.top - FOOTNOTE_LINE
            for line in text:
                self._text(LEFT + 4, y, line, size=FOOTNOTE_SIZE)
                y -= FOOTNOTE_LINE
            self._finish_page(number, len(pages) + len(self.text_pages))

    def _finish_page(self, number: int, count: int) -> None:
        if count > 1:
            self._text(self.right_edge, 24, f"Page {number} of {count}", size=8, align="right")
        self.canvas.showPage()

    def _table_lines(self) -> list[tuple[list[str], float]]:
        """Split rows into printed lines, so even a very long row can cross a page.

        Each line comes with the space above it, which sets rows apart.
        """
        lines = []
        description = next(i for i, c in enumerate(self.doc.columns) if c.align == "left")
        for row in self.doc.rows:
            wrapped = self._wrap(row[description], self._width(description) - 8)
            for index, text in enumerate(wrapped):
                cells = list(row) if index == 0 else [""] * len(row)
                cells[description] = text
                lines.append((cells, 0 if index else ROW_GAP))
        return lines

    @staticmethod
    def _split_pages(lines: list, room: float) -> list[list]:
        pages, used = [[]], 0.0
        for cells, gap in lines:
            if used + gap + LINE > room and pages[-1]:
                pages.append([])
                used = 0.0
            pages[-1].append((cells, gap))
            used += gap + LINE
        return pages

    def _split_text_pages(self) -> list[list[str]]:
        """Move footnotes to pages of their own when they would crowd out the table."""
        if len(self.footnotes) <= self.most_footnotes:
            return []
        width = self.right_edge - LEFT - 8
        lines = [" ".join(self.doc.left[0]), ""]
        for note in self.doc.footnotes:
            for paragraph in note.splitlines():
                lines += self._wrap(paragraph, width, size=FOOTNOTE_SIZE) or [""]
            lines.append("")
        self.footnotes = ["Terms and notes are on the next page."]
        room = int((self.top - FOOTNOTES_END) / FOOTNOTE_LINE)
        return [lines[start : start + room] for start in range(0, len(lines), room)]

    def _wrap_footnotes(self) -> list[str]:
        """Lines beside the totals are short; lines below them use the full width."""
        narrow = self.first_total - LEFT - 100
        wide = self.right_edge - LEFT - 8
        beside = int(TOTALS_HEIGHT / FOOTNOTE_LINE) + 1
        lines: list[str] = []
        for note in self.doc.footnotes:
            for paragraph in note.splitlines():
                rest = paragraph
                while rest:
                    width = narrow if len(lines) < beside else wide
                    line = self._wrap(rest, width, size=FOOTNOTE_SIZE)[0]
                    lines.append(line)
                    rest = rest.strip()[len(line) :].strip()
        return lines

    def _measure_blocks(self) -> dict:
        """Wrap the buyer and seller blocks, in smaller type if they are very long."""
        size, lowest = TEXT_SIZE, self.height - LOWEST_BLOCK_END
        while (blocks := self._blocks_at(size))["bottom"] < lowest and size > 4:
            size -= 0.5
        return blocks

    def _blocks_at(self, size: float) -> dict:
        line = LINE * size / TEXT_SIZE
        middle = self.edges[2]
        left = [
            (label, self._wrap(value, middle - LEFT - 82, size=size) or [""])
            for label, value in self.doc.left
        ]
        right = [
            (label, self._wrap(value, self.right_edge - middle - 86, size=size) or [""])
            for label, value in self.doc.right
        ]
        heights = [sum(len(value) * line + 5 for _, value in side) for side in (left, right)]
        return {
            "left": left,
            "right": right,
            "bottom": self.top - max(heights),
            "size": size,
            "line": line,
        }

    # Drawing -----------------------------------------------------------------

    def _frame(self) -> None:
        doc, canvas = self.doc, self.canvas
        # Starts every page, so the rest of the page is reduced with it.
        canvas.scale(self.scale, self.scale)
        if doc.watermark:
            canvas.saveState()
            canvas.setFillColor(Color(0.64, 0.29, 0.17, alpha=0.13))
            canvas.translate(LEFT + (self.right_edge - LEFT) / 2, self.height * 0.475)
            canvas.rotate(50)
            canvas.setFont(BOLD, 92)
            canvas.drawCentredString(0, 0, doc.watermark)
            canvas.restoreState()

        address = [line for line in doc.address.splitlines() if line.strip()]
        if doc.side_strip:
            canvas.setFillColor(STRIP_COLOR)
            canvas.rect(
                self.strip_left,
                0,
                self.strip_right - self.strip_left,
                self.height,
                stroke=0,
                fill=1,
            )
            width = self.strip_right - self.strip_left - 4
            lines = []
            for text in [*address, *doc.phones]:
                lines += self._wrap(text, width, size=8)
            y = 36 + (len(lines) - 1) * 10
            for text in lines:
                self._text(
                    (self.strip_left + self.strip_right) / 2, y, text, size=8, align="center"
                )
                y -= 10
            if doc.email:
                canvas.saveState()
                canvas.translate(self.strip_right + 13, 36)
                canvas.rotate(90)
                self._text(0, 0, doc.email, size=11)
                canvas.restoreState()
        else:
            canvas.setStrokeColor(self.accent)
            canvas.setLineWidth(0.6)
            canvas.line(LEFT, 52, self.right_edge, 52)
            contact = "   ".join(part for part in [*doc.phones, doc.email] if part)
            width = self.right_edge - LEFT - 70
            size = 8.0
            place = ", ".join(part.strip().rstrip(",") for part in address)
            while len(lines := self._wrap(place, width, size=size)) > 2 and size > 4:
                size -= 0.5
            for index, text in enumerate([*lines, contact]):
                self._text(LEFT, 42 - index * 10, text, size=size)

    def _title(self) -> None:
        doc = self.doc
        centre = LEFT + (self.right_edge - LEFT) / 2
        # The logo's box reaches past the table, as on the original.
        box_right, box_width, box_height = self.width - LEFT, 108, 54
        if doc.logo is not None:
            # On a narrow page a long title moves left to stay clear of the logo.
            half = pdfmetrics.stringWidth(doc.title, BOLD, TITLE_SIZE) / 2
            centre = min(centre, box_right - box_width - 10 - half)
        self._text(
            centre,
            self.height - TITLE_LINE,
            doc.title,
            size=TITLE_SIZE,
            bold=True,
            align="center",
            accent=True,
        )
        if doc.logo is not None:
            image = ImageReader(str(doc.logo))
            width, height = image.getSize()
            scale = min(box_width / width, box_height / height)
            self.canvas.drawImage(
                image,
                box_right - width * scale,
                self.height - LOGO_BOTTOM + (box_height - height * scale) / 2,
                width * scale,
                height * scale,
                mask="auto",
            )

    def _blocks(self) -> None:
        for side, x, value_x in (
            ("left", LEFT + 3, LEFT + 80),
            ("right", self.edges[2] + 4, self.edges[2] + 84),
        ):
            size, line = self.blocks["size"], self.blocks["line"]
            y = self.top - line + 3
            for label, value in self.blocks[side]:
                self._text(x, y, label, size=size, bold=True)
                for text in value:
                    self._text(value_x, y, text, size=size)
                    y -= line
                y -= 5

    def _table(self, top: float, lines: list[tuple[list[str], float]]) -> None:
        canvas = self.canvas
        canvas.setStrokeColor(self.accent)
        canvas.setLineWidth(0.8)
        canvas.rect(LEFT, self.table_bottom, self.right_edge - LEFT, top - self.table_bottom)
        canvas.line(LEFT, top - self.header_height, self.right_edge, top - self.header_height)
        for x in self.edges[1:-1]:
            canvas.line(x, self.table_bottom, x, top)

        for index, title in enumerate(self.header_lines):
            y = top - (self.header_height - len(title) * LINE) / 2 - LINE + 3
            for text in title:
                self._text(self.edges[index] + 4, y, text, bold=True)
                y -= LINE
        y = top - self.header_height - LINE + 4
        for cells, gap in lines:
            y -= gap
            self._cells(y, cells)
            y -= LINE

    def _cells(self, y: float, cells: list[str], *, bold: bool = False) -> None:
        for index, text in enumerate(cells):
            align = self.doc.columns[index].align
            x = {
                "left": self.edges[index] + 4,
                "center": (self.edges[index] + self.edges[index + 1]) / 2,
                "right": self.edges[index + 1] - 4,
            }[align]
            # A very large amount shrinks instead of running into its neighbour.
            size = TEXT_SIZE
            font = BOLD if bold else REGULAR
            while size > 5 and pdfmetrics.stringWidth(text, font, size) > self._width(index) - 6:
                size -= 0.5
            self._text(x, y, text, size=size, bold=bold, align=align)

    def _totals(self) -> None:
        count = len(self.doc.totals)
        first = len(self.doc.columns) - count
        bottom = self.table_bottom - TOTALS_HEIGHT
        self.canvas.setStrokeColor(self.accent)
        self.canvas.rect(
            self.edges[first], bottom, self.right_edge - self.edges[first], TOTALS_HEIGHT
        )
        for x in self.edges[first + 1 : -1]:
            self.canvas.line(x, bottom, x, self.table_bottom)
        self._cells(bottom + 8, [""] * first + self.doc.totals, bold=True)
        self._text(
            self.edges[first] - 6, bottom + 8, self.doc.total_label, bold=True, align="right"
        )

        y = self.table_bottom - 12
        for text in self.footnotes:
            self._text(LEFT + 4, y, text, size=FOOTNOTE_SIZE)
            y -= FOOTNOTE_LINE

        self._text(LEFT + 3, 62, "Signature :", bold=True)
        self.canvas.setStrokeColor(INK)
        self.canvas.setDash(1, 2)
        self.canvas.line(LEFT + 56, 60, LEFT + 190, 60)
        self.canvas.setDash()

    # Text --------------------------------------------------------------------

    def _width(self, index: int) -> float:
        return self.edges[index + 1] - self.edges[index]

    @staticmethod
    def _wrap(text: str, width: float, *, size: float = TEXT_SIZE, bold: bool = False) -> list[str]:
        """Break into lines, also inside a word that is wider than the space."""
        font = BOLD if bold else REGULAR
        lines = []
        for line in simpleSplit(text.replace("\t", " "), font, size, width):
            while pdfmetrics.stringWidth(line, font, size) > width and len(line) > 1:
                cut = len(line) - 1
                while cut > 1 and pdfmetrics.stringWidth(line[:cut], font, size) > width:
                    cut -= 1
                lines.append(line[:cut])
                line = line[cut:]
            lines.append(line)
        return lines

    def _text(
        self,
        x: float,
        y: float,
        text: str,
        *,
        size: float = TEXT_SIZE,
        bold: bool = False,
        align: str = "left",
        accent: bool = False,
    ) -> None:
        self.canvas.setFillColor(self.accent if accent else INK)
        self.canvas.setFont(BOLD if bold else REGULAR, size)
        draw = {
            "left": self.canvas.drawString,
            "center": self.canvas.drawCentredString,
            "right": self.canvas.drawRightString,
        }[align]
        draw(x, y, text)
        self.canvas.setFillColor(white)
