"""Inventory Management System - menu-driven command line application.

Run with:  python main.py

Data is stored as JSON files in the data/ folder and loaded at startup.
The application keeps running until the user selects Exit (option 10).
"""

import os
import sys
from datetime import date
from typing import Any, Iterable, Sequence

from services.category_service import CategoryService
from services.export_service import ExportService
from services.data_service import DataService
from services.product_service import ProductService
from services.purchase_service import PurchaseService
from services.report_service import ReportService
from services.sales_service import SalesService
from services.stock_service import StockService
from services.supplier_service import SupplierService


# ----------------------------------------------------------------------
# Presentation helpers (colour only on a real terminal, never when piped)
# ----------------------------------------------------------------------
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


class InventoryApp:
    """Menu-driven CLI; all business rules live in the service layer."""

    def __init__(self, data_dir: str | None = None) -> None:
        self.data_service = DataService(data_dir)
        self.store = self.data_service.load_all()
        self.categories = CategoryService(self.store, self.data_service)
        self.suppliers = SupplierService(self.store, self.data_service)
        self.products = ProductService(self.store, self.data_service)
        self.purchases = PurchaseService(self.store, self.data_service)
        self.sales = SalesService(self.store, self.data_service)
        self.stock = StockService(self.store, self.data_service)
        self.reports = ReportService(self.store, self.data_service)
        self.exports = ExportService(self.store, self.data_service)

    def _reload_services(self, store: dict[str, list[dict]]) -> None:
        """Rebind every service after a backup restore replaces the store."""
        self.store = store
        self.categories = CategoryService(store, self.data_service)
        self.suppliers = SupplierService(store, self.data_service)
        self.products = ProductService(store, self.data_service)
        self.purchases = PurchaseService(store, self.data_service)
        self.sales = SalesService(store, self.data_service)
        self.stock = StockService(store, self.data_service)
        self.reports = ReportService(store, self.data_service)
        self.exports = ExportService(store, self.data_service)

    def show_dashboard(self) -> None:
        """Banner with store name, date, quick stats and stock alerts."""
        stats = self.reports.dashboard_stats()
        line = "=" * 72
        print()
        print(paint(line, "cyan"))
        print(paint(f"  INVENTORY MANAGEMENT SYSTEM  |  {STORE_NAME}", "bold"))
        print(f"  Date: {date.today().isoformat()}   "
              f"Products: {stats['total_products']}   "
              f"Categories: {stats['total_categories']}   "
              f"Suppliers: {stats['total_suppliers']}")
        print(f"  Stock Units: {stats['total_stock_quantity']}   "
              f"Stock Value: {money(stats['stock_value'])}   "
              f"Sales Revenue: {money(stats['total_sales_revenue'])}")
        print(paint(line, "cyan"))
        if stats["low_stock_count"] or stats["out_of_stock_count"]:
            print_warning(
                f"{stats['low_stock_count']} low-stock and "
                f"{stats['out_of_stock_count']} out-of-stock product(s) "
                "need attention (Stock Management > Stock Alerts)."
            )

    # ------------------------------------------------------------------
    # Shared display helpers
    # ------------------------------------------------------------------
    def show_categories(self, rows: list[dict] | None = None) -> None:
        rows = self.categories.list_categories() if rows is None else rows
        print_table(
            ["ID", "Category Name", "Description"],
            [[c["category_id"], c["category_name"], c["description"]] for c in rows],
        )

    def show_suppliers(self, rows: list[dict] | None = None) -> None:
        rows = self.suppliers.list_suppliers() if rows is None else rows
        print_table(
            ["ID", "Supplier Name", "Contact Person", "Phone", "Email"],
            [
                [
                    s["supplier_id"],
                    s["supplier_name"],
                    s["contact_person"],
                    s["phone"],
                    s["email"],
                ]
                for s in rows
            ],
        )

    def show_products(self, rows: list[dict] | None = None) -> None:
        """Show products joined with category and supplier names."""
        if rows is None:
            rows = self.reports.product_category_supplier_report()
        print_table(
            [
                "ID",
                "Product Name",
                "Category",
                "Supplier",
                "Purchase",
                "Selling",
                "Qty",
                "Stock Value",
                "Status",
            ],
            [
                [
                    p["product_id"],
                    p["product_name"],
                    p["category_name"],
                    p["supplier_name"],
                    money(p["purchase_price"]),
                    money(p["selling_price"]),
                    p["quantity"],
                    money(p.get("stock_value",
                                round(p["quantity"] * p["purchase_price"], 2))),
                    p["stock_status"],
                ]
                for p in rows
            ],
        )

    def show_purchase_rows(self, rows: list[dict]) -> None:
        if not rows:
            print_info("No purchases found.")
            return
        for purchase in rows:
            print(
                f"\nPurchase #{purchase['purchase_id']} | "
                f"Supplier: {purchase['supplier_name']} | "
                f"Date: {purchase['purchase_date']} | "
                f"Status: {purchase['status']} | "
                f"Total: {money(purchase['total_amount'])}"
            )
            print_table(
                ["Product", "Quantity", "Unit Cost", "Subtotal"],
                [
                    [
                        item["product_name"],
                        item["quantity"],
                        money(item["unit_cost"]),
                        money(item["subtotal"]),
                    ]
                    for item in purchase["items"]
                ],
            )

    def show_sale_rows(self, rows: list[dict]) -> None:
        if not rows:
            print_info("No sales found.")
            return
        for sale in rows:
            print(
                f"\nSale #{sale['sale_id']} | Customer: {sale['customer_name']} | "
                f"Date: {sale['sale_date']} | Total: {money(sale['total_amount'])}"
            )
            print_table(
                ["Product", "Quantity", "Unit Price", "Subtotal"],
                [
                    [
                        item["product_name"],
                        item["quantity"],
                        money(item["unit_price"]),
                        money(item["subtotal"]),
                    ]
                    for item in sale["items"]
                ],
            )

    def show_receipt(self, sale: dict) -> None:
        print()
        print("-" * 52)
        print(paint(f"SALE RECEIPT  |  {STORE_NAME}", "bold"))
        print("-" * 52)
        print(f"Sale ID : {sale['sale_id']}")
        print(f"Customer: {sale['customer_name']}")
        print(f"Date    : {sale['sale_date']}")
        print("-" * 52)
        for item in sale["items"]:
            print(
                f"{item['product_name']:<24} x{item['quantity']:<4} "
                f"{money(item['unit_price']):>12} {money(item['subtotal']):>12}"
            )
        print("-" * 52)
        print(f"{'TOTAL':<42} {money(sale['total_amount']):>12}")
        print("-" * 52)
        print("Thank you for shopping with us. Please visit again!")

    def show_movements(self, rows: list[dict]) -> None:
        print_table(
            ["ID", "Product", "Type", "Qty Change", "Ref", "Date", "Remarks"],
            [
                [
                    m["movement_id"],
                    m["product_name"],
                    m["movement_type"],
                    f"{m['quantity']:+d}",
                    m["reference_id"] or "-",
                    m["movement_date"],
                    m["remarks"],
                ]
                for m in rows
            ],
        )

    # ------------------------------------------------------------------
    # 1. Category Management
    # ------------------------------------------------------------------
    def category_menu(self) -> None:
        while True:
            heading("CATEGORY MANAGEMENT")
            print("1. Add Category")
            print("2. View Categories")
            print("3. Search Category")
            print("4. Update Category")
            print("5. Delete Category")
            print("6. Back to Main Menu")
            choice = input("Enter your choice: ").strip()
            try:
                if choice == "1":
                    category_id = prompt_int("Category ID: ")
                    name = prompt_text("Category Name: ")
                    description = prompt_text("Description: ", required=False)
                    self.categories.add_category(category_id, name, description)
                    print_success(f"Category '{name}' added successfully.")
                elif choice == "2":
                    self.show_categories()
                elif choice == "3":
                    keyword = prompt_text("Enter category ID or name to search: ")
                    self.show_categories(self.categories.search_categories(keyword))
                elif choice == "4":
                    self.show_categories()
                    category_id = prompt_int("Category ID to update: ")
                    name = prompt_text(
                        "New name (press Enter to keep current): ", required=False
                    )
                    description = prompt_text(
                        "New description (press Enter to keep current): ",
                        required=False,
                    )
                    self.categories.update_category(
                        category_id,
                        category_name=name or None,
                        description=description or None,
                    )
                    print_success("Category updated successfully.")
                elif choice == "5":
                    self.show_categories()
                    category_id = prompt_int("Category ID to delete: ")
                    if confirm(f"Delete category {category_id}?"):
                        self.categories.delete_category(category_id)
                        print_success("Category deleted successfully.")
                elif choice == "6":
                    return
                else:
                    print_warning("Invalid choice. Please select 1-6.")
            except ValueError as error:
                print_error(str(error))

    # ------------------------------------------------------------------
    # 2. Supplier Management
    # ------------------------------------------------------------------
    def supplier_menu(self) -> None:
        while True:
            heading("SUPPLIER MANAGEMENT")
            print("1. Add Supplier")
            print("2. View Suppliers")
            print("3. Search Supplier")
            print("4. Update Supplier")
            print("5. Delete Supplier")
            print("6. Back to Main Menu")
            choice = input("Enter your choice: ").strip()
            try:
                if choice == "1":
                    supplier_id = prompt_int("Supplier ID: ")
                    name = prompt_text("Supplier Name: ")
                    contact = prompt_text("Contact Person: ", required=False)
                    phone = prompt_text("Phone: ", required=False)
                    email = prompt_text("Email: ", required=False)
                    address = prompt_text("Address: ", required=False)
                    self.suppliers.add_supplier(
                        supplier_id, name, contact, phone, email, address
                    )
                    print_success(f"Supplier '{name}' added successfully.")
                elif choice == "2":
                    self.show_suppliers()
                elif choice == "3":
                    keyword = prompt_text("Enter supplier ID or name to search: ")
                    self.show_suppliers(self.suppliers.search_suppliers(keyword))
                elif choice == "4":
                    self.show_suppliers()
                    supplier_id = prompt_int("Supplier ID to update: ")
                    print("Press Enter to keep the current value.")
                    changes = {
                        "supplier_name": prompt_text("New name: ", required=False)
                        or None,
                        "contact_person": prompt_text(
                            "New contact person: ", required=False
                        )
                        or None,
                        "phone": prompt_text("New phone: ", required=False) or None,
                        "email": prompt_text("New email: ", required=False) or None,
                        "address": prompt_text("New address: ", required=False)
                        or None,
                    }
                    self.suppliers.update_supplier(supplier_id, **changes)
                    print_success("Supplier updated successfully.")
                elif choice == "5":
                    self.show_suppliers()
                    supplier_id = prompt_int("Supplier ID to delete: ")
                    if confirm(f"Delete supplier {supplier_id}?"):
                        self.suppliers.delete_supplier(supplier_id)
                        print_success("Supplier deleted successfully.")
                elif choice == "6":
                    return
                else:
                    print_warning("Invalid choice. Please select 1-6.")
            except ValueError as error:
                print_error(str(error))

    # ------------------------------------------------------------------
    # 3. Product Management
    # ------------------------------------------------------------------
    def product_menu(self) -> None:
        while True:
            heading("PRODUCT MANAGEMENT")
            print("1. Add Product")
            print("2. View Products")
            print("3. Search Product")
            print("4. View Product Details (with Category and Supplier)")
            print("5. Update Product")
            print("6. Delete Product")
            print("7. Global Search (Products, Categories, Suppliers)")
            print("8. Back to Main Menu")
            choice = input("Enter your choice: ").strip()
            try:
                if choice == "1":
                    self.show_categories()
                    self.show_suppliers()
                    product_id = prompt_int("Product ID: ")
                    name = prompt_text("Product Name: ")
                    category_id = prompt_int("Category ID: ")
                    supplier_id = prompt_int("Supplier ID: ")
                    purchase_price = prompt_float("Purchase Price: ")
                    selling_price = prompt_float("Selling Price: ")
                    quantity = prompt_int("Opening Quantity: ")
                    reorder_level = prompt_int("Reorder Level: ")
                    self.products.add_product(
                        product_id,
                        name,
                        category_id,
                        supplier_id,
                        purchase_price,
                        selling_price,
                        quantity,
                        reorder_level,
                    )
                    print_success(f"Product '{name}' added successfully.")
                elif choice == "2":
                    self.show_products()
                elif choice == "3":
                    keyword = prompt_text("Enter product ID or name to search: ")
                    found = self.products.search_products(keyword)
                    rows = [
                        self.products.product_details(p["product_id"]) for p in found
                    ]
                    self.show_products(rows)
                elif choice == "4":
                    product_id = prompt_int("Product ID: ")
                    details = self.products.product_details(product_id)
                    print()
                    print(f"Product ID    : {details['product_id']}")
                    print(f"Product Name  : {details['product_name']}")
                    print(
                        f"Category      : {details['category_name']} "
                        f"(ID {details['category_id']})"
                    )
                    print(
                        f"Supplier      : {details['supplier_name']} "
                        f"(ID {details['supplier_id']})"
                    )
                    print(f"Purchase Price: {money(details['purchase_price'])}")
                    print(f"Selling Price : {money(details['selling_price'])}")
                    print(f"Quantity      : {details['quantity']}")
                    print(f"Reorder Level : {details['reorder_level']}")
                    print(f"Stock Status  : {details['stock_status']}")
                    stock_value = round(
                        details["quantity"] * details["purchase_price"], 2
                    )
                    potential = round(
                        details["quantity"] * details["selling_price"], 2
                    )
                    margin = details["selling_price"] - details["purchase_price"]
                    print(f"Stock Value   : {money(stock_value)} (at purchase cost)")
                    print(f"Potential Sale: {money(potential)}")
                    print(f"Margin / Unit : {money(margin)}")
                    print(f"Created At    : {details['created_at']}")
                elif choice == "5":
                    self.show_products()
                    product_id = prompt_int("Product ID to update: ")
                    print("Press Enter to keep the current value.")
                    print("(Quantity is changed through Purchase, Sale or Stock.)")
                    changes = {
                        "product_name": prompt_text("New name: ", required=False)
                        or None,
                        "category_id": prompt_optional_int("New category ID: "),
                        "supplier_id": prompt_optional_int("New supplier ID: "),
                        "purchase_price": prompt_optional_float(
                            "New purchase price: "
                        ),
                        "selling_price": prompt_optional_float("New selling price: "),
                        "reorder_level": prompt_optional_int("New reorder level: "),
                    }
                    self.products.update_product(product_id, **changes)
                    print_success("Product updated successfully.")
                elif choice == "6":
                    self.show_products()
                    product_id = prompt_int("Product ID to delete: ")
                    if confirm(f"Delete product {product_id}?"):
                        self.products.delete_product(product_id)
                        print_success("Product deleted successfully.")
                elif choice == "7":
                    keyword = prompt_text("Search keyword: ")
                    self.show_global_search(keyword)
                elif choice == "8":
                    return
                else:
                    print_warning("Invalid choice. Please select 1-8.")
            except ValueError as error:
                print_error(str(error))

    def show_global_search(self, keyword: str) -> None:
        """Show matches from products, categories and suppliers together."""
        results = self.reports.global_search(keyword)
        total = sum(len(rows) for rows in results.values())
        print_info(f"{total} match(es) for '{keyword}':")
        print("\nMatching Products:")
        self.show_products(results["products"])
        print("\nMatching Categories:")
        self.show_categories(results["categories"])
        print("\nMatching Suppliers:")
        self.show_suppliers(results["suppliers"])

    # ------------------------------------------------------------------
    # 4. Purchase Management
    # ------------------------------------------------------------------
    def purchase_menu(self) -> None:
        while True:
            heading("PURCHASE MANAGEMENT")
            print("1. Create Purchase")
            print("2. View Purchase History")
            print("3. Back to Main Menu")
            choice = input("Enter your choice: ").strip()
            try:
                if choice == "1":
                    self.create_purchase_flow()
                elif choice == "2":
                    self.show_purchase_rows(self.purchases.purchase_history())
                elif choice == "3":
                    return
                else:
                    print_warning("Invalid choice. Please select 1-3.")
            except ValueError as error:
                print_error(str(error))

    def create_purchase_flow(self) -> None:
        self.show_suppliers()
        supplier_id = prompt_int("Supplier ID: ")
        if self.suppliers.get_supplier(supplier_id) is None:
            raise ValueError(f"Supplier ID {supplier_id} does not exist.")
        self.show_products()
        items = []
        while True:
            product_id = prompt_int("Product ID: ")
            quantity = prompt_int("Quantity: ")
            unit_cost = prompt_float("Unit Cost: ")
            items.append(
                {
                    "product_id": product_id,
                    "quantity": quantity,
                    "unit_cost": unit_cost,
                }
            )
            if not confirm("Add another item?"):
                break

        # Validate and calculate first; stock changes only on confirmation.
        purchase, prepared_items = self.purchases.prepare_purchase(
            supplier_id, items
        )
        supplier = self.suppliers.get_supplier(supplier_id)
        heading(f"PURCHASE SUMMARY - {supplier['supplier_name']}")
        print_table(
            ["Product", "Qty", "Unit Cost", "Subtotal", "Stock After"],
            [
                [
                    self.products.get_product(item["product_id"])["product_name"],
                    item["quantity"],
                    money(item["unit_cost"]),
                    money(item["subtotal"]),
                    self.products.get_product(item["product_id"])["quantity"]
                    + item["quantity"],
                ]
                for item in prepared_items
            ],
        )
        print(f"Total Amount: {money(purchase['total_amount'])}")
        if confirm("Confirm this purchase?"):
            self.purchases.confirm_purchase(purchase, prepared_items)
            print_success(
                f"Purchase #{purchase['purchase_id']} completed. "
                "Stock increased and IN movements recorded."
            )
        else:
            print_info("Purchase cancelled. Stock was not changed.")

    # ------------------------------------------------------------------
    # 5. Sales Management
    # ------------------------------------------------------------------
    def sales_menu(self) -> None:
        while True:
            heading("SALES MANAGEMENT")
            print("1. Create Sale")
            print("2. View Sales History")
            print("3. View Sale Receipt")
            print("4. Back to Main Menu")
            choice = input("Enter your choice: ").strip()
            try:
                if choice == "1":
                    self.create_sale_flow()
                elif choice == "2":
                    self.show_sale_rows(self.sales.sale_history())
                elif choice == "3":
                    sale_id = prompt_int("Sale ID: ")
                    self.show_receipt(self.sales.receipt(sale_id))
                elif choice == "4":
                    return
                else:
                    print_warning("Invalid choice. Please select 1-4.")
            except ValueError as error:
                print_error(str(error))

    def create_sale_flow(self) -> None:
        customer_name = prompt_text("Customer Name: ")
        self.show_products()
        items = []
        while True:
            product_id = prompt_int("Product ID: ")
            quantity = prompt_int("Quantity: ")
            items.append({"product_id": product_id, "quantity": quantity})
            if not confirm("Add another item?"):
                break

        # Stock is checked here; nothing is deducted until confirmation.
        sale, prepared_items = self.sales.prepare_sale(customer_name, items)
        heading(f"SALE SUMMARY - {customer_name}")
        print_table(
            ["Product", "Qty", "Unit Price", "Subtotal", "Stock After"],
            [
                [
                    self.products.get_product(item["product_id"])["product_name"],
                    item["quantity"],
                    money(item["unit_price"]),
                    money(item["subtotal"]),
                    self.products.get_product(item["product_id"])["quantity"]
                    - item["quantity"],
                ]
                for item in prepared_items
            ],
        )
        print(f"Total Amount: {money(sale['total_amount'])}")
        if confirm("Confirm this sale?"):
            self.sales.confirm_sale(sale, prepared_items)
            print_success("Sale completed. Stock deducted and OUT movements recorded.")
            self.show_receipt(self.sales.receipt(sale["sale_id"]))
        else:
            print_info("Sale cancelled. Stock was not changed.")

    # ------------------------------------------------------------------
    # 6. Stock Management
    # ------------------------------------------------------------------
    def stock_menu(self) -> None:
        while True:
            heading("STOCK MANAGEMENT")
            print("1. View Current Stock")
            print("2. Adjust Stock Quantity")
            print("3. View Stock Movement History (All Products)")
            print("4. View Movement History for a Product")
            print("5. Low Stock Products")
            print("6. Out of Stock Products")
            print("7. Stock Alerts (Low + Out of Stock)")
            print("8. Back to Main Menu")
            choice = input("Enter your choice: ").strip()
            try:
                if choice == "1":
                    print_table(
                        ["ID", "Product Name", "Quantity", "Reorder Level", "Status"],
                        [
                            [
                                row["product_id"],
                                row["product_name"],
                                row["quantity"],
                                row["reorder_level"],
                                row["stock_status"],
                            ]
                            for row in self.stock.view_stock()
                        ],
                    )
                elif choice == "2":
                    self.show_products()
                    product_id = prompt_int("Product ID: ")
                    product = self.products.get_product(product_id)
                    if product is None:
                        raise ValueError(f"Product ID {product_id} does not exist.")
                    print(f"Current quantity: {product['quantity']}")
                    new_quantity = prompt_int("New Quantity: ")
                    reason = prompt_text("Reason for adjustment: ")
                    movement = self.stock.adjust_stock(
                        product_id, new_quantity, reason
                    )
                    print(
                        f"Stock adjusted by {movement['quantity']:+d}. "
                        f"New quantity: {new_quantity}."
                    )
                elif choice == "3":
                    self.show_movements(self.stock.movement_history())
                elif choice == "4":
                    product_id = prompt_int("Product ID: ")
                    self.show_movements(self.stock.movement_history(product_id))
                elif choice == "5":
                    rows = [
                        self.products.product_details(p["product_id"])
                        for p in self.stock.low_stock_products()
                    ]
                    print("Low stock (quantity at or below reorder level):")
                    self.show_products(rows)
                elif choice == "6":
                    rows = [
                        self.products.product_details(p["product_id"])
                        for p in self.stock.out_of_stock_products()
                    ]
                    print("Out of stock products:")
                    self.show_products(rows)
                elif choice == "7":
                    self.show_stock_alerts()
                elif choice == "8":
                    return
                else:
                    print_warning("Invalid choice. Please select 1-8.")
            except ValueError as error:
                print_error(str(error))

    def show_stock_alerts(self) -> None:
        """Combined low-stock and out-of-stock alert list."""
        low = [self.products.product_details(p["product_id"])
               for p in self.stock.low_stock_products()]
        out = [self.products.product_details(p["product_id"])
               for p in self.stock.out_of_stock_products()]
        if not low and not out:
            print_success("No stock alerts. Every product is above its reorder level.")
            return
        print_warning(f"{len(out)} out-of-stock and {len(low)} low-stock product(s):")
        self.show_products(out + low)

    # ------------------------------------------------------------------
    # 7. Product Relationship Reports (join-like operations)
    # ------------------------------------------------------------------
    def relationship_menu(self) -> None:
        while True:
            heading("PRODUCT RELATIONSHIP REPORTS")
            print("1. Product + Category + Supplier")
            print("2. Purchase + Supplier + Items + Products")
            print("3. Sale + Items + Products")
            print("4. Product + Stock Movements")
            print("5. Products by Category")
            print("6. Products by Supplier")
            print("7. Purchases by Supplier")
            print("8. Items in a Sale")
            print("9. All Transactions for a Product")
            print("10. Back to Main Menu")
            choice = input("Enter your choice: ").strip()
            try:
                if choice == "1":
                    self.show_products(
                        self.reports.product_category_supplier_report()
                    )
                elif choice == "2":
                    self.show_purchase_rows(self.reports.purchase_join_report())
                elif choice == "3":
                    self.show_sale_rows(self.reports.sale_join_report())
                elif choice == "4":
                    self.show_movements(self.reports.product_movement_report())
                elif choice == "5":
                    self.show_categories()
                    category_id = prompt_int("Category ID: ")
                    self.show_products(self.reports.products_by_category(category_id))
                elif choice == "6":
                    self.show_suppliers()
                    supplier_id = prompt_int("Supplier ID: ")
                    self.show_products(self.reports.products_by_supplier(supplier_id))
                elif choice == "7":
                    self.show_suppliers()
                    supplier_id = prompt_int("Supplier ID: ")
                    self.show_purchase_rows(
                        self.reports.purchases_by_supplier(supplier_id)
                    )
                elif choice == "8":
                    sale_id = prompt_int("Sale ID: ")
                    items = self.reports.items_in_sale(sale_id)
                    print_table(
                        ["Product", "Quantity", "Unit Price", "Subtotal"],
                        [
                            [
                                item["product_name"],
                                item["quantity"],
                                money(item["unit_price"]),
                                money(item["subtotal"]),
                            ]
                            for item in items
                        ],
                    )
                elif choice == "9":
                    product_id = prompt_int("Product ID: ")
                    result = self.reports.transactions_for_product(product_id)
                    product = result["product"]
                    print(
                        f"\n{product['product_name']} "
                        f"(Category: {product['category_name']}, "
                        f"Supplier: {product['supplier_name']}, "
                        f"Current Quantity: {product['quantity']})"
                    )
                    print("\nPurchases:")
                    print_table(
                        ["Purchase", "Date", "Supplier", "Qty", "Unit Cost"],
                        [
                            [
                                item["purchase_id"],
                                item["purchase_date"],
                                item["supplier_name"],
                                item["quantity"],
                                money(item["unit_cost"]),
                            ]
                            for item in result["purchases"]
                        ],
                    )
                    print("\nSales:")
                    print_table(
                        ["Sale", "Date", "Customer", "Qty", "Unit Price"],
                        [
                            [
                                item["sale_id"],
                                item["sale_date"],
                                item["customer_name"],
                                item["quantity"],
                                money(item["unit_price"]),
                            ]
                            for item in result["sales"]
                        ],
                    )
                    print("\nStock Movements:")
                    self.show_movements(result["movements"])
                elif choice == "10":
                    return
                else:
                    print_warning("Invalid choice. Please select 1-10.")
            except ValueError as error:
                print_error(str(error))

    # ------------------------------------------------------------------
    # 8. Filtering and Sorting
    # ------------------------------------------------------------------
    def show_transaction_rows(self, rows: list[dict]) -> None:
        if not rows:
            print_info("No transactions found.")
            return
        table_rows = []
        for row in rows:
            if row["type"] == "Purchase":
                table_rows.append(
                    [
                        "Purchase",
                        row["purchase_id"],
                        row["purchase_date"],
                        row["supplier_name"],
                        len(row["items"]),
                        money(row["total_amount"]),
                    ]
                )
            else:
                table_rows.append(
                    [
                        "Sale",
                        row["sale_id"],
                        row["sale_date"],
                        row["customer_name"],
                        len(row["items"]),
                        money(row["total_amount"]),
                    ]
                )
        print_table(
            ["Type", "ID", "Date", "Supplier / Customer", "Items", "Total"],
            table_rows,
        )

    def filtering_sorting_menu(self) -> None:
        while True:
            heading("FILTERING AND SORTING")
            print("1. Filter Products by Category")
            print("2. Filter Products by Supplier")
            print("3. Filter Products by Selling Price Range")
            print("4. Filter Products by Stock Status")
            print("5. Filter Transactions by Date")
            print("6. Filter Transactions by Supplier")
            print("7. Filter Transactions by Product")
            print("8. Filter Transactions by Type")
            print("9. Sort Products")
            print("10. Sort Purchases by Date")
            print("11. Sort Sales by Date")
            print("12. Sort Sales by Total Amount")
            print("13. Back to Main Menu")
            choice = input("Enter your choice: ").strip()
            try:
                if choice == "1":
                    self.show_categories()
                    category_id = prompt_int("Category ID: ")
                    self.show_products(
                        self.reports.filter_products(category_id=category_id)
                    )
                elif choice == "2":
                    self.show_suppliers()
                    supplier_id = prompt_int("Supplier ID: ")
                    self.show_products(
                        self.reports.filter_products(supplier_id=supplier_id)
                    )
                elif choice == "3":
                    min_price = prompt_float("Minimum Selling Price: ")
                    max_price = prompt_float("Maximum Selling Price: ")
                    if min_price > max_price:
                        raise ValueError(
                            "Minimum price cannot be greater than maximum price."
                        )
                    self.show_products(
                        self.reports.filter_products(
                            min_price=min_price, max_price=max_price
                        )
                    )
                elif choice == "4":
                    print("1. Available Stock")
                    print("2. Low Stock")
                    print("3. Out of Stock")
                    status_choice = input("Enter your choice: ").strip()
                    status_map = {"1": "available", "2": "low", "3": "out"}
                    if status_choice not in status_map:
                        raise ValueError("Invalid stock status choice.")
                    self.show_products(
                        self.reports.filter_products(status=status_map[status_choice])
                    )
                elif choice == "5":
                    date = prompt_text("Date (YYYY-MM-DD): ")
                    self.show_transaction_rows(
                        self.reports.filter_transactions(date=date)
                    )
                elif choice == "6":
                    self.show_suppliers()
                    supplier_id = prompt_int("Supplier ID: ")
                    self.show_transaction_rows(
                        self.reports.filter_transactions(supplier_id=supplier_id)
                    )
                elif choice == "7":
                    product_id = prompt_int("Product ID: ")
                    self.show_transaction_rows(
                        self.reports.filter_transactions(product_id=product_id)
                    )
                elif choice == "8":
                    print("1. Purchases Only")
                    print("2. Sales Only")
                    type_choice = input("Enter your choice: ").strip()
                    type_map = {"1": "purchase", "2": "sale"}
                    if type_choice not in type_map:
                        raise ValueError("Invalid transaction type choice.")
                    self.show_transaction_rows(
                        self.reports.filter_transactions(
                            transaction_type=type_map[type_choice]
                        )
                    )
                elif choice == "9":
                    self.sort_products_flow()
                elif choice == "10":
                    reverse = self.ask_sort_direction("Oldest first", "Newest first")
                    self.show_purchase_rows(
                        self.reports.sort_purchases_by_date(reverse=reverse)
                    )
                elif choice == "11":
                    reverse = self.ask_sort_direction("Oldest first", "Newest first")
                    self.show_sale_rows(
                        self.reports.sort_sales("date", reverse=reverse)
                    )
                elif choice == "12":
                    reverse = self.ask_sort_direction(
                        "Lowest amount first", "Highest amount first"
                    )
                    self.show_sale_rows(
                        self.reports.sort_sales("total_amount", reverse=reverse)
                    )
                elif choice == "13":
                    return
                else:
                    print_warning("Invalid choice. Please select 1-13.")
            except ValueError as error:
                print_error(str(error))

    def ask_sort_direction(self, ascending_label: str, descending_label: str) -> bool:
        print(f"1. {ascending_label}")
        print(f"2. {descending_label}")
        choice = input("Enter your choice: ").strip()
        if choice == "1":
            return False
        if choice == "2":
            return True
        raise ValueError("Invalid sorting direction.")

    def sort_products_flow(self) -> None:
        print("1. Name A-Z")
        print("2. Name Z-A")
        print("3. Selling Price Low to High")
        print("4. Selling Price High to Low")
        print("5. Quantity Low to High")
        print("6. Quantity High to Low")
        print("7. Purchase Price Low to High")
        print("8. Purchase Price High to Low")
        choice = input("Enter your choice: ").strip()
        options = {
            "1": ("name", False),
            "2": ("name", True),
            "3": ("selling_price", False),
            "4": ("selling_price", True),
            "5": ("quantity", False),
            "6": ("quantity", True),
            "7": ("purchase_price", False),
            "8": ("purchase_price", True),
        }
        if choice not in options:
            raise ValueError("Invalid sorting choice.")
        key, reverse = options[choice]
        self.show_products(self.reports.sort_products(key, reverse=reverse))

    # ------------------------------------------------------------------
    # 9. Inventory Reports and Analytics
    # ------------------------------------------------------------------
    def reports_menu(self) -> None:
        while True:
            heading("INVENTORY REPORTS AND ANALYTICS")
            print("1. Inventory Report")
            print("2. Supplier Report")
            print("3. Sales Report")
            print("4. Purchase Report")
            print("5. Category-Wise Stock Summary")
            print("6. Top Selling Products")
            print("7. Export Reports to CSV")
            print("8. Backup Data (JSON)")
            print("9. Restore Latest Backup")
            print("10. Back to Main Menu")
            choice = input("Enter your choice: ").strip()
            try:
                if choice == "1":
                    self.show_inventory_report()
                elif choice == "2":
                    self.show_supplier_report()
                elif choice == "3":
                    self.show_sales_report()
                elif choice == "4":
                    self.show_purchase_report()
                elif choice == "5":
                    self.show_category_summary()
                elif choice == "6":
                    self.show_top_products()
                elif choice == "7":
                    self.export_reports_flow()
                elif choice == "8":
                    path = self.data_service.backup_data()
                    print_success(f"Backup created: {display_path(path)}")
                elif choice == "9":
                    backups = self.data_service.list_backups()
                    if not backups:
                        raise ValueError("No backup found. Create a backup first.")
                    print_info(f"Latest backup: {display_path(backups[-1])}")
                    if confirm("Restore it? Current data will be replaced."):
                        path, store = self.data_service.restore_latest_backup()
                        self._reload_services(store)
                        print_success(f"Data restored from {display_path(path)}.")
                    else:
                        print_info("Restore cancelled. Data was not changed.")
                elif choice == "10":
                    return
                else:
                    print_warning("Invalid choice. Please select 1-10.")
            except ValueError as error:
                print_error(str(error))

    def show_inventory_report(self) -> None:
        report = self.reports.inventory_report()
        heading("INVENTORY REPORT")
        print(f"Total Products              : {report['total_products']}")
        print(f"Total Categories            : {report['total_categories']}")
        print(f"Total Stock Quantity        : {report['total_stock_quantity']}")
        print(
            "Inventory Purchase Value    : "
            f"{money(report['inventory_purchase_value'])}"
        )
        print(
            "Potential Selling Value     : "
            f"{money(report['potential_selling_value'])}"
        )
        if report["highest_priced"]:
            highest = report["highest_priced"]
            print(
                f"Highest-Priced Product      : {highest['product_name']} "
                f"({money(highest['selling_price'])})"
            )
            lowest = report["lowest_priced"]
            print(
                f"Lowest-Priced Product       : {lowest['product_name']} "
                f"({money(lowest['selling_price'])})"
            )
        print("\nLow Stock Products:")
        self.show_products(report["low_stock"])
        print("\nOut of Stock Products:")
        self.show_products(report["out_of_stock"])
        self.show_category_summary()

    def show_supplier_report(self) -> None:
        report = self.reports.supplier_report()
        heading("SUPPLIER REPORT")
        print(f"Total Suppliers: {report['total_suppliers']}\n")
        print_table(
            ["ID", "Supplier", "Products", "Purchases", "Purchase Value"],
            [
                [
                    row["supplier_id"],
                    row["supplier_name"],
                    row["product_count"],
                    row["purchase_count"],
                    money(row["total_purchase_value"]),
                ]
                for row in report["suppliers"]
            ],
        )
        highest = report["highest_purchase_value_supplier"]
        if highest:
            print(
                f"\nHighest Purchase Value Supplier: {highest['supplier_name']} "
                f"({money(highest['total_purchase_value'])})"
            )

    def show_sales_report(self) -> None:
        report = self.reports.sales_report()
        heading("SALES REPORT")
        print(f"Total Sales Transactions: {report['total_transactions']}")
        print(f"Total Sales Revenue     : {money(report['total_revenue'])}")
        print(f"Total Products Sold     : {report['total_products_sold']}")
        best = report["best_selling_product"]
        if best:
            print(
                f"Best-Selling Product    : {best['product_name']} "
                f"({best['quantity_sold']} sold)"
            )
        highest = report["highest_value_sale"]
        if highest:
            print(
                f"Highest-Value Sale      : Sale #{highest['sale_id']} to "
                f"{highest['customer_name']} ({money(highest['total_amount'])})"
            )
        print("\nSales Grouped by Date:")
        print_table(
            ["Date", "Transactions", "Revenue"],
            [
                [row["sale_date"], row["transactions"], money(row["revenue"])]
                for row in report["sales_by_date"]
            ],
        )

    def show_purchase_report(self) -> None:
        report = self.reports.purchase_report()
        heading("PURCHASE REPORT")
        print(f"Total Purchase Transactions: {report['total_transactions']}")
        print(f"Total Purchase Expenditure : {money(report['total_expenditure'])}")
        most = report["most_frequently_purchased"]
        if most:
            print(
                f"Most Frequently Purchased  : {most['product_name']} "
                f"({most['quantity_purchased']} units)"
            )
        print("\nPurchases Grouped by Supplier:")
        print_table(
            ["Supplier", "Transactions", "Expenditure"],
            [
                [
                    row["supplier_name"],
                    row["transactions"],
                    money(row["expenditure"]),
                ]
                for row in report["purchases_by_supplier"]
            ],
        )

    def show_category_summary(self) -> None:
        """Category-wise product, stock and value summary."""
        heading("CATEGORY-WISE STOCK SUMMARY")
        print_table(
            ["ID", "Category", "Products", "Stock Qty", "Stock Value",
             "Potential Revenue", "Low", "Out"],
            [
                [
                    row["category_id"], row["category_name"],
                    row["product_count"], row["stock_quantity"],
                    money(row["stock_value"]), money(row["potential_revenue"]),
                    row["low_stock_count"], row["out_of_stock_count"],
                ]
                for row in self.reports.category_summary()
            ],
        )

    def show_top_products(self) -> None:
        """Top sellers by quantity, plus highest stock-value products."""
        heading("TOP SELLING PRODUCTS")
        print_table(
            ["Rank", "Product", "Quantity Sold", "Revenue"],
            [
                [rank, row["product_name"], row["quantity_sold"],
                 money(row["revenue"])]
                for rank, row in enumerate(
                    self.reports.top_selling_products(5), start=1
                )
            ],
        )
        print("\nHighest Stock Value:")
        print_table(
            ["Rank", "Product", "Qty", "Stock Value"],
            [
                [rank, row["product_name"], row["quantity"],
                 money(row["stock_value"])]
                for rank, row in enumerate(
                    self.reports.top_products_by_stock_value(5), start=1
                )
            ],
        )

    def export_reports_flow(self) -> None:
        """Export one or all CSV reports into the exports/ folder."""
        print("1. Products (with Category and Supplier)")
        print("2. Low-Stock Alerts")
        print("3. Sales")
        print("4. Purchases")
        print("5. Export All Reports")
        choice = input("Enter your choice: ").strip()
        actions = {
            "1": self.exports.export_products,
            "2": self.exports.export_low_stock,
            "3": self.exports.export_sales,
            "4": self.exports.export_purchases,
        }
        if choice in actions:
            print_success(f"Exported: {display_path(actions[choice]())}")
        elif choice == "5":
            for path in self.exports.export_all():
                print_success(f"Exported: {display_path(path)}")
        else:
            raise ValueError("Invalid export choice.")

    # ------------------------------------------------------------------
    # Main menu
    # ------------------------------------------------------------------
    def run(self) -> None:
        while True:
            self.show_dashboard()
            print("1. Category Management")
            print("2. Supplier Management")
            print("3. Product Management")
            print("4. Purchase Management")
            print("5. Sales Management")
            print("6. Stock Management")
            print("7. Product Relationship Reports")
            print("8. Filtering and Sorting")
            print("9. Inventory Reports and Analytics")
            print("10. Exit")
            choice = input("Enter your choice: ").strip()
            if choice == "1":
                self.category_menu()
            elif choice == "2":
                self.supplier_menu()
            elif choice == "3":
                self.product_menu()
            elif choice == "4":
                self.purchase_menu()
            elif choice == "5":
                self.sales_menu()
            elif choice == "6":
                self.stock_menu()
            elif choice == "7":
                self.relationship_menu()
            elif choice == "8":
                self.filtering_sorting_menu()
            elif choice == "9":
                self.reports_menu()
            elif choice == "10":
                print_success("Thank you for using the Inventory Management System. Goodbye!")
                return
            else:
                print_warning("Invalid choice. Please select 1-10.")


def main() -> None:
    """Start the application."""
    app = InventoryApp()
    try:
        app.run()
    except (EOFError, KeyboardInterrupt):
        print("\nThank you for using the Inventory Management System. Goodbye!")


if __name__ == "__main__":
    main()
