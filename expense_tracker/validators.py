"""Parsing + validation: the single place where messy user input is cleaned.

Every function here either returns a clean value or raises ValidationError
with a message that is safe to show to the user.  Keeping validation separate
from the menu code means the rules can be unit tested without anybody typing
at a keyboard (see tests/test_validators.py).
"""

from __future__ import annotations

import datetime as dt
import re

from . import config


class ValidationError(ValueError):
    """Raised when user supplied data cannot be accepted."""


# Strip currency symbols, spaces and thousands separators before parsing.
_AMOUNT_NOISE = re.compile(r"[,\s₹$€£]|rs\.?", re.IGNORECASE)
_RELATIVE_DAYS = re.compile(r"^-\s*(\d{1,4})\s*d?$")
_CATEGORY_OK = re.compile(r"^[A-Za-z][A-Za-z0-9 &/+-]*$")

_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%Y/%m/%d",
    "%d.%m.%Y",
    "%d %b %Y",
    "%d %B %Y",
    "%b %d %Y",
    "%B %d %Y",
    "%d-%m-%y",
    "%d/%m/%y",
)

_MONTH_FORMATS = ("%Y-%m", "%m-%Y", "%m/%Y", "%b %Y", "%B %Y", "%b-%Y", "%Y%m")


# --------------------------------------------------------------------------
# Amounts
# --------------------------------------------------------------------------
def parse_amount(text):
    """Parse an amount, tolerating "1,250", "Rs 90" and "120+45".

    The "a+b" form is a small convenience for splitting a combined bill and
    exercises the arithmetic operators the brief asks for.

    >>> parse_amount(" 1,250.50 ")
    1250.5
    >>> parse_amount("120+45")
    165.0
    """
    if text is None:
        raise ValidationError("Amount cannot be empty.")

    raw = str(text).strip()
    if not raw:
        raise ValidationError("Amount cannot be empty. Example: 249.50")

    cleaned = _AMOUNT_NOISE.sub("", raw)
    if not cleaned:
        raise ValidationError(repr(raw) + " does not contain a number.")

    parts = cleaned.split("+")
    if len(parts) > 1 and all(part.strip() for part in parts):
        value = 0.0
        for part in parts:
            value += _single_amount(part, raw)
    else:
        value = _single_amount(cleaned, raw)

    if value < config.MIN_AMOUNT:
        raise ValidationError(
            "Amount must be at least %.2f; got %.2f." % (config.MIN_AMOUNT, value)
        )
    if value > config.MAX_AMOUNT:
        raise ValidationError(
            "Amount looks unrealistic (limit is {:,.0f}).".format(config.MAX_AMOUNT)
        )
    return round(value, 2)


def _single_amount(chunk, original):
    """Convert one numeric chunk to a float or raise a friendly error."""
    chunk = chunk.strip()
    try:
        value = float(chunk)
    except (TypeError, ValueError):
        raise ValidationError(
            repr(original) + " is not a valid number. Example: 249.50"
        ) from None
    if value != value or value in (float("inf"), float("-inf")):
        raise ValidationError("Amount must be a finite number.")
    if value < 0:
        raise ValidationError("Amount cannot be negative. Enter a positive value.")
    return value


# --------------------------------------------------------------------------
# Dates
# --------------------------------------------------------------------------
def parse_date(text, today=None, allow_future=False):
    """Parse a date in many everyday formats and return YYYY-MM-DD.

    Shortcuts: empty or "today" or "t", "yesterday" or "y", and "-3" meaning
    three days ago.
    """
    today = today or dt.date.today()
    raw = "" if text is None else str(text).strip()
    lowered = raw.lower()

    if lowered in ("", "t", "today", "now"):
        return today.isoformat()
    if lowered in ("y", "yest", "yesterday"):
        return (today - dt.timedelta(days=1)).isoformat()

    relative = _RELATIVE_DAYS.match(lowered)
    if relative:
        days = int(relative.group(1))
        if days > 3650:
            raise ValidationError("That is more than 10 years ago.")
        return (today - dt.timedelta(days=days)).isoformat()

    parsed = None
    for fmt in _DATE_FORMATS:
        try:
            parsed = dt.datetime.strptime(raw, fmt).date()
            break
        except ValueError:
            continue

    if parsed is None:
        raise ValidationError(
            repr(raw) + " is not a valid date. Use YYYY-MM-DD (e.g. "
            + today.isoformat() + "), or press Enter for today."
        )
    if parsed.year < config.MIN_YEAR:
        raise ValidationError("Dates before %d are not supported." % config.MIN_YEAR)
    if parsed > today and not allow_future:
        raise ValidationError(
            parsed.isoformat() + " is in the future. Expenses can only be "
            "recorded up to today."
        )
    return parsed.isoformat()


def parse_month(text, today=None):
    """Parse a month selector and return YYYY-MM (empty = current month)."""
    today = today or dt.date.today()
    raw = "" if text is None else str(text).strip()
    lowered = raw.lower()
    if not raw or lowered in ("this", "current", "this month"):
        return today.strftime(config.MONTH_FORMAT)
    if lowered in ("last", "previous", "last month"):
        first_of_month = today.replace(day=1)
        return (first_of_month - dt.timedelta(days=1)).strftime(config.MONTH_FORMAT)

    for fmt in _MONTH_FORMATS:
        try:
            return dt.datetime.strptime(raw, fmt).strftime(config.MONTH_FORMAT)
        except ValueError:
            continue
    raise ValidationError(
        repr(raw) + " is not a valid month. Use YYYY-MM, e.g. 2026-08."
    )


# --------------------------------------------------------------------------
# Categories, payment methods, menu choices
# --------------------------------------------------------------------------
def parse_category(text, categories, allow_new=True):
    """Resolve user input to a category name.

    A number picks from the list, otherwise an exact (case-insensitive) match
    wins, then a unique prefix match.  Anything else becomes a new category
    when allow_new is true.
    """
    raw = "" if text is None else str(text).strip()
    if not raw:
        raise ValidationError("Category cannot be empty.")

    if raw.isdigit():
        index = int(raw)
        if 1 <= index <= len(categories):
            return categories[index - 1]
        raise ValidationError(
            "Choose a number between 1 and %d, or type a name." % len(categories)
        )

    for name in categories:
        if name.lower() == raw.lower():
            return name

    matches = [name for name in categories if name.lower().startswith(raw.lower())]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ValidationError(
            repr(raw) + " is ambiguous - did you mean " + " or ".join(matches) + "?"
        )

    if not allow_new:
        raise ValidationError(
            "Unknown value " + repr(raw) + ". Known: " + ", ".join(categories) + "."
        )
    if len(raw) > config.MAX_CATEGORY_LENGTH:
        raise ValidationError(
            "Category names must be %d characters or fewer."
            % config.MAX_CATEGORY_LENGTH
        )
    if not _CATEGORY_OK.match(raw):
        raise ValidationError(
            "A category must start with a letter and use only letters, "
            "digits and spaces."
        )
    return raw.title()


def parse_payment(text, methods=None):
    """Resolve the payment method, defaulting to Cash on empty input."""
    methods = methods or config.PAYMENT_METHODS
    raw = "" if text is None else str(text).strip()
    if not raw:
        return methods[0]
    return parse_category(raw, methods, allow_new=False)


def parse_note(text):
    """Clean an optional note: trimmed, single spaced and length limited."""
    raw = "" if text is None else str(text).strip()
    raw = re.sub(r"\s+", " ", raw)
    if len(raw) > config.MAX_NOTE_LENGTH:
        raw = raw[: config.MAX_NOTE_LENGTH - 3].rstrip() + "..."
    return raw


def parse_choice(text, valid):
    """Validate a menu choice against the allowed keys."""
    raw = "" if text is None else str(text).strip().lower()
    options = [str(option).lower() for option in valid]
    if not raw:
        raise ValidationError("Please enter one of: " + ", ".join(options))
    if raw not in options:
        raise ValidationError(
            repr(raw) + " is not on the menu. Valid options: " + ", ".join(options)
        )
    return raw


def parse_positive_int(text, default=None, maximum=10000):
    """Parse a positive whole number, used for "top N" style prompts."""
    raw = "" if text is None else str(text).strip()
    if not raw and default is not None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValidationError(repr(raw) + " is not a whole number.") from None
    if value <= 0:
        raise ValidationError("Please enter a number greater than zero.")
    if value > maximum:
        raise ValidationError("Please enter a number no larger than %d." % maximum)
    return value


def parse_yes_no(text, default=None):
    """Parse a yes/no answer into a boolean."""
    raw = "" if text is None else str(text).strip().lower()
    if not raw and default is not None:
        return default
    if raw in ("y", "yes", "yeah", "yep"):
        return True
    if raw in ("n", "no", "nope"):
        return False
    raise ValidationError("Please answer y or n.")
