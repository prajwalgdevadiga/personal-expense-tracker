"""Personal Expense Tracker - a command line expense manager in pure Python.

Package layout (each module has one job):

===============  =========================================================
module           responsibility
===============  =========================================================
``config``       constants: paths, categories, colours, limits
``models``       the expense dictionary and how to build/read one
``validators``   turning messy typed input into clean values (or errors)
``storage``      CSV load/save with atomic writes and backups
``reports``      every calculation - totals, averages, trends, filters
``budgets``      optional monthly limits per category
``charts``       matplotlib visualisations
``ui``           colours, tables, prompts, the retry-until-valid loop
``views``        report text built from ``reports`` + ``ui``
``app``          the menus and the main program loop
===============  =========================================================
"""

from .config import APP_NAME, VERSION

__all__ = ["APP_NAME", "VERSION"]
__version__ = VERSION
