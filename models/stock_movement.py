"""Stock Movement entity.

Fields: movement_id (PK), product_id (FK), movement_type
(IN / OUT / ADJUSTMENT), quantity, reference_id, movement_date, remarks.

Every stock change (purchase, sale or manual adjustment) creates one of
these records, giving a complete audit history. ``quantity`` is stored as a
signed change: positive for IN, negative for OUT, and the signed difference
for ADJUSTMENT.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

MOVEMENT_TYPES: tuple[str, ...] = ("IN", "OUT", "ADJUSTMENT")


@dataclass
class StockMovement:
    """One recorded change to a product's stock level.

    Attributes:
        movement_id: Unique identifier (primary key).
        product_id: ID of the product whose stock changed.
        movement_type: One of ``MOVEMENT_TYPES`` (stored upper-case).
        quantity: Signed, non-zero change in units.
        reference_id: ID of the related purchase/sale, or 0 if none.
        movement_date: ISO date of the change; today when omitted.
        remarks: Optional note explaining the change (stored stripped).
    """

    movement_id: int
    product_id: int
    movement_type: str
    quantity: int
    reference_id: int = 0
    movement_date: str = ""
    remarks: str = ""

    def __post_init__(self) -> None:
        """Validate the type/quantity and normalise every field."""
        self.movement_id = int(self.movement_id)
        self.product_id = int(self.product_id)
        self.movement_type = str(self.movement_type).strip().upper()
        if self.movement_type not in MOVEMENT_TYPES:
            raise ValueError(
                "Movement type must be one of: " + ", ".join(MOVEMENT_TYPES)
            )
        self.quantity = int(self.quantity)
        if self.quantity == 0:
            raise ValueError("Movement quantity cannot be zero.")
        self.reference_id = int(self.reference_id or 0)
        if not self.movement_date:
            self.movement_date = date.today().isoformat()
        self.remarks = str(self.remarks).strip()

    def to_dict(self) -> dict[str, Any]:
        """Return this movement as a plain dict, ready for JSON storage."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> StockMovement:
        """Build (and validate) a stock movement from a stored dict."""
        return cls(
            movement_id=int(data["movement_id"]),
            product_id=int(data["product_id"]),
            movement_type=data["movement_type"],
            quantity=int(data["quantity"]),
            reference_id=int(data.get("reference_id", 0)),
            movement_date=data.get("movement_date", ""),
            remarks=data.get("remarks", ""),
        )
