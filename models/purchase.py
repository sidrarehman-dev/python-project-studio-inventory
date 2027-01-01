"""Purchase and Purchase Item entities.

Purchases: purchase_id (PK), supplier_id (FK), purchase_date,
total_amount, status.
Purchase Items: purchase_item_id (PK), purchase_id (FK), product_id (FK),
quantity, unit_cost, subtotal.

Purchases and Products have a many-to-many relationship, resolved through
Purchase Items.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

VALID_STATUSES: tuple[str, ...] = ("Completed", "Pending", "Cancelled")


@dataclass
class Purchase:
    """Stock bought from one supplier in a single order.

    Attributes:
        purchase_id: Unique positive identifier (primary key).
        supplier_id: ID of the supplier the stock was bought from.
        purchase_date: ISO date of the purchase; today when omitted.
        total_amount: Non-negative order total, rounded to 2 decimals.
        status: One of ``VALID_STATUSES``.
    """

    purchase_id: int
    supplier_id: int
    purchase_date: str = ""
    total_amount: float = 0.0
    status: str = "Completed"

    def __post_init__(self) -> None:
        """Validate and normalise every field (see class attributes)."""
        if int(self.purchase_id) <= 0:
            raise ValueError("Purchase ID must be a positive whole number.")
        if int(self.supplier_id) <= 0:
            raise ValueError("Supplier ID must be a positive whole number.")
        self.purchase_id = int(self.purchase_id)
        self.supplier_id = int(self.supplier_id)
        if not self.purchase_date:
            self.purchase_date = date.today().isoformat()
        if not math.isfinite(float(self.total_amount)):
            raise ValueError("Purchase total must be a finite number.")
        self.total_amount = round(float(self.total_amount), 2)
        if self.total_amount < 0:
            raise ValueError("Purchase total cannot be negative.")
        if self.status not in VALID_STATUSES:
            raise ValueError(
                "Purchase status must be one of: " + ", ".join(VALID_STATUSES)
            )

    def to_dict(self) -> dict[str, Any]:
        """Return this purchase as a plain dict, ready for JSON storage."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Purchase:
        """Build (and validate) a purchase from a stored dict."""
        return cls(
            purchase_id=int(data["purchase_id"]),
            supplier_id=int(data["supplier_id"]),
            purchase_date=data.get("purchase_date", ""),
            total_amount=float(data.get("total_amount", 0)),
            status=data.get("status", "Completed"),
        )


@dataclass
class PurchaseItem:
    """One product line within a purchase.

    Attributes:
        purchase_item_id: Unique identifier (primary key).
        purchase_id: ID of the purchase this line belongs to.
        product_id: ID of the product bought.
        quantity: Number of units bought; must be greater than zero.
        unit_cost: Non-negative cost per unit.
        subtotal: ``quantity * unit_cost`` rounded to 2 decimals; always
            derived in ``__post_init__``, whatever value is passed in.
    """

    purchase_item_id: int
    purchase_id: int
    product_id: int
    quantity: int
    unit_cost: float
    subtotal: float = 0.0

    def __post_init__(self) -> None:
        """Validate quantity/cost and derive the subtotal."""
        self.purchase_item_id = int(self.purchase_item_id)
        self.purchase_id = int(self.purchase_id)
        self.product_id = int(self.product_id)
        self.quantity = int(self.quantity)
        self.unit_cost = float(self.unit_cost)
        if self.quantity <= 0:
            raise ValueError("Purchase quantity must be greater than zero.")
        if not math.isfinite(self.unit_cost):
            raise ValueError("Unit cost must be a finite number.")
        if self.unit_cost < 0:
            raise ValueError("Unit cost cannot be negative.")
        # Subtotal is always derived, so it can never disagree with
        # quantity * unit_cost.
        self.subtotal = round(self.quantity * self.unit_cost, 2)

    def to_dict(self) -> dict[str, Any]:
        """Return this item as a plain dict, ready for JSON storage."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PurchaseItem:
        """Build (and validate) a purchase item from a stored dict."""
        return cls(
            purchase_item_id=int(data["purchase_item_id"]),
            purchase_id=int(data["purchase_id"]),
            product_id=int(data["product_id"]),
            quantity=int(data["quantity"]),
            unit_cost=float(data["unit_cost"]),
            subtotal=float(data.get("subtotal", 0)),
        )
