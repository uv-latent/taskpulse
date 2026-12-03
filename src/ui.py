"""Small terminal presentation helpers (tables, rules, optional colour).

Kept separate from the CLI so the report generator and the tests can reuse the
same formatting without importing interactive code.
"""

from __future__ import annotations

import os
import sys

_ANSI_ENABLED = False

RESET = "\033[0m"
STYLES = {
    "bold": "\033[1m",
    "dim": "\033[2m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
    "grey": "\033[90m",
}


def enable_ansi(enable: bool = True) -> bool:
    """Turn ANSI colours on when the host terminal supports them."""
    global _ANSI_ENABLED
    if not enable or os.environ.get("NO_COLOR"):
        _ANSI_ENABLED = False
        return False
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)) == 0:
                _ANSI_ENABLED = False
                return False
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
        except Exception:  # pragma: no cover - non-console hosts
            _ANSI_ENABLED = False
            return False
    _ANSI_ENABLED = True
    return True


def configure_stdout() -> None:
    """Use UTF-8 output so accented titles and symbols never crash on Windows."""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):  # pragma: no cover
        pass


def paint(text: str, style: str) -> str:
    if not _ANSI_ENABLED or style not in STYLES:
        return text
    return f"{STYLES[style]}{text}{RESET}"


def truncate(text: object, width: int) -> str:
    value = str(text)
    if width <= 0:
        return ""
    if len(value) <= width:
        return value
    if width <= 3:
        return value[:width]
    return value[: width - 3].rstrip() + "..."


def _pad(text: str, width: int, align: str) -> str:
    if align == "r":
        return text.rjust(width)
    if align == "c":
        return text.center(width)
    return text.ljust(width)


def render_table(
    headers: list[str],
    rows: list[list[str]],
    *,
    aligns: list[str] | None = None,
    widths: list[int] | None = None,
    gap: str = "  ",
) -> str:
    """Render a compact fixed-width table.

    ``widths`` (optional) hard-caps column widths and triggers truncation; the
    default sizes columns to their natural width.
    """
    columns = len(headers)
    aligns = aligns or ["l"] * columns
    rows = [list(map(str, row)) for row in rows] or [["-"] * columns]

    natural = []
    for index in range(columns):
        longest = max(
            [len(headers[index])] + [len(row[index]) for row in rows if index < len(row)]
        )
        natural.append(longest)
    if widths:
        natural = [
            min(natural[i], widths[i]) if i < len(widths) else natural[i]
            for i in range(columns)
        ]

    def format_row(cells: list[str]) -> str:
        return gap.join(
            _pad(truncate(cells[i], natural[i]), natural[i], aligns[i])
            for i in range(columns)
        ).rstrip()

    lines = [format_row(headers), "-" * len(format_row(headers))]
    lines.extend(format_row(row) for row in rows)
    return "\n".join(lines)


def rule(width: int = 68, char: str = "-") -> str:
    return char * width


def wrap(text: str, width: int = 88) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) > width and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or [""]
