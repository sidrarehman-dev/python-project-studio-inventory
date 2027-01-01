"""Tests for the improvement fixes (one or more per fix)."""
import math, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.test_inventory import InventoryTestCase
from models.product import Product
from models.purchase import Purchase, PurchaseItem
from models.sale import Sale, SaleItem

class TestFinitePrices(InventoryTestCase):
    def test_nan_and_inf_rejected_everywhere(self):
        for bad in (math.nan, math.inf, -math.inf):
            with self.assertRaises(ValueError):
                Product(9, "X", 1, 1, bad, 10)
            with self.assertRaises(ValueError):
                Product(9, "X", 1, 1, 10, bad)
            with self.assertRaises(ValueError):
                PurchaseItem(1, 1, 1, 1, bad)
            with self.assertRaises(ValueError):
                SaleItem(1, 1, 1, 1, bad)
            with self.assertRaises(ValueError):
                Purchase(1, 1, total_amount=bad)
            with self.assertRaises(ValueError):
                Sale(1, "A", total_amount=bad)
            with self.assertRaises(ValueError):
                self.products.add_product(9, "X", 1, 1, bad, 10)
            with self.assertRaises(ValueError):
                self.purchases.create_purchase(1, [{"product_id":1,"quantity":1,"unit_cost":bad}])
        self.assertEqual(len(self.products.list_products()), 3)

import json, os, tempfile
from services.data_service import DataError, DataService

class TestLoadValidation(InventoryTestCase):
    def _write(self, name, records):
        with open(os.path.join(self.temp_dir.name, name), "w") as h:
            json.dump(records, h)
    def test_duplicate_id_reported_with_file_and_record(self):
        self._write("categories.json", [
            {"category_id":1,"category_name":"A"},
            {"category_id":1,"category_name":"B"}])
        with self.assertRaises(DataError) as c:
            DataService(self.temp_dir.name).load_all()
        self.assertIn("categories.json", str(c.exception))
        self.assertIn("duplicate", str(c.exception))
    def test_bad_foreign_key_and_invalid_record_reported(self):
        products=[dict(p) for p in self.store["products"]]
        products[0]["category_id"]=999
        self._write("products.json", products)
        with self.assertRaises(DataError) as c:
            DataService(self.temp_dir.name).load_all()
        self.assertIn("products.json", str(c.exception))
        self.assertIn("category_id=999", str(c.exception))
        products[0]["category_id"]=1; products[0]["selling_price"]=-5
        self._write("products.json", products)
        with self.assertRaises(DataError):
            DataService(self.temp_dir.name).load_all()
    def test_restore_validates_and_leaves_data_untouched(self):
        backup=os.path.join(self.temp_dir.name,"bk")
        self.data_service.backup_data(backup)
        with open(os.path.join(backup,"sales.json"),"w") as h:
            json.dump([{"sale_id":1,"customer_name":""}],h)
        with self.assertRaises(DataError):
            self.data_service.restore_backup(backup)
        with open(os.path.join(self.temp_dir.name,"categories.json")) as h:
            self.assertEqual(len(json.load(h)),2)
    def test_existing_sample_data_loads(self):
        store=DataService(self.temp_dir.name).load_all()
        self.assertEqual(len(store["products"]),3)

import copy
from unittest.mock import patch

class TestAtomicSaving(InventoryTestCase):
    def test_failed_save_rolls_back_memory_and_disk(self):
        before=copy.deepcopy(self.store)
        with patch.object(self.data_service,"save_all",side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.sales.create_sale("Ahmed",[{"product_id":1,"quantity":2}])
        self.assertEqual(self.store,before)
        reloaded=DataService(self.temp_dir.name).load_all()
        self.assertEqual(reloaded["sales"],[])
        self.assertEqual(reloaded["products"][0]["quantity"],10)
    def test_interrupted_save_recovers_consistently_on_load(self):
        # Simulate crash after journal written and only one file replaced:
        # new categories file in place, new products still a temp file.
        new_cats=[{"category_id":1,"category_name":"NewCat","description":""},
                  {"category_id":2,"category_name":"Groceries","description":""}]
        with open(os.path.join(self.temp_dir.name,"categories.json"),"w") as h:
            json.dump(new_cats,h)
        temp_name=".products.json.test.tmp"
        new_products=copy.deepcopy(self.store["products"]);new_products[0]["quantity"]=7
        with open(os.path.join(self.temp_dir.name,temp_name),"w") as h:
            json.dump(new_products,h)
        with open(os.path.join(self.temp_dir.name,".save_journal.json"),"w") as h:
            json.dump({"categories.json":".categories.json.test.tmp",
                       "products.json":temp_name},h)
        store=DataService(self.temp_dir.name).load_all()
        self.assertEqual(store["categories"][0]["category_name"],"NewCat")
        self.assertEqual(store["products"][0]["quantity"],7)
        self.assertFalse(os.path.exists(os.path.join(self.temp_dir.name,".save_journal.json")))

class TestDuplicateCategoryNames(InventoryTestCase):
    def test_add_and_update_block_case_insensitive_trimmed(self):
        with self.assertRaises(ValueError):
            self.categories.add_category(9,"  electronics ")
        with self.assertRaises(ValueError):
            self.categories.update_category(2,category_name="ELECTRONICS")
        # Renaming to its own name (different case) is allowed.
        self.categories.update_category(1,category_name="electronics")
    def test_existing_duplicates_warn_not_delete(self):
        cats=[{"category_id":1,"category_name":"Electronics","description":""},
              {"category_id":2,"category_name":" electronics","description":""}]
        # Products reference categories 1 and 2, so data stays loadable.
        with open(os.path.join(self.temp_dir.name,"categories.json"),"w") as h:
            json.dump(cats,h)
        ds=DataService(self.temp_dir.name);store=ds.load_all()
        self.assertEqual(len(store["categories"]),2)
        self.assertTrue(any("duplicate category" in w for w in ds.warnings))

from services.export_service import ExportService, escape_csv_cell
class TestCsvInjection(InventoryTestCase):
    def test_escape_text_not_numbers(self):
        for bad in ("=2+2","+cmd","-cmd","@cmd","\t=cmd","\r=cmd"):
            self.assertEqual(escape_csv_cell(bad),"'"+bad)
        self.assertEqual(escape_csv_cell(-5),-5)
        self.assertEqual(escape_csv_cell(3.5),3.5)
        self.assertEqual(escape_csv_cell("Mouse"),"Mouse")
    def test_export_escapes_product_name(self):
        self.products.add_product(9,"=HYPERLINK(evil)",1,1,10,20,1,0)
        exports=ExportService(self.store,self.data_service,
                              export_dir=os.path.join(self.temp_dir.name,"exp"))
        with open(exports.export_products(),newline="") as h:
            rows=list(__import__("csv").reader(h))
        self.assertTrue(any(r[1]=="'=HYPERLINK(evil)" for r in rows))
        self.assertTrue(any(r[4]=="1200.0" for r in rows))  # numeric untouched

class TestProfitReport(InventoryTestCase):
    def test_unit_cost_stored_at_sale_time(self):
        sale=self.sales.create_sale("Ahmed",[{"product_id":1,"quantity":2}])
        item=self.store["sale_items"][0]
        self.assertEqual(item["unit_cost"],1200)
        # Later price change does not change recorded profit.
        self.products.update_product(1,purchase_price=500)
        report=self.reports.profit_report()
        self.assertEqual(report["total_profit"],2*(1800-1200))
        self.assertFalse(report["has_estimated"])
    def test_old_sale_without_unit_cost_is_estimated(self):
        self.store["sales"].append({"sale_id":99,"customer_name":"Old",
            "sale_date":"2026-01-01","total_amount":3600.0})
        self.store["sale_items"].append({"sale_item_id":99,"sale_id":99,
            "product_id":1,"quantity":2,"unit_price":1800.0,"subtotal":3600.0})
        report=self.reports.profit_report()
        self.assertTrue(report["has_estimated"])
        self.assertEqual(report["estimated_profit"],2*(1800-1200))
        self.assertEqual(report["sales"][0]["estimated"],True)

class TestPendingPurchases(InventoryTestCase):
    def test_pending_no_stock_then_complete_once(self):
        before=self.products.get_product(1)["quantity"]
        moves=len(self.store["stock_movements"])
        p=self.purchases.create_purchase(1,[{"product_id":1,"quantity":5,"unit_cost":1100}],status="Pending")
        self.assertEqual(self.products.get_product(1)["quantity"],before)
        self.assertEqual(len(self.store["stock_movements"]),moves)
        self.purchases.complete_purchase(p["purchase_id"])
        self.assertEqual(self.products.get_product(1)["quantity"],before+5)
        with self.assertRaises(ValueError):
            self.purchases.complete_purchase(p["purchase_id"])
        self.assertEqual(self.products.get_product(1)["quantity"],before+5)
        with self.assertRaises(ValueError):
            self.purchases.cancel_purchase(p["purchase_id"])
    def test_only_pending_can_cancel_and_reports_completed_only(self):
        p=self.purchases.create_purchase(1,[{"product_id":1,"quantity":5,"unit_cost":1100}],status="Pending")
        self.assertEqual(self.reports.purchase_report()["total_expenditure"],0)
        self.assertEqual(self.reports.supplier_report()["suppliers"][0]["total_purchase_value"],0)
        self.purchases.cancel_purchase(p["purchase_id"])
        self.assertEqual(self.products.get_product(1)["quantity"],10)
        with self.assertRaises(ValueError):
            self.purchases.complete_purchase(p["purchase_id"])
        done=self.purchases.create_purchase(1,[{"product_id":1,"quantity":1,"unit_cost":100}])
        self.assertEqual(self.reports.purchase_report()["total_expenditure"],100)
        with self.assertRaises(ValueError):
            self.purchases.cancel_purchase(done["purchase_id"])

class TestMenuModules(unittest.TestCase):
    def test_main_is_thin_entry_point_and_app_importable(self):
        import main
        from menus.app import InventoryApp
        self.assertIs(main.InventoryApp, InventoryApp)
        self.assertTrue(callable(main.money))
