"""Tests for monthly budgets: storage, status and the traffic-light rules."""

import tempfile
import unittest
from pathlib import Path

from expense_tracker import budgets, models

LEDGER = [
    models.make_expense(1, "2026-07-01", "Rent", 12000.0, "NetBanking", "July rent"),
    models.make_expense(2, "2026-07-04", "Food", 150.0, "UPI", "Team lunch"),
    models.make_expense(3, "2026-07-04", "Entertainment", 500.0, "Card", "Movie"),
    models.make_expense(4, "2026-08-02", "Food", 900.0, "UPI", "August food"),
]

LIMITS = {"Food": 500.0, "Transport": 100.0, "Rent": 12000.0}


class ClassifyTests(unittest.TestCase):
    def test_under_eighty_percent_is_fine(self):
        self.assertEqual(budgets.classify(0), budgets.STATE_OK)
        self.assertEqual(budgets.classify(79.9), budgets.STATE_OK)

    def test_eighty_to_one_hundred_is_a_warning(self):
        self.assertEqual(budgets.classify(80), budgets.STATE_WARN)
        self.assertEqual(budgets.classify(100), budgets.STATE_WARN)

    def test_above_one_hundred_is_over(self):
        self.assertEqual(budgets.classify(100.1), budgets.STATE_OVER)


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.rows = budgets.status(LEDGER, LIMITS, "2026-07")
        self.by_category = {row["category"]: row for row in self.rows}

    def test_one_row_per_budget(self):
        self.assertEqual(len(self.rows), 3)

    def test_spending_is_counted_only_for_that_month(self):
        self.assertEqual(self.by_category["Food"]["spent"], 150.0)

    def test_remaining_and_percentage(self):
        food = self.by_category["Food"]
        self.assertEqual(food["remaining"], 350.0)
        self.assertEqual(food["percent"], 30.0)
        self.assertEqual(food["state"], budgets.STATE_OK)

    def test_a_category_with_no_spending_shows_zero(self):
        transport = self.by_category["Transport"]
        self.assertEqual(transport["spent"], 0.0)
        self.assertEqual(transport["state"], budgets.STATE_OK)

    def test_exactly_on_the_limit_is_a_warning_not_an_overspend(self):
        self.assertEqual(self.by_category["Rent"]["state"], budgets.STATE_WARN)

    def test_overspending_is_flagged(self):
        rows = budgets.status(LEDGER, {"Food": 500.0}, "2026-08")
        self.assertEqual(rows[0]["state"], budgets.STATE_OVER)
        self.assertEqual(rows[0]["remaining"], -400.0)

    def test_rows_are_sorted_by_pressure(self):
        percentages = [row["percent"] for row in self.rows]
        self.assertEqual(percentages, sorted(percentages, reverse=True))

    def test_no_budgets_means_no_rows(self):
        self.assertEqual(budgets.status(LEDGER, {}, "2026-07"), [])


class OverallTests(unittest.TestCase):
    def test_totals_across_every_budget(self):
        summary = budgets.overall(budgets.status(LEDGER, LIMITS, "2026-07"))
        self.assertEqual(summary["limit"], 12600.0)
        self.assertEqual(summary["spent"], 12150.0)
        self.assertEqual(summary["remaining"], 450.0)
        self.assertEqual(summary["percent"], 96.4)
        self.assertEqual(summary["state"], budgets.STATE_WARN)
        self.assertEqual(summary["over_count"], 0)

    def test_overall_of_nothing_is_none(self):
        self.assertIsNone(budgets.overall([]))


class UnbudgetedTests(unittest.TestCase):
    def test_categories_without_a_budget_are_listed(self):
        uncovered = budgets.unbudgeted_spending(LEDGER, LIMITS, "2026-07")
        self.assertEqual(uncovered, {"Entertainment": 500.0})


class BudgetFileTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.path = Path(self._temp.name) / "budgets.csv"
        self.addCleanup(self._temp.cleanup)

    def test_round_trip(self):
        budgets.save_budgets(LIMITS, self.path)
        self.assertEqual(budgets.load_budgets(self.path), LIMITS)

    def test_missing_file_gives_an_empty_table(self):
        self.assertEqual(budgets.load_budgets(self.path), {})

    def test_damaged_lines_are_ignored(self):
        self.path.write_text(
            "category,monthly_limit\n"
            "Food,500\n"
            "Broken,not-a-number\n"
            "Zero,0\n"
            ",900\n"
            "Transport,150.5\n",
            encoding="utf-8",
        )
        self.assertEqual(
            budgets.load_budgets(self.path), {"Food": 500.0, "Transport": 150.5}
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
