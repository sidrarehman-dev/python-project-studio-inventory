"""Tests for tools/regenerate_preview.py (HTML preview regeneration)."""
import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "regenerate_preview", ROOT / "tools" / "regenerate_preview.py"
)
regen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(regen)


class TestRegeneratePreview(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copy(ROOT / "index.html", self.tmp / "index.html")
        shutil.copytree(ROOT / "data", self.tmp / "data")
        (self.tmp / "database_design").mkdir()
        shutil.copy(
            ROOT / "database_design" / "inventory_erd.png",
            self.tmp / "database_design" / "inventory_erd.png",
        )

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _edit_json(self, name, mutate):
        path = self.tmp / "data" / f"{name}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        mutate(data)
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_regenerates_from_json_escapes_and_is_idempotent(self):
        # Hostile text must be escaped in both the script block and HTML.
        self._edit_json(
            "products",
            lambda d: d[0].update(product_name="</script><b>Mouse & Co</b>"),
        )
        # A Pending purchase must not change the Completed purchase total.
        self._edit_json(
            "purchases",
            lambda d: d.append({
                "purchase_id": 999, "supplier_id": 1,
                "purchase_date": "2027-01-01", "total_amount": 777777,
                "status": "Pending",
            }),
        )

        regen.regenerate(self.tmp)
        page = (self.tmp / "index.html").read_text(encoding="utf-8")

        self.assertNotIn("</script><b>", page)
        self.assertEqual(page.count("</script>"), 1)
        self.assertIn("&lt;b&gt;Mouse &amp; Co&lt;/b&gt;", page)
        # Strip the embedded ERD image: base64 can contain "SKU" by chance.
        visible = __import__("re").sub(
            r"data:image/png;base64,[A-Za-z0-9+/=]+", "", page
        )
        self.assertNotIn("SKU", visible)
        self.assertIn("Product ID", page)
        self.assertIn("Out of Stock", page)
        self.assertIn("Total Completed Purchases", page)
        # Pending row is listed, but totals count Completed purchases only.
        self.assertIn("Purchases (Completed, 9 orders)", page)
        self.assertIn("Rs. 480,390", page)
        self.assertIn(
            "Static preview of sample data. "
            "The application runs in the command line.",
            page,
        )

        regen.regenerate(self.tmp)
        self.assertEqual(
            page, (self.tmp / "index.html").read_text(encoding="utf-8"),
            "second regeneration must make no change",
        )


if __name__ == "__main__":
    unittest.main()
