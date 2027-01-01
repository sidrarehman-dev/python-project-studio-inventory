"""Shared CLI presentation and input helpers."""
from __future__ import annotations
import math
import os
import sys
from typing import Any, Iterable, Sequence

STORE_NAME = "Smart Retail Store"
USE_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ
_COLORS = {
    "reset": "\033[0m", "bold": "\033[1m", "cyan": "\033[36m",
    "green": "\033[32m", "yellow": "\033[33m", "red": "\033[31m",
}

def paint(text: str, color: str) -> str:
    """Wrap text in an ANSI colour, but only on an interactive terminal."""
    if not USE_COLOR:
        return text
    return f"{_COLORS[color]}{text}{_COLORS['reset']}"

def print_success(message: str) -> None:
    print(paint(f"[OK] {message}", "green"))

def print_error(message: str) -> None:
    print(paint(f"[ERROR] {message}", "red"))

def print_info(message: str) -> None:
    print(paint(f"[INFO] {message}", "cyan"))

def print_warning(message: str) -> None:
    print(paint(f"[ALERT] {message}", "yellow"))

def display_path(path: str) -> str:
    """Show a path relative to the project folder when possible."""
    try:
        return os.path.relpath(path, os.path.dirname(os.path.abspath(__file__)))
    except ValueError:
        return path

def money(amount: float) -> str:
    """Format an amount as Pakistani Rupees, e.g. Rs. 12,500.00."""
    return f"Rs. {amount:,.2f}"

def _is_number_like(cell: str) -> bool:
    cleaned = cell.replace("Rs.", "").replace(",", "").replace("%", "").strip()
    try:
        float(cleaned)
        return True
    except ValueError:
        return False

def print_table(headers: Sequence[str], rows: Iterable[Sequence[Any]],
                title: str | None = None) -> None:
    """Print a boxed, aligned table; numbers and money are right-aligned."""
    text_rows = [[str(cell) for cell in row] for row in rows]
    if title:
        print(paint(title, "bold"))
    if not text_rows:
        print_info("No records found.")
        return
    widths = [
        max(len(headers[i]), *(len(row[i]) for row in text_rows))
        for i in range(len(headers))
    ]
    border = "+" + "+".join("-" * (width + 2) for width in widths) + "+"

    def render(cells: Sequence[str], header: bool = False) -> str:
        parts = []
        for i, cell in enumerate(cells):
            if header:
                padded = cell.center(widths[i])
                padded = paint(padded, "bold")
            elif _is_number_like(cell):
                padded = cell.rjust(widths[i])
            else:
                padded = cell.ljust(widths[i])
                if cell == "Low Stock":
                    padded = paint(padded, "yellow")
                elif cell == "Out of Stock":
                    padded = paint(padded, "red")
                elif cell == "In Stock":
                    padded = paint(padded, "green")
            parts.append(f" {padded} ")
        return "|" + "|".join(parts) + "|"

    print(border)
    print(render(list(headers), header=True))
    print(border)
    for row in text_rows:
        print(render(row))
    print(border)
    print(f"({len(text_rows)} record{'s' if len(text_rows) != 1 else ''})")

def prompt_text(label: str, required: bool = True) -> str:
    while True:
        value = input(label).strip()
        if value or not required:
            return value
        print_warning("This field cannot be empty. Please try again.")

def prompt_int(label: str) -> int:
    while True:
        value = input(label).strip()
        try:
            return int(value)
        except ValueError:
            print_warning("Please enter a whole number.")

def prompt_float(label: str) -> float:
    while True:
        value = input(label).strip()
        try:
            return float(value)
        except ValueError:
            print_warning("Please enter a number, for example 1250 or 1250.50.")

def prompt_optional_int(label: str) -> int | None:
    """Return None when the user presses Enter (keep current value)."""
    while True:
        value = input(label).strip()
        if not value:
            return None
        try:
            return int(value)
        except ValueError:
            print_warning("Please enter a whole number, or press Enter to keep current.")

def prompt_optional_float(label: str) -> float | None:
    while True:
        value = input(label).strip()
        if not value:
            return None
        try:
            return float(value)
        except ValueError:
            print_warning("Please enter a number, or press Enter to keep current.")

def confirm(label: str) -> bool:
    while True:
        answer = input(label + " (y/n): ").strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print_warning("Please enter y or n.")

def heading(title: str) -> None:
    """Print a boxed section heading."""
    line = "=" * max(60, len(title) + 4)
    print()
    print(paint(line, "cyan"))
    print(paint(f"  {title}", "bold"))
    print(paint(line, "cyan"))
