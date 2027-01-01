"""TransactionMenusMixin: menu/display methods split from main.py."""
from __future__ import annotations
from datetime import date
from typing import Any
from menus.helpers import (STORE_NAME, confirm, display_path, heading, money,
    paint, print_error, print_info, print_success, print_table,
    print_warning, prompt_float, prompt_int, prompt_optional_float,
    prompt_optional_int, prompt_text)


class TransactionMenusMixin:
    """Mixin; expects InventoryApp services on self."""

    def purchase_menu(self) -> None:
        while True:
            heading("PURCHASE MANAGEMENT")
            print("1. Create Purchase")
            print("2. View Purchase History")
            print("3. Complete Pending Purchase")
            print("4. Cancel Pending Purchase")
            print("5. Back to Main Menu")
            choice = input("Enter your choice: ").strip()
            try:
                if choice == "1":
                    self.create_purchase_flow()
                elif choice == "2":
                    self.show_purchase_rows(self.purchases.purchase_history())
                elif choice == "3":
                    purchase_id = prompt_int("Pending Purchase ID: ")
                    self.purchases.complete_purchase(purchase_id)
                    print_success(f"Purchase #{purchase_id} completed. Stock increased.")
                elif choice == "4":
                    purchase_id = prompt_int("Pending Purchase ID: ")
                    self.purchases.cancel_purchase(purchase_id)
                    print_success(f"Purchase #{purchase_id} cancelled. Stock unchanged.")
                elif choice == "5":
                    return
                else:
                    print_warning("Invalid choice. Please select 1-5.")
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
        if confirm("Confirm this purchase now (stock increases)?"):
            self.purchases.confirm_purchase(purchase, prepared_items)
            print_success(
                f"Purchase #{purchase['purchase_id']} completed. "
                "Stock increased and IN movements recorded."
            )
        elif confirm("Save it as Pending instead (stock unchanged)?"):
            purchase["status"] = "Pending"
            self.purchases.confirm_purchase(purchase, prepared_items)
            print_success(
                f"Purchase #{purchase['purchase_id']} saved as Pending. "
                "Complete it later from Purchase Management."
            )
        else:
            print_info("Purchase discarded. Stock was not changed.")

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
