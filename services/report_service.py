"""Join-like reports, relationship queries, filtering, sorting, analytics.

Joins are done the relational way in Python: records store only foreign-key
IDs, and names/details are matched from the related lists at report time.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import TYPE_CHECKING, Any

from services.data_service import find_by_id
from services.product_service import stock_status
from services.stock_service import StockService

if TYPE_CHECKING:
    from services.data_service import DataService

Record = dict[str, Any]
Store = dict[str, list[Record]]


class ReportService:
    def __init__(self, store: Store, data_service: DataService) -> None:
        self.store = store
        self.data_service = data_service
        self.stock_service = StockService(store, data_service)

    # ------------------------------------------------------------------
    # Name lookups (the "join" step)
    # ------------------------------------------------------------------
    def _category_name(self, category_id: int) -> str:
        category = find_by_id(self.store["categories"], "category_id", category_id)
        return category["category_name"] if category else "Unknown"

    def _supplier_name(self, supplier_id: int) -> str:
        supplier = find_by_id(self.store["suppliers"], "supplier_id", supplier_id)
        return supplier["supplier_name"] if supplier else "Unknown"

    def _product_name(self, product_id: int) -> str:
        product = find_by_id(self.store["products"], "product_id", product_id)
        return product["product_name"] if product else "Unknown"

    def _enrich_product(self, product: Record) -> Record:
        row = dict(product)
        row["category_name"] = self._category_name(product["category_id"])
        row["supplier_name"] = self._supplier_name(product["supplier_id"])
        row["stock_status"] = stock_status(
            product["quantity"], product["reorder_level"]
        )
        # Value tied up in this product's stock, at purchase cost.
        row["stock_value"] = round(
            product["quantity"] * product["purchase_price"], 2
        )
        row["potential_revenue"] = round(
            product["quantity"] * product["selling_price"], 2
        )
        return row

    # ------------------------------------------------------------------
    # Required combined (join-like) reports
    # ------------------------------------------------------------------
    def product_category_supplier_report(self) -> list[Record]:
        return [
            self._enrich_product(product)
            for product in sorted(
                self.store["products"], key=lambda p: p["product_id"]
            )
        ]

    def purchase_join_report(self) -> list[Record]:
        rows = []
        for purchase in sorted(
            self.store["purchases"], key=lambda p: p["purchase_id"]
        ):
            items = [
                {**item, "product_name": self._product_name(item["product_id"])}
                for item in self.store["purchase_items"]
                if item["purchase_id"] == purchase["purchase_id"]
            ]
            rows.append(
                {
                    **purchase,
                    "supplier_name": self._supplier_name(purchase["supplier_id"]),
                    "items": items,
                }
            )
        return rows

    def sale_join_report(self) -> list[Record]:
        rows = []
        for sale in sorted(self.store["sales"], key=lambda s: s["sale_id"]):
            items = [
                {**item, "product_name": self._product_name(item["product_id"])}
                for item in self.store["sale_items"]
                if item["sale_id"] == sale["sale_id"]
            ]
            rows.append({**sale, "items": items})
        return rows

    def product_movement_report(self, product_id: int | None = None) -> list[Record]:
        return self.stock_service.movement_history(product_id)

    # ------------------------------------------------------------------
    # Relationship queries
    # ------------------------------------------------------------------
    def products_by_category(self, category_id: int) -> list[Record]:
        if find_by_id(self.store["categories"], "category_id", category_id) is None:
            raise ValueError(f"Category ID {category_id} does not exist.")
        return [
            self._enrich_product(p)
            for p in self.store["products"]
            if p["category_id"] == category_id
        ]

    def products_by_supplier(self, supplier_id: int) -> list[Record]:
        if find_by_id(self.store["suppliers"], "supplier_id", supplier_id) is None:
            raise ValueError(f"Supplier ID {supplier_id} does not exist.")
        return [
            self._enrich_product(p)
            for p in self.store["products"]
            if p["supplier_id"] == supplier_id
        ]

    def purchases_by_supplier(self, supplier_id: int) -> list[Record]:
        if find_by_id(self.store["suppliers"], "supplier_id", supplier_id) is None:
            raise ValueError(f"Supplier ID {supplier_id} does not exist.")
        return [
            row
            for row in self.purchase_join_report()
            if row["supplier_id"] == supplier_id
        ]

    def items_in_sale(self, sale_id: int) -> list[Record]:
        if find_by_id(self.store["sales"], "sale_id", sale_id) is None:
            raise ValueError(f"Sale ID {sale_id} does not exist.")
        return [
            {**item, "product_name": self._product_name(item["product_id"])}
            for item in self.store["sale_items"]
            if item["sale_id"] == sale_id
        ]

    def transactions_for_product(self, product_id: int) -> dict[str, Any]:
        """All purchases, sales and movements that mention one product."""
        if find_by_id(self.store["products"], "product_id", product_id) is None:
            raise ValueError(f"Product ID {product_id} does not exist.")
        purchases = []
        for item in self.store["purchase_items"]:
            if item["product_id"] == product_id:
                purchase = find_by_id(
                    self.store["purchases"], "purchase_id", item["purchase_id"]
                )
                purchases.append(
                    {
                        **item,
                        "purchase_date": purchase["purchase_date"]
                        if purchase
                        else "",
                        "supplier_name": self._supplier_name(
                            purchase["supplier_id"]
                        )
                        if purchase
                        else "Unknown",
                    }
                )
        sales = []
        for item in self.store["sale_items"]:
            if item["product_id"] == product_id:
                sale = find_by_id(self.store["sales"], "sale_id", item["sale_id"])
                sales.append(
                    {
                        **item,
                        "sale_date": sale["sale_date"] if sale else "",
                        "customer_name": sale["customer_name"] if sale else "",
                    }
                )
        return {
            "product": self._enrich_product(
                find_by_id(self.store["products"], "product_id", product_id)
            ),
            "purchases": purchases,
            "sales": sales,
            "movements": self.stock_service.movement_history(product_id),
        }

    # ------------------------------------------------------------------
    # Filtering
    # ------------------------------------------------------------------
    def filter_products(
        self,
        category_id: int | None = None,
        supplier_id: int | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        status: str | None = None,
    ) -> list[Record]:
        """Filter by category, supplier, selling-price range, stock status.

        ``status`` is one of 'available' (quantity > 0), 'low' or 'out'.
        """
        results = []
        for product in self.store["products"]:
            if category_id is not None and product["category_id"] != category_id:
                continue
            if supplier_id is not None and product["supplier_id"] != supplier_id:
                continue
            if min_price is not None and product["selling_price"] < min_price:
                continue
            if max_price is not None and product["selling_price"] > max_price:
                continue
            if status == "available" and product["quantity"] <= 0:
                continue
            if status == "low" and not (
                0 < product["quantity"] <= product["reorder_level"]
            ):
                continue
            if status == "out" and product["quantity"] != 0:
                continue
            results.append(self._enrich_product(product))
        return results

    def filter_transactions(
        self,
        transaction_type: str | None = None,
        date: str | None = None,
        supplier_id: int | None = None,
        product_id: int | None = None,
    ) -> list[Record]:
        """Filter purchases/sales by type, date, supplier and product.

        ``transaction_type`` is 'purchase', 'sale' or None for both. Dates
        match the stored ISO date (YYYY-MM-DD) exactly.
        """
        rows = []
        if transaction_type in (None, "purchase"):
            for row in self.purchase_join_report():
                if date and row["purchase_date"] != date:
                    continue
                if supplier_id is not None and row["supplier_id"] != supplier_id:
                    continue
                if product_id is not None and not any(
                    item["product_id"] == product_id for item in row["items"]
                ):
                    continue
                rows.append({"type": "Purchase", **row})
        if transaction_type in (None, "sale"):
            for row in self.sale_join_report():
                if date and row["sale_date"] != date:
                    continue
                if supplier_id is not None:
                    continue  # sales have no supplier
                if product_id is not None and not any(
                    item["product_id"] == product_id for item in row["items"]
                ):
                    continue
                rows.append({"type": "Sale", **row})
        return rows

    # ------------------------------------------------------------------
    # Sorting (all use sorted() with explicit keys)
    # ------------------------------------------------------------------
    def sort_products(self, key: str, reverse: bool = False) -> list[Record]:
        keys = {
            "name": lambda p: p["product_name"].lower(),
            "selling_price": lambda p: p["selling_price"],
            "purchase_price": lambda p: p["purchase_price"],
            "quantity": lambda p: p["quantity"],
        }
        if key not in keys:
            raise ValueError(f"Unknown product sort key: {key}")
        enriched = [self._enrich_product(p) for p in self.store["products"]]
        return sorted(enriched, key=keys[key], reverse=reverse)

    def sort_purchases_by_date(self, reverse: bool = False) -> list[Record]:
        return sorted(
            self.purchase_join_report(),
            key=lambda p: (p["purchase_date"], p["purchase_id"]),
            reverse=reverse,
        )

    def sort_sales(self, key: str = "date", reverse: bool = False) -> list[Record]:
        keys = {
            "date": lambda s: (s["sale_date"], s["sale_id"]),
            "total_amount": lambda s: s["total_amount"],
        }
        if key not in keys:
            raise ValueError(f"Unknown sale sort key: {key}")
        return sorted(self.sale_join_report(), key=keys[key], reverse=reverse)

    # ------------------------------------------------------------------
    # Reports and analytics
    # ------------------------------------------------------------------
    def inventory_report(self) -> dict[str, Any]:
        products = self.store["products"]
        priced = sorted(products, key=lambda p: p["selling_price"])
        return {
            "total_products": len(products),
            "total_categories": len(self.store["categories"]),
            "total_stock_quantity": sum(p["quantity"] for p in products),
            "inventory_purchase_value": round(
                sum(p["quantity"] * p["purchase_price"] for p in products), 2
            ),
            "potential_selling_value": round(
                sum(p["quantity"] * p["selling_price"] for p in products), 2
            ),
            "low_stock": [
                self._enrich_product(p)
                for p in self.stock_service.low_stock_products()
            ],
            "out_of_stock": [
                self._enrich_product(p)
                for p in self.stock_service.out_of_stock_products()
            ],
            "highest_priced": self._enrich_product(priced[-1]) if priced else None,
            "lowest_priced": self._enrich_product(priced[0]) if priced else None,
        }

    def supplier_report(self) -> dict[str, Any]:
        products_per_supplier = Counter(
            p["supplier_id"] for p in self.store["products"]
        )
        completed = [p for p in self.store["purchases"]
                     if p.get("status", "Completed") == "Completed"]
        purchases_per_supplier = Counter(p["supplier_id"] for p in completed)
        purchase_value = defaultdict(float)
        for purchase in completed:
            purchase_value[purchase["supplier_id"]] += purchase["total_amount"]

        rows = []
        for supplier in sorted(
            self.store["suppliers"], key=lambda s: s["supplier_id"]
        ):
            sid = supplier["supplier_id"]
            rows.append(
                {
                    "supplier_id": sid,
                    "supplier_name": supplier["supplier_name"],
                    "product_count": products_per_supplier.get(sid, 0),
                    "purchase_count": purchases_per_supplier.get(sid, 0),
                    "total_purchase_value": round(purchase_value.get(sid, 0.0), 2),
                }
            )
        highest = max(rows, key=lambda r: r["total_purchase_value"], default=None)
        return {
            "total_suppliers": len(self.store["suppliers"]),
            "suppliers": rows,
            "highest_purchase_value_supplier": highest,
        }

    def sales_report(self) -> dict[str, Any]:
        sales = self.store["sales"]
        sold_counter = Counter()
        for item in self.store["sale_items"]:
            sold_counter[item["product_id"]] += item["quantity"]

        best_selling = None
        if sold_counter:
            product_id, quantity = sold_counter.most_common(1)[0]
            best_selling = {
                "product_id": product_id,
                "product_name": self._product_name(product_id),
                "quantity_sold": quantity,
            }

        by_date = defaultdict(lambda: {"transactions": 0, "revenue": 0.0})
        for sale in sales:
            by_date[sale["sale_date"]]["transactions"] += 1
            by_date[sale["sale_date"]]["revenue"] += sale["total_amount"]

        highest_sale = max(sales, key=lambda s: s["total_amount"], default=None)
        return {
            "total_transactions": len(sales),
            "total_revenue": round(sum(s["total_amount"] for s in sales), 2),
            "total_products_sold": sum(sold_counter.values()),
            "best_selling_product": best_selling,
            "highest_value_sale": highest_sale,
            "sales_by_date": [
                {
                    "sale_date": date,
                    "transactions": values["transactions"],
                    "revenue": round(values["revenue"], 2),
                }
                for date, values in sorted(by_date.items())
            ],
        }

    def profit_report(self) -> dict[str, Any]:
        """Revenue, cost and profit per sale and in total.

        New sale items carry unit_cost from sale time (exact). Old
        items without it use the product's current purchase price and
        are flagged estimated, per item, per sale and in the totals.
        """
        rows = []
        for sale in sorted(self.store["sales"], key=lambda x: x["sale_id"]):
            items = []
            for item in self.store["sale_items"]:
                if item["sale_id"] != sale["sale_id"]:
                    continue
                estimated = item.get("unit_cost") is None
                if estimated:
                    product = find_by_id(
                        self.store["products"], "product_id", item["product_id"])
                    unit_cost = product["purchase_price"] if product else 0.0
                else:
                    unit_cost = item["unit_cost"]
                revenue = round(item["quantity"] * item["unit_price"], 2)
                cost = round(item["quantity"] * unit_cost, 2)
                items.append({
                    **item,
                    "product_name": self._product_name(item["product_id"]),
                    "unit_cost_used": unit_cost,
                    "revenue": revenue,
                    "cost": cost,
                    "profit": round(revenue - cost, 2),
                    "estimated": estimated,
                })
            rows.append({
                **sale,
                "items": items,
                "revenue": round(sum(i["revenue"] for i in items), 2),
                "cost": round(sum(i["cost"] for i in items), 2),
                "profit": round(sum(i["profit"] for i in items), 2),
                "estimated": any(i["estimated"] for i in items),
            })
        exact = [i for r in rows for i in r["items"] if not i["estimated"]]
        est = [i for r in rows for i in r["items"] if i["estimated"]]
        return {
            "sales": rows,
            "total_revenue": round(sum(r["revenue"] for r in rows), 2),
            "total_cost": round(sum(r["cost"] for r in rows), 2),
            "total_profit": round(sum(r["profit"] for r in rows), 2),
            "exact_profit": round(sum(i["profit"] for i in exact), 2),
            "estimated_profit": round(sum(i["profit"] for i in est), 2),
            "has_estimated": bool(est),
        }

    def purchase_report(self) -> dict[str, Any]:
        # Totals count Completed purchases only; Pending/Cancelled
        # purchases have not (or will not) brought stock in.
        purchases = [p for p in self.store["purchases"]
                     if p.get("status", "Completed") == "Completed"]
        completed_ids = {p["purchase_id"] for p in purchases}
        purchased_counter = Counter()
        for item in self.store["purchase_items"]:
            if item["purchase_id"] not in completed_ids:
                continue
            purchased_counter[item["product_id"]] += item["quantity"]

        most_frequent = None
        if purchased_counter:
            product_id, quantity = purchased_counter.most_common(1)[0]
            most_frequent = {
                "product_id": product_id,
                "product_name": self._product_name(product_id),
                "quantity_purchased": quantity,
            }

        by_supplier = defaultdict(lambda: {"transactions": 0, "expenditure": 0.0})
        for purchase in purchases:
            entry = by_supplier[purchase["supplier_id"]]
            entry["transactions"] += 1
            entry["expenditure"] += purchase["total_amount"]

        return {
            "total_transactions": len(purchases),
            "total_expenditure": round(
                sum(p["total_amount"] for p in purchases), 2
            ),
            "most_frequently_purchased": most_frequent,
            "purchases_by_supplier": [
                {
                    "supplier_id": supplier_id,
                    "supplier_name": self._supplier_name(supplier_id),
                    "transactions": values["transactions"],
                    "expenditure": round(values["expenditure"], 2),
                }
                for supplier_id, values in sorted(by_supplier.items())
            ],
        }

    # ------------------------------------------------------------------
    # Dashboard, global search and extra analytics
    # ------------------------------------------------------------------
    def dashboard_stats(self) -> dict[str, Any]:
        """Quick numbers shown in the main-menu dashboard header."""
        inventory = self.inventory_report()
        return {
            "total_products": inventory["total_products"],
            "total_categories": inventory["total_categories"],
            "total_suppliers": len(self.store["suppliers"]),
            "total_stock_quantity": inventory["total_stock_quantity"],
            "stock_value": inventory["inventory_purchase_value"],
            "potential_selling_value": inventory["potential_selling_value"],
            "low_stock_count": len(inventory["low_stock"]),
            "out_of_stock_count": len(inventory["out_of_stock"]),
            "total_sales_revenue": round(
                sum(s["total_amount"] for s in self.store["sales"]), 2
            ),
            "total_purchases": sum(1 for p in self.store["purchases"]
                                   if p.get("status", "Completed") == "Completed"),
            "total_sales": len(self.store["sales"]),
        }

    def global_search(self, keyword: str) -> dict[str, list[dict[str, Any]]]:
        """Search products, categories and suppliers with one keyword.

        Matching is case-insensitive and partial. Products also match on
        their category or supplier name, so searching "Electronics" or a
        supplier name finds the related products too.
        """
        needle = str(keyword).strip().lower()
        if not needle:
            raise ValueError("Enter a keyword to search for.")

        def matches(*values: Any) -> bool:
            return any(needle in str(value).lower() for value in values)

        categories = [
            dict(c) for c in self.store["categories"]
            if matches(c["category_id"], c["category_name"], c["description"])
        ]
        suppliers = [
            dict(s) for s in self.store["suppliers"]
            if matches(
                s["supplier_id"], s["supplier_name"], s["contact_person"],
                s["phone"], s["email"], s["address"],
            )
        ]
        products = [
            row for row in self.product_category_supplier_report()
            if matches(
                row["product_id"], row["product_name"],
                row["category_name"], row["supplier_name"],
            )
        ]
        return {
            "categories": categories,
            "suppliers": suppliers,
            "products": products,
        }

    def category_summary(self) -> list[dict[str, Any]]:
        """Per-category product count, stock quantity and stock value."""
        rows = []
        for category in sorted(
            self.store["categories"], key=lambda c: c["category_id"]
        ):
            products = [
                p for p in self.store["products"]
                if p["category_id"] == category["category_id"]
            ]
            rows.append(
                {
                    "category_id": category["category_id"],
                    "category_name": category["category_name"],
                    "product_count": len(products),
                    "stock_quantity": sum(p["quantity"] for p in products),
                    "stock_value": round(
                        sum(p["quantity"] * p["purchase_price"] for p in products), 2
                    ),
                    "potential_revenue": round(
                        sum(p["quantity"] * p["selling_price"] for p in products), 2
                    ),
                    "low_stock_count": sum(
                        1 for p in products
                        if 0 < p["quantity"] <= p["reorder_level"]
                    ),
                    "out_of_stock_count": sum(
                        1 for p in products if p["quantity"] == 0
                    ),
                }
            )
        return rows

    def top_selling_products(self, limit: int = 5) -> list[dict[str, Any]]:
        """Best sellers by quantity sold, with revenue per product."""
        quantity = Counter()
        revenue: dict[int, float] = defaultdict(float)
        for item in self.store["sale_items"]:
            quantity[item["product_id"]] += item["quantity"]
            revenue[item["product_id"]] += item["subtotal"]
        rows = [
            {
                "product_id": product_id,
                "product_name": self._product_name(product_id),
                "quantity_sold": qty,
                "revenue": round(revenue[product_id], 2),
            }
            for product_id, qty in quantity.items()
        ]
        rows.sort(key=lambda r: (-r["quantity_sold"], r["product_name"].lower()))
        return rows[:limit]

    def top_products_by_stock_value(self, limit: int = 5) -> list[dict[str, Any]]:
        """Products holding the most stock value (quantity x cost)."""
        rows = self.product_category_supplier_report()
        rows.sort(key=lambda r: (-r["stock_value"], r["product_name"].lower()))
        return rows[:limit]
