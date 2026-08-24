#!/usr/bin/env python3
"""Personal Expense Tracker - program entry point.

Usage
-----
    python main.py                 start the interactive menu (the normal way)
    python main.py --report        print the full report and exit
    python main.py --charts        write every chart into charts/ and exit
    python main.py --demo          guided, non-interactive tour of the features
    python main.py --add 250 Food --note "Team lunch"
    python main.py --file other.csv    work on a different ledger

Every mode shares the same package, so what the demo prints is exactly what the
interactive program does.
"""

from __future__ import annotations

import argparse
import sys

from expense_tracker import charts, config, reports, ui, validators, views
from expense_tracker.app import ExpenseTracker, make_all_charts, print_full_report, quick_add
from expense_tracker.validators import ValidationError


def build_parser():
    """Command line options - argparse keeps the CLI self documenting."""
    parser = argparse.ArgumentParser(
        prog="main.py",
        description=config.APP_NAME + " - track, analyse and visualise your spending.",
        epilog="Run without options for the interactive menu.",
    )
    parser.add_argument("--file", metavar="CSV", help="use a different expenses file")
    parser.add_argument("--budgets", metavar="CSV", help="use a different budgets file")
    parser.add_argument("--report", action="store_true", help="print the full report and exit")
    parser.add_argument("--charts", action="store_true", help="generate every chart and exit")
    parser.add_argument("--demo", action="store_true", help="non-interactive feature tour")
    parser.add_argument("--add", nargs=2, metavar=("AMOUNT", "CATEGORY"),
                        help="add one expense without opening the menu")
    parser.add_argument("--date", help="date for --add (default: today)")
    parser.add_argument("--payment", default="Cash", help="payment method for --add")
    parser.add_argument("--note", default="", help="note for --add")
    parser.add_argument("--no-color", action="store_true", help="plain output, no ANSI colour")
    parser.add_argument("--version", action="version",
                        version="%(prog)s " + config.VERSION)
    return parser


def run_demo(expense_path=None, budget_path=None):
    """A scripted tour: the reports, the guard rails and the charts.

    Useful for a demonstration or a screen recording, because it needs no
    typing and always shows the same sequence.
    """
    tracker = ExpenseTracker(expense_path, budget_path, quiet=True)
    tracker.load()

    print()
    print(ui.banner(config.APP_NAME + " - guided tour",
                    "everything below is produced by the same code the menu uses"))

    if not tracker.expenses:
        ui.warn("No data yet - creating a sample ledger first.")
        import sample_data

        sample_data.generate(expense_path=tracker.expense_path,
                             budget_path=tracker.budget_path)
        tracker.load()

    stats = reports.summary(tracker.expenses)
    ui.info("Loaded %d expenses worth %s from %s."
            % (stats["count"], ui.money(stats["total"]),
               _relative(tracker.expense_path)))

    print()
    print(views.expense_table(tracker.expenses, limit=8, title="1. Recent expenses"))
    print()
    print(views.summary_report(tracker.expenses))
    print()
    print(views.category_report(tracker.expenses))
    print()
    print(views.monthly_report(tracker.expenses))
    print()
    print(views.top_report(tracker.expenses, 5))
    print()
    print(views.payment_report(tracker.expenses))
    print()
    print(views.weekday_report(tracker.expenses))

    month = (reports.months_available(tracker.expenses) or [None])[-1]
    if month:
        print()
        print(views.budget_report(tracker.expenses, tracker.budgets, month))

    _demo_validation()
    _demo_charts(tracker)

    print()
    print(ui.banner("Tour complete",
                    "run 'python main.py' to use the tracker interactively"))
    return 0


def _demo_validation():
    """Show the error handling instead of just claiming it exists."""
    print(ui.heading("Error handling - every bad input is caught"))
    samples = [
        ("amount", "abc"),
        ("amount", "-50"),
        ("amount", ""),
        ("amount", "1,250.50"),
        ("amount", "120+45"),
        ("date", "31-02-2026"),
        ("date", "2099-01-01"),
        ("date", "yesterday"),
        ("category", "Fo"),
        ("category", "!!!"),
        ("month", "2026-13"),
    ]
    parsers = {
        "amount": validators.parse_amount,
        "date": validators.parse_date,
        "month": validators.parse_month,
        "category": lambda text: validators.parse_category(
            text, config.DEFAULT_CATEGORIES
        ),
    }

    rows = []
    for field, raw in samples:
        try:
            value = parsers[field](raw)
            outcome = ui.paint(ui.glyphs()["tick"] + " accepted as " + str(value), ui.GREEN)
        except ValidationError as error:
            outcome = ui.paint(ui.glyphs()["cross"] + " " + str(error), ui.RED)
        rows.append([field, repr(raw), outcome])

    print(ui.table(["FIELD", "TYPED", "WHAT THE PROGRAM DOES"], rows))
    print()
    ui.hint("In the menu the prompt simply asks again - the program never crashes.")


def _demo_charts(tracker):
    """Generate the PNG charts as part of the tour."""
    print(ui.heading("Charts"))
    if not charts.CHARTS_AVAILABLE:
        ui.warn("matplotlib is not installed, so charts were skipped.")
        ui.hint("pip install matplotlib")
        return
    created, skipped = charts.generate_all(tracker.expenses, tracker.budgets)
    for path in created:
        ui.success("Saved " + _relative(path))
    for reason in skipped:
        ui.hint("skipped " + reason)


def _relative(path):
    from pathlib import Path

    try:
        return str(Path(path).relative_to(config.BASE_DIR))
    except ValueError:
        return str(path)


def main(argv=None):
    """Parse the options and hand over to the right mode."""
    args = build_parser().parse_args(argv)
    ui.init(force_color=False if args.no_color else None)
    config.ensure_dirs()

    if args.add:
        amount, category = args.add
        return quick_add(args.file, amount, category, args.date, args.payment, args.note)
    if args.report:
        return print_full_report(args.file, args.budgets)
    if args.charts:
        return make_all_charts(args.file, args.budgets)
    if args.demo:
        return run_demo(args.file, args.budgets)

    tracker = ExpenseTracker(args.file, args.budgets)
    return tracker.run()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        # Ctrl+C anywhere: leave the terminal tidy instead of dumping a traceback.
        print()
        ui.info("Interrupted - anything you saved is still in the CSV file.")
        sys.exit(130)
