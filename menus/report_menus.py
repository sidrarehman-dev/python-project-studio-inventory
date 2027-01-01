"""ReportMenusMixin: menu/display methods split from main.py."""
from __future__ import annotations
from datetime import date
from typing import Any
from menus.helpers import (STORE_NAME, confirm, display_path, heading, money,
    paint, print_error, print_info, print_success, print_table,
    print_warning, prompt_float, prompt_int, prompt_optional_float,
    prompt_optional_int, prompt_text)


class ReportMenusMixin:
    """Mixin; expects InventoryApp services on self."""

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
                    self.show_profit_report()
                elif choice == "11":
                    return
                else:
                    print_warning("Invalid choice. Please select 1-11.")
            except ValueError as error:
                print_error(str(error))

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
            print("10. Profit Report")
            print("11. Back to Main Menu")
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
                    self.show_profit_report()
                elif choice == "11":
                    return
                else:
                    print_warning("Invalid choice. Please select 1-11.")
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

    def show_profit_report(self) -> None:
        report = self.reports.profit_report()
        heading("PROFIT REPORT")
        rows = [[r["sale_id"], r["customer_name"], money(r["revenue"]),
                 money(r["cost"]), money(r["profit"]),
                 "Estimated" if r["estimated"] else "Exact"]
                for r in report["sales"]]
        print_table(["Sale", "Customer", "Revenue", "Cost", "Profit", "Basis"], rows)
        print(f"Total Revenue : {money(report['total_revenue'])}")
        print(f"Total Cost    : {money(report['total_cost'])}")
        print(f"Total Profit  : {money(report['total_profit'])}")
        if report["has_estimated"]:
            print_warning(
                "Old sales without a stored unit cost use the current "
                f"purchase price; estimated profit: {money(report['estimated_profit'])}."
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
