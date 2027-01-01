"""Inventory Management System - menu-driven command line application.

Run with:  python main.py

Data is stored as JSON files in the data/ folder and loaded at startup.
The application keeps running until the user selects Exit (option 10).
Menu code lives in the menus/ package; this file is the entry point.
"""

from menus.app import InventoryApp
from menus.helpers import money, print_error, print_table
from services.data_service import DataError

__all__ = ["InventoryApp", "main", "money", "print_table"]


def main() -> None:
    """Start the application; corrupted data stops with a clear error."""
    try:
        app = InventoryApp()
    except DataError as error:
        print_error(str(error))
        return
    try:
        app.run()
    except (EOFError, KeyboardInterrupt):
        print("\nThank you for using the Inventory Management System. Goodbye!")


if __name__ == "__main__":
    main()
