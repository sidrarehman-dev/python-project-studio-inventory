"""DisplayMixin: menu/display methods split from main.py."""
from __future__ import annotations
from datetime import date
from typing import Any
from menus.helpers import (STORE_NAME, confirm, display_path, heading, money,
    paint, print_error, print_info, print_success, print_table,
    print_warning, prompt_float, prompt_int, prompt_optional_float,
    prompt_optional_int, prompt_text)


class DisplayMixin:
    """Mixin; expects InventoryApp services on self."""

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
