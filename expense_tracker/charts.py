"""Matplotlib visualisations.

Chart design rules followed here (they are what make a chart readable rather
than merely colourful):

* colour follows the **category**, never its rank, so a category keeps its
  colour across every chart;
* every mark is **directly labelled**, so colour is never the only channel
  carrying meaning (this also covers colour-vision deficiency and printing);
* one measure per axis - never two y-scales on one plot;
* recessive chrome: hairline gridlines behind the data, no heavy borders, no 3D
  and no chart junk.

matplotlib is an optional dependency: if it is missing the program keeps
working and simply reports that charts are unavailable.
"""

from __future__ import annotations

import datetime as dt
import math
from pathlib import Path

from . import budgets as budgets_module
from . import config, reports

try:                                   # optional dependency, handled gracefully
    import matplotlib

    matplotlib.use("Agg")              # write PNG files without needing a GUI
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    CHARTS_AVAILABLE = True
    IMPORT_ERROR = None
except Exception as error:             # pragma: no cover - depends on the host
    CHARTS_AVAILABLE = False
    IMPORT_ERROR = str(error)


class ChartError(Exception):
    """Raised when a chart cannot be produced (no data, no matplotlib, ...)."""


MAX_SLICES = 8                         # beyond this the tail folds into "Other"


# --------------------------------------------------------------------------
# Shared helpers
# --------------------------------------------------------------------------
def _require_matplotlib():
    if not CHARTS_AVAILABLE:
        raise ChartError(
            "matplotlib is not installed, so charts are unavailable. "
            "Install it with:  pip install matplotlib"
        )


def _colour_for(category, index=0):
    """Stable colour per category, falling back to the neutral slot."""
    if category in config.CATEGORY_COLORS:
        return config.CATEGORY_COLORS[category]
    if category in ("Other", "Everything else"):
        return config.NEUTRAL_SLOT
    return config.CATEGORICAL_SLOTS[index % len(config.CATEGORICAL_SLOTS)]


def _money(value):
    """Short money label for chart annotations (2.5k / 1.2L style)."""
    value = float(value)
    if value >= 100000:
        return "%.1fL" % (value / 100000)
    if value >= 1000:
        return "%.1fk" % (value / 1000)
    return "%.0f" % value


def _new_figure(width, height):
    figure, axes = plt.subplots(figsize=(width, height))
    figure.patch.set_facecolor(config.CHART_SURFACE)
    _style_axes(axes)
    return figure, axes


def _style_axes(axes, grid_axis="y"):
    """Recessive chrome: hairline grid behind the data, minimal spines."""
    axes.set_facecolor(config.CHART_SURFACE)
    for side in ("top", "right", "left"):
        axes.spines[side].set_visible(False)
    axes.spines["bottom"].set_color(config.BASELINE)
    axes.spines["bottom"].set_linewidth(0.8)
    axes.tick_params(colors=config.INK_MUTED, labelsize=9, length=0)
    if grid_axis:
        axes.grid(axis=grid_axis, color=config.GRIDLINE, linewidth=0.8, zorder=0)
        axes.set_axisbelow(True)


def _titles(axes, title, subtitle=None):
    """Left-aligned title with an optional subtitle underneath it.

    The subtitle is offset in *points* rather than axes fractions, so it keeps
    the same visual gap no matter how tall the figure is.
    """
    axes.set_title(
        title,
        loc="left",
        fontsize=13,
        fontweight="bold",
        color=config.INK_PRIMARY,
        pad=26 if subtitle else 10,
    )
    if subtitle:
        axes.annotate(
            subtitle,
            xy=(0.0, 1.0),
            xycoords="axes fraction",
            xytext=(0, 7),
            textcoords="offset points",
            fontsize=9.5,
            color=config.INK_SECONDARY,
            va="bottom",
            ha="left",
        )


def _save(figure, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.tight_layout()
    figure.savefig(str(path), dpi=150, facecolor=figure.get_facecolor())
    plt.close(figure)
    return path


def _fold_tail(totals, limit=MAX_SLICES):
    """Keep the biggest categories and collect the rest into 'Other'."""
    items = list(totals.items())
    if len(items) <= limit:
        return items
    head = items[: limit - 1]
    tail_total = round(sum(amount for _, amount in items[limit - 1:]), 2)
    head.append(("Other", tail_total))
    return head


def _guard(expenses, what):
    if not expenses:
        raise ChartError("There are no expenses to chart yet (%s)." % what)


# --------------------------------------------------------------------------
# 1. Category share - donut
# --------------------------------------------------------------------------
def category_pie(expenses, path=None, month=None):
    """Share of spending per category as a labelled donut."""
    _require_matplotlib()
    selected = reports.filter_expenses(expenses, month=month) if month else expenses
    _guard(selected, "category pie")

    items = _fold_tail(reports.by_category(selected))
    labels = [name for name, _ in items]
    values = [amount for _, amount in items]
    colours = [_colour_for(name, index) for index, name in enumerate(labels)]
    total = sum(values)

    figure, axes = plt.subplots(figsize=(8.5, 6.2))
    figure.patch.set_facecolor(config.CHART_SURFACE)
    axes.set_facecolor(config.CHART_SURFACE)

    wedges, _ = axes.pie(
        values,
        colors=colours,
        startangle=90,
        counterclock=False,
        wedgeprops={"width": 0.42, "edgecolor": config.CHART_SURFACE, "linewidth": 2},
    )

    # Direct labels beat a legend: identity never rests on colour alone.
    for wedge, label, value in zip(wedges, labels, values):
        angle = (wedge.theta2 + wedge.theta1) / 2.0
        radians = math.radians(angle)
        x = 1.12 * math.cos(radians)
        y = 1.12 * math.sin(radians)
        share = value / total * 100 if total else 0
        if share < 2.5:
            continue                      # too thin to label without collisions
        axes.text(
            x,
            y,
            "%s\n%s  (%.0f%%)" % (label, _money(value), share),
            ha="left" if x >= 0 else "right",
            va="center",
            fontsize=9,
            color=config.INK_SECONDARY,
        )

    axes.text(
        0, 0.12, _money(total), ha="center", va="center",
        fontsize=22, fontweight="bold", color=config.INK_PRIMARY,
    )
    axes.text(
        0, -0.16, "total spent", ha="center", va="center",
        fontsize=10, color=config.INK_MUTED,
    )
    axes.set_title(
        "Where the money goes" + (" - " + month if month else ""),
        loc="left", fontsize=13, fontweight="bold", color=config.INK_PRIMARY,
        pad=22,
    )
    axes.text(
        0, 1.015,
        "%d expenses across %d categories"
        % (len(selected), len(reports.by_category(selected))),
        transform=axes.transAxes, fontsize=9.5, color=config.INK_SECONDARY,
        va="bottom",
    )
    axes.set_xlim(-1.75, 1.75)
    axes.set_ylim(-1.35, 1.35)
    axes.set_aspect("equal")

    return _save(figure, path or config.CHART_DIR / "category_pie.png")


# --------------------------------------------------------------------------
# 2. Category totals - horizontal bars
# --------------------------------------------------------------------------
def category_bar(expenses, path=None, month=None):
    """Total per category as ranked horizontal bars with value labels."""
    _require_matplotlib()
    selected = reports.filter_expenses(expenses, month=month) if month else expenses
    _guard(selected, "category bar chart")

    items = _fold_tail(reports.by_category(selected), limit=12)
    items.reverse()                        # biggest at the top of the chart
    labels = [name for name, _ in items]
    values = [amount for _, amount in items]
    colours = [_colour_for(name, len(items) - 1 - index) for index, name in enumerate(labels)]

    figure, axes = _new_figure(9, max(3.6, 0.52 * len(items) + 2.0))
    _style_axes(axes, grid_axis="x")
    bars = axes.barh(labels, values, color=colours, height=0.62, zorder=3)

    span = max(values) if values else 1
    for bar, value in zip(bars, values):
        axes.text(
            bar.get_width() + span * 0.015,
            bar.get_y() + bar.get_height() / 2,
            _money(value),
            va="center", fontsize=9.5, color=config.INK_SECONDARY,
        )

    axes.set_xlim(0, span * 1.16)
    axes.xaxis.set_major_formatter(FuncFormatter(lambda value, _: _money(value)))
    axes.set_xlabel("amount spent", fontsize=9.5, color=config.INK_MUTED)
    _titles(
        axes,
        "Spending by category" + (" - " + month if month else ""),
        "ranked by total, %s overall" % _money(sum(values)),
    )
    return _save(figure, path or config.CHART_DIR / "category_bar.png")


# --------------------------------------------------------------------------
# 3. Monthly trend
# --------------------------------------------------------------------------
def monthly_trend(expenses, path=None):
    """Monthly totals with the average marked as a reference line."""
    _require_matplotlib()
    _guard(expenses, "monthly trend")

    totals = reports.by_month(expenses)
    months = list(totals.keys())
    values = list(totals.values())
    average = sum(values) / len(values)

    figure, axes = _new_figure(9.5, 5.0)
    bars = axes.bar(
        months, values, color=config.SEQUENTIAL_HUE, width=0.58, zorder=3,
    )
    # The busiest month is called out with the reserved "critical" hue.
    peak = values.index(max(values))
    bars[peak].set_color(config.STATUS_COLORS["critical"])

    axes.axhline(average, color=config.INK_MUTED, linewidth=1.2, linestyle="--", zorder=2)
    axes.text(
        len(months) - 0.4, average, " average " + _money(average),
        va="bottom", ha="right", fontsize=9, color=config.INK_MUTED,
    )

    for index, (bar, value) in enumerate(zip(bars, values)):
        axes.text(
            bar.get_x() + bar.get_width() / 2,
            value + max(values) * 0.02,
            _money(value),
            ha="center", fontsize=9.5,
            color=config.INK_PRIMARY if index == peak else config.INK_SECONDARY,
            fontweight="bold" if index == peak else "normal",
        )

    # The current month is still filling up - say so, or the last bar reads as
    # a real drop in spending.
    subtitle = "%d months tracked - highest was %s (%s)" % (
        len(months), months[peak], _money(values[peak])
    )
    current_month = dt.date.today().strftime(config.MONTH_FORMAT)
    if months[-1] == current_month:
        axes.annotate(
            "still in progress",
            xy=(len(months) - 1, values[-1]),
            xytext=(0, 22),
            textcoords="offset points",
            ha="center", fontsize=8.5, style="italic", color=config.INK_MUTED,
        )
        subtitle += "  |  %s is still in progress" % current_month

    axes.set_ylim(0, max(values) * 1.18)
    axes.yaxis.set_major_formatter(FuncFormatter(lambda value, _: _money(value)))
    axes.set_ylabel("spent per month", fontsize=9.5, color=config.INK_MUTED)
    _titles(axes, "Monthly spending trend", subtitle)
    return _save(figure, path or config.CHART_DIR / "monthly_trend.png")


# --------------------------------------------------------------------------
# 4. Budget versus actual
# --------------------------------------------------------------------------
def budget_vs_actual(expenses, budget_table, month, path=None):
    """Bullet-style bars: the budget as a track, spending drawn inside it."""
    _require_matplotlib()
    if not budget_table:
        raise ChartError("No budgets have been set, so there is nothing to compare.")

    rows = budgets_module.status(expenses, budget_table, month)
    if not rows:
        raise ChartError("No budget data for " + month + ".")
    rows = list(reversed(rows))

    labels = [row["category"] for row in rows]
    limits = [row["limit"] for row in rows]
    spent = [row["spent"] for row in rows]
    colours = [
        config.STATUS_COLORS["critical"] if row["state"] == budgets_module.STATE_OVER
        else config.STATUS_COLORS["warning"] if row["state"] == budgets_module.STATE_WARN
        else config.STATUS_COLORS["good"]
        for row in rows
    ]

    figure, axes = _new_figure(9.5, max(3.6, 0.62 * len(rows) + 2.0))
    _style_axes(axes, grid_axis="x")
    axes.barh(labels, limits, color=config.GRIDLINE, height=0.62, zorder=2)
    axes.barh(labels, spent, color=colours, height=0.34, zorder=3)

    span = max(max(limits), max(spent)) if rows else 1
    for index, row in enumerate(rows):
        marker = "over" if row["state"] == budgets_module.STATE_OVER else "used"
        axes.text(
            max(row["limit"], row["spent"]) + span * 0.015,
            index,
            "%s of %s  (%.0f%% %s)"
            % (_money(row["spent"]), _money(row["limit"]), row["percent"], marker),
            va="center", fontsize=9, color=config.INK_SECONDARY,
        )

    axes.set_xlim(0, span * 1.38)
    axes.xaxis.set_major_formatter(FuncFormatter(lambda value, _: _money(value)))
    over = sum(1 for row in rows if row["state"] == budgets_module.STATE_OVER)
    _titles(
        axes,
        "Budget vs actual - " + month,
        "grey track = monthly limit, bar = spent"
        + ("  |  %d over budget" % over if over else "  |  all within budget"),
    )
    return _save(figure, path or config.CHART_DIR / "budget_vs_actual.png")


# --------------------------------------------------------------------------
# 5. Weekday pattern
# --------------------------------------------------------------------------
def weekday_bar(expenses, path=None):
    """Which days of the week are expensive."""
    _require_matplotlib()
    _guard(expenses, "weekday chart")

    totals = reports.by_weekday(expenses)
    days = [day[:3] for day in totals]
    values = list(totals.values())

    figure, axes = _new_figure(8.5, 4.4)
    bars = axes.bar(days, values, color=config.SEQUENTIAL_HUE, width=0.6, zorder=3)
    peak = values.index(max(values))
    bars[peak].set_color(config.STATUS_COLORS["critical"])

    for bar, value in zip(bars, values):
        if value <= 0:
            continue
        axes.text(
            bar.get_x() + bar.get_width() / 2,
            value + max(values) * 0.02,
            _money(value),
            ha="center", fontsize=9, color=config.INK_SECONDARY,
        )

    axes.set_ylim(0, max(values) * 1.16 if max(values) else 1)
    axes.yaxis.set_major_formatter(FuncFormatter(lambda value, _: _money(value)))
    _titles(
        axes,
        "Spending by day of the week",
        "heaviest day: %s" % list(totals.keys())[peak],
    )
    return _save(figure, path or config.CHART_DIR / "weekday_bar.png")


# --------------------------------------------------------------------------
# 6. Cumulative spend within a month
# --------------------------------------------------------------------------
def cumulative_month(expenses, month, budget_table=None, path=None):
    """A running total through one month, against the budget line."""
    _require_matplotlib()
    selected = reports.filter_expenses(expenses, month=month)
    _guard(selected, "cumulative chart for " + month)

    daily = reports.daily_totals(selected)
    days = [int(date[8:10]) for date in daily]
    running = []
    total = 0.0
    for amount in daily.values():
        total += amount
        running.append(round(total, 2))

    figure, axes = _new_figure(9.5, 4.8)
    axes.plot(
        days, running, color=config.SEQUENTIAL_HUE, linewidth=2,
        marker="o", markersize=4.5, zorder=3,
    )
    axes.fill_between(days, running, color=config.SEQUENTIAL_HUE, alpha=0.10, zorder=2)

    subtitle = "running total, ends at " + _money(running[-1])
    if budget_table:
        limit = sum(float(value) for value in budget_table.values())
        if limit > 0:
            axes.axhline(
                limit, color=config.STATUS_COLORS["critical"],
                linewidth=1.4, linestyle="--", zorder=4,
            )
            axes.text(
                days[0], limit, " total budget " + _money(limit),
                va="bottom", fontsize=9, color=config.STATUS_COLORS["critical"],
            )
            subtitle += "  |  budget " + _money(limit)

    axes.text(
        days[-1], running[-1], "  " + _money(running[-1]),
        va="center", fontsize=9.5, fontweight="bold", color=config.INK_PRIMARY,
    )
    axes.set_xlabel("day of month", fontsize=9.5, color=config.INK_MUTED)
    axes.yaxis.set_major_formatter(FuncFormatter(lambda value, _: _money(value)))
    axes.set_xlim(0.5, 31.5)
    _titles(axes, "How " + month + " added up", subtitle)
    return _save(figure, path or config.CHART_DIR / ("cumulative_%s.png" % month))


# --------------------------------------------------------------------------
# 7. Dashboard - four views on one sheet
# --------------------------------------------------------------------------
def dashboard(expenses, budget_table=None, path=None):
    """A single-page overview: category share, trend, top expenses, weekdays."""
    _require_matplotlib()
    _guard(expenses, "dashboard")

    stats = reports.summary(expenses)
    figure = plt.figure(figsize=(13.5, 9))
    figure.patch.set_facecolor(config.CHART_SURFACE)
    grid = figure.add_gridspec(
        2, 2, hspace=0.42, wspace=0.24,
        left=0.06, right=0.97, top=0.83, bottom=0.07,
    )

    figure.text(
        0.06, 0.945, "Personal Expense Tracker - overview",
        fontsize=19, fontweight="bold", color=config.INK_PRIMARY,
    )
    figure.text(
        0.06, 0.905,
        "%s spent | %d entries | %s to %s | %s per day"
        % (
            _money(stats["total"]), stats["count"], stats["first_date"],
            stats["last_date"], _money(stats["daily_average"]),
        ),
        fontsize=11, color=config.INK_SECONDARY,
    )

    # -- top left: category share (donut) ---------------------------------
    axes = figure.add_subplot(grid[0, 0])
    axes.set_facecolor(config.CHART_SURFACE)
    items = _fold_tail(reports.by_category(expenses), limit=7)
    values = [amount for _, amount in items]
    labels = [name for name, _ in items]
    colours = [_colour_for(name, index) for index, name in enumerate(labels)]
    wedges, _ = axes.pie(
        values, colors=colours, startangle=90, counterclock=False,
        wedgeprops={"width": 0.40, "edgecolor": config.CHART_SURFACE, "linewidth": 2},
    )
    axes.legend(
        wedges,
        ["%s  %s" % (name, _money(amount)) for name, amount in items],
        loc="center left", bbox_to_anchor=(1.0, 0.5), frameon=False,
        fontsize=9, labelcolor=config.INK_SECONDARY,
    )
    axes.set_title(
        "Category share", loc="left", fontsize=12,
        fontweight="bold", color=config.INK_PRIMARY,
    )

    # -- top right: monthly trend -----------------------------------------
    axes = figure.add_subplot(grid[0, 1])
    _style_axes(axes)
    monthly = reports.by_month(expenses)
    month_values = list(monthly.values())
    bars = axes.bar(
        list(monthly.keys()), month_values,
        color=config.SEQUENTIAL_HUE, width=0.58, zorder=3,
    )
    bars[month_values.index(max(month_values))].set_color(
        config.STATUS_COLORS["critical"]
    )
    for bar, value in zip(bars, month_values):
        axes.text(
            bar.get_x() + bar.get_width() / 2, value + max(month_values) * 0.03,
            _money(value), ha="center", fontsize=8.5, color=config.INK_SECONDARY,
        )
    axes.set_ylim(0, max(month_values) * 1.2)
    axes.yaxis.set_major_formatter(FuncFormatter(lambda value, _: _money(value)))
    axes.tick_params(axis="x", rotation=45)
    axes.set_title(
        "Monthly trend", loc="left", fontsize=12,
        fontweight="bold", color=config.INK_PRIMARY,
    )

    # -- bottom left: the biggest expense in each category ------------------
    # (one row per category, so a recurring bill cannot fill the whole panel)
    axes = figure.add_subplot(grid[1, 0])
    _style_axes(axes, grid_axis="x")
    biggest_per_category = {}
    for expense in expenses:
        category = expense["category"]
        current = biggest_per_category.get(category)
        if current is None or float(expense["amount"]) > float(current["amount"]):
            biggest_per_category[category] = expense
    top = sorted(
        biggest_per_category.values(), key=lambda item: float(item["amount"])
    )[-6:]

    names = [item["category"] for item in top]
    amounts = [float(item["amount"]) for item in top]
    axes.barh(
        names, amounts,
        color=[_colour_for(item["category"]) for item in top],
        height=0.6, zorder=3,
    )
    for index, (value, item) in enumerate(zip(amounts, top)):
        axes.text(
            value + max(amounts) * 0.02, index,
            "%s  %s" % (_money(value), item["date"]),
            va="center", fontsize=8.5, color=config.INK_SECONDARY,
        )
    axes.set_xlim(0, max(amounts) * 1.42)
    axes.xaxis.set_major_formatter(FuncFormatter(lambda value, _: _money(value)))
    axes.set_title(
        "Biggest expense in each category", loc="left", fontsize=12,
        fontweight="bold", color=config.INK_PRIMARY,
    )

    # -- bottom right: budgets if set, otherwise the weekday pattern -------
    axes = figure.add_subplot(grid[1, 1])
    _style_axes(axes, grid_axis="x" if budget_table else "y")
    latest_month = (reports.months_available(expenses) or [None])[-1]
    rows = budgets_module.status(expenses, budget_table, latest_month) if budget_table else []
    if rows:
        rows = list(reversed(rows))
        axes.barh(
            [row["category"] for row in rows], [row["limit"] for row in rows],
            color=config.GRIDLINE, height=0.6, zorder=2,
        )
        axes.barh(
            [row["category"] for row in rows], [row["spent"] for row in rows],
            color=[
                config.STATUS_COLORS["critical"] if row["state"] == budgets_module.STATE_OVER
                else config.STATUS_COLORS["warning"] if row["state"] == budgets_module.STATE_WARN
                else config.STATUS_COLORS["good"]
                for row in rows
            ],
            height=0.32, zorder=3,
        )
        span = max(max(row["limit"], row["spent"]) for row in rows)
        for index, row in enumerate(rows):
            axes.text(
                max(row["limit"], row["spent"]) + span * 0.02, index,
                "%.0f%%" % row["percent"], va="center", fontsize=9,
                color=config.INK_SECONDARY,
            )
        axes.set_xlim(0, span * 1.25)
        axes.xaxis.set_major_formatter(FuncFormatter(lambda value, _: _money(value)))
        axes.set_title(
            "Budget vs actual - " + latest_month, loc="left", fontsize=12,
            fontweight="bold", color=config.INK_PRIMARY,
        )
    else:
        weekday = reports.by_weekday(expenses)
        weekday_values = list(weekday.values())
        axes.bar(
            [day[:3] for day in weekday], weekday_values,
            color=config.SEQUENTIAL_HUE, width=0.6, zorder=3,
        )
        axes.yaxis.set_major_formatter(FuncFormatter(lambda value, _: _money(value)))
        axes.set_title(
            "Spending by weekday", loc="left", fontsize=12,
            fontweight="bold", color=config.INK_PRIMARY,
        )

    path = Path(path or config.CHART_DIR / "dashboard.png")
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(str(path), dpi=150, facecolor=figure.get_facecolor())
    plt.close(figure)
    return path


# --------------------------------------------------------------------------
# Convenience
# --------------------------------------------------------------------------
def generate_all(expenses, budget_table=None, month=None):
    """Produce every chart that the current data supports.

    Returns ``(created_paths, skipped_messages)`` - a chart that cannot be
    drawn (no budgets, for instance) is skipped with a reason instead of
    stopping the batch.
    """
    _require_matplotlib()
    month = month or (reports.months_available(expenses) or [None])[-1]
    jobs = [
        ("category pie", lambda: category_pie(expenses)),
        ("category bar", lambda: category_bar(expenses)),
        ("monthly trend", lambda: monthly_trend(expenses)),
        ("weekday pattern", lambda: weekday_bar(expenses)),
        ("dashboard", lambda: dashboard(expenses, budget_table)),
    ]
    if month:
        jobs.append(
            ("cumulative " + month,
             lambda: cumulative_month(expenses, month, budget_table))
        )
    if budget_table and month:
        jobs.append(
            ("budget vs actual",
             lambda: budget_vs_actual(expenses, budget_table, month))
        )

    created = []
    skipped = []
    for name, job in jobs:
        try:
            created.append(job())
        except ChartError as error:
            skipped.append("%s: %s" % (name, error))
        except Exception as error:         # a broken chart must not kill the app
            skipped.append("%s: unexpected problem (%s)" % (name, error))
    return created, skipped
