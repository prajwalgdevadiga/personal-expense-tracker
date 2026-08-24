"""Console presentation toolkit: colours, boxes, tables and safe prompts.

Only the standard library is used.  ANSI colour is enabled on Windows through
a small ctypes call, and every glyph has an ASCII fallback so the program still
looks right in a plain ``cmd.exe`` window that cannot print box characters.
"""

from __future__ import annotations

import os
import re
import sys

from . import config
from .validators import ValidationError

WIDTH = 78

#: Sentinel returned by ask() when the user backs out of a prompt.
CANCEL = object()

_ANSI = re.compile(r"\x1b\[[0-9;]*m")

_STATE = {"color": False, "unicode": False}


# --------------------------------------------------------------------------
# Terminal capability detection
# --------------------------------------------------------------------------
def init(force_color=None):
    """Prepare the terminal: UTF-8 output where possible, ANSI colour on Windows."""
    try:                       # make sure the rupee sign and box glyphs survive
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError, ValueError):
        pass

    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            # 0x0004 = ENABLE_VIRTUAL_TERMINAL_PROCESSING on the output handle.
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
        except Exception:      # pragma: no cover - depends on the host console
            pass

    if force_color is None:
        _STATE["color"] = config.USE_COLOR
    else:
        _STATE["color"] = bool(force_color)
    _STATE["unicode"] = _probe_unicode()
    return _STATE


def _probe_unicode():
    """True when the terminal can print the fancy glyphs we would like to use."""
    encoding = getattr(sys.stdout, "encoding", None) or "ascii"
    try:
        "─│█₹".encode(encoding)
        return True
    except (LookupError, UnicodeEncodeError):
        return False


def glyphs():
    """The active glyph set (unicode when supported, ASCII otherwise)."""
    if _STATE["unicode"]:
        return {
            "h": "─", "v": "│", "tl": "╭", "tr": "╮",
            "bl": "╰", "br": "╯", "bar": "█", "half": "▌",
            "dot": "·", "up": "▲", "down": "▼", "flat": "─",
            "tick": "✓", "cross": "✗", "warn": "⚠", "arrow": "→",
        }
    return {
        "h": "-", "v": "|", "tl": "+", "tr": "+", "bl": "+", "br": "+",
        "bar": "#", "half": "=", "dot": ".", "up": "^", "down": "v",
        "flat": "-", "tick": "OK", "cross": "X", "warn": "!", "arrow": "->",
    }


# --------------------------------------------------------------------------
# Colour
# --------------------------------------------------------------------------
RESET = "\x1b[0m"
BOLD = "\x1b[1m"
DIM = "\x1b[2m"
RED = "\x1b[31m"
GREEN = "\x1b[32m"
YELLOW = "\x1b[33m"
BLUE = "\x1b[34m"
MAGENTA = "\x1b[35m"
CYAN = "\x1b[36m"
GREY = "\x1b[90m"


def paint(text, *styles):
    """Wrap *text* in ANSI styles, or return it untouched when colour is off."""
    if not _STATE["color"] or not styles:
        return str(text)
    return "".join(styles) + str(text) + RESET


def visible_len(text):
    """Length of *text* ignoring ANSI escape sequences."""
    return len(_ANSI.sub("", str(text)))


def pad(text, width, align="l"):
    """Pad *text* to *width*, counting only visible characters."""
    filler = " " * max(0, width - visible_len(text))
    if align == "r":
        return filler + str(text)
    if align == "c":
        left = len(filler) // 2
        return " " * left + str(text) + " " * (len(filler) - left)
    return str(text) + filler


# --------------------------------------------------------------------------
# Money and numbers
# --------------------------------------------------------------------------
def symbol():
    """The currency symbol the terminal can actually display."""
    if _STATE["unicode"]:
        return config.CURRENCY_SYMBOL
    return config.CURRENCY_FALLBACK


def money(amount, signed=False):
    """Format an amount with the currency symbol and thousands separators."""
    value = float(amount)
    sign = "+" if (signed and value > 0) else ("-" if value < 0 else "")
    return "%s%s%s" % (sign, symbol(), format(abs(value), ",.2f"))


def plural(count, singular, many=None):
    """'1 entry' / '2 entries' - small touch, but it reads much better."""
    word = singular if count == 1 else (many or singular + "s")
    return "%d %s" % (count, word)


def percent(value, digits=1):
    """Format a percentage for display."""
    return format(float(value), "." + str(digits) + "f") + "%"


def bar(value, maximum, width=24, style=None):
    """A horizontal text bar - the console's own little chart."""
    marks = glyphs()
    if maximum <= 0:
        return " " * width
    filled = int(round(width * min(float(value) / float(maximum), 1.0)))
    drawn = marks["bar"] * filled + marks["dot"] * (width - filled)
    return paint(drawn, style) if style else drawn


def trend_marker(change):
    """An up/down/flat marker with a colour that matches the direction."""
    marks = glyphs()
    if change is None:
        return paint(marks["flat"] + " first", GREY)
    if change > 0:
        return paint(marks["up"] + " " + money(change), RED)
    if change < 0:
        return paint(marks["down"] + " " + money(abs(change)), GREEN)
    return paint(marks["flat"] + " no change", GREY)


# --------------------------------------------------------------------------
# Blocks of output
# --------------------------------------------------------------------------
def rule(width=WIDTH, style=GREY):
    """A horizontal rule."""
    return paint(glyphs()["h"] * width, style)


def banner(title, subtitle=None, width=WIDTH):
    """A boxed title used for the welcome screen and section headers."""
    marks = glyphs()
    inner = width - 2
    lines = [marks["tl"] + marks["h"] * inner + marks["tr"]]
    lines.append(marks["v"] + pad(" " + title, inner) + marks["v"])
    if subtitle:
        lines.append(marks["v"] + pad(" " + subtitle, inner) + marks["v"])
    lines.append(marks["bl"] + marks["h"] * inner + marks["br"])
    body = "\n".join(lines)
    return paint(body, BOLD, CYAN)


def heading(text, width=WIDTH):
    """A section heading with an underline."""
    marks = glyphs()
    return "\n" + paint(text.upper(), BOLD, CYAN) + "\n" + paint(
        marks["h"] * min(width, max(len(text), 12)), GREY
    )


def table(headers, rows, aligns=None, indent=2):
    """Render an aligned text table and return it as a single string."""
    if not rows:
        return paint(" " * indent + "(nothing to show)", GREY)

    columns = len(headers)
    aligns = aligns or ["l"] * columns
    widths = [visible_len(header) for header in headers]
    for row in rows:
        for index, cell in enumerate(row[:columns]):
            widths[index] = max(widths[index], visible_len(cell))

    marks = glyphs()
    prefix = " " * indent
    header_line = prefix + "  ".join(
        paint(pad(headers[index], widths[index], aligns[index]), BOLD)
        for index in range(columns)
    )
    separator = prefix + paint(
        "  ".join(marks["h"] * widths[index] for index in range(columns)), GREY
    )

    body = []
    for row in rows:
        cells = []
        for index in range(columns):
            cell = row[index] if index < len(row) else ""
            cells.append(pad(cell, widths[index], aligns[index]))
        body.append(prefix + "  ".join(cells).rstrip())

    return "\n".join([header_line, separator] + body)


def key_values(pairs, indent=2, key_width=None):
    """Render aligned ``label: value`` lines."""
    key_width = key_width or max(len(str(key)) for key, _ in pairs)
    lines = []
    for key, value in pairs:
        lines.append(
            " " * indent + paint(pad(str(key) + ":", key_width + 1), GREY) + " " + str(value)
        )
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Messages
# --------------------------------------------------------------------------
def success(message):
    print(paint(" " + glyphs()["tick"] + " " + str(message), GREEN))


def failure(message):
    print(paint(" " + glyphs()["cross"] + " " + str(message), RED))


def warn(message):
    print(paint(" " + glyphs()["warn"] + " " + str(message), YELLOW))


def info(message):
    print(paint(" " + glyphs()["arrow"] + " " + str(message), BLUE))


def hint(message):
    print(paint("   " + str(message), GREY))


def blank():
    print()


# --------------------------------------------------------------------------
# Input
# --------------------------------------------------------------------------
def ask(prompt, parser=None, default=None, allow_cancel=True, hint_text=None):
    """Prompt until the answer is valid - the heart of the error handling.

    *parser* is any callable that returns a clean value or raises
    ValidationError.  Invalid input prints the reason and asks again rather
    than crashing, and typing ``cancel`` (or Ctrl+C) backs out and returns the
    CANCEL sentinel.
    """
    if hint_text:
        hint(hint_text)

    suffix = ""
    if default is not None:
        suffix = paint(" [" + str(default) + "]", GREY)

    while True:
        try:
            raw = input(paint(" " + prompt, BOLD) + suffix + ": ")
        except (EOFError, KeyboardInterrupt):
            print()
            return CANCEL

        if allow_cancel and raw.strip().lower() in ("cancel", "back", "!q"):
            info("Cancelled.")
            return CANCEL

        if parser is None:
            return raw.strip()

        try:
            return parser(raw)
        except ValidationError as error:
            failure(str(error))
            if allow_cancel:
                hint("(type 'cancel' to go back)")


def pause():
    """Wait for the user before redrawing the menu."""
    try:
        input(paint("\n   Press Enter to continue...", GREY))
    except (EOFError, KeyboardInterrupt):
        print()


def clear():
    """Clear the screen, ignoring terminals that do not support it."""
    try:
        os.system("cls" if os.name == "nt" else "clear")
    except Exception:          # pragma: no cover - purely cosmetic
        pass


def menu(title, options, footer=None):
    """Render a numbered menu block."""
    lines = [heading(title)]
    for key, label in options:
        lines.append("   " + paint(str(key) + ".", BOLD, YELLOW) + " " + label)
    if footer:
        lines.append("")
        lines.append(paint("   " + footer, GREY))
    return "\n".join(lines)
