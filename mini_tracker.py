#!/usr/bin/env python3
"""Mini Personal Expense Tracker - the "mini project before the full one".

The brief suggests starting small: add expenses, view them, and grow from
there.  This single file is that starting point and it is deliberately kept
simple - one file, no packages, only the standard library - so the core ideas
are easy to read:

    * a LIST of DICTIONARIES holds the expenses
    * the csv module saves and loads them
    * a while loop plus if/elif drives the menu
    * try/except keeps bad input from crashing the program

Run it with:  python mini_tracker.py

The full version (main.py) keeps the same ideas and adds reports, charts,
budgets, search and editing.
"""

import csv
import datetime
import os

DATA_FILE = os.path.join("data", "mini_expenses.csv")
CATEGORIES = ["Food", "Transport", "Entertainment", "Shopping", "Bills", "Other"]

# The whole ledger: a list of dictionaries.
expenses = []


def load_expenses():
    """Read saved expenses from the CSV file when the program starts."""
    if not os.path.exists(DATA_FILE):
        return []

    loaded = []
    try:
        with open(DATA_FILE, "r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            for row in reader:
                try:
                    loaded.append(
                        {
                            "date": row["date"],
                            "category": row["category"],
                            "amount": float(row["amount"]),
                        }
                    )
                except (KeyError, ValueError, TypeError):
                    print("  Skipping a damaged row in the file:", row)
    except OSError as error:
        print("  Could not read the file:", error)
    return loaded


def save_expenses():
    """Write every expense back to the CSV file."""
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    try:
        with open(DATA_FILE, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=["date", "category", "amount"])
            writer.writeheader()
            for expense in expenses:
                writer.writerow(expense)
        print("  Saved", len(expenses), "expense(s) to", DATA_FILE)
    except OSError as error:
        print("  Could not save the file:", error)


def ask_amount():
    """Keep asking until the user types a valid positive number."""
    while True:
        text = input("  Enter the amount: ").strip()
        try:
            amount = float(text)
        except ValueError:
            print("  '" + text + "' is not a number. Try something like 250.50")
            continue
        if amount <= 0:
            print("  The amount has to be greater than zero.")
            continue
        return round(amount, 2)


def ask_category():
    """Let the user pick a category by number or by name."""
    print("  Categories:", ", ".join(
        str(number) + ") " + name for number, name in enumerate(CATEGORIES, start=1)
    ))
    while True:
        text = input("  Enter the category: ").strip()
        if text.isdigit():
            index = int(text)
            if 1 <= index <= len(CATEGORIES):
                return CATEGORIES[index - 1]
            print("  Please choose a number between 1 and", len(CATEGORIES))
            continue
        if text:
            return text.title()
        print("  The category cannot be empty.")


def ask_date():
    """Read a date, defaulting to today when the user just presses Enter."""
    while True:
        text = input("  Enter the date (YYYY-MM-DD, Enter for today): ").strip()
        if not text:
            return datetime.date.today().isoformat()
        try:
            return datetime.datetime.strptime(text, "%Y-%m-%d").date().isoformat()
        except ValueError:
            print("  That is not a valid date. Example: 2026-08-14")


def add_expense():
    """Ask for one expense and store it as a dictionary."""
    print("\n-- Add an expense --")
    amount = ask_amount()
    category = ask_category()
    date = ask_date()

    expenses.append({"date": date, "category": category, "amount": amount})
    print("  Added:", date, category, amount)


def view_expenses():
    """Print every expense in a simple table."""
    print("\n-- All expenses --")
    if not expenses:
        print("  Nothing recorded yet.")
        return

    print("  {:<12} {:<16} {:>10}".format("Date", "Category", "Amount"))
    print("  " + "-" * 40)
    for expense in sorted(expenses, key=lambda item: item["date"]):
        print("  {:<12} {:<16} {:>10.2f}".format(
            expense["date"], expense["category"], expense["amount"]
        ))
    print("  " + "-" * 40)
    print("  {:<12} {:<16} {:>10.2f}".format(
        "", "TOTAL", sum(item["amount"] for item in expenses)
    ))


def generate_report():
    """Total spending, spending per category and the biggest expense."""
    print("\n-- Report --")
    if not expenses:
        print("  Nothing to report yet.")
        return

    total = sum(expense["amount"] for expense in expenses)
    print("  Total spent      :", round(total, 2))
    print("  Number of entries:", len(expenses))
    print("  Average expense  :", round(total / len(expenses), 2))

    # Spending by category, built with a dictionary.
    totals = {}
    for expense in expenses:
        category = expense["category"]
        totals[category] = totals.get(category, 0) + expense["amount"]

    print("\n  Spending by category:")
    for category, amount in sorted(totals.items(), key=lambda pair: -pair[1]):
        share = amount / total * 100
        bar = "#" * int(share / 4)
        print("    {:<16} {:>10.2f}  {:>5.1f}%  {}".format(
            category, amount, share, bar
        ))

    biggest = max(expenses, key=lambda item: item["amount"])
    print("\n  Biggest expense  :", biggest["amount"],
          "(" + biggest["category"] + " on " + biggest["date"] + ")")


def main():
    """Show the menu until the user chooses to save and exit."""
    global expenses
    expenses = load_expenses()

    print("=" * 46)
    print("Welcome to Personal Expense Tracker!")
    print("=" * 46)
    if expenses:
        print(len(expenses), "expense(s) loaded from", DATA_FILE)

    while True:
        print("\n1. Add an Expense")
        print("2. View All Expenses")
        print("3. Generate Report")
        print("4. Save and Exit")

        choice = input("\nEnter your choice: ").strip()

        if choice == "1":
            add_expense()
        elif choice == "2":
            view_expenses()
        elif choice == "3":
            generate_report()
        elif choice == "4":
            save_expenses()
            print("Goodbye!")
            break
        else:
            print("  '" + choice + "' is not on the menu. Please enter 1, 2, 3 or 4.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted - exiting without saving.")
