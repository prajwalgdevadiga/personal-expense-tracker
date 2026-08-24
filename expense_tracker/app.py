"""The interactive application: menus, flows and the main program loop.

This module owns the *control flow* the brief asks for - a ``while`` loop that
keeps the program alive, ``if/elif`` dispatch for the menu, ``for`` loops over
the records - while every calculation, every file access and every validation
rule lives in its own module.  That separation is what keeps this file
readable even though it drives ten different screens.
"""

from __future__ import annotations

import datetime as dt
import os
import sys
from pathlib import Path

from . import budgets as budgets_module
from . import charts, config, models, reports, storage, ui, validators, views
from .storage import StorageError
from .validators import ValidationError


class ExpenseTracker:
    """Holds the ledger in memory and drives every screen."""

    def __init__(self, expense_path=None, budget_path=None, quiet=False):
        self.expense_path = Path(expense_path or config.EXPENSE_FILE)
        self.budget_path = Path(budget_path or config.BUDGET_FILE)
        self.expenses = []           # list of expense dictionaries
        self.budgets = {}            # {category: monthly limit}
        self.unsaved_changes = False
        self.quiet = quiet
        config.ensure_dirs()

    # ------------------------------------------------------------------
    # Data plumbing
    # ------------------------------------------------------------------
    def load(self):
        """Read the CSV files, reporting (but surviving) any bad rows."""
        try:
            self.expenses, problems = storage.load_expenses(self.expense_path)
        except StorageError as error:
            ui.failure(str(error))
            ui.hint("Starting with an empty ledger; your file has been left alone.")
            self.expenses, problems = [], []

        try:
            self.budgets = budgets_module.load_budgets(self.budget_path)
        except StorageError as error:
            ui.failure(str(error))
            self.budgets = {}

        if problems and not self.quiet:
            ui.warn("%d row(s) in the CSV could not be read and were skipped:"
                    % len(problems))
            for problem in problems[:5]:
                ui.hint(problem)
            if len(problems) > 5:
                ui.hint("...and %d more" % (len(problems) - 5))
        return self.expenses

    def save(self, announce=True):
        """Persist the ledger; returns True when the write succeeded."""
        try:
            storage.save_expenses(self.expenses, self.expense_path)
            budgets_module.save_budgets(self.budgets, self.budget_path)
        except StorageError as error:
            ui.failure(str(error))
            return False
        self.unsaved_changes = False
        if announce and not self.quiet:
            ui.success(
                "Saved %d expense(s) to %s"
                % (len(self.expenses), _pretty_path(self.expense_path))
            )
        return True

    def categories(self):
        """Categories offered in menus: the defaults plus any the user added."""
        return reports.categories_used(self.expenses)

    def find(self, expense_id):
        """Look up one expense by id, or None."""
        for expense in self.expenses:
            if int(expense["id"]) == int(expense_id):
                return expense
        return None

    def add_expense(self, date, category, amount, payment="Cash", note=""):
        """Create, store and return one expense (used by the UI and by tests)."""
        expense = models.make_expense(
            models.next_id(self.expenses), date, category, amount, payment, note
        )
        self.expenses.append(expense)
        self.unsaved_changes = True
        return expense

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    MENU = [
        ("1", "Add an Expense"),
        ("2", "View All Expenses"),
        ("3", "Generate Report"),
        ("4", "Visualise Expenses (charts)"),
        ("5", "Search and Filter"),
        ("6", "Edit or Delete an Expense"),
        ("7", "Budgets"),
        ("8", "Import / Export"),
        ("9", "Save and Exit"),
    ]

    def run(self):
        """The program loop: keep showing the menu until the user exits."""
        self.load()
        self.welcome()

        while True:                                     # <- the main while loop
            print(
                ui.menu(
                    "Main menu",
                    self.MENU,
                    footer="Tip: type 'cancel' inside any prompt to back out.",
                )
            )
            choice = ui.ask(
                "Enter your choice",
                lambda text: validators.parse_choice(
                    text, [key for key, _ in self.MENU]
                ),
                allow_cancel=False,
            )
            if choice is ui.CANCEL:                     # Ctrl+C at the menu
                choice = "9"

            if choice == "1":
                self.flow_add()
            elif choice == "2":
                self.flow_view()
            elif choice == "3":
                self.menu_reports()
            elif choice == "4":
                self.menu_charts()
            elif choice == "5":
                self.flow_search()
            elif choice == "6":
                self.flow_manage()
            elif choice == "7":
                self.menu_budgets()
            elif choice == "8":
                self.menu_transfer()
            elif choice == "9":
                if self.flow_exit():
                    return 0

    def welcome(self):
        """Opening screen with a one-line status of the ledger."""
        print()
        print(ui.banner(
            "Welcome to " + config.APP_NAME + "!",
            config.AUTHOR_LINE + "  |  v" + config.VERSION,
        ))
        if self.expenses:
            stats = reports.summary(self.expenses)
            ui.info(
                "%d expenses loaded - %s spent between %s and %s."
                % (
                    stats["count"], ui.money(stats["total"]),
                    stats["first_date"], stats["last_date"],
                )
            )
            forecast = reports.month_forecast(self.expenses)
            if forecast:
                ui.hint(
                    "This month so far: %s (on track for about %s)."
                    % (ui.money(forecast["spent"]), ui.money(forecast["projected"]))
                )
            self._budget_alerts()
        else:
            ui.info("No expenses yet - choose option 1 to record your first one.")

    def _budget_alerts(self):
        """Warn on the front page when a budget is already blown."""
        if not self.budgets:
            return
        month = dt.date.today().strftime(config.MONTH_FORMAT)
        for row in budgets_module.status(self.expenses, self.budgets, month):
            if row["state"] == budgets_module.STATE_OVER:
                ui.warn(
                    "%s is over budget for %s (%s of %s)."
                    % (
                        row["category"], month,
                        ui.money(row["spent"]), ui.money(row["limit"]),
                    )
                )

    # ------------------------------------------------------------------
    # 1. Add
    # ------------------------------------------------------------------
    def flow_add(self):
        """Collect one expense from the user, validating every field."""
        print(ui.heading("Add an expense"))
        category_list = self.categories()
        ui.hint(
            "Categories: "
            + "  ".join(
                "%d)%s" % (index, name)
                for index, name in enumerate(category_list, start=1)
            )
        )

        amount = ui.ask(
            "Amount",
            validators.parse_amount,
            hint_text="Numbers only - 250, 1,250.50 or 120+45 to add two bills.",
        )
        if amount is ui.CANCEL:
            return

        category = ui.ask(
            "Category",
            lambda text: validators.parse_category(text, category_list),
            hint_text="Type a name or its number; a new name creates a new category.",
        )
        if category is ui.CANCEL:
            return

        date = ui.ask(
            "Date",
            validators.parse_date,
            default="today",
            hint_text="Enter for today, 'yesterday', '-3' for three days ago, "
                      "or a date like 2026-08-14.",
        )
        if date is ui.CANCEL:
            return

        payment = ui.ask(
            "Paid by",
            validators.parse_payment,
            default=config.PAYMENT_METHODS[0],
            hint_text="One of: " + ", ".join(config.PAYMENT_METHODS),
        )
        if payment is ui.CANCEL:
            return

        note = ui.ask("Note (optional)", validators.parse_note, default="skip")
        if note is ui.CANCEL:
            return

        expense = self.add_expense(date, category, amount, payment, note)
        self.save(announce=False)
        ui.blank()
        ui.success("Recorded: " + views.expense_line(expense))
        self._after_add_feedback(expense)
        ui.pause()

    def _after_add_feedback(self, expense):
        """Immediate context: what this category has cost this month so far."""
        month = models.month_of(expense)
        same_category = reports.filter_expenses(
            self.expenses, month=month, categories=[expense["category"]]
        )
        spent = reports.total_spent(same_category)
        ui.hint(
            "%s in %s is now %s across %s."
            % (
                expense["category"], month, ui.money(spent),
                ui.plural(len(same_category), "entry", "entries"),
            )
        )

        limit = self.budgets.get(expense["category"])
        if not limit:
            return
        percent = spent / limit * 100
        state = budgets_module.classify(percent)
        if state == budgets_module.STATE_OVER:
            ui.warn(
                "That puts %s %s over its %s budget."
                % (
                    expense["category"], ui.money(spent - limit), ui.money(limit),
                )
            )
        elif state == budgets_module.STATE_WARN:
            ui.warn(
                "%s has used %s of its %s budget."
                % (expense["category"], ui.percent(percent), ui.money(limit))
            )
        else:
            ui.hint(
                "Budget: %s of %s used (%s left)."
                % (ui.percent(percent), ui.money(limit), ui.money(limit - spent))
            )

    # ------------------------------------------------------------------
    # 2. View
    # ------------------------------------------------------------------
    def flow_view(self):
        """List expenses, newest last, with an optional row limit."""
        if not self._require_data():
            return
        answer = ui.ask(
            "How many of the most recent entries",
            lambda text: text.strip().lower() if text.strip().lower() in ("all", "")
            else validators.parse_positive_int(text),
            default="20",
        )
        if answer is ui.CANCEL:
            return
        limit = None if answer in ("all",) else (20 if answer == "" else answer)

        print()
        print(views.expense_table(self.expenses, limit=limit, title="All expenses"))
        ui.pause()

    # ------------------------------------------------------------------
    # 3. Reports
    # ------------------------------------------------------------------
    REPORT_MENU = [
        ("1", "Summary - totals, averages, extremes"),
        ("2", "Category-wise breakdown"),
        ("3", "Monthly trend and month-end forecast"),
        ("4", "Top expenses"),
        ("5", "Payment methods and weekday pattern"),
        ("6", "One month in focus"),
        ("7", "Budget status"),
        ("8", "Export the full report to a text file"),
        ("0", "Back to the main menu"),
    ]

    def menu_reports(self):
        """Report sub-menu - loops until the user goes back."""
        if not self._require_data():
            return
        while True:
            print(ui.menu("Reports", self.REPORT_MENU))
            choice = ui.ask(
                "Choose a report",
                lambda text: validators.parse_choice(
                    text, [key for key, _ in self.REPORT_MENU]
                ),
            )
            if choice is ui.CANCEL or choice == "0":
                return

            print()
            if choice == "1":
                print(views.summary_report(self.expenses))
            elif choice == "2":
                print(views.category_report(self.expenses))
            elif choice == "3":
                print(views.monthly_report(self.expenses))
            elif choice == "4":
                count = ui.ask(
                    "How many",
                    lambda text: validators.parse_positive_int(text, default=5),
                    default="5",
                )
                if count is ui.CANCEL:
                    continue
                print()
                print(views.top_report(self.expenses, count))
            elif choice == "5":
                print(views.payment_report(self.expenses))
                print()
                print(views.weekday_report(self.expenses))
            elif choice == "6":
                month = self._ask_month()
                if month is None:
                    continue
                print()
                print(views.month_snapshot(self.expenses, month, self.budgets))
            elif choice == "7":
                month = self._ask_month()
                if month is None:
                    continue
                print()
                print(views.budget_report(self.expenses, self.budgets, month))
            elif choice == "8":
                self._export_report()
            ui.pause()

    def _ask_month(self):
        """Shared month prompt; returns None when the user cancels."""
        available = reports.months_available(self.expenses)
        ui.hint("Months with data: " + ", ".join(available))
        month = ui.ask(
            "Month",
            validators.parse_month,
            default=available[-1] if available else "this month",
            hint_text="YYYY-MM, or 'last' for last month; Enter uses the latest.",
        )
        if month is ui.CANCEL:
            return None
        return month or (available[-1] if available else None)

    def _export_report(self):
        """Write the whole report to a plain text file."""
        text = views.strip_colour(views.full_report(self.expenses, self.budgets))
        target = config.EXPORT_DIR / storage.timestamped_name("expense_report", "txt")
        try:
            path = storage.write_text_file(text, target)
        except StorageError as error:
            ui.failure(str(error))
            return
        ui.success("Report written to " + _pretty_path(path))

    # ------------------------------------------------------------------
    # 4. Charts
    # ------------------------------------------------------------------
    CHART_MENU = [
        ("1", "Pie chart - share per category"),
        ("2", "Bar chart - total per category"),
        ("3", "Monthly spending trend"),
        ("4", "Weekday pattern"),
        ("5", "Cumulative spending in a month"),
        ("6", "Budget vs actual"),
        ("7", "Dashboard - everything on one sheet"),
        ("8", "Generate all charts"),
        ("0", "Back to the main menu"),
    ]

    def menu_charts(self):
        """Chart sub-menu; each option writes a PNG into charts/."""
        if not self._require_data():
            return
        if not charts.CHARTS_AVAILABLE:
            ui.failure("matplotlib is not installed, so charts are unavailable.")
            ui.hint("Install it with:  pip install matplotlib")
            ui.pause()
            return

        while True:
            print(ui.menu("Visualise expenses", self.CHART_MENU))
            choice = ui.ask(
                "Choose a chart",
                lambda text: validators.parse_choice(
                    text, [key for key, _ in self.CHART_MENU]
                ),
            )
            if choice is ui.CANCEL or choice == "0":
                return

            try:
                if choice == "1":
                    self._announce_chart(charts.category_pie(self.expenses))
                elif choice == "2":
                    self._announce_chart(charts.category_bar(self.expenses))
                elif choice == "3":
                    self._announce_chart(charts.monthly_trend(self.expenses))
                elif choice == "4":
                    self._announce_chart(charts.weekday_bar(self.expenses))
                elif choice == "5":
                    month = self._ask_month()
                    if month is None:
                        continue
                    self._announce_chart(
                        charts.cumulative_month(self.expenses, month, self.budgets)
                    )
                elif choice == "6":
                    month = self._ask_month()
                    if month is None:
                        continue
                    self._announce_chart(
                        charts.budget_vs_actual(self.expenses, self.budgets, month)
                    )
                elif choice == "7":
                    self._announce_chart(charts.dashboard(self.expenses, self.budgets))
                elif choice == "8":
                    created, skipped = charts.generate_all(self.expenses, self.budgets)
                    for path in created:
                        ui.success("Saved " + _pretty_path(path))
                    for reason in skipped:
                        ui.hint("skipped " + reason)
                    if created:
                        self._offer_to_open(created[-1])
            except charts.ChartError as error:
                ui.failure(str(error))
            ui.pause()

    def _announce_chart(self, path):
        ui.success("Chart saved to " + _pretty_path(path))
        self._offer_to_open(path)

    def _offer_to_open(self, path):
        """Offer to open the PNG in the system viewer (Windows/macOS/Linux)."""
        answer = ui.ask("Open it now? (y/n)", validators.parse_yes_no, default="n")
        if answer is not True:
            return
        try:
            if os.name == "nt":
                os.startfile(str(path))                       # noqa: S606
            elif sys.platform == "darwin":
                os.system("open '%s'" % path)
            else:
                os.system("xdg-open '%s'" % path)
        except Exception as error:
            ui.hint("Could not open the file automatically (%s)." % error)

    # ------------------------------------------------------------------
    # 5. Search
    # ------------------------------------------------------------------
    def flow_search(self):
        """Filter the ledger by keyword, category, month and amount range."""
        if not self._require_data():
            return
        print(ui.heading("Search and filter"))
        ui.hint("Leave a field empty to ignore it.")

        keyword = ui.ask("Keyword (note or category)", validators.parse_note, default="any")
        if keyword is ui.CANCEL:
            return

        category = ui.ask(
            "Category",
            lambda text: validators.parse_category(
                text, self.categories(), allow_new=False
            ) if text.strip() else "",
            default="any",
        )
        if category is ui.CANCEL:
            return

        month = ui.ask(
            "Month (YYYY-MM)",
            lambda text: validators.parse_month(text) if text.strip() else "",
            default="any",
        )
        if month is ui.CANCEL:
            return

        minimum = ui.ask(
            "Minimum amount",
            lambda text: validators.parse_amount(text) if text.strip() else None,
            default="any",
        )
        if minimum is ui.CANCEL:
            return

        maximum = ui.ask(
            "Maximum amount",
            lambda text: validators.parse_amount(text) if text.strip() else None,
            default="any",
        )
        if maximum is ui.CANCEL:
            return

        found = reports.filter_expenses(
            self.expenses,
            month=month or None,
            categories=[category] if category else None,
            min_amount=minimum,
            max_amount=maximum,
            keyword=keyword or None,
        )

        print()
        if not found:
            ui.warn("No expenses matched those filters.")
            ui.pause()
            return

        print(views.expense_table(found, title="Search results"))
        print()
        ui.info(
            "%d match(es), %s in total, average %s."
            % (
                len(found),
                ui.money(reports.total_spent(found)),
                ui.money(reports.average_expense(found)),
            )
        )

        answer = ui.ask(
            "Export these results to CSV? (y/n)", validators.parse_yes_no, default="n"
        )
        if answer is True:
            target = config.EXPORT_DIR / storage.timestamped_name("search_results", "csv")
            try:
                path = storage.export_expenses(found, target)
                ui.success("Exported to " + _pretty_path(path))
            except StorageError as error:
                ui.failure(str(error))
        ui.pause()

    # ------------------------------------------------------------------
    # 6. Edit / delete
    # ------------------------------------------------------------------
    def flow_manage(self):
        """Edit a single field of an expense, or delete the record."""
        if not self._require_data():
            return
        print(views.expense_table(self.expenses, limit=10, title="Recent expenses"))

        expense_id = ui.ask(
            "ID to edit or delete",
            lambda text: validators.parse_positive_int(text, maximum=10 ** 9),
        )
        if expense_id is ui.CANCEL:
            return

        expense = self.find(expense_id)
        if expense is None:
            ui.failure("No expense has id %s." % expense_id)
            ui.pause()
            return

        print()
        ui.info("Selected: " + models.describe(expense))
        options = [
            ("1", "Change the amount"),
            ("2", "Change the category"),
            ("3", "Change the date"),
            ("4", "Change the payment method"),
            ("5", "Change the note"),
            ("6", "Delete this expense"),
            ("0", "Back"),
        ]
        print(ui.menu("What would you like to do?", options))
        choice = ui.ask(
            "Choice",
            lambda text: validators.parse_choice(text, [key for key, _ in options]),
        )
        if choice is ui.CANCEL or choice == "0":
            return

        if choice == "1":
            value = ui.ask("New amount", validators.parse_amount)
            if value is not ui.CANCEL:
                expense["amount"] = value
        elif choice == "2":
            value = ui.ask(
                "New category",
                lambda text: validators.parse_category(text, self.categories()),
            )
            if value is not ui.CANCEL:
                expense["category"] = value
        elif choice == "3":
            value = ui.ask("New date", validators.parse_date, default="today")
            if value is not ui.CANCEL:
                expense["date"] = value
        elif choice == "4":
            value = ui.ask("New payment method", validators.parse_payment)
            if value is not ui.CANCEL:
                expense["payment"] = value
        elif choice == "5":
            value = ui.ask("New note", validators.parse_note, default="skip")
            if value is not ui.CANCEL:
                expense["note"] = value
        elif choice == "6":
            confirm = ui.ask(
                "Delete '" + models.describe(expense) + "'? (y/n)",
                validators.parse_yes_no,
                default="n",
            )
            if confirm is True:
                self.expenses.remove(expense)
                self.unsaved_changes = True
                self.save(announce=False)
                ui.success("Deleted.")
            else:
                ui.info("Nothing was deleted.")
            ui.pause()
            return

        self.unsaved_changes = True
        self.save(announce=False)
        ui.success("Updated: " + models.describe(expense))
        ui.pause()

    # ------------------------------------------------------------------
    # 7. Budgets
    # ------------------------------------------------------------------
    def menu_budgets(self):
        """Set, change and review monthly budgets."""
        while True:
            month = dt.date.today().strftime(config.MONTH_FORMAT)
            print()
            print(views.budget_report(self.expenses, self.budgets, month))
            options = [
                ("1", "Set or change a budget"),
                ("2", "Remove a budget"),
                ("3", "Check another month"),
                ("0", "Back to the main menu"),
            ]
            print(ui.menu("Budgets", options))
            choice = ui.ask(
                "Choice",
                lambda text: validators.parse_choice(text, [key for key, _ in options]),
            )
            if choice is ui.CANCEL or choice == "0":
                return

            if choice == "1":
                category = ui.ask(
                    "Category",
                    lambda text: validators.parse_category(text, self.categories()),
                )
                if category is ui.CANCEL:
                    continue
                limit = ui.ask(
                    "Monthly limit for " + str(category), validators.parse_amount
                )
                if limit is ui.CANCEL:
                    continue
                self.budgets[category] = limit
                self.save(announce=False)
                ui.success(
                    "Budget for %s set to %s per month." % (category, ui.money(limit))
                )
            elif choice == "2":
                if not self.budgets:
                    ui.warn("There are no budgets to remove.")
                    continue
                category = ui.ask(
                    "Category to remove",
                    lambda text: validators.parse_category(
                        text, sorted(self.budgets), allow_new=False
                    ),
                )
                if category is ui.CANCEL:
                    continue
                self.budgets.pop(category, None)
                self.save(announce=False)
                ui.success("Removed the budget for " + str(category) + ".")
            elif choice == "3":
                month = self._ask_month()
                if month is None:
                    continue
                print()
                print(views.budget_report(self.expenses, self.budgets, month))
                ui.pause()

    # ------------------------------------------------------------------
    # 8. Import / export
    # ------------------------------------------------------------------
    def menu_transfer(self):
        """Backup, export and import - all built on the csv module."""
        options = [
            ("1", "Export everything to a new CSV file"),
            ("2", "Import expenses from another CSV file"),
            ("3", "Where is my data stored?"),
            ("0", "Back to the main menu"),
        ]
        while True:
            print(ui.menu("Import / export", options))
            choice = ui.ask(
                "Choice",
                lambda text: validators.parse_choice(text, [key for key, _ in options]),
            )
            if choice is ui.CANCEL or choice == "0":
                return

            if choice == "1":
                if not self._require_data():
                    continue
                target = config.EXPORT_DIR / storage.timestamped_name("expenses", "csv")
                try:
                    path = storage.export_expenses(self.expenses, target)
                    ui.success("Exported %d expenses to %s"
                               % (len(self.expenses), _pretty_path(path)))
                except StorageError as error:
                    ui.failure(str(error))
            elif choice == "2":
                self._import_flow()
            elif choice == "3":
                print()
                print(ui.key_values([
                    ("Expenses", _pretty_path(self.expense_path)),
                    ("Budgets", _pretty_path(self.budget_path)),
                    ("Backup", _pretty_path(self.expense_path) + ".bak"),
                    ("Charts", _pretty_path(config.CHART_DIR)),
                    ("Exports", _pretty_path(config.EXPORT_DIR)),
                ]))
            ui.pause()

    def _import_flow(self):
        """Merge another CSV into the ledger, skipping exact duplicates."""
        raw = ui.ask("Path to the CSV file", hint_text="e.g. exports/expenses_2026.csv")
        if raw is ui.CANCEL or not raw:
            return
        source = Path(raw.strip().strip('"'))
        if not source.exists():
            ui.failure("There is no file at " + str(source))
            return

        try:
            added, duplicates, problems = storage.import_expenses(source, self.expenses)
        except StorageError as error:
            ui.failure(str(error))
            return

        for problem in problems[:5]:
            ui.hint("skipped " + problem)
        if not added:
            ui.warn("Nothing new to import (%d duplicate row(s))." % duplicates)
            return

        ui.info("Ready to import %d new expense(s), %s in total."
                % (len(added), ui.money(reports.total_spent(added))))
        confirm = ui.ask("Import them? (y/n)", validators.parse_yes_no, default="y")
        if confirm is not True:
            ui.info("Import cancelled.")
            return

        self.expenses.extend(added)
        self.unsaved_changes = True
        self.save(announce=False)
        ui.success("Imported %d expense(s); %d duplicate(s) skipped."
                   % (len(added), duplicates))

    # ------------------------------------------------------------------
    # 9. Exit
    # ------------------------------------------------------------------
    def flow_exit(self):
        """Save and say goodbye; returns True when the program should stop."""
        if self.unsaved_changes and not self.save():
            keep_going = ui.ask(
                "Saving failed. Exit anyway and lose the changes? (y/n)",
                validators.parse_yes_no,
                default="n",
            )
            if keep_going is not True:
                return False
        else:
            self.save()

        print()
        if self.expenses:
            stats = reports.summary(self.expenses)
            print(ui.key_values([
                ("Entries", str(stats["count"])),
                ("Total tracked", ui.money(stats["total"])),
                ("Top category", "%s (%s)" % (
                    stats["top_category"], ui.money(stats["top_category_total"])
                )),
            ]))
        print()
        print(ui.banner("Goodbye - your expenses are safe in " +
                        _pretty_path(self.expense_path)))
        return True

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------
    def _require_data(self):
        """Guard used by every screen that needs at least one expense."""
        if self.expenses:
            return True
        ui.warn("There are no expenses yet - add one with option 1 first.")
        ui.pause()
        return False


def _pretty_path(path):
    """Show a path relative to the project folder when possible."""
    path = Path(path)
    try:
        return str(path.relative_to(config.BASE_DIR))
    except ValueError:
        return str(path)


# --------------------------------------------------------------------------
# Non-interactive entry points (used by main.py and by the demo)
# --------------------------------------------------------------------------
def print_full_report(expense_path=None, budget_path=None):
    """Print the whole report and exit - handy for screenshots and marking."""
    # Not quiet: if the CSV has damaged rows, say so before the numbers.
    tracker = ExpenseTracker(expense_path, budget_path)
    tracker.load()
    if not tracker.expenses:
        ui.warn("No expenses found. Run 'python sample_data.py' to create some.")
        return 1
    print(views.full_report(tracker.expenses, tracker.budgets))
    return 0


def make_all_charts(expense_path=None, budget_path=None):
    """Generate every chart without entering the menu."""
    tracker = ExpenseTracker(expense_path, budget_path)
    tracker.load()
    if not tracker.expenses:
        ui.warn("No expenses found. Run 'python sample_data.py' to create some.")
        return 1
    try:
        created, skipped = charts.generate_all(tracker.expenses, tracker.budgets)
    except charts.ChartError as error:
        ui.failure(str(error))
        return 1
    for path in created:
        ui.success("Saved " + _pretty_path(path))
    for reason in skipped:
        ui.hint("skipped " + reason)
    return 0


def quick_add(expense_path, amount, category, date=None, payment="Cash", note=""):
    """Add one expense straight from the command line."""
    tracker = ExpenseTracker(expense_path, quiet=True)
    tracker.load()
    try:
        expense = tracker.add_expense(
            validators.parse_date(date),
            validators.parse_category(category, tracker.categories()),
            validators.parse_amount(amount),
            validators.parse_payment(payment),
            validators.parse_note(note),
        )
    except ValidationError as error:
        ui.failure(str(error))
        return 1
    tracker.save(announce=False)
    ui.success("Recorded: " + views.expense_line(expense))
    return 0
