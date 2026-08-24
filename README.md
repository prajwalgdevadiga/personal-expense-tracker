# Personal Expense Tracker

A command-line expense manager written in pure Python. Record what you spend,
find out where the money actually goes, set monthly budgets, and turn the whole
thing into charts — all from the terminal, with your data kept in a plain CSV
file you can open in Excel any time.

> **AI Major Project** — Python fundamentals: control flow, data types, lists &
> dictionaries, functions, file handling, error handling and visualisation.

---

## Quick start

```bash
cd PersonalExpenseTracker
```

```bash
pip install matplotlib
```

```bash
python sample_data.py
```

```bash
python main.py
```

`sample_data.py` fills the tracker with six months of realistic expenses so the
reports and charts have something to show. Skip it if you would rather start
from an empty ledger — the program creates the CSV file on its own.

Only `matplotlib` is needed, and only for the charts; every other feature runs
on the standard library alone.

---

## What it does

| # | Requirement from the brief | Where it lives | What you get |
|---|---|---|---|
| 1 | Add, view and categorise expenses | `app.flow_add`, `app.flow_view` | Guided prompts, 10 built-in categories, your own categories accepted |
| 2 | Generate reports | `reports.py` + `views.py` | Totals, averages, median, category and monthly breakdowns, top expenses, weekday and payment analysis |
| 3 | Store data in a file | `storage.py` | CSV via the `csv` module, atomic writes, automatic `.bak` backup |
| 4 | Visualise with charts | `charts.py` | 7 matplotlib charts including a full dashboard |
| 5 | Error handling | `validators.py` + `ui.ask` | Every input validated; bad input re-asks instead of crashing |

Beyond the brief, because a tracker you would actually use needs them:

- **Monthly budgets** per category with traffic-light status (`on track` →
  `close to limit` → `OVER BUDGET`)
- **Search & filter** by keyword, category, month and amount range, with the
  results exportable to their own CSV
- **Edit & delete** any entry by id
- **Month-end forecast** from the current run rate
- **Import/export** — merge another CSV in, skipping exact duplicates
- **Report export** to a plain text file for printing or submission

---

## The menus

```
Welcome to Personal Expense Tracker!

MAIN MENU
   1. Add an Expense
   2. View All Expenses
   3. Generate Report
   4. Visualise Expenses (charts)
   5. Search and Filter
   6. Edit or Delete an Expense
   7. Budgets
   8. Import / Export
   9. Save and Exit

 Enter your choice:
```

Options 1–3 are exactly the operations the brief asks for; the rest are the
extras. Typing `cancel` in any prompt backs out; `Ctrl+C` never loses data.

### Input shortcuts worth knowing

| Prompt | You can type | Result |
|---|---|---|
| Amount | `250` · `1,250.50` · `₹499` · `Rs 90` | all accepted |
| Amount | `120+45` | split bill, stored as `165.00` |
| Category | `3` · `food` · `tra` | number, exact name, or unique prefix |
| Category | `Pet Care` | creates a new category |
| Date | *(Enter)* · `yesterday` · `-3` | today, yesterday, three days ago |
| Date | `2026-08-14` · `14-08-2026` · `14 Aug 2026` | many formats understood |
| Month | `2026-08` · `last` · `Aug 2026` | anywhere a month is asked for |

---

## Command line modes

The program is also usable without the menu, which makes it easy to demonstrate
and to screenshot:

```bash
python main.py --demo
```

| Command | What it does |
|---|---|
| `python main.py` | interactive menu (the normal way) |
| `python main.py --demo` | full non-interactive tour: every report, the validation rules, and all charts |
| `python main.py --report` | print the complete report and exit |
| `python main.py --charts` | write every chart into `charts/` and exit |
| `python main.py --add 250 Food --note "Team lunch"` | add one expense straight from the shell |
| `python main.py --file other.csv` | work on a different ledger |
| `python main.py --no-color` | plain output, no ANSI colour |

---

## Charts

`python main.py --charts` writes seven PNG files into `charts/`:

| File | Chart |
|---|---|
| `dashboard.png` | everything on one sheet — category share, monthly trend, biggest expense per category, budget vs actual |
| `category_pie.png` | donut of spending share, every slice labelled |
| `category_bar.png` | ranked bars per category |
| `monthly_trend.png` | month-by-month totals against the average |
| `weekday_bar.png` | which days of the week cost the most |
| `cumulative_2026-08.png` | running total through a month against the budget line |
| `budget_vs_actual.png` | bullet chart: spending drawn inside the budget track |

The charts follow a few deliberate rules: a category keeps the **same colour in
every chart**, every mark is **directly labelled** so colour is never the only
thing carrying meaning, and no chart uses two y-scales. The eight-colour
palette is colour-vision-safe; a ninth category folds into a neutral "Other"
rather than inventing a new hue.

---

## Project structure

```
PersonalExpenseTracker/
├── main.py                  entry point + command line options
├── mini_tracker.py          the "mini project" version (single file, 4-item menu)
├── sample_data.py           realistic sample ledger generator
├── run_tests.py             runs the whole test suite
├── expense_tracker/
│   ├── config.py            paths, categories, limits, chart palette
│   ├── models.py            the expense dictionary and how to build/read one
│   ├── validators.py        turning typed input into clean values (or errors)
│   ├── storage.py           CSV load/save, atomic writes, backups, import/export
│   ├── reports.py           every calculation — totals, trends, filters
│   ├── budgets.py           monthly limits and traffic-light status
│   ├── charts.py            matplotlib visualisations
│   ├── ui.py                colours, tables, prompts, retry-until-valid loop
│   ├── views.py             report text built from reports + ui
│   └── app.py               menus and the main program loop
├── tests/                   141 unit and integration tests
├── data/                    expenses.csv, budgets.csv (created on first run)
├── charts/                  generated PNG charts
├── exports/                 exported reports and filtered CSVs
└── docs/                    project report and sample output
```

Each module has exactly one job, so a change to (say) how a report is worded
never touches the code that reads the file.

---

## How the data is stored

`data/expenses.csv` — written with Python's `csv` module, safe to open in Excel:

```csv
id,date,category,amount,payment,note
1,2026-03-01,Rent,11126.75,NetBanking,Monthly room rent
2,2026-03-01,Entertainment,870.72,Card,Gaming top-up
3,2026-03-02,Food,91.02,Cash,Chai and samosa
```

In memory each row is a **dictionary**, and the ledger is a **list** of them —
exactly the structure the brief asks for:

```python
{"id": 3, "date": "2026-03-02", "category": "Food",
 "amount": 91.02, "payment": "Cash", "note": "Chai and samosa"}
```

Saving is **atomic**: the new file is written alongside the old one and only
swapped in once it is complete, and the previous version is kept as
`expenses.csv.bak`. A power cut mid-save cannot corrupt your data.

`data/budgets.csv` holds the optional monthly limits.

---

## Error handling

Nothing the user types can crash the program. Every value goes through
`validators.py`, which either returns a clean value or raises `ValidationError`
with a message that explains the fix:

| You type | What happens |
|---|---|
| `abc` as an amount | `'abc' is not a valid number. Example: 249.50` |
| `-50` as an amount | `Amount cannot be negative. Enter a positive value.` |
| `31-02-2026` | `'31-02-2026' is not a valid date. Use YYYY-MM-DD...` |
| `2099-01-01` | `2099-01-01 is in the future. Expenses can only be recorded up to today.` |
| `g` where `Groceries` and `Gifts` both exist | `'g' is ambiguous - did you mean Groceries or Gifts?` |
| a menu option that does not exist | the menu is shown again |

The same care applies to files: a missing CSV just means "first run", a
hand-edited file with a broken row loads everything else and reports the lines
it skipped, and a file missing its `amount` column is refused with a clear
message rather than a stack trace.

Run `python main.py --demo` to see all of this demonstrated.

---

## Tests

```bash
python run_tests.py
```

141 tests, standard-library `unittest` only, no plugins to install:

| File | Covers |
|---|---|
| `tests/test_validators.py` | every parsing and validation rule, including the failures |
| `tests/test_reports.py` | all the maths, checked against a hand-worked fixture |
| `tests/test_storage.py` | round trips, damaged files, backups, import/export |
| `tests/test_budgets.py` | budget status, thresholds and the budget file |
| `tests/test_app.py` | end-to-end flows, report text and chart generation |

The interactive flows are tested by scripting `input()`, so the tests prove the
menu really does re-ask after bad input instead of falling over.

---

## The mini project

`mini_tracker.py` is the simplified first stage the brief suggests building
before the full version — one file, no packages, and the exact four-item menu
from the specification:

```bash
python mini_tracker.py
```

```
Welcome to Personal Expense Tracker!

1. Add an Expense
2. View All Expenses
3. Generate Report
4. Save and Exit

Enter your choice:
```

It stores its data separately in `data/mini_expenses.csv`, so the two versions
never interfere with each other.

---

## Build phases

| Phase | Brief | Delivered |
|---|---|---|
| 1 | Menu, add/view expenses | `mini_tracker.py`, then `app.flow_add` / `app.flow_view` |
| 2 | CSV save & load on startup | `storage.py` — plus atomic writes and backups |
| 3 | Reports and calculations | `reports.py` — 20+ functions, all unit tested |
| 4 | Matplotlib charts *(optional)* | `charts.py` — 7 chart types including a dashboard |
