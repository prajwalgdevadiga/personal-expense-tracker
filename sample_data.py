#!/usr/bin/env python3
"""Create a realistic sample ledger so the reports and charts have something
to show.

    python sample_data.py              six months of data (asks before replacing)
    python sample_data.py --months 12  a full year
    python sample_data.py --force      overwrite without asking

The generator is seeded, so everybody who runs it gets exactly the same
ledger - handy when the output has to match a report or a screenshot.
"""

from __future__ import annotations

import argparse
import calendar
import datetime as dt
import random
import sys

from expense_tracker import config, models, storage, ui
from expense_tracker.budgets import save_budgets

# (category, times per month, amount range, notes, likely payment methods)
PROFILES = [
    ("Food", 14, (60, 480), [
        "Canteen lunch", "Chai and samosa", "Team dinner", "Late night snack",
        "Coffee", "Weekend brunch", "Food delivery", "Street food",
    ], ["UPI", "Cash", "Card"]),
    ("Groceries", 5, (280, 2400), [
        "Weekly vegetables", "Supermarket run", "Milk and eggs", "Rice and dal",
        "Fruits", "Household supplies",
    ], ["UPI", "Card"]),
    ("Transport", 11, (25, 420), [
        "Metro card top-up", "Auto to college", "Cab share", "Petrol",
        "Bus pass", "Parking",
    ], ["UPI", "Cash"]),
    ("Rent", 1, (11500, 12500), ["Monthly room rent"], ["NetBanking"]),
    ("Bills", 3, (240, 2100), [
        "Electricity bill", "Mobile recharge", "Broadband", "Water bill",
        "Streaming subscription",
    ], ["NetBanking", "UPI", "Card"]),
    ("Shopping", 2, (350, 4200), [
        "T-shirt", "Running shoes", "Headphones", "Backpack", "Stationery",
        "Birthday gift",
    ], ["Card", "UPI"]),
    ("Entertainment", 3, (150, 1200), [
        "Movie ticket", "Concert", "Gaming top-up", "Weekend outing",
        "Bowling with friends",
    ], ["UPI", "Card", "Wallet"]),
    ("Health", 1, (200, 2600), [
        "Pharmacy", "Doctor visit", "Gym membership", "Eye checkup",
    ], ["Card", "Cash"]),
    ("Education", 1, (400, 5200), [
        "Textbook", "Online course", "Lab manual", "Workshop fee",
        "Printing project report",
    ], ["Card", "NetBanking"]),
]

BUDGETS = {
    "Food": 6000.0,
    "Groceries": 7000.0,
    "Transport": 2500.0,
    "Rent": 12000.0,
    "Bills": 3500.0,
    "Entertainment": 2000.0,
    "Shopping": 3000.0,
}


def generate(months=6, expense_path=None, budget_path=None, seed=7, today=None):
    """Build the ledger and write both CSV files. Returns the expense list."""
    random.seed(seed)
    today = today or dt.date.today()
    expenses = []
    next_id = 1

    for month_offset in range(months - 1, -1, -1):
        month_start = _shift_month(today.replace(day=1), -month_offset)
        days_in_month = calendar.monthrange(month_start.year, month_start.month)[1]
        last_day = days_in_month if month_offset else today.day

        # Spending drifts a little from month to month, and festival months
        # (October / December here) cost noticeably more.
        drift = random.uniform(0.85, 1.15)
        if month_start.month in (10, 12):
            drift *= 1.25

        for category, frequency, (low, high), notes, methods in PROFILES:
            count = max(1, int(round(frequency * drift * random.uniform(0.75, 1.25))))
            count = max(1, int(count * last_day / days_in_month))

            for _ in range(count):
                day = 1 if category == "Rent" else random.randint(1, last_day)
                if category == "Rent" and month_offset == 0 and today.day < 1:
                    continue
                date = month_start.replace(day=min(day, last_day))

                amount = round(random.uniform(low, high) * drift, 2)
                # Weekends cost more for the fun categories.
                if date.weekday() >= 5 and category in ("Food", "Entertainment"):
                    amount = round(amount * random.uniform(1.1, 1.6), 2)

                expenses.append(
                    models.make_expense(
                        next_id,
                        date.isoformat(),
                        category,
                        amount,
                        random.choice(methods),
                        random.choice(notes),
                    )
                )
                next_id += 1

    expenses.sort(key=lambda item: item["date"])
    for index, expense in enumerate(expenses, start=1):
        expense["id"] = index

    storage.save_expenses(expenses, expense_path, make_backup=False)
    save_budgets(BUDGETS, budget_path)
    return expenses


def _shift_month(date, offset):
    """Move a date by whole months, keeping day 1."""
    month_index = date.month - 1 + offset
    year = date.year + month_index // 12
    month = month_index % 12 + 1
    return dt.date(year, month, 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--months", type=int, default=6, help="how many months (default 6)")
    parser.add_argument("--seed", type=int, default=7, help="random seed (default 7)")
    parser.add_argument("--force", action="store_true", help="replace existing data")
    args = parser.parse_args(argv)

    ui.init()
    config.ensure_dirs()

    if config.EXPENSE_FILE.exists() and not args.force:
        existing, _ = storage.load_expenses()
        if existing:
            ui.warn("%s already holds %d expenses."
                    % (config.EXPENSE_FILE.name, len(existing)))
            answer = input("   Replace them with fresh sample data? (y/n): ").strip().lower()
            if answer not in ("y", "yes"):
                ui.info("Left the existing data alone.")
                return 0

    if args.months < 1 or args.months > 60:
        ui.failure("Choose between 1 and 60 months.")
        return 1

    expenses = generate(months=args.months, seed=args.seed)
    total = sum(expense["amount"] for expense in expenses)
    ui.success("Created %d sample expenses (%s) across %d months."
               % (len(expenses), ui.money(total), args.months))
    ui.hint("Data file: " + str(config.EXPENSE_FILE))
    ui.hint("Budgets:   " + str(config.BUDGET_FILE))
    ui.info("Now run:  python main.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
