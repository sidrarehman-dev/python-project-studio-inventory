"""CSV export of inventory, sales, purchase and low-stock reports.

Exports are written to an ``exports/`` folder next to ``data/`` with a
timestamp in the file name, so repeated exports never overwrite each
other. Only the standard-library ``csv`` module is used.
"""

from __future__ import annotations

import csv
import os
from datetime import datetime
from typing import Any

from services.report_service import ReportService


def escape_csv_cell(value: Any) -> Any:
    """Neutralise spreadsheet formula injection in text cells.

    A text cell starting with =, +, -, @, tab or carriage return is
    prefixed with a single quote so Excel/Sheets treat it as text.
    Numeric cells are returned unchanged.
    """
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


class ExportService:
    """Writes report data to CSV files that open in Excel/Sheets."""

    def __init__(self, store: dict[str, list[dict[str, Any]]],
                 data_service: Any, export_dir: str | None = None) -> None:
        self.store = store
        self.data_service = data_service
        self.reports = ReportService(store, data_service)
        if export_dir is None:
            export_dir = os.path.join(
                os.path.dirname(os.path.abspath(data_service.data_dir)), "exports"
            )
        self.export_dir = export_dir

    # ------------------------------------------------------------------
    def _write_csv(self, name: str, headers: list[str],
                   rows: list[list[Any]]) -> str:
        """Write one CSV file and return its path."""
        os.makedirs(self.export_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(self.export_dir, f"{name}_{stamp}.csv")
        # Avoid clobbering an export made in the same second.
        counter = 1
        while os.path.exists(path):
            path = os.path.join(self.export_dir, f"{name}_{stamp}_{counter}.csv")
            counter += 1
        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow([escape_csv_cell(h) for h in headers])
            writer.writerows(
                [escape_csv_cell(cell) for cell in row] for row in rows
            )
        return path

    def export_products(self) -> str:
        """Export the Product + Category + Supplier join as CSV."""
        rows = [
            [
                p["product_id"], p["product_name"], p["category_name"],
                p["supplier_name"], p["purchase_price"], p["selling_price"],
                p["quantity"], p["reorder_level"], p["stock_value"],
                p["stock_status"],
            ]
            for p in self.reports.product_category_supplier_report()
        ]
        return self._write_csv(
            "products",
            ["Product ID", "Product Name", "Category", "Supplier",
             "Purchase Price", "Selling Price", "Quantity",
             "Reorder Level", "Stock Value (Purchase)", "Stock Status"],
            rows,
        )

    def export_low_stock(self) -> str:
        """Export low-stock and out-of-stock products as one CSV."""
        report = self.reports.inventory_report()
        rows = [
            [
                p["product_id"], p["product_name"], p["category_name"],
                p["supplier_name"], p["quantity"], p["reorder_level"],
                p["stock_status"],
            ]
            for p in report["low_stock"] + report["out_of_stock"]
        ]
        return self._write_csv(
            "low_stock_alerts",
            ["Product ID", "Product Name", "Category", "Supplier",
             "Quantity", "Reorder Level", "Stock Status"],
            rows,
        )

    def export_sales(self) -> str:
        """Export every sale line (Sale + Items + Products) as CSV."""
        rows = []
        for sale in self.reports.sale_join_report():
            for item in sale["items"]:
                rows.append([
                    sale["sale_id"], sale["customer_name"], sale["sale_date"],
                    item["product_name"], item["quantity"],
                    item["unit_price"], item["subtotal"], sale["total_amount"],
                ])
        return self._write_csv(
            "sales",
            ["Sale ID", "Customer", "Sale Date", "Product", "Quantity",
             "Unit Price", "Subtotal", "Sale Total"],
            rows,
        )

    def export_purchases(self) -> str:
        """Export every purchase line (Purchase + Supplier + Items)."""
        rows = []
        for purchase in self.reports.purchase_join_report():
            for item in purchase["items"]:
                rows.append([
                    purchase["purchase_id"], purchase["supplier_name"],
                    purchase["purchase_date"], purchase["status"],
                    item["product_name"], item["quantity"],
                    item["unit_cost"], item["subtotal"],
                    purchase["total_amount"],
                ])
        return self._write_csv(
            "purchases",
            ["Purchase ID", "Supplier", "Purchase Date", "Status",
             "Product", "Quantity", "Unit Cost", "Subtotal",
             "Purchase Total"],
            rows,
        )

    def export_all(self) -> list[str]:
        """Export all four reports; return the list of file paths."""
        return [
            self.export_products(),
            self.export_low_stock(),
            self.export_sales(),
            self.export_purchases(),
        ]
