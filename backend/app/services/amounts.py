"""Invoice arithmetic. No database access, so every rule is easy to test.

Each line is rounded to two decimals, half up, and totals are sums of rounded
lines. The figures on a printed invoice therefore always add up.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.core.errors import AppError

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
LIMIT = Decimal("999999999999.99")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class LineAmounts:
    tax_rate: Decimal
    # Before discount and without tax.
    subtotal: Decimal
    discount: Decimal
    net_amount: Decimal
    tax_amount: Decimal
    gross_amount: Decimal


@dataclass(frozen=True)
class Totals:
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    total: Decimal


def calculate_line(
    quantity: Decimal,
    unit_price: Decimal,
    discount: Decimal,
    tax_rate: Decimal,
    *,
    includes_tax: bool,
) -> LineAmounts:
    """Work out one line. The discount comes off before tax is charged."""
    before = money(quantity * unit_price)
    if before > LIMIT:
        raise AppError(422, "amount_too_large", "A line amount is too large.")
    if discount > before:
        raise AppError(422, "discount_too_large", "A discount is larger than its line.")
    after = before - discount
    if includes_tax:
        subtotal = before - _tax_inside(before, tax_rate)
        tax = _tax_inside(after, tax_rate)
        net = after - tax
    else:
        subtotal, net = before, after
        tax = money(net * tax_rate / 100)
    return LineAmounts(
        tax_rate=tax_rate,
        subtotal=subtotal,
        discount=subtotal - net,
        net_amount=net,
        tax_amount=tax,
        gross_amount=net + tax,
    )


def add_up(lines: Iterable[LineAmounts]) -> Totals:
    lines = list(lines)
    totals = Totals(
        subtotal=sum((line.subtotal for line in lines), ZERO),
        discount_total=sum((line.discount for line in lines), ZERO),
        tax_total=sum((line.tax_amount for line in lines), ZERO),
        total=sum((line.gross_amount for line in lines), ZERO),
    )
    if totals.total > LIMIT:
        raise AppError(422, "amount_too_large", "The cash memo total is too large.")
    return totals


def _tax_inside(amount: Decimal, tax_rate: Decimal) -> Decimal:
    return money(amount * tax_rate / (100 + tax_rate))
