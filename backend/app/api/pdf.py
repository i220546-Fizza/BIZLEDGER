from fastapi import Response


class PDFResponse(Response):
    media_type = "application/pdf"


def pdf_response(content: bytes, name: str) -> PDFResponse:
    safe = "".join(char if char.isalnum() or char in "-_" else "-" for char in name)
    return PDFResponse(content, headers={"Content-Disposition": f'inline; filename="{safe}.pdf"'})
