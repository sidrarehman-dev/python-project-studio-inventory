"""Purchase management.

A purchase is built from a list of items first and only applied (stock
increased, IN movements recorded, records saved) when it is confirmed, so
an abandoned or invalid purchase never changes stock.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from models.purchase import Purchase, PurchaseItem
from services.data_service import find_by_id, next_id, atomic
from services.stock_service import StockService

if TYPE_CHECKING:
    from services.data_service import DataService

# A stored record is a plain dict (as produced by a model's to_dict());
# the store maps each entity name to its list of records.
Record = dict[str, Any]
Store = dict[str, list[Record]]


class PurchaseService:
    """Build, confirm and list purchases in the shared store.

    Confirming a purchase increases stock, records an IN movement per
    item and persists everything through ``data_service``. Records are
    returned as plain dicts, matching the stored format.
    """

    def __init__(self, store: Store, data_service: DataService) -> None:
        """Bind the service to the in-memory store and its saver."""
        self.store = store
        self.data_service = data_service
        self.stock_service = StockService(store, data_service)

    # ------------------------------------------------------------------
    def prepare_purchase(
        self, supplier_id: int, items: list[Record], status: str = "Completed"
    ) -> tuple[Record, list[Record]]:
        """Validate a purchase and return (purchase_dict, item_dicts).

        ``items`` is a list of dicts with product_id, quantity and
        unit_cost. Nothing is saved or changed at this stage.
        """
        if find_by_id(self.store["suppliers"], "supplier_id", supplier_id) is None:
            raise ValueError(f"Supplier ID {supplier_id} does not exist.")
        if not items:
            raise ValueError("A purchase must contain at least one item.")

        purchase_id = next_id(self.store["purchases"], "purchase_id")
        item_id = next_id(self.store["purchase_items"], "purchase_item_id")
        prepared_items = []
        total = 0.0
        for entry in items:
            product = find_by_id(
                self.store["products"], "product_id", int(entry["product_id"])
            )
            if product is None:
                raise ValueError(f"Product ID {entry['product_id']} does not exist.")
            item = PurchaseItem(
                purchase_item_id=item_id,
                purchase_id=purchase_id,
                product_id=product["product_id"],
                quantity=int(entry["quantity"]),
                unit_cost=float(entry["unit_cost"]),
            )
            prepared_items.append(item.to_dict())
            total += item.subtotal
            item_id += 1

        purchase = Purchase(
            purchase_id=purchase_id,
            supplier_id=supplier_id,
            total_amount=round(total, 2),
            status=status,
        )
        return purchase.to_dict(), prepared_items

    @atomic
    def confirm_purchase(self, purchase: Record, items: list[Record]) -> Record:
        """Apply a prepared purchase: save records, increase stock, log IN.

        ``purchase`` and ``items`` are the dicts returned by
        ``prepare_purchase``. Returns the stored purchase record.
        """
        if purchase.get("status") == "Cancelled":
            raise ValueError("A cancelled purchase cannot be confirmed.")
        self.store["purchases"].append(purchase)
        self.store["purchase_items"].extend(items)
        if purchase.get("status") == "Pending":
            # Pending: record only, stock and movements untouched.
            self.data_service.save_all(self.store)
            return purchase
        self._apply_stock(purchase, items)
        self.data_service.save_all(self.store)
        return purchase

    def _apply_stock(self, purchase: Record, items: list[Record]) -> None:
        """Increase stock and log IN movements (Completed purchases)."""
        for item in items:
            product = find_by_id(
                self.store["products"], "product_id", item["product_id"]
            )
            product["quantity"] += item["quantity"]
            self.stock_service.record_movement(
                product_id=item["product_id"],
                movement_type="IN",
                quantity=item["quantity"],
                reference_id=purchase["purchase_id"],
                remarks=f"Purchase #{purchase['purchase_id']}",
            )

    @atomic
    def complete_purchase(self, purchase_id: int) -> Record:
        """Complete a Pending purchase: stock increases exactly once."""
        purchase = find_by_id(self.store["purchases"], "purchase_id", purchase_id)
        if purchase is None:
            raise ValueError(f"Purchase ID {purchase_id} does not exist.")
        if purchase["status"] != "Pending":
            raise ValueError(
                f"Only a Pending purchase can be completed; "
                f"purchase #{purchase_id} is {purchase['status']}."
            )
        items = self.purchase_items(purchase_id)
        if not items:
            raise ValueError(f"Purchase #{purchase_id} has no items.")
        for item in items:
            if find_by_id(self.store["products"], "product_id",
                          item["product_id"]) is None:
                raise ValueError(f"Product ID {item['product_id']} does not exist.")
        purchase["status"] = "Completed"
        self._apply_stock(purchase, items)
        self.data_service.save_all(self.store)
        return purchase

    @atomic
    def cancel_purchase(self, purchase_id: int) -> Record:
        """Cancel a Pending purchase; stock is never changed."""
        purchase = find_by_id(self.store["purchases"], "purchase_id", purchase_id)
        if purchase is None:
            raise ValueError(f"Purchase ID {purchase_id} does not exist.")
        if purchase["status"] != "Pending":
            raise ValueError(
                f"Only a Pending purchase can be cancelled; "
                f"purchase #{purchase_id} is {purchase['status']}."
            )
        purchase["status"] = "Cancelled"
        self.data_service.save_all(self.store)
        return purchase

    def create_purchase(
        self, supplier_id: int, items: list[Record], status: str = "Completed"
    ) -> Record:
        """Convenience wrapper: prepare and immediately confirm.

        With status="Pending" the purchase is recorded without
        changing stock until complete_purchase() is called.
        """
        purchase, prepared_items = self.prepare_purchase(supplier_id, items, status)
        return self.confirm_purchase(purchase, prepared_items)

    # ------------------------------------------------------------------
    def list_purchases(self) -> list[Record]:
        """Return all purchases, sorted by ID."""
        return sorted(self.store["purchases"], key=lambda p: p["purchase_id"])

    def purchase_items(self, purchase_id: int) -> list[Record]:
        """Return the item records belonging to one purchase."""
        return [
            item
            for item in self.store["purchase_items"]
            if item["purchase_id"] == purchase_id
        ]

    def purchase_history(self) -> list[Record]:
        """Join-like rows: purchase + supplier name + item details.

        Each item also gains its ``product_name`` (or "Unknown" if the
        product no longer exists), as does the purchase's
        ``supplier_name``.
        """
        rows = []
        for purchase in self.list_purchases():
            supplier = find_by_id(
                self.store["suppliers"], "supplier_id", purchase["supplier_id"]
            )
            items = []
            for item in self.purchase_items(purchase["purchase_id"]):
                product = find_by_id(
                    self.store["products"], "product_id", item["product_id"]
                )
                items.append(
                    {
                        **item,
                        "product_name": product["product_name"]
                        if product
                        else "Unknown",
                    }
                )
            rows.append(
                {
                    **purchase,
                    "supplier_name": supplier["supplier_name"]
                    if supplier
                    else "Unknown",
                    "items": items,
                }
            )
        return rows
