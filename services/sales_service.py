"""Sales management.

Stock is checked for every item before a sale is prepared, and quantities
are deducted only when the sale is confirmed. Confirming also creates OUT
stock movements and returns the data needed to print a receipt.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from models.sale import Sale, SaleItem
from services.data_service import find_by_id, next_id, atomic
from services.stock_service import StockService

if TYPE_CHECKING:
    from services.data_service import DataService

# A stored record is a plain dict (as produced by a model's to_dict());
# the store maps each entity name to its list of records.
Record = dict[str, Any]
Store = dict[str, list[Record]]


class SalesService:
    """Build, confirm and list sales in the shared store.

    Confirming a sale deducts stock, records an OUT movement per item
    and persists everything through ``data_service``. Records are
    returned as plain dicts, matching the stored format.
    """

    def __init__(self, store: Store, data_service: DataService) -> None:
        """Bind the service to the in-memory store and its saver."""
        self.store = store
        self.data_service = data_service
        self.stock_service = StockService(store, data_service)

    # ------------------------------------------------------------------
    def prepare_sale(
        self, customer_name: str, items: list[Record]
    ) -> tuple[Record, list[Record]]:
        """Validate a sale (including stock) without changing anything.

        ``items`` is a list of dicts with product_id and quantity; the unit
        price is taken from the product's selling_price. Repeated products
        are combined so the stock check sees the full requested quantity.
        Returns (sale_dict, item_dicts).
        """
        if not str(customer_name).strip():
            raise ValueError("Customer name cannot be empty.")
        if not items:
            raise ValueError("A sale must contain at least one item.")

        combined = {}
        for entry in items:
            product_id = int(entry["product_id"])
            quantity = int(entry["quantity"])
            if quantity <= 0:
                raise ValueError("Sale quantity must be greater than zero.")
            combined[product_id] = combined.get(product_id, 0) + quantity

        sale_id = next_id(self.store["sales"], "sale_id")
        item_id = next_id(self.store["sale_items"], "sale_item_id")
        prepared_items = []
        total = 0.0
        for product_id, quantity in combined.items():
            product = find_by_id(self.store["products"], "product_id", product_id)
            if product is None:
                raise ValueError(f"Product ID {product_id} does not exist.")
            if quantity > product["quantity"]:
                raise ValueError(
                    f"Insufficient stock for '{product['product_name']}': "
                    f"requested {quantity}, available {product['quantity']}."
                )
            item = SaleItem(
                sale_item_id=item_id,
                sale_id=sale_id,
                product_id=product_id,
                quantity=quantity,
                unit_price=product["selling_price"],
                unit_cost=product["purchase_price"],
            )
            prepared_items.append(item.to_dict())
            total += item.subtotal
            item_id += 1

        sale = Sale(
            sale_id=sale_id,
            customer_name=customer_name,
            total_amount=round(total, 2),
        )
        return sale.to_dict(), prepared_items

    @atomic
    def confirm_sale(self, sale: Record, items: list[Record]) -> Record:
        """Apply a prepared sale: save records, deduct stock, log OUT.

        ``sale`` and ``items`` are the dicts returned by
        ``prepare_sale``; stock is re-checked first in case it changed
        since preparation. Returns the stored sale record.
        """
        # Re-check stock at confirmation time in case it changed.
        for item in items:
            product = find_by_id(
                self.store["products"], "product_id", item["product_id"]
            )
            if item["quantity"] > product["quantity"]:
                raise ValueError(
                    f"Insufficient stock for '{product['product_name']}': "
                    f"requested {item['quantity']}, "
                    f"available {product['quantity']}."
                )
        self.store["sales"].append(sale)
        self.store["sale_items"].extend(items)
        for item in items:
            product = find_by_id(
                self.store["products"], "product_id", item["product_id"]
            )
            product["quantity"] -= item["quantity"]
            self.stock_service.record_movement(
                product_id=item["product_id"],
                movement_type="OUT",
                quantity=-item["quantity"],
                reference_id=sale["sale_id"],
                remarks=f"Sale #{sale['sale_id']} to {sale['customer_name']}",
            )
        self.data_service.save_all(self.store)
        return sale

    def create_sale(self, customer_name: str, items: list[Record]) -> Record:
        """Convenience wrapper: prepare and immediately confirm."""
        sale, prepared_items = self.prepare_sale(customer_name, items)
        return self.confirm_sale(sale, prepared_items)

    # ------------------------------------------------------------------
    def list_sales(self) -> list[Record]:
        """Return all sales, sorted by ID."""
        return sorted(self.store["sales"], key=lambda s: s["sale_id"])

    def sale_items(self, sale_id: int) -> list[Record]:
        """Return the item records belonging to one sale."""
        return [item for item in self.store["sale_items"] if item["sale_id"] == sale_id]

    def sale_history(self) -> list[Record]:
        """Join-like rows: sale + item details with product names.

        Each item gains its ``product_name`` (or "Unknown" if the
        product no longer exists).
        """
        rows = []
        for sale in self.list_sales():
            items = []
            for item in self.sale_items(sale["sale_id"]):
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
            rows.append({**sale, "items": items})
        return rows

    def receipt(self, sale_id: int) -> Record:
        """Return one sale with named items, ready to display as a receipt.

        Raises ValueError if the sale does not exist.
        """
        for row in self.sale_history():
            if row["sale_id"] == sale_id:
                return row
        raise ValueError(f"Sale ID {sale_id} does not exist.")
