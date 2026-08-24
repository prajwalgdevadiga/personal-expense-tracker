"""CSV persistence built on Python's standard ``csv`` module.

Design goals
------------
1. **Never lose data.**  Saving writes to a temporary file first and only then
   atomically replaces the real file, so a crash mid-write cannot leave a
   half-written ledger behind.  The previous version is kept as ``.bak``.
2. **Never crash on a bad file.**  A hand-edited CSV with a broken row is very
   likely in a project like this, so corrupt rows are skipped and reported
   instead of taking the whole program down.
"""

from __future__ import annotations

import csv
import datetime as dt
import os
import shutil
import tempfile
from pathlib import Path

from . import config, models
from .validators import ValidationError


class StorageError(Exception):
    """Raised when a file cannot be read or written at all."""


# --------------------------------------------------------------------------
# Reading
# --------------------------------------------------------------------------
def load_expenses(path=None):
    """Load the ledger from CSV.

    Returns a ``(expenses, problems)`` tuple where *expenses* is a list of
    expense dictionaries and *problems* is a list of human readable strings
    describing rows that had to be skipped.  A missing file is not an error -
    it simply means this is the first run.
    """
    path = Path(path or config.EXPENSE_FILE)
    expenses = []
    problems = []

    if not path.exists():
        return expenses, problems

    try:
        with path.open("r", newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                return expenses, problems

            headers = [name.strip().lower() for name in reader.fieldnames]
            missing = [
                column for column in ("date", "category", "amount")
                if column not in headers
            ]
            if missing:
                raise StorageError(
                    "%s is missing required column(s): %s"
                    % (path.name, ", ".join(missing))
                )

            for line_number, raw_row in enumerate(reader, start=2):
                row = {
                    (key or "").strip().lower(): value
                    for key, value in raw_row.items()
                    if key is not None
                }
                try:
                    expenses.append(models.from_row(row, fallback_id=len(expenses) + 1))
                except ValidationError as error:
                    problems.append("line %d: %s" % (line_number, error))
    except UnicodeDecodeError:
        raise StorageError(
            "%s is not a readable text file (bad character encoding)." % path.name
        ) from None
    except csv.Error as error:
        raise StorageError("%s is not valid CSV: %s" % (path.name, error)) from None
    except OSError as error:
        raise StorageError("Could not read %s: %s" % (path, error)) from None

    _repair_ids(expenses)
    expenses.sort(key=lambda item: (item["date"], item["id"]))
    return expenses, problems


def _repair_ids(expenses):
    """Make ids unique and positive without changing the user's data."""
    seen = set()
    next_free = 1
    for expense in expenses:
        expense_id = int(expense.get("id") or 0)
        if expense_id <= 0 or expense_id in seen:
            while next_free in seen:
                next_free += 1
            expense_id = next_free
        seen.add(expense_id)
        expense["id"] = expense_id


# --------------------------------------------------------------------------
# Writing
# --------------------------------------------------------------------------
def save_expenses(expenses, path=None, make_backup=True):
    """Write the ledger to CSV atomically and return the path written."""
    path = Path(path or config.EXPENSE_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)

    ordered = sorted(expenses, key=lambda item: (item["date"], int(item["id"])))

    handle = None
    temp_name = None
    try:
        handle = tempfile.NamedTemporaryFile(
            mode="w",
            newline="",
            encoding="utf-8",
            dir=str(path.parent),
            prefix=path.stem + "_",
            suffix=".tmp",
            delete=False,
        )
        temp_name = handle.name
        writer = csv.DictWriter(handle, fieldnames=models.FIELDNAMES)
        writer.writeheader()
        for expense in ordered:
            writer.writerow(models.to_row(expense))
        handle.flush()
        os.fsync(handle.fileno())
        handle.close()
        handle = None

        if make_backup and path.exists():
            shutil.copy2(str(path), str(path.with_suffix(path.suffix + ".bak")))

        os.replace(temp_name, str(path))
        temp_name = None
    except OSError as error:
        raise StorageError("Could not save to %s: %s" % (path, error)) from None
    finally:
        if handle is not None:
            handle.close()
        if temp_name and os.path.exists(temp_name):
            try:
                os.remove(temp_name)
            except OSError:
                pass

    return path


# --------------------------------------------------------------------------
# Import / export helpers
# --------------------------------------------------------------------------
def export_expenses(expenses, path):
    """Export any list of expenses (e.g. a filtered view) to a CSV file."""
    path = Path(path)
    return save_expenses(expenses, path=path, make_backup=False)


def import_expenses(path, existing):
    """Merge the contents of another CSV into *existing*.

    Rows that exactly duplicate an existing entry (same date, category, amount
    and note) are skipped so importing the same file twice is harmless.
    """
    incoming, problems = load_expenses(path)
    if not incoming:
        return [], 0, problems

    fingerprints = {_fingerprint(expense) for expense in existing}
    added = []
    duplicates = 0
    next_id = models.next_id(existing)

    for expense in incoming:
        if _fingerprint(expense) in fingerprints:
            duplicates += 1
            continue
        expense["id"] = next_id
        next_id += 1
        fingerprints.add(_fingerprint(expense))
        added.append(expense)

    return added, duplicates, problems


def _fingerprint(expense):
    """Identity of an expense for duplicate detection (ignores the id)."""
    return (
        expense["date"],
        expense["category"].lower(),
        round(float(expense["amount"]), 2),
        expense.get("note", "").lower(),
    )


def write_text_file(text, path):
    """Write a generated report to disk, creating parent folders as needed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.write_text(text, encoding="utf-8")
    except OSError as error:
        raise StorageError("Could not write %s: %s" % (path, error)) from None
    return path


def timestamped_name(prefix, extension):
    """Build a unique file name such as ``report_20260817_1930.txt``."""
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    return "%s_%s.%s" % (prefix, stamp, extension.lstrip("."))
