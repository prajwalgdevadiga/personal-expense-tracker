# Personal Expense Tracker — Project Report

**Course:** Artificial Intelligence — Major Project
**Deliverable:** A command-line Personal Expense Tracker in Python
**Version:** 1.0.0

---

## 1. Objective

Build a command-line application that lets a person record daily expenses,
organise them by category, understand their spending through reports and
charts, and keep the history in a file between runs — while demonstrating the
core Python concepts: control flow, data types, lists and dictionaries,
functions, file handling, exception handling and visualisation.

---

## 2. What was delivered

| Item | File(s) | Size |
|---|---|---|
| Full application | `expense_tracker/` (10 modules) | 3,643 lines |
| Entry point & CLI | `main.py` | 194 lines |
| Mini project (Phase 1) | `mini_tracker.py` | 213 lines |
| Sample data generator | `sample_data.py` | 168 lines |
| Test suite | `tests/` (5 files) | 993 lines, **141 tests** |
| Documentation | `README.md`, this report | — |
| Generated charts | `charts/*.png` | 7 charts |

**Total: 4,271 lines of application code + 993 lines of tests, 147 functions, 141 passing tests.**

---

## 3. Requirement compliance

Every numbered requirement from the project brief, and where it is implemented.

### 3.1 Basic operations

| Requirement | Implementation | Evidence |
|---|---|---|
| **Add expenses** (amount, category, date) | `app.ExpenseTracker.flow_add()` | Prompts for amount, category, date, payment method and an optional note; each field validated before it is accepted |
| **View expenses** | `app.flow_view()` → `views.expense_table()` | Aligned table of id, date, category, amount, payment and note with a running total |
| **Categorise expenses** | `config.DEFAULT_CATEGORIES` + `validators.parse_category()` | 10 built-in categories; user-defined categories are accepted and remembered; `reports.by_category()` groups them |

### 3.2 Data structures

| Requirement | Implementation |
|---|---|
| Use **lists** and **dictionaries** | The ledger is a `list`; each expense is a `dict` built by `models.make_expense()` |
| Keys like `amount`, `category`, `date` | `models.FIELDNAMES = ["id", "date", "category", "amount", "payment", "note"]` |

```python
{"id": 3, "date": "2026-03-02", "category": "Food",
 "amount": 91.02, "payment": "Cash", "note": "Chai and samosa"}
```

Dictionaries are also used for every aggregation (`{category: total}`,
`{month: total}`, `{weekday: total}`), sets for de-duplication during import,
and tuples for fixed data such as accepted date formats.

### 3.3 File handling

| Requirement | Implementation |
|---|---|
| Save to CSV using the `csv` module | `storage.save_expenses()` — `csv.DictWriter` |
| Load on start-up | `storage.load_expenses()` — `csv.DictReader`, called by `app.load()` |

Beyond the requirement:

- **Atomic writes** — data is written to a temporary file, flushed, `fsync`ed
  and then swapped in with `os.replace()`, so an interrupted save cannot
  corrupt the ledger.
- **Automatic backup** — the previous file is kept as `expenses.csv.bak`.
- **Damage tolerance** — a hand-edited file with broken rows still loads; the
  bad lines are skipped and reported by line number.
- **Import/export** — merge another CSV in, with exact duplicates skipped.

### 3.4 Functions and modularity

147 functions across 10 modules, each module with a single responsibility:

| Module | Responsibility | Lines |
|---|---|---|
| `config.py` | paths, categories, limits, chart palette | 116 |
| `models.py` | the expense dictionary: build, read, describe | 129 |
| `validators.py` | parse and validate every user input | 279 |
| `storage.py` | CSV persistence, backups, import/export | 214 |
| `reports.py` | all calculations (pure functions, no printing) | 315 |
| `budgets.py` | monthly limits and traffic-light status | 133 |
| `charts.py` | matplotlib visualisations | 665 |
| `ui.py` | colours, tables, prompts, retry-until-valid | 333 |
| `views.py` | report text = `reports` + `ui` | 520 |
| `app.py` | menus and the main program loop | 915 |

The function names the brief suggests are all present, as
`add_expense()`, `view_expenses()` (`flow_view`) and `generate_report()`
(`menu_reports` + the `views.*_report` family).

**Why the split matters:** `reports.py` returns numbers and never prints, so
the same functions feed the console reports, the exported text file *and* the
charts, and can be unit tested without any I/O.

### 3.5 Reports and calculations

| Report | Function |
|---|---|
| Total spent | `reports.total_spent()` |
| Total monthly spending | `reports.by_month()` |
| Spending by category | `reports.by_category()`, `reports.category_shares()` |
| Highest expense | `reports.largest_expense()`, `reports.top_expenses()` |
| Averages | `reports.average_expense()`, `reports.median_expense()`, daily average |
| Comparisons | `reports.month_over_month()` — change and % change per month |
| Forecast | `reports.month_forecast()` — projected month-end from the run rate |
| Patterns | `reports.by_weekday()`, `reports.by_payment()`, `reports.busiest_day()` |
| Filtering | `reports.filter_expenses()` — date range, month, category, amount range, keyword |

Arithmetic and logical operators are used throughout: sums and averages,
percentage shares (`amount / total * 100`), month-on-month deltas, run-rate
projection (`spent / days_elapsed * days_in_month`), and comparison chains that
decide budget states.

### 3.6 Data visualisation

Seven matplotlib charts (`charts.py`), all written as PNG files:

| Chart | Function | Type |
|---|---|---|
| Category share | `category_pie()` | labelled donut |
| Category totals | `category_bar()` | ranked horizontal bars |
| Monthly trend | `monthly_trend()` | bars + average reference line |
| Weekday pattern | `weekday_bar()` | bars |
| Cumulative month | `cumulative_month()` | line + area vs budget line |
| Budget vs actual | `budget_vs_actual()` | bullet chart |
| Dashboard | `dashboard()` | 2×2 overview sheet |

Design rules applied: one colour per category across **all** charts, every mark
directly labelled (so colour is never the only carrier of meaning), a
colour-vision-safe eight-hue palette with a neutral "Other" bucket beyond it,
recessive gridlines, and never two y-scales on one plot.

### 3.7 Control flow

| Requirement | Where |
|---|---|
| `if / elif / else` menu navigation | `app.run()` dispatch, every sub-menu |
| `while` loop keeping the program alive | `app.run()`, each sub-menu, and `ui.ask()` (re-asks until valid) |
| `for` loops | iterating expenses in every report, chart and table |

### 3.8 Error and exception handling

Three layers:

1. **Input** — `validators.py` raises `ValidationError`; `ui.ask()` catches it,
   prints the reason and asks again. The program cannot be crashed by typing.
2. **Files** — `storage.py` catches `OSError`, `csv.Error` and
   `UnicodeDecodeError` and raises `StorageError` with a readable message;
   individual bad rows are skipped rather than aborting the load.
3. **Runtime** — `matplotlib` is imported inside `try/except` so the program
   still runs without it; a chart that cannot be drawn is skipped with a
   reason; `KeyboardInterrupt` and `EOFError` exit cleanly instead of dumping a
   traceback.

Examples of handled input:

| Input | Response |
|---|---|
| `abc` as an amount | `'abc' is not a valid number. Example: 249.50` |
| `-50` | `Amount cannot be negative. Enter a positive value.` |
| *(empty)* | `Amount cannot be empty. Example: 249.50` |
| `31-02-2026` | rejected — February has no 31st |
| `2099-01-01` | rejected — future dates are not expenses yet |
| `!!!` as a category | rejected — must start with a letter |
| `2026-13` as a month | rejected — invalid month |
| `1,250.50`, `₹499`, `120+45` | **accepted** — 1250.5, 499.0, 165.0 |

### 3.9 Mini project before the full one

`mini_tracker.py` — one file, standard library only, implementing exactly the
menu given in the brief (Add / View / Generate Report / Save and Exit). It is
the readable starting point; the full application keeps the same ideas and adds
the rest.

---

## 4. Architecture

```
                 ┌───────────────┐
   keyboard ───▶ │    app.py     │  menus, main while loop
                 └───────┬───────┘
                         │
      ┌──────────────────┼──────────────────┐
      ▼                  ▼                  ▼
┌───────────┐     ┌────────────┐     ┌────────────┐
│validators │     │  views.py  │     │ charts.py  │
│  (input)  │     │  (text)    │     │  (PNG)     │
└─────┬─────┘     └──────┬─────┘     └──────┬─────┘
      │                  │                  │
      │            ┌─────▼──────┐    ┌──────▼─────┐
      │            │ reports.py │    │ budgets.py │
      │            │  (maths)   │    │  (limits)  │
      │            └─────┬──────┘    └──────┬─────┘
      │                  │                  │
      └──────────┬───────┴──────────────────┘
                 ▼
          ┌─────────────┐        ┌──────────────┐
          │  models.py  │◀──────▶│  storage.py  │
          │   (dict)    │        │    (CSV)     │
          └─────────────┘        └──────┬───────┘
                                        ▼
                                  data/expenses.csv
```

Dependencies point one way only: `app` knows about everything, `reports` knows
nothing about the screen, and `models` knows nothing about anybody. That is why
the calculations can be tested with no terminal and no files.

---

## 5. Testing

```
python run_tests.py
```

```
141 tests run  |  0 failures  |  0 errors  |  0 skipped
RESULT: PASS
```

| Test file | Tests | Focus |
|---|---|---|
| `test_validators.py` | 46 | every parsing rule, and every rejection |
| `test_reports.py` | 31 | maths checked against a hand-worked 7-expense fixture |
| `test_storage.py` | 19 | round trips, corrupt files, BOM, backups, import |
| `test_budgets.py` | 17 | thresholds at 79.9 / 80 / 100 / 100.1 % |
| `test_app.py` | 28 | end-to-end flows, report text, chart files |

Notable cases:

- **Scripted `input()`** — `test_add_flow_reasks_after_bad_input_instead_of_crashing`
  feeds `abc`, `-20`, `250` and proves the prompt loops and then stores 250.
- **Damaged CSV** — six rows in, four broken (bad date, bad amount, missing
  category, negative amount); exactly two load and four problems are reported.
- **Atomicity** — no `.tmp` files are left behind and the `.bak` file contains
  the previous version.
- **Charts** — every chart function writes a real PNG larger than 5 KB, and
  refuses an empty ledger with a clear error rather than an exception.

---

## 6. Sample output

See `docs/sample_output.txt` for the complete captured run. Summary section:

```
SUMMARY
  Total spent:         ₹211,532.00
  Entries recorded:    212
  Average per entry:   ₹997.79
  Median entry:        ₹356.02
  Period covered:      2026-03-01 to 2026-08-17  (170 days, 127 with spending)
  Average per day:     ₹1,244.31
  Biggest expense:     ₹11,952.94  (Rent, 2026-04-01 - Monthly room rent)
  Top category:        Rent  (₹67,670.89, 32.0% of everything)
  Heaviest single day: 2026-08-01  ₹14,868.22

SPENDING BY CATEGORY
  CATEGORY            TOTAL  SHARE  COUNT     AVERAGE  DISTRIBUTION
  Rent           ₹67,670.89  32.0%      6  ₹11,278.48  ██████████████████████
  Groceries      ₹32,917.47  15.6%     27   ₹1,219.17  ███████████···········
  Shopping       ₹23,777.47  11.2%     10   ₹2,377.75  ████████··············
  Education      ₹20,912.44   9.9%      6   ₹3,485.41  ███████···············
  Food           ₹17,101.10   8.1%     72     ₹237.52  ██████················
```

---

## 7. Python concepts demonstrated

| Concept | Where |
|---|---|
| Variables, numeric & string types | throughout; `round()`, f-string and `%` formatting |
| Lists, dictionaries, sets, tuples | ledger, aggregations, duplicate detection, format tables |
| Conditionals | menu dispatch, budget classification, validation |
| Loops (`while`, `for`) | main loop, prompt retry loop, every aggregation |
| Functions, default & keyword arguments | 147 functions, e.g. `filter_expenses(expenses, month=None, ...)` |
| Higher-order functions | `ui.ask(prompt, parser)` takes a validator as an argument; `sorted(key=...)` |
| Comprehensions & generators | aggregations, `sum(... for ...)` |
| Classes | `ExpenseTracker`, custom exceptions `ValidationError`, `StorageError`, `ChartError` |
| Modules & packages | `expense_tracker/` with `__init__.py` |
| File handling | `csv`, `pathlib`, `tempfile`, atomic `os.replace()` |
| Exception handling | `try/except/else/finally`, custom exceptions, `raise ... from None` |
| Standard library | `csv`, `datetime`, `calendar`, `collections`, `argparse`, `random`, `unittest` |
| Third-party visualisation | `matplotlib` |
| Testing | `unittest`, fixtures, mocking `input()` and `config.CHART_DIR` |

---

## 8. Limitations and possible extensions

- Single user, single currency, one file — no accounts or multi-user support.
- The forecast is a simple run-rate projection; it does not know that rent is
  paid once a month.
- Recurring expenses must be entered each time (an obvious next feature).
- No GUI or web interface — the brief asked for a command-line program.
- Possible extensions: recurring-expense templates, income tracking and net
  savings, per-month budget history, and export to Excel or PDF.

---

## 9. How to run

```bash
pip install matplotlib
python sample_data.py        # optional: six months of realistic data
python main.py               # interactive menu
python main.py --demo        # non-interactive tour of every feature
python run_tests.py          # 141 tests
python mini_tracker.py       # the Phase-1 mini project
```

Tested on Windows 11 with Python 3.14.5 and matplotlib 3.11.1. No other
dependency is required; every feature except the charts runs on the standard
library alone.
