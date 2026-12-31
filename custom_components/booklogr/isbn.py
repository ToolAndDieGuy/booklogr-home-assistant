"""Checking ISBNs, so that a misread digit is caught before it's saved."""

import re
import secrets

# BookLogr can't hold a book without an ISBN, so books printed before them get a made-up code.
NO_ISBN = "NOISBN-"


def clean(value: str) -> str | None:
    """Return an ISBN-13, or None if the check digit says it was misread."""
    isbn = re.sub(r"[\s-]", "", value).upper()
    if re.fullmatch(r"\d{9}[\dX]", isbn):
        total = sum((10 - place) * (10 if digit == "X" else int(digit)) for place, digit in enumerate(isbn))
        return _thirteen("978" + isbn[:9]) if total % 11 == 0 else None
    if re.fullmatch(r"97[89]\d{10}", isbn) and _thirteen(isbn[:12]) == isbn:
        return isbn
    return None


def made_up() -> str:
    """Return a code for a book without an ISBN."""
    return f"{NO_ISBN}{secrets.token_hex(4).upper()}"


def _thirteen(twelve: str) -> str:
    total = sum(int(digit) * (3 if place % 2 else 1) for place, digit in enumerate(twelve))
    return twelve + str(-total % 10)
