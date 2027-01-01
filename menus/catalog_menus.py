"""CatalogMenusMixin: menu/display methods split from main.py."""
from __future__ import annotations
from datetime import date
from typing import Any
from menus.helpers import (STORE_NAME, confirm, display_path, heading, money,
    paint, print_error, print_info, print_success, print_table,
    print_warning, prompt_float, prompt_int, prompt_optional_float,
    prompt_optional_int, prompt_text)


class CatalogMenusMixin:
    """Mixin; expects InventoryApp services on self."""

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
