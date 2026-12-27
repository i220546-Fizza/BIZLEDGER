"""Invoice arithmetic and amounts in words."""

from decimal import Decimal as D

import pytest

from app.core.errors import AppError
from app.documents.words import amount_in_words
from app.services.amounts import add_up, calculate_line


def line(quantity, price, discount="0", rate="0", *, includes_tax=False):
    return calculate_line(D(quantity), D(price), D(discount), D(rate), includes_tax=includes_tax)


@pytest.mark.parametrize(
    ("args", "includes_tax", "net", "tax", "gross"),
    [
        (("100", "35", "0", "18"), False, "3500.00", "630.00", "4130.00"),
        # Discount first, then tax on what is left.
        (("100", "35", "500", "18"), False, "3000.00", "540.00", "3540.00"),
        # The same sale with the tax already inside the price.
        (("100", "41.30", "0", "18"), True, "3500.00", "630.00", "4130.00"),
        (("100", "41.30", "590", "18"), True, "3000.00", "540.00", "3540.00"),
        # Half a paisa rounds up: 0.05 at 10% is 0.005.
        (("1", "0.05", "0", "10"), False, "0.05", "0.01", "0.06"),
        (("1", "100", "0", "18"), True, "84.75", "15.25", "100.00"),
        (("2.5", "10.01", "0", "0"), False, "25.03", "0.00", "25.03"),
        (("1", "10", "10", "18"), False, "0.00", "0.00", "0.00"),
    ],
)
def test_one_line(args, includes_tax, net, tax, gross):
    result = line(*args, includes_tax=includes_tax)

    assert (result.net_amount, result.tax_amount, result.gross_amount) == (D(net), D(tax), D(gross))


@pytest.mark.parametrize("includes_tax", [True, False])
def test_totals_always_add_up(includes_tax):
    prices = ("0.01", "0.99", "3.33", "19.99", "1234.57")
    rates = ("0", "1", "17", "18.5", "100")
    lines = [
        line(quantity, price, "0.01", rate, includes_tax=includes_tax)
        for price in prices
        for rate in rates
        for quantity in ("1", "3", "7.125")
    ]

    totals = add_up(lines)

    assert totals.total == totals.subtotal - totals.discount_total + totals.tax_total
    assert totals.total == sum(item.gross_amount for item in lines)
    assert all(item.net_amount == item.subtotal - item.discount for item in lines)


def test_discount_cannot_exceed_the_line():
    with pytest.raises(AppError):
        line("1", "10", "10.01")


@pytest.mark.parametrize(
    ("amount", "words"),
    [
        ("0", "Rupees Zero Only"),
        ("15.05", "Rupees Fifteen and Paisa Five Only"),
        ("342", "Rupees Three Hundred Forty-Two Only"),
        ("100000", "Rupees One Hundred Thousand Only"),
        (
            "12345678.90",
            "Rupees Twelve Million Three Hundred Forty-Five Thousand "
            "Six Hundred Seventy-Eight and Paisa Ninety Only",
        ),
    ],
)
def test_amount_in_words(amount, words):
    assert amount_in_words(D(amount)) == words
