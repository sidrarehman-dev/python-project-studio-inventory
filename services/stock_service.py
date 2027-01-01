"""Stock viewing, manual adjustment and movement history.

Every stock change in the system is recorded here as a Stock Movement, so
the movement history is a complete audit trail.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from models.stock_movement import StockMovement
from services.data_service import find_by_id, next_id, atomic
from services.product_service import stock_status

if TYPE_CHECKING:
    from services.data_service import DataService

# A stored record is a plain dict (as produced by a model's to_dict());
# the store maps each entity name to its list of records.
Record = dict[str, Any]
Store = dict[str, list[Record]]


class StockService:
    """Record stock movements and report on current stock levels.

    Adjustments are persisted through ``data_service`` before returning;
    ``record_movement`` only appends the audit record, leaving saving
    (and the quantity change itself) to its caller. Records are
    returned as plain dicts, matching the stored format.
    """

    def __init__(self, store: Store, data_service: DataService) -> None:
        """Bind the service to the in-memory store and its saver."""
        self.store = store
        self.data_service = data_service

    # ------------------------------------------------------------------
    def record_movement(
        self,
        product_id: int,
        movement_type: str,
        quantity: int,
        reference_id: int = 0,
        remarks: str = "",
    ) -> Record:
        """Append a movement record (does not change product quantity).

        ``quantity`` is the signed change (positive for IN, negative
        for OUT). Returns the stored movement record; the caller is
        responsible for saving the store.
        """
        movement = StockMovement(
            movement_id=next_id(self.store["stock_movements"], "movement_id"),
            product_id=product_id,
            movement_type=movement_type,
            quantity=quantity,
            reference_id=reference_id,
            remarks=remarks,
        )
        self.store["stock_movements"].append(movement.to_dict())
        return movement.to_dict()

    def view_stock(self) -> list[Record]:
        """Return one row per product (sorted by ID) with stock status."""
        rows = []
        for product in sorted(self.store["products"], key=lambda p: p["product_id"]):
            rows.append(
                {
                    "product_id": product["product_id"],
                    "product_name": product["product_name"],
                    "quantity": product["quantity"],
                    "reorder_level": product["reorder_level"],
                    "stock_status": stock_status(
                        product["quantity"], product["reorder_level"]
                    ),
                }
            )
        return rows

    @atomic
    def adjust_stock(
        self, product_id: int, new_quantity: int, reason: str
    ) -> Record:
        """Set a product's quantity manually, recording the difference.

        Returns the ADJUSTMENT movement record. Raises ValueError if
        the product does not exist, the new quantity is negative or
        unchanged, or no reason is given.
        """
        product = find_by_id(self.store["products"], "product_id", product_id)
        if product is None:
            raise ValueError(f"Product ID {product_id} does not exist.")
        new_quantity = int(new_quantity)
        if new_quantity < 0:
            raise ValueError("Stock quantity cannot be negative.")
        reason = str(reason).strip()
        if not reason:
            raise ValueError("A reason is required for a stock adjustment.")
        difference = new_quantity - product["quantity"]
        if difference == 0:
            raise ValueError("New quantity is the same as the current quantity.")
        product["quantity"] = new_quantity
        movement = self.record_movement(
            product_id, "ADJUSTMENT", difference, reference_id=0, remarks=reason
        )
        self.data_service.save_all(self.store)
        return movement

    def movement_history(self, product_id: int | None = None) -> list[Record]:
        """Return movement rows sorted by ID, each with product_name added.

        With ``product_id`` given, only that product's movements are
        returned; raises ValueError if the product does not exist.
        """
        movements = self.store["stock_movements"]
        if product_id is not None:
            if find_by_id(self.store["products"], "product_id", product_id) is None:
                raise ValueError(f"Product ID {product_id} does not exist.")
            movements = [m for m in movements if m["product_id"] == product_id]
        # Join-like enrichment: attach the product name for display.
        rows = []
        for movement in sorted(movements, key=lambda m: m["movement_id"]):
            product = find_by_id(
                self.store["products"], "product_id", movement["product_id"]
            )
            row = dict(movement)
            row["product_name"] = product["product_name"] if product else "Unknown"
            rows.append(row)
        return rows

    def low_stock_products(self) -> list[Record]:
        """Quantity above zero but at or below the reorder level."""
        return [
            product
            for product in self.store["products"]
            if 0 < product["quantity"] <= product["reorder_level"]
        ]

    def out_of_stock_products(self) -> list[Record]:
        """Return products whose quantity is zero."""
        return [p for p in self.store["products"] if p["quantity"] == 0]
