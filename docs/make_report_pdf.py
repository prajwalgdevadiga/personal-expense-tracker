#!/usr/bin/env python3
"""Build the project report PDF (docs/Personal_Expense_Tracker_Report.pdf).

Run from the project folder:  python docs/make_report_pdf.py
Needs reportlab, and borrows the DejaVu fonts that ship with matplotlib so the
rupee sign and the box-drawing characters in the sample output come out right.
"""

import os
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate, PageBreak,
    PageTemplate, Paragraph, Preformatted, Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "Personal_Expense_Tracker_Report.pdf"

STUDENT = "Prajwal G"
EMAIL = "prajwalgdevadiga@gmail.com"
COURSE = "Artificial Intelligence - Major Project"

INK = colors.HexColor("#12181f")
INK2 = colors.HexColor("#3f4a59")
MUTED = colors.HexColor("#6f7a89")
ACCENT = colors.HexColor("#1f5fa8")
RULE = colors.HexColor("#c9d2de")
SHADE = colors.HexColor("#f2f4f7")


# --------------------------------------------------------------------------
# Fonts
# --------------------------------------------------------------------------
def register_fonts():
    """Register DejaVu (shipped with matplotlib) and return the cmap we can use."""
    import matplotlib

    ttf = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    faces = {
        "DejaVu": "DejaVuSans.ttf",
        "DejaVu-Bold": "DejaVuSans-Bold.ttf",
        "DejaVu-Italic": "DejaVuSans-Oblique.ttf",
        "DejaVuMono": "DejaVuSansMono.ttf",
        "DejaVuMono-Bold": "DejaVuSansMono-Bold.ttf",
    }
    for name, filename in faces.items():
        pdfmetrics.registerFont(TTFont(name, str(ttf / filename)))
    pdfmetrics.registerFontFamily(
        "DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu-Italic"
    )

    from fontTools.ttLib import TTFont as FTFont

    mono_chars = set()
    with FTFont(str(ttf / "DejaVuSansMono.ttf")) as font:
        for table in font["cmap"].tables:
            mono_chars.update(table.cmap.keys())
    return mono_chars


MONO_CHARS = register_fonts()

# Anything the mono face cannot draw is swapped for a plain equivalent so the
# PDF never shows an empty box.
FALLBACKS = {
    "✓": "[ok]", "✗": "[x]", "⚠": "!", "→": "->",
    "▲": "^", "▼": "v",
}


def mono_safe(text):
    out = []
    for char in text:
        # Newlines and tabs are layout, not glyphs - they must survive untouched
        # or every code block collapses onto a single line.
        if char in "\n\r\t" or ord(char) in MONO_CHARS:
            out.append(char)
        else:
            out.append(FALLBACKS.get(char, "?"))
    return "".join(out)


# --------------------------------------------------------------------------
# Styles
# --------------------------------------------------------------------------
base = getSampleStyleSheet()

S = {
    "body": ParagraphStyle(
        "body", parent=base["Normal"], fontName="DejaVu", fontSize=10,
        leading=15.5, textColor=INK2, spaceAfter=9, alignment=TA_JUSTIFY,
    ),
    "h1": ParagraphStyle(
        "h1", fontName="DejaVu-Bold", fontSize=16, leading=20, textColor=INK,
        spaceBefore=20, spaceAfter=10,
    ),
    "h2": ParagraphStyle(
        "h2", fontName="DejaVu-Bold", fontSize=11.5, leading=15, textColor=INK,
        spaceBefore=14, spaceAfter=6,
    ),
    "caption": ParagraphStyle(
        "caption", fontName="DejaVu-Italic", fontSize=8.5, leading=12,
        textColor=MUTED, spaceBefore=4, spaceAfter=14, alignment=TA_CENTER,
    ),
    "mono": ParagraphStyle(
        "mono", fontName="DejaVuMono", fontSize=7.4, leading=9.6,
        textColor=INK, backColor=SHADE, borderPadding=8, spaceBefore=4,
        spaceAfter=12,
    ),
    "cell": ParagraphStyle(
        "cell", fontName="DejaVu", fontSize=8.6, leading=12, textColor=INK2,
    ),
    "cellb": ParagraphStyle(
        "cellb", fontName="DejaVu-Bold", fontSize=8.6, leading=12, textColor=INK,
    ),
    "cellmono": ParagraphStyle(
        "cellmono", fontName="DejaVuMono", fontSize=8, leading=12, textColor=ACCENT,
    ),
    "title": ParagraphStyle(
        "title", fontName="DejaVu-Bold", fontSize=27, leading=33, textColor=INK,
        alignment=TA_CENTER,
    ),
    "subtitle": ParagraphStyle(
        "subtitle", fontName="DejaVu", fontSize=12.5, leading=18, textColor=INK2,
        alignment=TA_CENTER,
    ),
    "meta": ParagraphStyle(
        "meta", fontName="DejaVu", fontSize=11, leading=19, textColor=INK,
        alignment=TA_CENTER,
    ),
    "metasmall": ParagraphStyle(
        "metasmall", fontName="DejaVu", fontSize=9.5, leading=15, textColor=MUTED,
        alignment=TA_CENTER,
    ),
}


def para(text, style="body"):
    return Paragraph(text, S[style])


def code_block(text, size=7.4):
    style = ParagraphStyle("m%s" % size, parent=S["mono"], fontSize=size,
                           leading=size * 1.3)
    return Preformatted(mono_safe(text), style)


def table(rows, widths, header=True, mono_col=None):
    """Simple two/three column table with a hairline grid."""
    data = []
    for index, row in enumerate(rows):
        cells = []
        for col, value in enumerate(row):
            if index == 0 and header:
                cells.append(Paragraph(value, S["cellb"]))
            elif col == mono_col:
                cells.append(Paragraph(value, S["cellmono"]))
            else:
                cells.append(Paragraph(value, S["cell"]))
        data.append(cells)

    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        style += [
            ("LINEBELOW", (0, 0), (-1, 0), 0.9, INK),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ]
    result = Table(data, colWidths=widths, hAlign="LEFT")
    result.setStyle(TableStyle(style))
    return result


def figure(path, caption, max_width=15.6 * cm):
    """Scale a chart to fit the text column, keeping its aspect ratio."""
    from PIL import Image as PILImage

    with PILImage.open(path) as opened:
        width, height = opened.size
    scale = max_width / width
    image = Image(str(path), width=width * scale, height=height * scale)
    image.hAlign = "CENTER"
    return KeepTogether([image, para(caption, "caption")])


# --------------------------------------------------------------------------
# Page furniture
# --------------------------------------------------------------------------
def decorate(canvas, doc):
    canvas.saveState()
    canvas.setFont("DejaVu", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(2 * cm, 1.35 * cm, "Personal Expense Tracker")
    canvas.drawRightString(A4[0] - 2 * cm, 1.35 * cm, "Page %d" % canvas.getPageNumber())
    canvas.setStrokeColor(RULE)
    canvas.setLineWidth(0.4)
    canvas.line(2 * cm, 1.75 * cm, A4[0] - 2 * cm, 1.75 * cm)
    canvas.restoreState()


def build():
    doc = BaseDocTemplate(
        str(OUT), pagesize=A4,
        leftMargin=2.4 * cm, rightMargin=2.4 * cm,
        topMargin=2.2 * cm, bottomMargin=2.2 * cm,
        title="Personal Expense Tracker - Project Report",
        author=STUDENT, subject=COURSE,
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[frame]),
        PageTemplate(id="body", frames=[frame], onPage=decorate),
    ])
    doc.build(story())
    return OUT


# --------------------------------------------------------------------------
# The report itself
# --------------------------------------------------------------------------
def story():
    flow = []

    # ---- cover -----------------------------------------------------------
    flow += [
        Spacer(1, 4.4 * cm),
        para("Personal Expense Tracker", "title"),
        Spacer(1, 0.5 * cm),
        para("A command-line expense manager written in Python", "subtitle"),
        Spacer(1, 3.2 * cm),
        para(COURSE, "metasmall"),
        Spacer(1, 1.0 * cm),
        para("<b>%s</b>" % STUDENT, "meta"),
        para(EMAIL, "metasmall"),
        Spacer(1, 3.0 * cm),
        para("August 2026", "metasmall"),
        NextPageTemplate("body"),
        PageBreak(),
    ]

    # ---- 1. introduction -------------------------------------------------
    flow += [
        para("1. Introduction", "h1"),
        para(
            "I keep losing track of small daily spends, which is what made this "
            "project interesting to build rather than just an exercise. The task "
            "was to write a command-line Personal Expense Tracker in Python that "
            "records expenses, saves them to a file, produces reports and draws a "
            "few charts, while using the core parts of the language: lists and "
            "dictionaries, functions, loops, file handling and exception handling."
        ),
        para(
            "The finished program does all of that. You run it from a terminal, it "
            "shows a menu, and everything you enter is kept in a CSV file that "
            "opens fine in Excel. On top of the required features I added monthly "
            "budgets, a search screen, editing and deleting, and a set of tests, "
            "because a tracker that cannot correct a typo is not much use in practice."
        ),
        para("What it can do", "h2"),
        table([
            ["Feature", "Notes"],
            ["Add an expense", "Amount, category, date, payment method and an optional note. "
                               "Every field is checked before it is stored."],
            ["View expenses", "A table of everything recorded, with a running total."],
            ["Reports", "Total spent, spending per category, per month, per weekday, "
                        "biggest expenses, averages and a month-end forecast."],
            ["Charts", "Seven matplotlib charts, saved as PNG files."],
            ["Budgets", "A monthly limit per category, with an on track / close to "
                        "limit / over budget status."],
            ["Search and filter", "By keyword, category, month or amount range, and the "
                                  "results can be exported to their own CSV."],
            ["Edit and delete", "Fix or remove any entry using its id."],
            ["Import and export", "Merge another CSV in; exact duplicates are skipped."],
        ], [4.2 * cm, 11.4 * cm]),
    ]

    # ---- 2. phases -------------------------------------------------------
    flow += [
        para("2. How I built it, phase by phase", "h1"),
        para(
            "The brief suggested starting with a mini version and growing it in four "
            "phases. I followed that order, and the mini version is still in the "
            "folder as <font face='DejaVuMono' size='9'>mini_tracker.py</font> so the "
            "starting point can be seen next to the finished program."
        ),
        table([
            ["Phase", "What was asked", "What I did"],
            ["Phase 1", "Basic menu, add and view expenses",
             "Wrote mini_tracker.py: a single file with the four-item menu from the "
             "brief, expenses held in a list of dictionaries."],
            ["Phase 2", "Save to CSV and load it at startup",
             "Added the csv module for reading and writing. Later moved this into "
             "storage.py and made saving safer (see section 6)."],
            ["Phase 3", "Reports and calculations",
             "Built reports.py with the totals, category and monthly breakdowns, "
             "averages, the highest expense, and filtering."],
            ["Phase 4", "Charts with matplotlib (marked optional)",
             "Built charts.py with seven charts, including a dashboard that puts four "
             "views on one sheet."],
        ], [1.9 * cm, 5.2 * cm, 8.5 * cm]),
        para(
            "After phase 4 I went back over the whole thing, split it into proper "
            "modules, and wrote tests. That rewrite is where most of the quality came "
            "from, because it forced me to separate the calculations from the printing."
        ),
    ]

    # ---- 3. structure ----------------------------------------------------
    flow += [
        para("3. How the code is organised", "h1"),
        para(
            "Everything started in one file, and by the time reports and charts were "
            "in it, finding anything was painful. So I split it into modules that each "
            "do one job. The rule I stuck to is that calculations never print anything "
            "and the screen code never calculates anything."
        ),
        table([
            ["File", "What it does"],
            ["main.py", "Starts the program and handles command line options."],
            ["expense_tracker/config.py", "File paths, category list, limits, chart colours."],
            ["expense_tracker/models.py", "Builds and reads one expense dictionary."],
            ["expense_tracker/validators.py", "Turns whatever was typed into a clean value, or raises an error."],
            ["expense_tracker/storage.py", "Reading and writing the CSV files."],
            ["expense_tracker/reports.py", "All the maths. Returns numbers, prints nothing."],
            ["expense_tracker/budgets.py", "Monthly limits and their status."],
            ["expense_tracker/charts.py", "The matplotlib charts."],
            ["expense_tracker/ui.py", "Tables, colours, and the prompt that keeps asking until the answer is valid."],
            ["expense_tracker/views.py", "Builds the report text from reports.py and ui.py."],
            ["expense_tracker/app.py", "The menus and the main loop."],
        ], [5.6 * cm, 10.0 * cm], mono_col=0),
        para(
            "The payoff is that reports.py can be tested on a list of dictionaries "
            "with no screen and no files involved, and the same functions feed the "
            "console reports, the exported text file and the charts."
        ),
    ]

    # ---- 4. data structures ---------------------------------------------
    flow += [
        para("4. Data structures", "h1"),
        para(
            "Each expense is a dictionary and the whole ledger is a list of them, "
            "which is exactly what the brief asked for. An entry looks like this:"
        ),
        code_block(
            '{"id": 3,\n'
            ' "date": "2026-03-02",\n'
            ' "category": "Food",\n'
            ' "amount": 91.02,\n'
            ' "payment": "Cash",\n'
            ' "note": "Chai and samosa"}',
            size=8.4,
        ),
        para(
            "I added <font face='DejaVuMono' size='9'>id</font>, "
            "<font face='DejaVuMono' size='9'>payment</font> and "
            "<font face='DejaVuMono' size='9'>note</font> to the three fields the brief "
            "listed. The id is what makes editing and deleting a specific row possible, "
            "and the payment method turned out to be one of the more interesting things "
            "to report on."
        ),
        para(
            "Dictionaries are also used for every grouped total "
            "(<font face='DejaVuMono' size='9'>{category: total}</font>, "
            "<font face='DejaVuMono' size='9'>{month: total}</font>), a set is used to "
            "spot duplicates when importing another file, and tuples hold fixed data "
            "such as the list of accepted date formats."
        ),
    ]

    # ---- 5. reports ------------------------------------------------------
    flow += [
        para("5. Reports", "h1"),
        para(
            "The report menu has eight options. Below is the summary and the "
            "category breakdown, taken from an actual run over six months of sample "
            "data (212 entries). The bars are drawn with plain text characters, so "
            "they show up in the terminal without needing matplotlib."
        ),
        code_block(
            "SUMMARY\n"
            "  Total spent:         ₹211,532.00\n"
            "  Entries recorded:    212\n"
            "  Average per entry:   ₹997.79\n"
            "  Median entry:        ₹356.02\n"
            "  Period covered:      2026-03-01 to 2026-08-17  (170 days, 127 with spending)\n"
            "  Average per day:     ₹1,244.31\n"
            "  Biggest expense:     ₹11,952.94  (Rent, 2026-04-01 - Monthly room rent)\n"
            "  Top category:        Rent  (₹67,670.89, 32.0% of everything)\n"
            "  Heaviest single day: 2026-08-01  ₹14,868.22\n"
            "\n"
            "SPENDING BY CATEGORY\n"
            "  CATEGORY            TOTAL  SHARE  COUNT     AVERAGE  DISTRIBUTION\n"
            "  ─────────────  ──────────  ─────  ─────  ──────────  ──────────────────────\n"
            "  Rent           ₹67,670.89  32.0%      6  ₹11,278.48  ██████████████████████\n"
            "  Groceries      ₹32,917.47  15.6%     27   ₹1,219.17  ███████████···········\n"
            "  Shopping       ₹23,777.47  11.2%     10   ₹2,377.75  ████████··············\n"
            "  Education      ₹20,912.44   9.9%      6   ₹3,485.41  ███████················\n"
            "  Food           ₹17,101.10   8.1%     72     ₹237.52  ██████················\n"
            "  Bills          ₹15,884.63   7.5%     15   ₹1,058.98  █████·················\n"
            "  Transport      ₹12,791.64   6.0%     56     ₹228.42  ████··················\n",
        ),
        para(
            "One number I am pleased with is the forecast. Part way through a month "
            "the program works out the daily run rate and projects where the month "
            "will end up, which is more useful than being told afterwards that you "
            "overspent."
        ),
        code_block(
            "  This month so far:   ₹26,523.92 over 17 of 31 days\n"
            "  Daily run rate:      ₹1,560.23\n"
            "  Projected month end: ₹48,367.15",
            size=8.4,
        ),
    ]

    # ---- 6. file handling ------------------------------------------------
    flow += [
        para("6. Saving and loading", "h1"),
        para(
            "Expenses are stored in <font face='DejaVuMono' size='9'>data/expenses.csv</font> "
            "using the csv module, and the file is read back when the program starts. "
            "The header row and a couple of entries look like this:"
        ),
        code_block(
            "id,date,category,amount,payment,note\n"
            "1,2026-03-01,Rent,11126.75,NetBanking,Monthly room rent\n"
            "2,2026-03-01,Entertainment,870.72,Card,Gaming top-up\n"
            "3,2026-03-02,Food,91.02,Cash,Chai and samosa",
            size=8.4,
        ),
        para(
            "Writing straight over the file made me nervous, because if the program "
            "stopped halfway through a save the ledger would be half written and the "
            "old copy already gone. So saving writes to a temporary file first and only "
            "swaps it in with <font face='DejaVuMono' size='9'>os.replace()</font> once "
            "the new file is complete, and the previous version is kept as "
            "<font face='DejaVuMono' size='9'>expenses.csv.bak</font>."
        ),
        para(
            "Loading is deliberately forgiving. If the file does not exist yet, that "
            "just means it is the first run. If someone has edited the file by hand and "
            "broken a row, the good rows still load and the bad ones are reported by "
            "line number instead of the program crashing:"
        ),
        code_block(
            "! 2 row(s) in the CSV could not be read and were skipped:\n"
            "   line 3: bad date 'BROKEN' (expected YYYY-MM-DD)\n"
            "   line 4: bad amount 'NOTANUMBER'",
            size=8.4,
        ),
    ]

    # ---- 7. charts -------------------------------------------------------
    flow += [
        PageBreak(),
        para("7. Charts", "h1"),
        para(
            "Charts are drawn with matplotlib and saved as PNG files in the "
            "<font face='DejaVuMono' size='9'>charts</font> folder. There are seven "
            "altogether; four of them are shown here. Two rules I set myself were that "
            "a category keeps the same colour in every chart, and that every bar or "
            "slice carries its own label, so the chart still makes sense in black and "
            "white or to someone who is colour blind."
        ),
        figure(ROOT / "charts" / "dashboard.png",
               "Figure 1: the dashboard, which puts four views on one sheet."),
        figure(ROOT / "charts" / "category_pie.png",
               "Figure 2: share of spending per category.", 10.8 * cm),
        figure(ROOT / "charts" / "monthly_trend.png",
               "Figure 3: monthly totals against the six-month average. The current "
               "month is marked as still in progress so the last bar is not read as a "
               "real drop.", 13.4 * cm),
        figure(ROOT / "charts" / "budget_vs_actual.png",
               "Figure 4: budgets for August. The grey track is the limit and the "
               "coloured bar is what has been spent.", 13.4 * cm),
    ]

    # ---- 8. error handling ----------------------------------------------
    flow += [
        para("8. Handling mistakes", "h1"),
        para(
            "This is the part I spent the most time on. Every value that is typed goes "
            "through <font face='DejaVuMono' size='9'>validators.py</font>, which either "
            "returns a clean value or raises an error carrying a message worth reading. "
            "The prompt catches that error, prints it and asks again, so a typo costs "
            "one line rather than the whole session."
        ),
        code_block(
            "  FIELD     TYPED         WHAT THE PROGRAM DOES\n"
            "  ────────  ────────────  ────────────────────────────────────────────\n"
            "  amount    'abc'         ✗ 'abc' is not a valid number. Example: 249.50\n"
            "  amount    '-50'         ✗ Amount cannot be negative.\n"
            "  amount    ''            ✗ Amount cannot be empty. Example: 249.50\n"
            "  amount    '1,250.50'    ✓ accepted as 1250.5\n"
            "  amount    '120+45'      ✓ accepted as 165.0\n"
            "  date      '31-02-2026'  ✗ not a valid date. Use YYYY-MM-DD.\n"
            "  date      '2099-01-01'  ✗ that date is in the future.\n"
            "  date      'yesterday'   ✓ accepted as 2026-08-16\n"
            "  category  'Fo'          ✓ accepted as Food\n"
            "  category  '!!!'         ✗ must start with a letter.\n"
            "  month     '2026-13'     ✗ not a valid month. Use YYYY-MM.",
        ),
        para(
            "Two of those rows are things I added because they annoyed me while "
            "testing. <font face='DejaVuMono' size='9'>1,250.50</font> with a comma in "
            "it used to be rejected, which felt silly, and "
            "<font face='DejaVuMono' size='9'>120+45</font> lets me split a shared bill "
            "without doing the arithmetic myself. Dates accept "
            "<font face='DejaVuMono' size='9'>yesterday</font> or "
            "<font face='DejaVuMono' size='9'>-3</font> for three days ago, because that "
            "is usually when I remember to record something."
        ),
        para("Beyond typing mistakes", "h2"),
        table([
            ["Situation", "What happens"],
            ["The CSV file is missing", "Treated as a first run, not an error."],
            ["A row in the CSV is damaged", "That row is skipped and reported; the rest still loads."],
            ["A required column is missing", "Refused with a clear message and the file is left untouched."],
            ["matplotlib is not installed", "Everything except the charts keeps working."],
            ["Ctrl+C is pressed", "Exits with a short message instead of a stack trace."],
        ], [5.4 * cm, 10.2 * cm]),
    ]

    # ---- 9. sample run ---------------------------------------------------
    flow += [
        para("9. A sample session", "h1"),
        para("This is what the program looks like when it starts:"),
        code_block(
            "╭────────────────────────────────────────────────────────╮\n"
            "│ Welcome to Personal Expense Tracker!                       │\n"
            "╰────────────────────────────────────────────────────────╯\n"
            " -> 212 expenses loaded - ₹211,532.00 spent between 2026-03-01\n"
            "    and 2026-08-17.\n"
            "    This month so far: ₹26,523.92 (on track for about ₹48,367.15).\n"
            " !  Shopping is over budget for 2026-08 (₹3,607.63 of ₹3,000.00).\n"
            "\n"
            "MAIN MENU\n"
            "   1. Add an Expense\n"
            "   2. View All Expenses\n"
            "   3. Generate Report\n"
            "   4. Visualise Expenses (charts)\n"
            "   5. Search and Filter\n"
            "   6. Edit or Delete an Expense\n"
            "   7. Budgets\n"
            "   8. Import / Export\n"
            "   9. Save and Exit\n"
            "\n"
            " Enter your choice: 1\n"
            "\n"
            "ADD AN EXPENSE\n"
            " Amount: 250\n"
            " Category: food\n"
            " Date [today]:\n"
            " Paid by [Cash]: upi\n"
            " Note (optional): Canteen lunch\n"
            "\n"
            " ✓ Recorded: 2026-08-17  Food  ₹250.00  Canteen lunch\n"
            "   Food in 2026-08 is now ₹1,779.16 across 8 entries.\n"
            "   Budget: 29.7% of ₹6,000.00 used (₹4,220.84 left).",
            size=7.8,
        ),
        para(
            "The first three menu options are the ones the brief asked for. The rest "
            "grew out of using the program: once there were a few hundred rows in the "
            "file, searching and editing stopped being optional."
        ),
    ]

    # ---- 10. testing -----------------------------------------------------
    flow += [
        para("10. Testing", "h1"),
        para(
            "Checking the reports by hand every time I changed something got old "
            "quickly, so I wrote tests with the standard library "
            "<font face='DejaVuMono' size='9'>unittest</font> module. There are 141 of "
            "them and they run in about two seconds with "
            "<font face='DejaVuMono' size='9'>python run_tests.py</font>."
        ),
        code_block(
            "  141 tests run  |  0 failures  |  0 errors  |  0 skipped\n"
            "  RESULT: PASS",
            size=8.4,
        ),
        table([
            ["Test file", "Tests", "What it checks"],
            ["test_validators.py", "46", "Every parsing rule, and every input that should be rejected."],
            ["test_reports.py", "31", "The maths, against a seven-expense fixture I worked out by hand."],
            ["test_app.py", "28", "Whole flows, the report text, and that the chart files appear."],
            ["test_storage.py", "19", "Saving and loading, damaged files, backups, importing."],
            ["test_budgets.py", "17", "The 80% and 100% thresholds, checked from both sides."],
        ], [4.3 * cm, 1.7 * cm, 9.6 * cm], mono_col=0),
        para(
            "The test I am happiest with replaces Python's "
            "<font face='DejaVuMono' size='9'>input()</font> with a list of scripted "
            "answers. It types <font face='DejaVuMono' size='9'>abc</font>, then "
            "<font face='DejaVuMono' size='9'>-20</font>, then "
            "<font face='DejaVuMono' size='9'>250</font>, and checks that the program "
            "asked again both times and finally stored 250. That way the error handling "
            "is actually proven rather than just described."
        ),
        para(
            "Writing the tests also found a real bug: one of them was generating charts "
            "without giving a path, so it overwrote the project's own charts folder with "
            "test data. Charts in tests now go to a temporary directory."
        ),
    ]

    # ---- 11. running -----------------------------------------------------
    flow += [
        para("11. Running the program", "h1"),
        code_block(
            "pip install matplotlib      # the only dependency, and only for charts\n"
            "python sample_data.py       # optional: six months of sample data\n"
            "python main.py              # the interactive menu\n"
            "\n"
            "python main.py --report     # print the full report and exit\n"
            "python main.py --charts     # write all seven charts and exit\n"
            "python main.py --demo       # a non-interactive tour of everything\n"
            "python run_tests.py         # run the 141 tests\n"
            "python mini_tracker.py      # the Phase 1 mini version",
            size=8.4,
        ),
        para(
            "Everything apart from the charts runs on the standard library alone "
            "(csv, datetime, calendar, collections, argparse, pathlib and unittest). "
            "It was written and tested on Windows 11 with Python 3.14."
        ),
    ]

    # ---- 12. conclusion --------------------------------------------------
    flow += [
        para("12. What I would do next", "h1"),
        para(
            "The program does everything the brief asked for and I use it, but there "
            "are obvious gaps. Rent has to be entered every month even though it is the "
            "same amount on the same date, so recurring expenses are the first thing I "
            "would add. The forecast is a plain run rate and does not know that a large "
            "fixed bill has already been paid this month, which makes it pessimistic "
            "early in the month. There is also no income side, so it tracks spending "
            "rather than savings."
        ),
        para(
            "Beyond that, a per-month budget history rather than one fixed limit, and "
            "an export to Excel, would both be useful. None of these need a new design, "
            "which I take as a sign that splitting the code into modules was worth the "
            "effort."
        ),
        para(
            "The most useful thing I learned was to keep the calculations away from the "
            "printing. Once <font face='DejaVuMono' size='9'>reports.py</font> only "
            "returned numbers, the same functions could feed the terminal, the exported "
            "text file and the charts, and I could test them without typing anything."
        ),
    ]

    return flow


if __name__ == "__main__":
    path = build()
    print("wrote %s (%.1f KB)" % (path, path.stat().st_size / 1024))
