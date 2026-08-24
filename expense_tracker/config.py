"""Central configuration for the Personal Expense Tracker.

Every tunable constant lives here so that the rest of the package never has to
hard-code a path, a category name or a currency symbol.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "Personal Expense Tracker"
VERSION = "1.0.0"
AUTHOR_LINE = "AI Major Project - Python (CLI)"

# --------------------------------------------------------------------------
# Filesystem layout
# --------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CHART_DIR = BASE_DIR / "charts"
EXPORT_DIR = BASE_DIR / "exports"

EXPENSE_FILE = DATA_DIR / "expenses.csv"
BUDGET_FILE = DATA_DIR / "budgets.csv"

# --------------------------------------------------------------------------
# Domain defaults
# --------------------------------------------------------------------------
DEFAULT_CATEGORIES = [
    "Food",
    "Groceries",
    "Transport",
    "Rent",
    "Bills",
    "Shopping",
    "Entertainment",
    "Education",
    "Health",
    "Other",
]

PAYMENT_METHODS = ["Cash", "UPI", "Card", "NetBanking", "Wallet"]

DATE_FORMAT = "%Y-%m-%d"
MONTH_FORMAT = "%Y-%m"

# Guard rails used by the validators.
MIN_AMOUNT = 0.01
MAX_AMOUNT = 10_000_000.00
MIN_YEAR = 1990
MAX_NOTE_LENGTH = 60
MAX_CATEGORY_LENGTH = 20

# A rupee symbol is the default, but the terminal may not be able to print it,
# so ui.py falls back to the ASCII form automatically.
CURRENCY_SYMBOL = os.environ.get("EXPENSE_CURRENCY", "\u20b9")
CURRENCY_FALLBACK = "Rs."

# ---------------------------------------------------------------------------
# Chart palette
# ---------------------------------------------------------------------------
# Eight categorical hues in a fixed, colour-vision-safe order.  Colour follows
# the *category* (never its rank), so a category keeps the same colour in every
# chart, and every chart also labels its marks directly - colour is never the
# only thing carrying meaning.
CATEGORICAL_SLOTS = [
    "#2a78d6",  # 1 blue
    "#eb6834",  # 2 orange
    "#1baf7a",  # 3 aqua
    "#eda100",  # 4 yellow
    "#e87ba4",  # 5 magenta
    "#008300",  # 6 green
    "#4a3aa7",  # 7 violet
    "#e34948",  # 8 red
]
NEUTRAL_SLOT = "#898781"        # catch-all bucket ("Other")
NEUTRAL_DARK = "#6b6a66"        # 9th category - a neutral, never a ninth hue

# The first eight categories take the eight validated hues in order; anything
# past that is neutral rather than an invented colour, and charts fold the long
# tail into "Other" so no chart ever shows more than eight coloured marks.
CATEGORY_COLORS = {
    name: CATEGORICAL_SLOTS[index]
    for index, name in enumerate(DEFAULT_CATEGORIES[: len(CATEGORICAL_SLOTS)])
}
CATEGORY_COLORS["Health"] = NEUTRAL_DARK
CATEGORY_COLORS["Other"] = NEUTRAL_SLOT

#: Traffic-light colours for budgets - reserved, never reused as series colours.
STATUS_COLORS = {
    "good": "#0ca30c",
    "warning": "#fab219",
    "serious": "#ec835a",
    "critical": "#d03b3b",
}

#: Chart chrome (light surface).
CHART_SURFACE = "#fcfcfb"
INK_PRIMARY = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRIDLINE = "#e1e0d9"
BASELINE = "#c3c2b7"
SEQUENTIAL_HUE = "#2a78d6"

# Colour output is disabled when piping to a file or when NO_COLOR is set
# (see https://no-color.org/).
USE_COLOR = os.environ.get("NO_COLOR") is None and sys.stdout.isatty()


def ensure_dirs() -> None:
    """Create the folders the application writes into (idempotent)."""
    for folder in (DATA_DIR, CHART_DIR, EXPORT_DIR):
        folder.mkdir(parents=True, exist_ok=True)
