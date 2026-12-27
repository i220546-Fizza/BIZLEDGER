from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints, field_validator


class InputModel(BaseModel):
    """Request body: unknown fields are rejected, so a typo is never ignored."""

    model_config = ConfigDict(extra="forbid")


class FormModel(InputModel):
    """A form where leaving a field empty clears it. Required fields then fail."""

    @field_validator("*", mode="before")
    @classmethod
    def _blank_is_none(cls, value):
        return None if isinstance(value, str) and not value.strip() else value


def few_lines(value: str | None) -> str | None:
    """For text printed below a table, where there is room for only so many lines."""
    if value is not None and len(value.splitlines()) > 12:
        raise ValueError("Use at most 12 lines.")
    return value


class Page[T](BaseModel):
    items: list[T]
    total: int


def one_line(value: str) -> str:
    if len(value.splitlines()) > 1:
        raise ValueError("Use one line.")
    return value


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


Name = Annotated[text(200, min_length=1), AfterValidator(one_line)]
