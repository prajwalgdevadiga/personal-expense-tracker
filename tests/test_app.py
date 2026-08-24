"""End-to-end tests: the tracker object, the report text and the charts.

The interactive flows are tested by scripting ``input()``, which proves the
menu loop really does re-ask after bad input instead of crashing.
"""

import builtins
import contextlib
import io
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from expense_tracker import charts, config, models, reports, views
from expense_tracker.app import ExpenseTracker, quick_add

LEDGER = [
    ("2026-06-05", "Food", 100.0, "UPI", "Canteen"),
    ("2026-06-20", "Food", 200.0, "Card", "Dinner"),
    ("2026-07-01", "Rent", 12000.0, "NetBanking", "July rent"),
    ("2026-07-04", "Entertainment", 500.0, "Card", "Movie"),
    ("2026-08-02", "Groceries", 800.0, "UPI", "Weekly veg"),
]


class ScriptedInput:
    """Feed a list of answers to input(); anything extra returns ''."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.asked = []

    def __call__(self, prompt=""):
        self.asked.append(prompt)
        return self.answers.pop(0) if self.answers else ""


class AppTestCase(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        folder = Path(self._temp.name)
        self.expense_path = folder / "expenses.csv"
        self.budget_path = folder / "budgets.csv"
        self.addCleanup(self._temp.cleanup)

        self.tracker = ExpenseTracker(self.expense_path, self.budget_path, quiet=True)
        self.tracker.load()
        for date, category, amount, payment, note in LEDGER:
            self.tracker.add_expense(date, category, amount, payment, note)

    @contextlib.contextmanager
    def scripted(self, answers):
        """Run a block with input() answered from *answers*, output captured."""
        script = ScriptedInput(answers)
        buffer = io.StringIO()
        original = builtins.input
        builtins.input = script
        try:
            with contextlib.redirect_stdout(buffer):
                yield script, buffer
        finally:
            builtins.input = original


class LedgerTests(AppTestCase):
    def test_ids_are_sequential(self):
        self.assertEqual([item["id"] for item in self.tracker.expenses], [1, 2, 3, 4, 5])

    def test_save_and_reload(self):
        self.assertTrue(self.tracker.save(announce=False))

        reopened = ExpenseTracker(self.expense_path, self.budget_path, quiet=True)
        reopened.load()
        self.assertEqual(len(reopened.expenses), 5)
        self.assertEqual(reports.total_spent(reopened.expenses), 13600.0)

    def test_unsaved_flag_tracks_changes(self):
        self.assertTrue(self.tracker.unsaved_changes)
        self.tracker.save(announce=False)
        self.assertFalse(self.tracker.unsaved_changes)

    def test_find_by_id(self):
        self.assertEqual(self.tracker.find(3)["category"], "Rent")
        self.assertIsNone(self.tracker.find(999))

    def test_categories_include_defaults_and_used(self):
        self.tracker.add_expense("2026-08-03", "Pet Care", 300.0)
        self.assertIn("Pet Care", self.tracker.categories())
        self.assertIn("Food", self.tracker.categories())

    def test_budgets_are_saved_alongside_expenses(self):
        self.tracker.budgets["Food"] = 500.0
        self.tracker.save(announce=False)

        reopened = ExpenseTracker(self.expense_path, self.budget_path, quiet=True)
        reopened.load()
        self.assertEqual(reopened.budgets, {"Food": 500.0})


class InteractiveFlowTests(AppTestCase):
    def test_add_flow_records_an_expense(self):
        answers = ["450", "Food", "2026-08-10", "UPI", "Pizza night", ""]
        with self.scripted(answers):
            self.tracker.flow_add()

        newest = self.tracker.expenses[-1]
        self.assertEqual(newest["amount"], 450.0)
        self.assertEqual(newest["category"], "Food")
        self.assertEqual(newest["date"], "2026-08-10")
        self.assertEqual(newest["note"], "Pizza night")

    def test_add_flow_reasks_after_bad_input_instead_of_crashing(self):
        answers = [
            "abc",              # not a number
            "-20",              # negative
            "250",              # finally valid
            "Food",
            "2099-01-01",       # in the future
            "2026-08-11",       # valid
            "UPI",
            "",                 # no note
            "",                 # pause
        ]
        with self.scripted(answers) as (_, buffer):
            self.tracker.flow_add()

        output = buffer.getvalue()
        self.assertIn("not a valid number", output)
        self.assertIn("future", output)
        self.assertEqual(self.tracker.expenses[-1]["amount"], 250.0)
        self.assertEqual(self.tracker.expenses[-1]["date"], "2026-08-11")

    def test_add_flow_can_be_cancelled(self):
        before = len(self.tracker.expenses)
        with self.scripted(["cancel"]):
            self.tracker.flow_add()
        self.assertEqual(len(self.tracker.expenses), before)

    def test_delete_flow_removes_the_record(self):
        with self.scripted(["3", "6", "y", ""]):
            self.tracker.flow_manage()
        self.assertIsNone(self.tracker.find(3))
        self.assertEqual(len(self.tracker.expenses), 4)

    def test_edit_flow_changes_the_amount(self):
        with self.scripted(["1", "1", "175.50", ""]):
            self.tracker.flow_manage()
        self.assertEqual(self.tracker.find(1)["amount"], 175.50)

    def test_view_flow_lists_entries(self):
        with self.scripted(["all", ""]) as (_, buffer):
            self.tracker.flow_view()
        self.assertIn("Weekly veg", buffer.getvalue())


class QuickAddTests(AppTestCase):
    def test_quick_add_writes_to_the_file(self):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = quick_add(self.expense_path, "199", "Food", "2026-08-12", "UPI", "CLI")
        self.assertEqual(code, 0)

        reopened = ExpenseTracker(self.expense_path, quiet=True)
        reopened.load()
        self.assertTrue(any(item["note"] == "CLI" for item in reopened.expenses))

    def test_quick_add_rejects_bad_input(self):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = quick_add(self.expense_path, "notanumber", "Food")
        self.assertEqual(code, 1)


class ViewTests(AppTestCase):
    def test_expense_table_shows_rows_and_total(self):
        text = views.strip_colour(views.expense_table(self.tracker.expenses))
        self.assertIn("Canteen", text)
        self.assertIn("TOTAL", text)

    def test_empty_table_has_a_friendly_message(self):
        text = views.strip_colour(views.expense_table([]))
        self.assertIn("No expenses", text)

    def test_summary_report_contains_the_headline_numbers(self):
        text = views.strip_colour(views.summary_report(self.tracker.expenses))
        self.assertIn("Total spent", text)
        self.assertIn("Biggest expense", text)

    def test_category_report_lists_every_category(self):
        text = views.strip_colour(views.category_report(self.tracker.expenses))
        for category in ("Food", "Rent", "Groceries", "Entertainment"):
            self.assertIn(category, text)

    def test_monthly_report_lists_every_month(self):
        text = views.strip_colour(views.monthly_report(self.tracker.expenses))
        for month in ("2026-06", "2026-07", "2026-08"):
            self.assertIn(month, text)

    def test_budget_report_without_budgets_explains_itself(self):
        text = views.strip_colour(
            views.budget_report(self.tracker.expenses, {}, "2026-07")
        )
        self.assertIn("No budgets set", text)

    def test_budget_report_flags_an_overspend(self):
        text = views.strip_colour(
            views.budget_report(self.tracker.expenses, {"Food": 100.0}, "2026-06")
        )
        self.assertIn("OVER BUDGET", text)

    def test_full_report_has_every_section(self):
        text = views.strip_colour(
            views.full_report(self.tracker.expenses, {"Food": 500.0})
        )
        for section in ("SUMMARY", "SPENDING BY CATEGORY", "MONTHLY TREND",
                        "TOP 5 EXPENSES", "PAYMENT METHODS", "BUDGETS"):
            self.assertIn(section, text)

    def test_strip_colour_removes_escape_codes(self):
        self.assertNotIn("\x1b", views.strip_colour(
            views.summary_report(self.tracker.expenses)
        ))


@unittest.skipUnless(charts.CHARTS_AVAILABLE, "matplotlib is not installed")
class ChartTests(AppTestCase):
    def setUp(self):
        super().setUp()
        # Charts default to config.CHART_DIR when no path is given, so point
        # that at the temporary folder - a test must never write into the
        # project's own charts/ directory.
        patcher = unittest.mock.patch.object(
            config, "CHART_DIR", Path(self._temp.name) / "charts"
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_every_chart_produces_a_png(self):
        folder = Path(self._temp.name) / "charts"
        expenses = self.tracker.expenses
        produced = [
            charts.category_pie(expenses, folder / "pie.png"),
            charts.category_bar(expenses, folder / "bar.png"),
            charts.monthly_trend(expenses, folder / "trend.png"),
            charts.weekday_bar(expenses, folder / "weekday.png"),
            charts.cumulative_month(expenses, "2026-07", None, folder / "cumulative.png"),
            charts.dashboard(expenses, {"Food": 500.0}, folder / "dashboard.png"),
            charts.budget_vs_actual(
                expenses, {"Food": 500.0}, "2026-06", folder / "budget.png"
            ),
        ]
        for path in produced:
            self.assertTrue(path.exists(), path)
            self.assertGreater(path.stat().st_size, 5000, path)

    def test_charts_refuse_an_empty_ledger_politely(self):
        with self.assertRaises(charts.ChartError):
            charts.category_pie([], Path(self._temp.name) / "empty.png")

    def test_budget_chart_needs_budgets(self):
        with self.assertRaises(charts.ChartError):
            charts.budget_vs_actual(self.tracker.expenses, {}, "2026-07")

    def test_generate_all_skips_what_it_cannot_draw(self):
        created, skipped = charts.generate_all(self.tracker.expenses, {})
        self.assertGreaterEqual(len(created), 4)
        self.assertTrue(all(path.exists() for path in created))

    def test_many_categories_fold_into_other(self):
        many = [
            models.make_expense(index, "2026-05-%02d" % (index + 1), "Cat%d" % index,
                                100.0 * (index + 1))
            for index in range(12)
        ]
        path = charts.category_pie(many, Path(self._temp.name) / "many.png")
        self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
