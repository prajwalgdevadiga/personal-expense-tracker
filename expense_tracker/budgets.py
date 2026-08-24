"""Optional monthly budgets per category.

This is the feature that turns a passive log into something useful: set a
monthly limit for a category and every report can then answer "am I on track?"
Budgets live in their own small CSV (``data/budgets.csv``) so the expense file
keeps exactly the shape the brief describes.
"""

from __future__ import annotations

import csv
from pathlib import Path

from . import config, reports
from .storage import StorageError

#: Spending above this share of the limit is flagged as a warning.
WARN_THRESHOLD = 80.0

STATE_OK = "ok"
STATE_WARN = "warning"
STATE_OVER = "over"


def load_budgets(path=None):
    """Load ``{category: monthly_limit}``; a missing file simply means none."""
    path = Path(path or config.BUDGET_FILE)
    budgets = {}
    if not path.exists():
        return budgets

    try:
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                category = (row.get("category") or "").strip()
                raw_limit = (row.get("monthly_limit") or "").strip()
                if not category or not raw_limit:
                    continue
                try:
                    limit = float(raw_limit)
                except ValueError:
                    continue          # silently ignore a damaged budget line
                if limit > 0:
                    budgets[category] = round(limit, 2)
    except (OSError, csv.Error) as error:
        raise StorageError("Could not read budgets: %s" % error) from None
    return budgets


def save_budgets(budgets, path=None):
    """Persist the budget table, sorted by category name."""
    path = Path(path or config.BUDGET_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["category", "monthly_limit"])
            writer.writeheader()
            for category in sorted(budgets):
                writer.writerow(
                    {
                        "category": category,
                        "monthly_limit": "%.2f" % float(budgets[category]),
                    }
                )
    except OSError as error:
        raise StorageError("Could not save budgets: %s" % error) from None
    return path


def status(expenses, budgets, month):
    """Compare one month's spending against the budgets.

    Returns a list of dictionaries (one per budgeted category) with the limit,
    the amount spent, what is left, the percentage used and a traffic-light
    state.
    """
    month_expenses = reports.filter_expenses(expenses, month=month)
    spent_by_category = reports.by_category(month_expenses)

    rows = []
    for category in sorted(budgets):
        limit = float(budgets[category])
        spent = float(spent_by_category.get(category, 0.0))
        percent = (spent / limit * 100) if limit else 0.0
        rows.append(
            {
                "category": category,
                "limit": round(limit, 2),
                "spent": round(spent, 2),
                "remaining": round(limit - spent, 2),
                "percent": round(percent, 1),
                "state": classify(percent),
            }
        )
    rows.sort(key=lambda row: -row["percent"])
    return rows


def classify(percent):
    """Turn a percentage of budget used into a traffic-light state."""
    if percent > 100:
        return STATE_OVER
    if percent >= WARN_THRESHOLD:
        return STATE_WARN
    return STATE_OK


def overall(rows):
    """Roll a status table up into one summary dictionary."""
    if not rows:
        return None
    limit = round(sum(row["limit"] for row in rows), 2)
    spent = round(sum(row["spent"] for row in rows), 2)
    percent = round(spent / limit * 100, 1) if limit else 0.0
    return {
        "limit": limit,
        "spent": spent,
        "remaining": round(limit - spent, 2),
        "percent": percent,
        "state": classify(percent),
        "over_count": sum(1 for row in rows if row["state"] == STATE_OVER),
        "warn_count": sum(1 for row in rows if row["state"] == STATE_WARN),
    }


def unbudgeted_spending(expenses, budgets, month):
    """Spending in the month that no budget covers - the blind spot."""
    month_expenses = reports.filter_expenses(expenses, month=month)
    return {
        category: amount
        for category, amount in reports.by_category(month_expenses).items()
        if category not in budgets
    }
