"""Turning numbers into something readable.

:mod:`expense_tracker.reports` does the maths, :mod:`expense_tracker.ui` knows
about colours and tables - this module joins the two and produces the actual
report text.  Every function returns a string instead of printing, so the same
report can be shown on screen *and* exported to a text file.
"""

from __future__ import annotations

from . import budgets as budgets_module
from . import config, models, reports, ui


# --------------------------------------------------------------------------
# Expense listings
# --------------------------------------------------------------------------
def expense_table(expenses, limit=None, title=None, show_total=True):
    """A table of individual expenses, newest last (like a bank statement)."""
    if not expenses:
        return ui.paint("   No expenses recorded yet - add one from the menu.", ui.GREY)

    ordered = sorted(expenses, key=lambda item: (item["date"], int(item["id"])))
    shown = ordered[-limit:] if limit and len(ordered) > limit else ordered

    rows = []
    for expense in shown:
        note = expense.get("note", "")
        rows.append(
            [
                ui.paint(str(expense["id"]), ui.GREY),
                expense["date"],
                _category_chip(expense["category"]),
                ui.money(expense["amount"]),
                ui.paint(expense.get("payment", ""), ui.GREY),
                note if len(note) <= 32 else note[:29] + "...",
            ]
        )

    parts = []
    if title:
        parts.append(ui.heading(title))
    parts.append(
        ui.table(
            ["ID", "DATE", "CATEGORY", "AMOUNT", "PAID BY", "NOTE"],
            rows,
            aligns=["r", "l", "l", "r", "l", "l"],
        )
    )
    if limit and len(ordered) > limit:
        parts.append(
            ui.paint(
                "   (showing the %d most recent of %d entries)"
                % (len(shown), len(ordered)),
                ui.GREY,
            )
        )
    if show_total:
        parts.append("")
        parts.append(
            "   "
            + ui.paint("TOTAL", ui.BOLD)
            + "  "
            + ui.paint(ui.money(reports.total_spent(shown)), ui.BOLD, ui.YELLOW)
            + ui.paint(
                "  across " + ui.plural(len(shown), "entry", "entries"), ui.GREY
            )
        )
    return "\n".join(parts)


def _category_chip(category):
    """Colour a category name so the eye can group rows quickly."""
    palette = [ui.CYAN, ui.MAGENTA, ui.BLUE, ui.YELLOW, ui.GREEN]
    return ui.paint(category, palette[sum(map(ord, category)) % len(palette)])


# --------------------------------------------------------------------------
# Reports
# --------------------------------------------------------------------------
def summary_report(expenses):
    """The headline report: totals, averages, extremes and coverage."""
    stats = reports.summary(expenses)
    if not stats["count"]:
        return ui.paint("   Nothing to report yet.", ui.GREY)

    largest = stats["largest"]
    smallest = stats["smallest"]
    busiest = stats["busiest_day"]

    pairs = [
        ("Total spent", ui.paint(ui.money(stats["total"]), ui.BOLD, ui.YELLOW)),
        ("Entries recorded", str(stats["count"])),
        ("Average per entry", ui.money(stats["average"])),
        ("Median entry", ui.money(stats["median"])),
        (
            "Period covered",
            "%s to %s  (%d days, %d with spending)"
            % (
                stats["first_date"],
                stats["last_date"],
                stats["days_covered"],
                stats["active_days"],
            ),
        ),
        ("Average per day", ui.money(stats["daily_average"])),
        (
            "Biggest expense",
            "%s  %s"
            % (
                ui.money(largest["amount"]),
                ui.paint(
                    "(%s, %s%s)"
                    % (
                        largest["category"],
                        largest["date"],
                        " - " + largest["note"] if largest.get("note") else "",
                    ),
                    ui.GREY,
                ),
            ),
        ),
        (
            "Smallest expense",
            "%s  %s"
            % (
                ui.money(smallest["amount"]),
                ui.paint("(%s, %s)" % (smallest["category"], smallest["date"]), ui.GREY),
            ),
        ),
        (
            "Top category",
            "%s  %s"
            % (
                stats["top_category"],
                ui.paint(
                    "(%s, %s of everything)"
                    % (
                        ui.money(stats["top_category_total"]),
                        ui.percent(stats["top_category_share"]),
                    ),
                    ui.GREY,
                ),
            ),
        ),
        ("Categories in use", str(stats["category_count"])),
    ]
    if busiest:
        pairs.append(
            ("Heaviest single day", "%s  %s" % (busiest[0], ui.money(busiest[1])))
        )

    return ui.heading("Summary") + "\n" + ui.key_values(pairs)


def category_report(expenses, month=None):
    """Category-wise spending with an inline bar chart."""
    selected = reports.filter_expenses(expenses, month=month) if month else expenses
    shares = reports.category_shares(selected)
    if not shares:
        return ui.paint("   No expenses in that period.", ui.GREY)

    biggest = max(item["total"] for item in shares)
    rows = []
    for item in shares:
        rows.append(
            [
                _category_chip(item["category"]),
                ui.money(item["total"]),
                ui.percent(item["share"]),
                str(item["count"]),
                ui.money(item["average"]),
                ui.bar(item["total"], biggest, width=22, style=ui.CYAN),
            ]
        )

    title = "Spending by category" + (" - " + month if month else "")
    total_line = (
        "   "
        + ui.paint("TOTAL", ui.BOLD)
        + "  "
        + ui.paint(ui.money(reports.total_spent(selected)), ui.BOLD, ui.YELLOW)
    )
    return "\n".join(
        [
            ui.heading(title),
            ui.table(
                ["CATEGORY", "TOTAL", "SHARE", "COUNT", "AVERAGE", "DISTRIBUTION"],
                rows,
                aligns=["l", "r", "r", "r", "r", "l"],
            ),
            "",
            total_line,
        ]
    )


def monthly_report(expenses):
    """Month by month totals with the change against the previous month."""
    rows_data = reports.month_over_month(expenses)
    if not rows_data:
        return ui.paint("   No expenses recorded yet.", ui.GREY)

    biggest = max(item["total"] for item in rows_data)
    rows = []
    for item in rows_data:
        percent_text = (
            ui.paint("-", ui.GREY)
            if item["percent"] is None
            else ui.percent(item["percent"])
        )
        rows.append(
            [
                item["month"],
                ui.money(item["total"]),
                ui.trend_marker(item["change"]),
                percent_text,
                ui.bar(item["total"], biggest, width=22, style=ui.BLUE),
            ]
        )

    parts = [
        ui.heading("Monthly trend"),
        ui.table(
            ["MONTH", "TOTAL", "CHANGE", "PCT", "TREND"],
            rows,
            aligns=["l", "r", "l", "r", "l"],
        ),
    ]

    averages = round(sum(item["total"] for item in rows_data) / len(rows_data), 2)
    parts.append("")
    parts.append(
        ui.key_values(
            [
                ("Months tracked", str(len(rows_data))),
                ("Average month", ui.money(averages)),
                (
                    "Highest month",
                    "%s (%s)"
                    % (
                        max(rows_data, key=lambda item: item["total"])["month"],
                        ui.money(biggest),
                    ),
                ),
            ]
        )
    )

    forecast = reports.month_forecast(expenses)
    if forecast:
        parts.append("")
        parts.append(_forecast_block(forecast))
    return "\n".join(parts)


def _forecast_block(forecast):
    """Run-rate projection for the month currently in progress."""
    return ui.key_values(
        [
            (
                "This month so far",
                "%s over %d of %d days"
                % (
                    ui.money(forecast["spent"]),
                    forecast["days_elapsed"],
                    forecast["days_in_month"],
                ),
            ),
            ("Daily run rate", ui.money(forecast["daily_rate"])),
            (
                "Projected month end",
                ui.paint(ui.money(forecast["projected"]), ui.BOLD, ui.MAGENTA),
            ),
        ]
    )


def top_report(expenses, count=5):
    """The biggest individual expenses."""
    top = reports.top_expenses(expenses, count)
    if not top:
        return ui.paint("   Nothing to rank yet.", ui.GREY)

    rows = []
    for rank, expense in enumerate(top, start=1):
        rows.append(
            [
                str(rank),
                expense["date"],
                _category_chip(expense["category"]),
                ui.money(expense["amount"]),
                expense.get("note", ""),
            ]
        )
    return ui.heading("Top %d expenses" % len(top)) + "\n" + ui.table(
        ["#", "DATE", "CATEGORY", "AMOUNT", "NOTE"],
        rows,
        aligns=["r", "l", "l", "r", "l"],
    )


def payment_report(expenses):
    """How the money left the account: cash, UPI, card and so on."""
    totals = reports.by_payment(expenses)
    if not totals:
        return ui.paint("   Nothing to show.", ui.GREY)
    grand_total = reports.total_spent(expenses)
    biggest = max(totals.values())
    rows = [
        [
            method,
            ui.money(amount),
            ui.percent(amount / grand_total * 100 if grand_total else 0),
            ui.bar(amount, biggest, width=18, style=ui.MAGENTA),
        ]
        for method, amount in totals.items()
    ]
    return ui.heading("Payment methods") + "\n" + ui.table(
        ["METHOD", "TOTAL", "SHARE", ""], rows, aligns=["l", "r", "r", "l"]
    )


def weekday_report(expenses):
    """Which days of the week cost the most."""
    totals = reports.by_weekday(expenses)
    if not any(totals.values()):
        return ui.paint("   Nothing to show.", ui.GREY)
    biggest = max(totals.values())
    rows = [
        [day, ui.money(amount), ui.bar(amount, biggest, width=20, style=ui.GREEN)]
        for day, amount in totals.items()
    ]
    return ui.heading("Spending by weekday") + "\n" + ui.table(
        ["DAY", "TOTAL", ""], rows, aligns=["l", "r", "l"]
    )


def budget_report(expenses, budget_table, month):
    """Budget versus actual for one month, with traffic-light colours."""
    if not budget_table:
        return (
            ui.heading("Budgets - " + month)
            + "\n"
            + ui.paint(
                "   No budgets set yet. Use the Budgets menu to add one.", ui.GREY
            )
        )

    rows_data = budgets_module.status(expenses, budget_table, month)
    colours = {
        budgets_module.STATE_OK: ui.GREEN,
        budgets_module.STATE_WARN: ui.YELLOW,
        budgets_module.STATE_OVER: ui.RED,
    }
    labels = {
        budgets_module.STATE_OK: "on track",
        budgets_module.STATE_WARN: "close to limit",
        budgets_module.STATE_OVER: "OVER BUDGET",
    }

    rows = []
    for item in rows_data:
        colour = colours[item["state"]]
        rows.append(
            [
                item["category"],
                ui.money(item["limit"]),
                ui.money(item["spent"]),
                ui.paint(ui.money(item["remaining"]), colour),
                ui.paint(ui.percent(item["percent"]), colour),
                ui.bar(item["percent"], 100, width=18, style=colour),
                ui.paint(labels[item["state"]], colour),
            ]
        )

    parts = [
        ui.heading("Budgets - " + month),
        ui.table(
            ["CATEGORY", "LIMIT", "SPENT", "LEFT", "USED", "", "STATUS"],
            rows,
            aligns=["l", "r", "r", "r", "r", "l", "l"],
        ),
    ]

    overall = budgets_module.overall(rows_data)
    if overall:
        colour = colours[overall["state"]]
        parts.append("")
        parts.append(
            ui.key_values(
                [
                    ("Budgeted", ui.money(overall["limit"])),
                    (
                        "Spent",
                        "%s  (%s)"
                        % (
                            ui.money(overall["spent"]),
                            ui.paint(ui.percent(overall["percent"]), colour),
                        ),
                    ),
                    ("Left", ui.paint(ui.money(overall["remaining"]), colour)),
                ]
            )
        )
        if overall["over_count"]:
            parts.append("")
            parts.append(
                ui.paint(
                    "   %s %d categor%s over budget this month."
                    % (
                        ui.glyphs()["warn"],
                        overall["over_count"],
                        "y is" if overall["over_count"] == 1 else "ies are",
                    ),
                    ui.RED,
                )
            )

    uncovered = budgets_module.unbudgeted_spending(expenses, budget_table, month)
    if uncovered:
        parts.append("")
        parts.append(
            ui.paint(
                "   Not covered by any budget: "
                + ", ".join(
                    "%s %s" % (name, ui.money(amount))
                    for name, amount in list(uncovered.items())[:5]
                ),
                ui.GREY,
            )
        )
    return "\n".join(parts)


# --------------------------------------------------------------------------
# Composite / exportable report
# --------------------------------------------------------------------------
def full_report(expenses, budget_table=None, month=None):
    """Everything in one document - what the 'export report' option writes."""
    sections = [
        ui.banner(
            config.APP_NAME + " - full report",
            "%d entries | generated by %s v%s"
            % (len(expenses), config.APP_NAME, config.VERSION),
        ),
        summary_report(expenses),
        category_report(expenses),
        monthly_report(expenses),
        top_report(expenses, 5),
        payment_report(expenses),
        weekday_report(expenses),
    ]
    if budget_table:
        month = month or (reports.months_available(expenses) or [None])[-1]
        if month:
            sections.append(budget_report(expenses, budget_table, month))
    return "\n\n".join(sections) + "\n"


def month_snapshot(expenses, month, budget_table=None):
    """A focused one-month report."""
    selected = reports.filter_expenses(expenses, month=month)
    if not selected:
        return ui.paint("   No expenses recorded for " + month + ".", ui.GREY)
    sections = [
        ui.heading("Month in focus - " + month),
        ui.key_values(
            [
                ("Total", ui.paint(ui.money(reports.total_spent(selected)), ui.BOLD)),
                ("Entries", str(len(selected))),
                ("Average entry", ui.money(reports.average_expense(selected))),
                (
                    "Busiest day",
                    "%s (%s)"
                    % (
                        reports.busiest_day(selected)[0],
                        ui.money(reports.busiest_day(selected)[1]),
                    ),
                ),
            ]
        ),
        category_report(expenses, month=month),
        top_report(selected, 3),
    ]
    if budget_table:
        sections.append(budget_report(expenses, budget_table, month))
    return "\n\n".join(sections)


def strip_colour(text):
    """Remove ANSI codes so a report can be written to a plain text file."""
    return ui._ANSI.sub("", text)


def expense_line(expense):
    """Short confirmation line used after add/edit/delete."""
    return "%s  %s  %s%s" % (
        expense["date"],
        expense["category"],
        ui.money(expense["amount"]),
        "  " + expense["note"] if expense.get("note") else "",
    )


__all__ = [
    "expense_table",
    "summary_report",
    "category_report",
    "monthly_report",
    "top_report",
    "payment_report",
    "weekday_report",
    "budget_report",
    "full_report",
    "month_snapshot",
    "strip_colour",
    "expense_line",
    "models",
]
