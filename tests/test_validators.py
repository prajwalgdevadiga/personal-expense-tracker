"""Tests for the validation layer - the rules that keep bad data out."""

import datetime as dt
import unittest

from expense_tracker import config
from expense_tracker.validators import (
    ValidationError,
    parse_amount,
    parse_category,
    parse_choice,
    parse_date,
    parse_month,
    parse_note,
    parse_payment,
    parse_positive_int,
    parse_yes_no,
)

TODAY = dt.date(2026, 8, 17)


class ParseAmountTests(unittest.TestCase):
    def test_plain_number(self):
        self.assertEqual(parse_amount("250"), 250.0)

    def test_decimal_is_rounded_to_paise(self):
        self.assertEqual(parse_amount("99.999"), 100.0)

    def test_thousands_separator_and_spaces(self):
        self.assertEqual(parse_amount(" 1,250.50 "), 1250.50)

    def test_currency_symbols_are_ignored(self):
        self.assertEqual(parse_amount("₹499"), 499.0)
        self.assertEqual(parse_amount("Rs 90"), 90.0)
        self.assertEqual(parse_amount("$12.5"), 12.5)

    def test_split_bill_is_added_up(self):
        self.assertEqual(parse_amount("120+45"), 165.0)
        self.assertEqual(parse_amount("100 + 50 + 25"), 175.0)

    def test_text_is_rejected(self):
        with self.assertRaises(ValidationError):
            parse_amount("abc")

    def test_empty_is_rejected(self):
        for bad in ("", "   ", None):
            with self.assertRaises(ValidationError):
                parse_amount(bad)

    def test_zero_and_negative_are_rejected(self):
        for bad in ("0", "-50", "-0.01"):
            with self.assertRaises(ValidationError):
                parse_amount(bad)

    def test_absurd_amount_is_rejected(self):
        with self.assertRaises(ValidationError):
            parse_amount(str(config.MAX_AMOUNT * 2))

    def test_error_message_is_helpful(self):
        with self.assertRaises(ValidationError) as caught:
            parse_amount("abc")
        self.assertIn("249.50", str(caught.exception))


class ParseDateTests(unittest.TestCase):
    def test_empty_means_today(self):
        self.assertEqual(parse_date("", today=TODAY), "2026-08-17")

    def test_iso_format(self):
        self.assertEqual(parse_date("2026-08-14", today=TODAY), "2026-08-14")

    def test_indian_format(self):
        self.assertEqual(parse_date("14-08-2026", today=TODAY), "2026-08-14")
        self.assertEqual(parse_date("14/08/2026", today=TODAY), "2026-08-14")

    def test_written_month(self):
        self.assertEqual(parse_date("14 Aug 2026", today=TODAY), "2026-08-14")

    def test_yesterday_shortcut(self):
        self.assertEqual(parse_date("yesterday", today=TODAY), "2026-08-16")

    def test_relative_days_shortcut(self):
        self.assertEqual(parse_date("-3", today=TODAY), "2026-08-14")

    def test_future_date_is_rejected(self):
        with self.assertRaises(ValidationError):
            parse_date("2026-12-25", today=TODAY)

    def test_future_date_allowed_when_asked(self):
        self.assertEqual(
            parse_date("2026-12-25", today=TODAY, allow_future=True), "2026-12-25"
        )

    def test_impossible_date_is_rejected(self):
        with self.assertRaises(ValidationError):
            parse_date("31-02-2026", today=TODAY)

    def test_nonsense_is_rejected(self):
        with self.assertRaises(ValidationError):
            parse_date("someday", today=TODAY)

    def test_ancient_date_is_rejected(self):
        with self.assertRaises(ValidationError):
            parse_date("1901-01-01", today=TODAY)


class ParseMonthTests(unittest.TestCase):
    def test_empty_is_current_month(self):
        self.assertEqual(parse_month("", today=TODAY), "2026-08")

    def test_iso_month(self):
        self.assertEqual(parse_month("2026-03", today=TODAY), "2026-03")

    def test_last_month_shortcut(self):
        self.assertEqual(parse_month("last", today=TODAY), "2026-07")

    def test_written_month(self):
        self.assertEqual(parse_month("Mar 2026", today=TODAY), "2026-03")

    def test_invalid_month_number(self):
        with self.assertRaises(ValidationError):
            parse_month("2026-13", today=TODAY)


class ParseCategoryTests(unittest.TestCase):
    CATEGORIES = ["Food", "Groceries", "Transport", "Rent"]

    def test_exact_match_is_case_insensitive(self):
        self.assertEqual(parse_category("food", self.CATEGORIES), "Food")

    def test_number_picks_from_the_list(self):
        self.assertEqual(parse_category("3", self.CATEGORIES), "Transport")

    def test_number_out_of_range(self):
        with self.assertRaises(ValidationError):
            parse_category("99", self.CATEGORIES)

    def test_unique_prefix_wins(self):
        self.assertEqual(parse_category("tra", self.CATEGORIES), "Transport")

    def test_ambiguous_prefix_is_reported(self):
        with self.assertRaises(ValidationError) as caught:
            parse_category("g", ["Groceries", "Gifts"])
        self.assertIn("ambiguous", str(caught.exception))

    def test_new_category_is_title_cased(self):
        self.assertEqual(parse_category("pet care", self.CATEGORIES), "Pet Care")

    def test_new_category_can_be_forbidden(self):
        with self.assertRaises(ValidationError):
            parse_category("Crypto", self.CATEGORIES, allow_new=False)

    def test_symbols_are_rejected(self):
        with self.assertRaises(ValidationError):
            parse_category("!!!", self.CATEGORIES)

    def test_empty_is_rejected(self):
        with self.assertRaises(ValidationError):
            parse_category("", self.CATEGORIES)

    def test_overlong_name_is_rejected(self):
        with self.assertRaises(ValidationError):
            parse_category("x" * (config.MAX_CATEGORY_LENGTH + 5), self.CATEGORIES)


class OtherParserTests(unittest.TestCase):
    def test_payment_defaults_to_cash(self):
        self.assertEqual(parse_payment(""), "Cash")

    def test_payment_prefix(self):
        self.assertEqual(parse_payment("net"), "NetBanking")

    def test_unknown_payment_is_rejected(self):
        with self.assertRaises(ValidationError):
            parse_payment("Barter")

    def test_note_is_trimmed_and_squeezed(self):
        self.assertEqual(parse_note("  team   lunch  "), "team lunch")

    def test_long_note_is_shortened(self):
        note = parse_note("x" * 200)
        self.assertLessEqual(len(note), config.MAX_NOTE_LENGTH)
        self.assertTrue(note.endswith("..."))

    def test_choice_accepts_valid_option(self):
        self.assertEqual(parse_choice("2", ["1", "2", "3"]), "2")

    def test_choice_rejects_invalid_option(self):
        with self.assertRaises(ValidationError):
            parse_choice("9", ["1", "2", "3"])

    def test_positive_int_default(self):
        self.assertEqual(parse_positive_int("", default=5), 5)

    def test_positive_int_rejects_zero_and_words(self):
        for bad in ("0", "-2", "five"):
            with self.assertRaises(ValidationError):
                parse_positive_int(bad)

    def test_yes_no(self):
        self.assertTrue(parse_yes_no("y"))
        self.assertFalse(parse_yes_no("no"))
        self.assertTrue(parse_yes_no("", default=True))
        with self.assertRaises(ValidationError):
            parse_yes_no("maybe")


if __name__ == "__main__":
    unittest.main(verbosity=2)
