"""Unit tests for the Inventory Management System (stdlib unittest only).

Run from the project root with either:
    python -m unittest discover -s tests -v
    python -m unittest tests.test_inventory -v
"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.category_service import CategoryService
from services.data_service import DataError, DataService
from services.product_service import ProductService
from services.purchase_service import PurchaseService
from services.report_service import ReportService
from services.sales_service import SalesService
from services.stock_service import StockService
from services.supplier_service import SupplierService


class InventoryTestCase(unittest.TestCase):
    """Base case: a fresh temporary data folder with sample records."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_service = DataService(self.temp_dir.name)
        self.store = self.data_service.load_all()
        self.categories = CategoryService(self.store, self.data_service)
        self.suppliers = SupplierService(self.store, self.data_service)
        self.products = ProductService(self.store, self.data_service)
        self.purchases = PurchaseService(self.store, self.data_service)
        self.sales = SalesService(self.store, self.data_service)
        self.stock = StockService(self.store, self.data_service)
        self.reports = ReportService(self.store, self.data_service)

        self.categories.add_category(1, "Electronics", "Gadgets")
        self.categories.add_category(2, "Groceries", "Food items")
        self.suppliers.add_supplier(
            1, "TechSource Traders", "Imran", "0300-1", "a@b.pk", "Lahore"
        )
        self.suppliers.add_supplier(2, "FreshMart Wholesale")
        self.products.add_product(1, "Wireless Mouse", 1, 1, 1200, 1800, 10, 3)
        self.products.add_product(2, "USB Keyboard", 1, 1, 2500, 3500, 2, 3)
        self.products.add_product(3, "Sugar 1kg", 2, 2, 160, 210, 0, 5)

    def tearDown(self):
        self.temp_dir.cleanup()


class TestCategorySupplierProduct(InventoryTestCase):
    def test_add_and_search_category(self):
        self.assertEqual(len(self.categories.list_categories()), 2)
        self.assertEqual(self.categories.search_categories("elect")[0]["category_id"], 1)
        self.assertEqual(self.categories.search_categories("2")[0]["category_name"], "Groceries")

    def test_duplicate_category_id_rejected(self):
        with self.assertRaises(ValueError):
            self.categories.add_category(1, "Duplicate")

    def test_delete_category_with_products_blocked(self):
        with self.assertRaises(ValueError):
            self.categories.delete_category(1)

    def test_delete_empty_category_allowed(self):
        self.categories.add_category(9, "Temporary")
        self.categories.delete_category(9)
        self.assertIsNone(self.categories.get_category(9))

    def test_update_category(self):
        self.categories.update_category(2, category_name="Grocery Items")
        self.assertEqual(self.categories.get_category(2)["category_name"], "Grocery Items")

    def test_supplier_search_update_and_delete_guard(self):
        self.assertEqual(self.suppliers.search_suppliers("fresh")[0]["supplier_id"], 2)
        self.suppliers.update_supplier(2, phone="0321-999")
        self.assertEqual(self.suppliers.get_supplier(2)["phone"], "0321-999")
        with self.assertRaises(ValueError):
            self.suppliers.delete_supplier(1)  # referenced by products

    def test_invalid_supplier_email_rejected(self):
        with self.assertRaises(ValueError):
            self.suppliers.add_supplier(9, "Bad Email Co", email="not-an-email")

    def test_product_requires_existing_category_and_supplier(self):
        with self.assertRaises(ValueError):
            self.products.add_product(9, "Ghost", 99, 1, 10, 20, 1, 1)
        with self.assertRaises(ValueError):
            self.products.add_product(9, "Ghost", 1, 99, 10, 20, 1, 1)

    def test_product_negative_price_rejected(self):
        with self.assertRaises(ValueError):
            self.products.add_product(9, "Bad", 1, 1, -5, 20, 1, 1)

    def test_product_details_join_names(self):
        details = self.products.product_details(1)
        self.assertEqual(details["category_name"], "Electronics")
        self.assertEqual(details["supplier_name"], "TechSource Traders")
        self.assertEqual(details["stock_status"], "In Stock")

    def test_delete_product_without_history_allowed(self):
        self.products.add_product(9, "Disposable", 1, 1, 10, 20, 0, 1)
        self.products.delete_product(9)
        self.assertIsNone(self.products.get_product(9))


class TestPurchaseAndSales(InventoryTestCase):
    def test_purchase_increases_stock_and_records_in_movement(self):
        purchase = self.purchases.create_purchase(
            1,
            [
                {"product_id": 1, "quantity": 5, "unit_cost": 1100},
                {"product_id": 2, "quantity": 3, "unit_cost": 2400},
            ],
        )
        self.assertEqual(purchase["total_amount"], 5 * 1100 + 3 * 2400)
        self.assertEqual(self.products.get_product(1)["quantity"], 15)
        self.assertEqual(self.products.get_product(2)["quantity"], 5)
        movements = self.stock.movement_history(1)
        self.assertEqual(movements[-1]["movement_type"], "IN")
        self.assertEqual(movements[-1]["quantity"], 5)
        self.assertEqual(movements[-1]["reference_id"], purchase["purchase_id"])

    def test_purchase_unknown_supplier_or_product_rejected(self):
        with self.assertRaises(ValueError):
            self.purchases.create_purchase(
                99, [{"product_id": 1, "quantity": 1, "unit_cost": 10}]
            )
        with self.assertRaises(ValueError):
            self.purchases.create_purchase(
                1, [{"product_id": 99, "quantity": 1, "unit_cost": 10}]
            )
        self.assertEqual(self.products.get_product(1)["quantity"], 10)

    def test_sale_deducts_stock_and_records_out_movement(self):
        sale = self.sales.create_sale(
            "Ahmed Khan",
            [
                {"product_id": 1, "quantity": 4},
                {"product_id": 2, "quantity": 1},
            ],
        )
        self.assertEqual(sale["total_amount"], 4 * 1800 + 3500)
        self.assertEqual(self.products.get_product(1)["quantity"], 6)
        movement = self.stock.movement_history(1)[-1]
        self.assertEqual(movement["movement_type"], "OUT")
        self.assertEqual(movement["quantity"], -4)
        receipt = self.sales.receipt(sale["sale_id"])
        self.assertEqual(receipt["items"][0]["product_name"], "Wireless Mouse")

    def test_insufficient_stock_sale_prevented_and_stock_unchanged(self):
        with self.assertRaises(ValueError):
            self.sales.create_sale("Ali", [{"product_id": 2, "quantity": 99}])
        self.assertEqual(self.products.get_product(2)["quantity"], 2)
        self.assertEqual(self.sales.list_sales(), [])

    def test_repeated_product_in_sale_combined_for_stock_check(self):
        with self.assertRaises(ValueError):
            self.sales.create_sale(
                "Ali",
                [
                    {"product_id": 2, "quantity": 2},
                    {"product_id": 2, "quantity": 1},
                ],
            )

    def test_delete_product_with_transaction_history_blocked(self):
        self.sales.create_sale("Ahmed", [{"product_id": 1, "quantity": 1}])
        with self.assertRaises(ValueError):
            self.products.delete_product(1)


class TestStock(InventoryTestCase):
    def test_manual_adjustment_records_reason(self):
        movement = self.stock.adjust_stock(1, 7, "Three damaged")
        self.assertEqual(movement["movement_type"], "ADJUSTMENT")
        self.assertEqual(movement["quantity"], -3)
        self.assertEqual(self.products.get_product(1)["quantity"], 7)

    def test_adjustment_requires_reason_and_change(self):
        with self.assertRaises(ValueError):
            self.stock.adjust_stock(1, 5, "")
        with self.assertRaises(ValueError):
            self.stock.adjust_stock(1, 10, "No change")
        with self.assertRaises(ValueError):
            self.stock.adjust_stock(1, -1, "Negative")

    def test_low_and_out_of_stock(self):
        low_ids = [p["product_id"] for p in self.stock.low_stock_products()]
        out_ids = [p["product_id"] for p in self.stock.out_of_stock_products()]
        self.assertEqual(low_ids, [2])  # qty 2 <= reorder 3, above zero
        self.assertEqual(out_ids, [3])


class TestJoinsFilteringSorting(InventoryTestCase):
    def setUp(self):
        super().setUp()
        self.purchases.create_purchase(
            1, [{"product_id": 1, "quantity": 5, "unit_cost": 1100}]
        )
        self.sales.create_sale("Ahmed Khan", [{"product_id": 1, "quantity": 4}])

    def test_product_category_supplier_join(self):
        row = self.reports.product_category_supplier_report()[0]
        self.assertEqual(row["category_name"], "Electronics")
        self.assertEqual(row["supplier_name"], "TechSource Traders")

    def test_purchase_and_sale_joins(self):
        purchase_row = self.reports.purchase_join_report()[0]
        self.assertEqual(purchase_row["supplier_name"], "TechSource Traders")
        self.assertEqual(purchase_row["items"][0]["product_name"], "Wireless Mouse")
        sale_row = self.reports.sale_join_report()[0]
        self.assertEqual(sale_row["customer_name"], "Ahmed Khan")
        self.assertEqual(sale_row["items"][0]["subtotal"], 7200)

    def test_relationship_queries(self):
        self.assertEqual(len(self.reports.products_by_category(1)), 2)
        self.assertEqual(len(self.reports.products_by_supplier(2)), 1)
        self.assertEqual(len(self.reports.purchases_by_supplier(1)), 1)
        self.assertEqual(len(self.reports.items_in_sale(1)), 1)
        transactions = self.reports.transactions_for_product(1)
        self.assertEqual(len(transactions["purchases"]), 1)
        self.assertEqual(len(transactions["sales"]), 1)
        self.assertEqual(len(transactions["movements"]), 3)  # opening + IN + OUT

    def test_filter_products(self):
        self.assertEqual(
            [p["product_id"] for p in self.reports.filter_products(category_id=2)],
            [3],
        )
        self.assertEqual(
            [
                p["product_id"]
                for p in self.reports.filter_products(min_price=1000, max_price=2000)
            ],
            [1],
        )
        self.assertEqual(
            [p["product_id"] for p in self.reports.filter_products(status="low")],
            [2],
        )
        self.assertEqual(
            [p["product_id"] for p in self.reports.filter_products(status="out")],
            [3],
        )
        self.assertEqual(
            len(self.reports.filter_products(status="available")), 2
        )

    def test_filter_transactions(self):
        self.assertEqual(
            len(self.reports.filter_transactions(transaction_type="purchase")), 1
        )
        self.assertEqual(
            len(self.reports.filter_transactions(transaction_type="sale")), 1
        )
        self.assertEqual(
            len(self.reports.filter_transactions(supplier_id=1)), 1
        )
        self.assertEqual(len(self.reports.filter_transactions(product_id=1)), 2)
        self.assertEqual(len(self.reports.filter_transactions(product_id=3)), 0)

    def test_sort_products(self):
        names = [p["product_name"] for p in self.reports.sort_products("name")]
        self.assertEqual(names, ["Sugar 1kg", "USB Keyboard", "Wireless Mouse"])
        prices = [
            p["selling_price"]
            for p in self.reports.sort_products("selling_price", reverse=True)
        ]
        self.assertEqual(prices, [3500, 1800, 210])
        quantities = [
            p["quantity"] for p in self.reports.sort_products("quantity")
        ]
        self.assertEqual(quantities, [0, 2, 11])
        purchase_prices = [
            p["purchase_price"]
            for p in self.reports.sort_products("purchase_price")
        ]
        self.assertEqual(purchase_prices, [160, 1200, 2500])

    def test_sort_sales_and_purchases(self):
        self.sales.create_sale("Fatima", [{"product_id": 2, "quantity": 1}])
        totals = [
            s["total_amount"]
            for s in self.reports.sort_sales("total_amount", reverse=True)
        ]
        self.assertEqual(totals, [7200, 3500])
        self.assertEqual(len(self.reports.sort_purchases_by_date()), 1)
        self.assertEqual(len(self.reports.sort_sales("date")), 2)


class TestReports(InventoryTestCase):
    def setUp(self):
        super().setUp()
        self.purchases.create_purchase(
            1,
            [
                {"product_id": 1, "quantity": 5, "unit_cost": 1100},
                {"product_id": 2, "quantity": 3, "unit_cost": 2400},
            ],
        )
        self.sales.create_sale(
            "Ahmed Khan",
            [
                {"product_id": 1, "quantity": 4},
                {"product_id": 2, "quantity": 1},
            ],
        )

    def test_inventory_report(self):
        report = self.reports.inventory_report()
        self.assertEqual(report["total_products"], 3)
        self.assertEqual(report["total_categories"], 2)
        # quantities: mouse 11, keyboard 4, sugar 0
        self.assertEqual(report["total_stock_quantity"], 15)
        self.assertEqual(
            report["inventory_purchase_value"], 11 * 1200 + 4 * 2500
        )
        self.assertEqual(
            report["potential_selling_value"], 11 * 1800 + 4 * 3500
        )
        self.assertEqual(report["highest_priced"]["product_name"], "USB Keyboard")
        self.assertEqual(report["lowest_priced"]["product_name"], "Sugar 1kg")
        self.assertEqual(len(report["out_of_stock"]), 1)

    def test_supplier_report(self):
        report = self.reports.supplier_report()
        self.assertEqual(report["total_suppliers"], 2)
        techsource = report["suppliers"][0]
        self.assertEqual(techsource["product_count"], 2)
        self.assertEqual(techsource["purchase_count"], 1)
        self.assertEqual(
            report["highest_purchase_value_supplier"]["supplier_name"],
            "TechSource Traders",
        )

    def test_sales_report(self):
        report = self.reports.sales_report()
        self.assertEqual(report["total_transactions"], 1)
        self.assertEqual(report["total_revenue"], 4 * 1800 + 3500)
        self.assertEqual(report["total_products_sold"], 5)
        self.assertEqual(
            report["best_selling_product"]["product_name"], "Wireless Mouse"
        )
        self.assertEqual(report["highest_value_sale"]["customer_name"], "Ahmed Khan")
        self.assertEqual(len(report["sales_by_date"]), 1)

    def test_purchase_report(self):
        report = self.reports.purchase_report()
        self.assertEqual(report["total_transactions"], 1)
        self.assertEqual(report["total_expenditure"], 5 * 1100 + 3 * 2400)
        self.assertEqual(
            report["most_frequently_purchased"]["product_name"], "Wireless Mouse"
        )
        self.assertEqual(report["purchases_by_supplier"][0]["transactions"], 1)


class TestJsonPersistence(unittest.TestCase):
    def test_missing_files_created_and_data_reloaded(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_service = DataService(temp_dir)
            store = data_service.load_all()
            for filename in (
                "categories.json",
                "suppliers.json",
                "products.json",
                "purchases.json",
                "purchase_items.json",
                "sales.json",
                "sale_items.json",
                "stock_movements.json",
            ):
                self.assertTrue(os.path.exists(os.path.join(temp_dir, filename)))
            CategoryService(store, data_service).add_category(1, "Electronics")

            reloaded = DataService(temp_dir).load_all()
            self.assertEqual(reloaded["categories"][0]["category_name"], "Electronics")

    def test_corrupted_file_stops_and_leaves_original_untouched(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            bad_path = os.path.join(temp_dir, "products.json")
            original = "{ this is not valid json"
            with open(bad_path, "w", encoding="utf-8") as handle:
                handle.write(original)
            data_service = DataService(temp_dir)
            with self.assertRaises(DataError) as ctx:
                data_service.load_all()
            self.assertIn("products.json", str(ctx.exception))
            self.assertIn("left untouched", str(ctx.exception))
            # Original is byte-for-byte unchanged, never emptied.
            with open(bad_path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), original)
            backups = [n for n in os.listdir(temp_dir)
                       if n.startswith("products.json.corrupted_")
                       and n.endswith(".bak")]
            self.assertEqual(len(backups), 1)
            with open(os.path.join(temp_dir, backups[0]),
                      encoding="utf-8") as handle:
                self.assertEqual(handle.read(), original)

if __name__ == "__main__":
    unittest.main()
