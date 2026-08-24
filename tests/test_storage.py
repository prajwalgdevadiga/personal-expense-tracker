"""Tests for CSV file handling: round trips, backups and damaged files."""

import tempfile
import unittest
from pathlib import Path

from expense_tracker import models, storage
from expense_tracker.storage import StorageError

SAMPLE = [
    models.make_expense(1, "2026-08-01", "Food", 250.0, "UPI", "Lunch, with team"),
    models.make_expense(2, "2026-08-02", "Transport", 40.5, "Cash", 'said "hi"'),
    models.make_expense(3, "2026-08-03", "Rent", 12000.0, "NetBanking", ""),
]


class StorageTestCase(unittest.TestCase):
    """Base class that gives every test its own throwaway folder."""

    def setUp(self):
        self._temp = tempfile.TemporaryDirectory()
        self.folder = Path(self._temp.name)
        self.path = self.folder / "expenses.csv"
        self.addCleanup(self._temp.cleanup)


class RoundTripTests(StorageTestCase):
    def test_save_then_load_returns_the_same_data(self):
        storage.save_expenses(SAMPLE, self.path)
        loaded, problems = storage.load_expenses(self.path)
        self.assertEqual(problems, [])
        self.assertEqual(len(loaded), 3)
        self.assertEqual(loaded[0]["category"], "Food")
        self.assertEqual(loaded[0]["amount"], 250.0)

    def test_commas_and_quotes_in_notes_survive(self):
        storage.save_expenses(SAMPLE, self.path)
        loaded, _ = storage.load_expenses(self.path)
        notes = {item["note"] for item in loaded}
        self.assertIn("Lunch, with team", notes)
        self.assertIn('said "hi"', notes)

    def test_amounts_keep_two_decimals(self):
        storage.save_expenses(SAMPLE, self.path)
        text = self.path.read_text(encoding="utf-8")
        self.assertIn("40.50", text)

    def test_file_has_a_header_row(self):
        storage.save_expenses(SAMPLE, self.path)
        first_line = self.path.read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual(first_line, ",".join(models.FIELDNAMES))

    def test_rows_are_written_in_date_order(self):
        shuffled = [SAMPLE[2], SAMPLE[0], SAMPLE[1]]
        storage.save_expenses(shuffled, self.path)
        loaded, _ = storage.load_expenses(self.path)
        self.assertEqual([item["date"] for item in loaded], sorted(
            item["date"] for item in SAMPLE
        ))

    def test_missing_file_is_not_an_error(self):
        loaded, problems = storage.load_expenses(self.folder / "nothing.csv")
        self.assertEqual(loaded, [])
        self.assertEqual(problems, [])

    def test_empty_file_is_not_an_error(self):
        self.path.write_text("", encoding="utf-8")
        loaded, problems = storage.load_expenses(self.path)
        self.assertEqual(loaded, [])
        self.assertEqual(problems, [])


class DamagedFileTests(StorageTestCase):
    def test_bad_rows_are_skipped_and_reported(self):
        self.path.write_text(
            "id,date,category,amount,payment,note\n"
            "1,2026-08-01,Food,250,UPI,ok\n"
            "2,not-a-date,Food,100,UPI,bad date\n"
            "3,2026-08-02,Food,abc,UPI,bad amount\n"
            "4,2026-08-03,,90,UPI,missing category\n"
            "5,2026-08-04,Food,-5,UPI,negative\n"
            "6,2026-08-05,Transport,60,Cash,fine\n",
            encoding="utf-8",
        )
        loaded, problems = storage.load_expenses(self.path)
        self.assertEqual(len(loaded), 2)
        self.assertEqual(len(problems), 4)
        self.assertTrue(all("line" in message for message in problems))

    def test_missing_required_column_raises(self):
        self.path.write_text("id,date,note\n1,2026-08-01,hello\n", encoding="utf-8")
        with self.assertRaises(StorageError) as caught:
            storage.load_expenses(self.path)
        self.assertIn("category", str(caught.exception))

    def test_a_file_saved_by_excel_with_a_bom_still_loads(self):
        self.path.write_text(
            "﻿id,date,category,amount,payment,note\n"
            "1,2026-08-01,Food,250,UPI,ok\n",
            encoding="utf-8",
        )
        loaded, problems = storage.load_expenses(self.path)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(problems, [])

    def test_duplicate_ids_are_repaired(self):
        self.path.write_text(
            "id,date,category,amount,payment,note\n"
            "1,2026-08-01,Food,250,UPI,a\n"
            "1,2026-08-02,Food,150,UPI,b\n"
            ",2026-08-03,Food,50,UPI,c\n",
            encoding="utf-8",
        )
        loaded, _ = storage.load_expenses(self.path)
        ids = [item["id"] for item in loaded]
        self.assertEqual(len(set(ids)), 3)
        self.assertTrue(all(item_id > 0 for item_id in ids))


class BackupAndAtomicityTests(StorageTestCase):
    def test_backup_is_written_on_the_second_save(self):
        storage.save_expenses(SAMPLE, self.path)
        self.assertFalse(self.path.with_suffix(".csv.bak").exists())

        storage.save_expenses(SAMPLE[:1], self.path)
        backup = self.path.with_suffix(".csv.bak")
        self.assertTrue(backup.exists())
        self.assertEqual(len(backup.read_text(encoding="utf-8").splitlines()), 4)

    def test_no_temporary_files_are_left_behind(self):
        storage.save_expenses(SAMPLE, self.path)
        storage.save_expenses(SAMPLE, self.path)
        leftovers = list(self.folder.glob("*.tmp"))
        self.assertEqual(leftovers, [])

    def test_saving_creates_missing_folders(self):
        nested = self.folder / "deep" / "deeper" / "expenses.csv"
        storage.save_expenses(SAMPLE, nested)
        self.assertTrue(nested.exists())


class ImportExportTests(StorageTestCase):
    def test_export_writes_the_given_subset(self):
        target = self.folder / "subset.csv"
        storage.export_expenses(SAMPLE[:2], target)
        loaded, _ = storage.load_expenses(target)
        self.assertEqual(len(loaded), 2)

    def test_import_merges_and_renumbers(self):
        source = self.folder / "incoming.csv"
        storage.export_expenses(
            [models.make_expense(1, "2026-09-01", "Health", 500.0, "Card", "Dentist")],
            source,
        )
        added, duplicates, problems = storage.import_expenses(source, SAMPLE)
        self.assertEqual(len(added), 1)
        self.assertEqual(duplicates, 0)
        self.assertEqual(problems, [])
        self.assertEqual(added[0]["id"], 4)

    def test_importing_the_same_file_twice_adds_nothing(self):
        source = self.folder / "incoming.csv"
        storage.export_expenses(SAMPLE, source)
        added, duplicates, _ = storage.import_expenses(source, SAMPLE)
        self.assertEqual(added, [])
        self.assertEqual(duplicates, 3)


class TextFileTests(StorageTestCase):
    def test_report_text_is_written(self):
        target = self.folder / "reports" / "out.txt"
        storage.write_text_file("hello report", target)
        self.assertEqual(target.read_text(encoding="utf-8"), "hello report")

    def test_timestamped_name_shape(self):
        name = storage.timestamped_name("expense_report", "txt")
        self.assertTrue(name.startswith("expense_report_"))
        self.assertTrue(name.endswith(".txt"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
