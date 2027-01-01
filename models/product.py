"""Product entity.

Fields: product_id (PK), product_name, category_id (FK), supplier_id (FK),
purchase_price, selling_price, quantity, reorder_level, created_at.

Only the category/supplier IDs are stored here; their names are looked up
from the related records when needed (no duplicated details).
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any


@dataclass
class Product:
    """A stocked product.

    Attributes:
        product_id: Unique positive identifier (primary key).
        product_name: Non-empty display name (stored stripped).
        category_id: ID of the category this product belongs to.
        supplier_id: ID of the supplier this product is bought from.
        purchase_price: Non-negative cost price per unit.
        selling_price: Non-negative sale price per unit.
        quantity: Non-negative number of units currently in stock.
        reorder_level: Non-negative threshold for the low-stock warning.
        created_at: ISO date the product was added; today when omitted.
    """

    product_id: int
    product_name: str
    category_id: int
    supplier_id: int
    purchase_price: float
    selling_price: float
    quantity: int = 0
    reorder_level: int = 0
    created_at: str = ""

    def __post_init__(self) -> None:
        """Validate and normalise every field (see class attributes)."""
        if not isinstance(self.product_id, int) or self.product_id <= 0:
            raise ValueError("Product ID must be a positive whole number.")
        self.product_name = str(self.product_name).strip()
        if not self.product_name:
            raise ValueError("Product name cannot be empty.")
        if int(self.category_id) <= 0:
            raise ValueError("Category ID must be a positive whole number.")
        if int(self.supplier_id) <= 0:
            raise ValueError("Supplier ID must be a positive whole number.")
        self.category_id = int(self.category_id)
        self.supplier_id = int(self.supplier_id)
        self.purchase_price = float(self.purchase_price)
        self.selling_price = float(self.selling_price)
        if not math.isfinite(self.purchase_price):
            raise ValueError("Purchase price must be a finite number.")
        if not math.isfinite(self.selling_price):
            raise ValueError("Selling price must be a finite number.")
        if self.purchase_price < 0:
            raise ValueError("Purchase price cannot be negative.")
        if self.selling_price < 0:
            raise ValueError("Selling price cannot be negative.")
        self.quantity = int(self.quantity)
        self.reorder_level = int(self.reorder_level)
        if self.quantity < 0:
            raise ValueError("Quantity cannot be negative.")
        if self.reorder_level < 0:
            raise ValueError("Reorder level cannot be negative.")
        if not self.created_at:
            self.created_at = date.today().isoformat()

    @property
    def stock_status(self) -> str:
        """Return 'Out of Stock', 'Low Stock' or 'In Stock'."""
        if self.quantity == 0:
            return "Out of Stock"
        if self.quantity <= self.reorder_level:
            return "Low Stock"
        return "In Stock"

    def to_dict(self) -> dict[str, Any]:
        """Return this product as a plain dict, ready for JSON storage."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Product:
        """Build (and validate) a product from a stored dict."""
        return cls(
            product_id=int(data["product_id"]),
            product_name=data["product_name"],
            category_id=int(data["category_id"]),
            supplier_id=int(data["supplier_id"]),
            purchase_price=float(data["purchase_price"]),
            selling_price=float(data["selling_price"]),
            quantity=int(data.get("quantity", 0)),
            reorder_level=int(data.get("reorder_level", 0)),
            created_at=data.get("created_at", ""),
        )
