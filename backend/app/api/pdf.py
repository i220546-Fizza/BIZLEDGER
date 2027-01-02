from typing import Annotated

from fastapi import Query, Response

from app.documents.layout import PaperSize

# The sheet a document is laid out for: ?paper=A5
Paper = Annotated[PaperSize, Query()]


class PDFResponse(Response):
    media_type = "application/pdf"


def pdf_response(content: bytes, name: str) -> PDFResponse:
    safe = "".join(char if char.isalnum() or char in "-_" else "-" for char in name)
    return PDFResponse(content, headers={"Content-Disposition": f'inline; filename="{safe}.pdf"'})
