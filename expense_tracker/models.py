"""The expense record itself.

The brief asks for each expense to be stored as a *dictionary* with keys such
as ``amount``, ``category`` and ``date``; the whole ledger is then a *list* of
those dictionaries.  This module keeps that promise and simply adds helper
functions so the raw dictionaries are always built and read the same way.

    expense = {
        "id": 7,
        "date": "2026-08-14",
        "category": "Food",
        "amount": 249.5,
        "payment": "UPI",
        "note": "Team lunch",
    }
"""

from __future__ import annotations

import datetime as dt

from . import config
from .validators import ValidationError

#: Column order used for the CSV file (also the dictionary key order).
FIELDNAMES = ["id", "date", "category", "amount", "payment", "note"]


def make_expense(expense_id, date, category, amount, payment="Cash", note=""):
    """Build one expense dictionary with clean, normalised values."""
    return {
        "id": int(expense_id),
        "date": str(date),
        "category": str(category).strip(),
        "amount": round(float(amount), 2),
        "payment": str(payment).strip() or "Cash",
        "note": str(note).strip()[: config.MAX_NOTE_LENGTH],
    }


def next_id(expenses):
    """Return the next free id for a list of expenses (ids start at 1)."""
    return max((int(item["id"]) for item in expenses), default=0) + 1


def to_row(expense):
    """Convert an expense dictionary into plain strings for csv.DictWriter."""
    return {
        "id": str(expense["id"]),
        "date": expense["date"],
        "category": expense["category"],
        "amount": "%.2f" % float(expense["amount"]),
        "payment": expense.get("payment", "Cash"),
        "note": expense.get("note", ""),
    }


def from_row(row, fallback_id=0):
    """Rebuild an expense dictionary from one CSV row.

    Raises ValidationError when the row cannot be trusted, which lets
    expense_tracker.storage skip corrupt lines instead of crashing.
    """
    if row is None:
        raise ValidationError("empty row")

    date_text = (row.get("date") or "").strip()
    category = (row.get("category") or "").strip()
    amount_text = (row.get("amount") or "").strip()

    if not date_text and not category and not amount_text:
        raise ValidationError("blank row")

    try:
        parsed_date = dt.datetime.strptime(date_text, config.DATE_FORMAT).date()
    except ValueError:
        raise ValidationError("bad date " + repr(date_text) + " (expected YYYY-MM-DD)") from None

    if not category:
        raise ValidationError("missing category")

    try:
        amount = float(amount_text)
    except ValueError:
        raise ValidationError("bad amount " + repr(amount_text)) from None
    if amount <= 0:
        raise ValidationError("amount must be positive, got " + amount_text)

    raw_id = (row.get("id") or "").strip()
    try:
        expense_id = int(raw_id)
    except ValueError:
        expense_id = int(fallback_id)

    return make_expense(
        expense_id,
        parsed_date.isoformat(),
        category,
        amount,
        row.get("payment") or "Cash",
        row.get("note") or "",
    )


def as_date(expense):
    """Return the expense date as a datetime.date object."""
    return dt.datetime.strptime(expense["date"], config.DATE_FORMAT).date()


def month_of(expense):
    """Return the YYYY-MM bucket an expense belongs to."""
    return expense["date"][:7]


def weekday_of(expense):
    """Return the weekday name (Monday ... Sunday) of an expense."""
    return as_date(expense).strftime("%A")


def describe(expense):
    """One-line human readable form, handy for confirmations and logs."""
    note = " - " + expense["note"] if expense.get("note") else ""
    return "#%s %s %s %.2f%s" % (
        expense["id"],
        expense["date"],
        expense["category"],
        expense["amount"],
        note,
    )
