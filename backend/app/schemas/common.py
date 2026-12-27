from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints


class InputModel(BaseModel):
    """Request body: unknown fields are rejected, so a typo is never ignored."""

    model_config = ConfigDict(extra="forbid")


def _printable(value: str) -> str:
    if any(ord(char) < 32 and char not in "\n\r\t" for char in value):
        raise ValueError("Remove the control characters.")
    return value


def text(max_length: int, min_length: int = 0):
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length),
        AfterValidator(_printable),
    ]


Name = text(200, min_length=1)
