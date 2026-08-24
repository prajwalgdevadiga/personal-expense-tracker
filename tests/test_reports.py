"""Tests for the calculation engine, using one small fixed ledger.

Every expected number below is worked out by hand from FIXTURE, so a failure
means the maths changed, not that the test data drifted.
"""

import datetime as dt
import unittest

from expense_tracker import models, reports

#: 7 expenses, 13,800 in total, spread over three months.
FIXTURE = [
    models.make_expense(1, "2026-06-05", "Food", 100.0, "UPI", "Canteen"),
    models.make_expense(2, "2026-06-15", "Transport", 50.0, "Cash", "Metro"),
    models.make_expense(3, "2026-06-20", "Food", 200.0, "Card", "Dinner out"),
    models.make_expense(4, "2026-07-01", "Rent", 12000.0, "NetBanking", "July rent"),
    models.make_expense(5, "2026-07-04", "Food", 150.0, "UPI", "Team lunch"),
    models.make_expense(6, "2026-07-04", "Entertainment", 500.0, "Card", "Movie"),
    models.make_expense(7, "2026-08-02", "Groceries", 800.0, "UPI", "Weekly veg"),
]


class AggregateTests(unittest.TestCase):
    def test_total(self):
        self.assertEqual(reports.total_spent(FIXTURE), 13800.0)

    def test_total_of_empty_list_is_zero(self):
        self.assertEqual(reports.total_spent([]), 0.0)

    def test_average(self):
        self.assertEqual(reports.average_expense(FIXTURE), 1971.43)

    def test_median_is_the_middle_value(self):
        self.assertEqual(reports.median_expense(FIXTURE), 200.0)

    def test_median_of_even_count_is_the_mean_of_the_middle_two(self):
        self.assertEqual(reports.median_expense(FIXTURE[:2]), 75.0)

    def test_empty_list_never_raises(self):
        self.assertEqual(reports.average_expense([]), 0.0)
        self.assertEqual(reports.median_expense([]), 0.0)
        self.assertIsNone(reports.largest_expense([]))
        self.assertIsNone(reports.busiest_day([]))

    def test_largest_and_smallest(self):
        self.assertEqual(reports.largest_expense(FIXTURE)["category"], "Rent")
        self.assertEqual(reports.smallest_expense(FIXTURE)["amount"], 50.0)

    def test_top_expenses_are_ordered(self):
        amounts = [item["amount"] for item in reports.top_expenses(FIXTURE, 3)]
        self.assertEqual(amounts, [12000.0, 800.0, 500.0])

    def test_top_expenses_handles_a_short_list(self):
        self.assertEqual(len(reports.top_expenses(FIXTURE, 100)), len(FIXTURE))


class GroupingTests(unittest.TestCase):
    def test_by_category_sorted_biggest_first(self):
        self.assertEqual(
            reports.by_category(FIXTURE),
            {
                "Rent": 12000.0,
                "Groceries": 800.0,
                "Entertainment": 500.0,
                "Food": 450.0,
                "Transport": 50.0,
            },
        )

    def test_by_month_in_chronological_order(self):
        self.assertEqual(
            list(reports.by_month(FIXTURE).items()),
            [("2026-06", 350.0), ("2026-07", 12650.0), ("2026-08", 800.0)],
        )

    def test_by_payment(self):
        self.assertEqual(reports.by_payment(FIXTURE)["NetBanking"], 12000.0)
        self.assertEqual(reports.by_payment(FIXTURE)["UPI"], 1050.0)

    def test_weekday_totals_cover_all_seven_days(self):
        weekdays = reports.by_weekday(FIXTURE)
        self.assertEqual(len(weekdays), 7)
        self.assertAlmostEqual(sum(weekdays.values()), 13800.0, places=2)

    def test_daily_totals_merge_same_day_entries(self):
        self.assertEqual(reports.daily_totals(FIXTURE)["2026-07-04"], 650.0)

    def test_busiest_day(self):
        self.assertEqual(reports.busiest_day(FIXTURE), ("2026-07-01", 12000.0))

    def test_counts_per_category(self):
        self.assertEqual(reports.count_by_category(FIXTURE)["Food"], 3)

    def test_category_shares_add_up_to_100(self):
        shares = reports.category_shares(FIXTURE)
        self.assertAlmostEqual(sum(item["share"] for item in shares), 100.0, places=0)
        rent = next(item for item in shares if item["category"] == "Rent")
        self.assertEqual(rent["share"], 87.0)
        food = next(item for item in shares if item["category"] == "Food")
        self.assertEqual(food["count"], 3)
        self.assertEqual(food["average"], 150.0)


class FilterTests(unittest.TestCase):
    def test_filter_by_month(self):
        self.assertEqual(len(reports.filter_expenses(FIXTURE, month="2026-07")), 3)

    def test_filter_by_category_is_case_insensitive(self):
        found = reports.filter_expenses(FIXTURE, categories=["food"])
        self.assertEqual(len(found), 3)

    def test_filter_by_date_range(self):
        found = reports.filter_expenses(
            FIXTURE, start="2026-06-15", end="2026-07-01"
        )
        self.assertEqual([item["id"] for item in found], [2, 3, 4])

    def test_filter_by_amount_range(self):
        found = reports.filter_expenses(FIXTURE, min_amount=500, max_amount=1000)
        self.assertEqual(sorted(item["id"] for item in found), [6, 7])

    def test_keyword_matches_note_or_category(self):
        self.assertEqual(len(reports.filter_expenses(FIXTURE, keyword="lunch")), 1)
        self.assertEqual(len(reports.filter_expenses(FIXTURE, keyword="rent")), 1)

    def test_filters_combine_with_and(self):
        found = reports.filter_expenses(
            FIXTURE, month="2026-06", categories=["Food"], min_amount=150
        )
        self.assertEqual([item["id"] for item in found], [3])

    def test_no_filters_returns_everything(self):
        self.assertEqual(len(reports.filter_expenses(FIXTURE)), len(FIXTURE))

    def test_months_available(self):
        self.assertEqual(
            reports.months_available(FIXTURE), ["2026-06", "2026-07", "2026-08"]
        )

    def test_categories_used_includes_custom_ones(self):
        extra = FIXTURE + [models.make_expense(8, "2026-08-03", "Pet Care", 300.0)]
        self.assertIn("Pet Care", reports.categories_used(extra))


class TrendTests(unittest.TestCase):
    def test_month_over_month_changes(self):
        rows = reports.month_over_month(FIXTURE)
        self.assertIsNone(rows[0]["change"])
        self.assertEqual(rows[1]["change"], 12300.0)
        self.assertEqual(rows[1]["percent"], 3514.3)
        self.assertEqual(rows[2]["change"], -11850.0)
        self.assertEqual(rows[2]["percent"], -93.7)

    def test_forecast_projects_from_the_run_rate(self):
        forecast = reports.month_forecast(
            FIXTURE, month="2026-08", today=dt.date(2026, 8, 10)
        )
        self.assertEqual(forecast["spent"], 800.0)
        self.assertEqual(forecast["daily_rate"], 80.0)
        self.assertEqual(forecast["projected"], 2480.0)
        self.assertEqual(forecast["remaining_days"], 21)

    def test_forecast_is_none_for_a_past_month(self):
        self.assertIsNone(
            reports.month_forecast(FIXTURE, month="2026-06", today=dt.date(2026, 8, 10))
        )


class SummaryTests(unittest.TestCase):
    def test_summary_headline_numbers(self):
        stats = reports.summary(FIXTURE)
        self.assertEqual(stats["count"], 7)
        self.assertEqual(stats["total"], 13800.0)
        self.assertEqual(stats["first_date"], "2026-06-05")
        self.assertEqual(stats["last_date"], "2026-08-02")
        self.assertEqual(stats["days_covered"], 59)
        self.assertEqual(stats["active_days"], 6)
        self.assertEqual(stats["category_count"], 5)
        self.assertEqual(stats["top_category"], "Rent")
        self.assertEqual(stats["top_category_share"], 87.0)

    def test_summary_of_empty_ledger_is_safe(self):
        stats = reports.summary([])
        self.assertEqual(stats["count"], 0)
        self.assertEqual(stats["total"], 0.0)
        self.assertIsNone(stats["largest"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
