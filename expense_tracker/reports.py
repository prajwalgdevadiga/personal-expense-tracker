"""The analytics engine: every calculation the reports are built from.

Nothing in this module prints anything.  Each function takes a list of expense
dictionaries and returns plain numbers, lists or dictionaries, which means the
whole report layer can be unit tested (see tests/test_reports.py) and reused by
both the console views and the matplotlib charts.
"""

from __future__ import annotations

import calendar
import datetime as dt
from collections import defaultdict

from . import config, models

WEEKDAY_ORDER = [
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
]


# --------------------------------------------------------------------------
# Simple aggregates
# --------------------------------------------------------------------------
def total_spent(expenses):
    """Sum of every amount in the list."""
    return round(sum(float(expense["amount"]) for expense in expenses), 2)


def average_expense(expenses):
    """Mean value of a single expense (0.0 for an empty list)."""
    if not expenses:
        return 0.0
    return round(total_spent(expenses) / len(expenses), 2)


def median_expense(expenses):
    """Middle value of the amounts - less skewed by one huge bill."""
    if not expenses:
        return 0.0
    amounts = sorted(float(expense["amount"]) for expense in expenses)
    middle = len(amounts) // 2
    if len(amounts) % 2 == 1:
        return round(amounts[middle], 2)
    return round((amounts[middle - 1] + amounts[middle]) / 2, 2)


def largest_expense(expenses):
    """The single biggest expense dictionary, or None."""
    return max(expenses, key=lambda item: float(item["amount"]), default=None)


def smallest_expense(expenses):
    """The single smallest expense dictionary, or None."""
    return min(expenses, key=lambda item: float(item["amount"]), default=None)


def top_expenses(expenses, count=5):
    """The *count* most expensive entries, biggest first."""
    return sorted(
        expenses, key=lambda item: float(item["amount"]), reverse=True
    )[:count]


# --------------------------------------------------------------------------
# Grouping
# --------------------------------------------------------------------------
def _group_totals(expenses, key_function):
    """Shared helper: sum amounts into buckets chosen by *key_function*."""
    buckets = defaultdict(float)
    for expense in expenses:
        buckets[key_function(expense)] += float(expense["amount"])
    return {key: round(value, 2) for key, value in buckets.items()}


def by_category(expenses, sort_by_value=True):
    """Total spent per category, largest first by default."""
    totals = _group_totals(expenses, lambda expense: expense["category"])
    if sort_by_value:
        pairs = sorted(totals.items(), key=lambda pair: (-pair[1], pair[0]))
    else:
        pairs = sorted(totals.items())
    return dict(pairs)


def by_month(expenses):
    """Total spent per YYYY-MM, in chronological order."""
    totals = _group_totals(expenses, models.month_of)
    return dict(sorted(totals.items()))


def by_payment(expenses):
    """Total spent per payment method, largest first."""
    totals = _group_totals(expenses, lambda expense: expense.get("payment", "Cash"))
    return dict(sorted(totals.items(), key=lambda pair: (-pair[1], pair[0])))


def by_weekday(expenses):
    """Total spent per weekday, Monday to Sunday (missing days show 0.0)."""
    totals = _group_totals(expenses, models.weekday_of)
    return {day: totals.get(day, 0.0) for day in WEEKDAY_ORDER}


def daily_totals(expenses):
    """Total spent per calendar day, in date order."""
    totals = _group_totals(expenses, lambda expense: expense["date"])
    return dict(sorted(totals.items()))


def count_by_category(expenses):
    """How many entries each category has (not the amount)."""
    counts = defaultdict(int)
    for expense in expenses:
        counts[expense["category"]] += 1
    return dict(sorted(counts.items(), key=lambda pair: (-pair[1], pair[0])))


def category_shares(expenses):
    """Per category: total, share of overall spending (%) and entry count."""
    totals = by_category(expenses)
    counts = count_by_category(expenses)
    grand_total = total_spent(expenses)
    shares = []
    for category, amount in totals.items():
        share = (amount / grand_total * 100) if grand_total else 0.0
        shares.append(
            {
                "category": category,
                "total": amount,
                "share": round(share, 1),
                "count": counts.get(category, 0),
                "average": round(amount / counts[category], 2) if counts.get(category) else 0.0,
            }
        )
    return shares


# --------------------------------------------------------------------------
# Filtering / searching
# --------------------------------------------------------------------------
def filter_expenses(
    expenses,
    start=None,
    end=None,
    month=None,
    categories=None,
    payment=None,
    min_amount=None,
    max_amount=None,
    keyword=None,
):
    """Return the subset of *expenses* matching every filter that was given.

    All filters are optional and combine with AND.  ``keyword`` is matched
    case-insensitively against the note and the category.
    """
    selected = list(expenses)

    if month:
        selected = [item for item in selected if models.month_of(item) == month]
    if start:
        selected = [item for item in selected if item["date"] >= start]
    if end:
        selected = [item for item in selected if item["date"] <= end]
    if categories:
        wanted = {name.lower() for name in categories}
        selected = [item for item in selected if item["category"].lower() in wanted]
    if payment:
        selected = [
            item for item in selected
            if item.get("payment", "").lower() == payment.lower()
        ]
    if min_amount is not None:
        selected = [item for item in selected if float(item["amount"]) >= min_amount]
    if max_amount is not None:
        selected = [item for item in selected if float(item["amount"]) <= max_amount]
    if keyword:
        needle = keyword.lower()
        selected = [
            item for item in selected
            if needle in item.get("note", "").lower()
            or needle in item["category"].lower()
        ]
    return selected


def months_available(expenses):
    """Every YYYY-MM that has at least one expense, oldest first."""
    return sorted({models.month_of(expense) for expense in expenses})


def categories_used(expenses, include_defaults=True):
    """Category list for menus: the defaults plus anything the user invented."""
    used = {expense["category"] for expense in expenses}
    ordered = list(config.DEFAULT_CATEGORIES) if include_defaults else []
    for category in sorted(used):
        if category not in ordered:
            ordered.append(category)
    return ordered


# --------------------------------------------------------------------------
# Trends
# --------------------------------------------------------------------------
def month_over_month(expenses):
    """Monthly totals with the change against the previous month.

    Each item is a dictionary with ``month``, ``total``, ``change`` and
    ``percent`` (``None`` for the very first month, which has nothing to
    compare against).
    """
    rows = []
    previous = None
    for month, amount in by_month(expenses).items():
        change = None if previous is None else round(amount - previous, 2)
        percent = None
        if previous:
            percent = round((amount - previous) / previous * 100, 1)
        rows.append(
            {"month": month, "total": amount, "change": change, "percent": percent}
        )
        previous = amount
    return rows


def month_forecast(expenses, month=None, today=None):
    """Project a month's final spend from the run rate so far.

    Returns ``None`` when the month is already over or has no data - there is
    nothing left to predict then.
    """
    today = today or dt.date.today()
    month = month or today.strftime(config.MONTH_FORMAT)
    if month != today.strftime(config.MONTH_FORMAT):
        return None

    this_month = filter_expenses(expenses, month=month)
    if not this_month:
        return None

    days_in_month = calendar.monthrange(today.year, today.month)[1]
    spent = total_spent(this_month)
    daily_rate = spent / today.day
    return {
        "month": month,
        "spent": spent,
        "days_elapsed": today.day,
        "days_in_month": days_in_month,
        "daily_rate": round(daily_rate, 2),
        "projected": round(daily_rate * days_in_month, 2),
        "remaining_days": days_in_month - today.day,
    }


def busiest_day(expenses):
    """The single day with the highest total, as a ``(date, total)`` pair."""
    totals = daily_totals(expenses)
    if not totals:
        return None
    return max(totals.items(), key=lambda pair: pair[1])


# --------------------------------------------------------------------------
# One-shot summary used by the headline report
# --------------------------------------------------------------------------
def summary(expenses):
    """Every headline number the summary report needs, in one dictionary."""
    if not expenses:
        return {
            "count": 0,
            "total": 0.0,
            "average": 0.0,
            "median": 0.0,
            "largest": None,
            "smallest": None,
            "first_date": None,
            "last_date": None,
            "days_covered": 0,
            "active_days": 0,
            "daily_average": 0.0,
            "category_count": 0,
            "top_category": None,
            "top_category_total": 0.0,
            "top_category_share": 0.0,
            "busiest_day": None,
        }

    dates = sorted(expense["date"] for expense in expenses)
    first_date = dates[0]
    last_date = dates[-1]
    span = (
        dt.date.fromisoformat(last_date) - dt.date.fromisoformat(first_date)
    ).days + 1
    grand_total = total_spent(expenses)
    categories = by_category(expenses)
    top_category, top_total = next(iter(categories.items()))

    return {
        "count": len(expenses),
        "total": grand_total,
        "average": average_expense(expenses),
        "median": median_expense(expenses),
        "largest": largest_expense(expenses),
        "smallest": smallest_expense(expenses),
        "first_date": first_date,
        "last_date": last_date,
        "days_covered": span,
        "active_days": len(daily_totals(expenses)),
        "daily_average": round(grand_total / span, 2) if span else 0.0,
        "category_count": len(categories),
        "top_category": top_category,
        "top_category_total": top_total,
        "top_category_share": round(top_total / grand_total * 100, 1) if grand_total else 0.0,
        "busiest_day": busiest_day(expenses),
    }
