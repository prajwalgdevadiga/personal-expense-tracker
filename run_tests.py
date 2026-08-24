#!/usr/bin/env python3
"""Run the whole test suite.

    python run_tests.py           normal run
    python run_tests.py -q        one line per test file
    python run_tests.py tests.test_reports    a single module

Only the standard library is used, so there is nothing to install.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def main(argv=None):
    argv = list(argv if argv is not None else sys.argv[1:])
    verbosity = 2
    if "-q" in argv:
        verbosity = 1
        argv.remove("-q")

    loader = unittest.TestLoader()
    if argv:
        suite = loader.loadTestsFromNames(argv)
    else:
        suite = loader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))

    result = unittest.TextTestRunner(verbosity=verbosity).run(suite)

    print()
    print("=" * 68)
    print(
        "  %d tests run  |  %d failures  |  %d errors  |  %d skipped"
        % (
            result.testsRun,
            len(result.failures),
            len(result.errors),
            len(result.skipped),
        )
    )
    print("  RESULT: " + ("PASS" if result.wasSuccessful() else "FAIL"))
    print("=" * 68)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
