"""Tests for dashboard, global search, analytics, CSV export, backup.

Run from the project root:
    python -m unittest discover -s tests -v
"""

import csv
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_inventory import InventoryTestCase

from services.export_service import ExportService


class TestDashboardAndSearch(InventoryTestCase):
    def test_dashboard_stats(self):
        stats = self.reports.dashboard_stats()
        self.assertEqual(stats["total_products"], 3)
        self.assertEqual(stats["total_categories"], 2)
        self.assertEqual(stats["total_stock_quantity"], 12)
        self.assertEqual(stats["stock_value"], 10 * 1200 + 2 * 2500)
        self.assertEqual(stats["low_stock_count"], 1)   # USB Keyboard
        self.assertEqual(stats["out_of_stock_count"], 1)  # Sugar 1kg

    def test_product_row_includes_stock_value(self):
        rows = self.reports.product_category_supplier_report()
        mouse = next(r for r in rows if r["product_id"] == 1)
        self.assertEqual(mouse["stock_value"], 12000)
        self.assertEqual(mouse["potential_revenue"], 18000)

    def test_global_search_matches_product_category_and_supplier(self):
        results = self.reports.global_search("techsource")
        self.assertEqual(len(results["suppliers"]), 1)
        self.assertEqual(len(results["products"]), 2)  # via supplier name
        results = self.reports.global_search("electronics")
        self.assertEqual(len(results["categories"]), 1)
        self.assertEqual(len(results["products"]), 2)  # via category name
        results = self.reports.global_search("sugar")
        self.assertEqual([p["product_name"] for p in results["products"]],
                         ["Sugar 1kg"])

    def test_global_search_rejects_empty_keyword(self):
        with self.assertRaises(ValueError):
            self.reports.global_search("   ")


class TestExtraAnalytics(InventoryTestCase):
    def setUp(self):
        super().setUp()
        sale, items = self.sales.prepare_sale(
            "Ahmed", [{"product_id": 1, "quantity": 4},
                      {"product_id": 2, "quantity": 1}]
        )
        self.sales.confirm_sale(sale, items)

    def test_category_summary(self):
        rows = {r["category_name"]: r for r in self.reports.category_summary()}
        electronics = rows["Electronics"]
        self.assertEqual(electronics["product_count"], 2)
        self.assertEqual(electronics["stock_quantity"], 6 + 1)
        self.assertEqual(electronics["stock_value"], 6 * 1200 + 1 * 2500)
        self.assertEqual(rows["Groceries"]["out_of_stock_count"], 1)

    def test_top_selling_products_order_and_revenue(self):
        top = self.reports.top_selling_products(5)
        self.assertEqual(top[0]["product_name"], "Wireless Mouse")
        self.assertEqual(top[0]["quantity_sold"], 4)
        self.assertEqual(top[0]["revenue"], 4 * 1800)
        self.assertEqual(top[1]["product_name"], "USB Keyboard")

    def test_top_products_by_stock_value(self):
        top = self.reports.top_products_by_stock_value(2)
        self.assertEqual(top[0]["product_name"], "Wireless Mouse")
        self.assertEqual(top[0]["stock_value"], 6 * 1200)


class TestCsvExport(InventoryTestCase):
    def setUp(self):
        super().setUp()
        self.export_dir = os.path.join(self.temp_dir.name, "exports")
        self.exports = ExportService(
            self.store, self.data_service, export_dir=self.export_dir
        )
        sale, items = self.sales.prepare_sale(
            "Ahmed", [{"product_id": 1, "quantity": 2}]
        )
        self.sales.confirm_sale(sale, items)

    def _read_csv(self, path):
        with open(path, newline="", encoding="utf-8") as handle:
            return list(csv.reader(handle))

    def test_export_products_csv(self):
        rows = self._read_csv(self.exports.export_products())
        self.assertEqual(rows[0][1], "Product Name")
        self.assertEqual(len(rows), 1 + 3)  # header + 3 products
        mouse = next(r for r in rows if r[1] == "Wireless Mouse")
        self.assertEqual(mouse[2], "Electronics")
        self.assertEqual(float(mouse[8]), 8 * 1200)  # stock value column

    def test_export_low_stock_and_sales_csv(self):
        low_rows = self._read_csv(self.exports.export_low_stock())
        names = [r[1] for r in low_rows[1:]]
        self.assertIn("USB Keyboard", names)
        self.assertIn("Sugar 1kg", names)
        sale_rows = self._read_csv(self.exports.export_sales())
        self.assertEqual(sale_rows[1][1], "Ahmed")
        self.assertEqual(float(sale_rows[1][7]), 3600)

    def test_export_all_creates_four_files(self):
        paths = self.exports.export_all()
        self.assertEqual(len(paths), 4)
        for path in paths:
            self.assertTrue(os.path.exists(path))


class TestBackupRestore(InventoryTestCase):
    def test_backup_then_restore_round_trip(self):
        backup_dir = os.path.join(self.temp_dir.name, "my_backup")
        created = self.data_service.backup_data(backup_dir)
        self.assertEqual(created, backup_dir)
        self.assertEqual(
            sorted(os.listdir(backup_dir)),
            sorted([
                "categories.json", "products.json", "purchase_items.json",
                "purchases.json", "sale_items.json", "sales.json",
                "stock_movements.json", "suppliers.json",
            ]),
        )
        # Change data after the backup, then restore it away.
        self.categories.add_category(9, "Temporary")
        restored = self.data_service.restore_backup(backup_dir)
        self.assertEqual(len(restored["categories"]), 2)
        with open(os.path.join(self.temp_dir.name, "categories.json"),
                  encoding="utf-8") as handle:
            self.assertEqual(len(json.load(handle)), 2)

    def test_restore_rejects_damaged_backup_without_touching_data(self):
        backup_dir = os.path.join(self.temp_dir.name, "bad_backup")
        self.data_service.backup_data(backup_dir)
        with open(os.path.join(backup_dir, "products.json"), "w",
                  encoding="utf-8") as handle:
            handle.write("{not json")
        with self.assertRaises(ValueError):
            self.data_service.restore_backup(backup_dir)
        with open(os.path.join(self.temp_dir.name, "products.json"),
                  encoding="utf-8") as handle:
            self.assertEqual(len(json.load(handle)), 3)  # unchanged

    def test_restore_latest_without_backup_raises(self):
        # Point the data dir inside the temp folder so no real backup
        # folder from the project can be picked up.
        self.data_service.data_dir = os.path.join(self.temp_dir.name, "data")
        with self.assertRaises(ValueError):
            self.data_service.restore_latest_backup()


class TestPresentationHelpers(unittest.TestCase):
    def test_table_has_no_ansi_codes_when_not_a_tty(self):
        import main

        buffer = io.StringIO()
        with redirect_stdout(buffer):
            main.print_table(["ID", "Name", "Price"],
                             [[1, "Mouse", main.money(1800)]])
        output = buffer.getvalue()
        self.assertNotIn("\033[", output)
        self.assertIn("Rs. 1,800.00", output)
        self.assertIn("(1 record)", output)

    def test_money_formatting(self):
        import main

        self.assertEqual(main.money(12500), "Rs. 12,500.00")
        self.assertEqual(main.money(0), "Rs. 0.00")


if __name__ == "__main__":
    unittest.main()
