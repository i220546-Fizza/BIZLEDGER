"""Amounts in words, for example "Rupees One Thousand Five Hundred and Paisa Fifty Only"."""

from decimal import Decimal

ONES = [
    "Zero",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
    "Thirteen",
    "Fourteen",
    "Fifteen",
    "Sixteen",
    "Seventeen",
    "Eighteen",
    "Nineteen",
]
TENS = ["Zero", "Ten", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
# In groups of three digits, like the commas in the printed amounts.
SCALES = ((10**9, "Billion"), (10**6, "Million"), (10**3, "Thousand"), (100, "Hundred"))


def number_in_words(number: int) -> str:
    for size, name in SCALES:
        if number >= size:
            rest = number % size
            words = f"{number_in_words(number // size)} {name}"
            return f"{words} {number_in_words(rest)}" if rest else words
    if number < 20:
        return ONES[number]
    ones = number % 10
    return f"{TENS[number // 10]}-{ONES[ones]}" if ones else TENS[number // 10]


def amount_in_words(amount: Decimal) -> str:
    rupees, paisa = divmod(int(amount * 100), 100)
    words = f"Rupees {number_in_words(rupees)}"
    if paisa:
        words += f" and Paisa {number_in_words(paisa)}"
    return f"{words} Only"
