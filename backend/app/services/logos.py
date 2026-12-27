"""Company logo files.

An upload is decoded and written again as PNG. What is stored is therefore always
a plain image, whatever the uploaded file also contained.
"""

import io
import uuid
import warnings
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from app.core.config import get_settings
from app.core.errors import AppError

MAX_BYTES = 2 * 1024 * 1024
MAX_PIXELS = 25_000_000
MAX_SIDE = 1600


def save(company_id: uuid.UUID, content: bytes) -> str:
    """Store a logo and return its path relative to the storage folder."""
    if len(content) > MAX_BYTES:
        raise AppError(413, "file_too_large", "The logo must be 2 MB or smaller.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(content), formats=["PNG", "JPEG", "WEBP"])
            # The size comes from the header, before any pixels are decoded.
            if image.width * image.height > MAX_PIXELS:
                raise AppError(400, "image_too_large", "The logo has too many pixels.")
            image = image.convert("RGBA")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError):
        raise AppError(
            400, "invalid_image", "Upload the logo as a PNG, JPEG or WebP image."
        ) from None
    image.thumbnail((MAX_SIDE, MAX_SIDE))

    relative = f"companies/{company_id}/logo-{uuid.uuid4().hex}.png"
    path = get_settings().storage_dir / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG")
    return relative


def find(relative: str | None) -> Path | None:
    if relative is None:
        return None
    path = get_settings().storage_dir / relative
    return path if path.is_file() else None


def remove(relative: str | None) -> None:
    if relative is not None:
        (get_settings().storage_dir / relative).unlink(missing_ok=True)
