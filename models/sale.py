"""Sale and Sale Item entities.

Sales: sale_id (PK), customer_name, sale_date, total_amount.
Sale Items: sale_item_id (PK), sale_id (FK), product_id (FK), quantity,
unit_price, subtotal.

Sales and Products have a many-to-many relationship, resolved through
Sale Items.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any


@dataclass
class Sale:
    """Stock sold to one customer in a single transaction.

    Attributes:
        sale_id: Unique positive identifier (primary key).
        customer_name: Non-empty customer name (stored stripped).
        sale_date: ISO date of the sale; today when omitted.
        total_amount: Non-negative sale total, rounded to 2 decimals.
    """

    sale_id: int
    customer_name: str
    sale_date: str = ""
    total_amount: float = 0.0

    def __post_init__(self) -> None:
        """Validate and normalise every field (see class attributes)."""
        if int(self.sale_id) <= 0:
            raise ValueError("Sale ID must be a positive whole number.")
        self.sale_id = int(self.sale_id)
        self.customer_name = str(self.customer_name).strip()
        if not self.customer_name:
            raise ValueError("Customer name cannot be empty.")
        if not self.sale_date:
            self.sale_date = date.today().isoformat()
        self.total_amount = round(float(self.total_amount), 2)
        if self.total_amount < 0:
            raise ValueError("Sale total cannot be negative.")

    def to_dict(self) -> dict[str, Any]:
        """Return this sale as a plain dict, ready for JSON storage."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Sale:
        """Build (and validate) a sale from a stored dict."""
        return cls(
            sale_id=int(data["sale_id"]),
            customer_name=data["customer_name"],
            sale_date=data.get("sale_date", ""),
            total_amount=float(data.get("total_amount", 0)),
        )


@dataclass
class SaleItem:
    """One product line within a sale.

    Attributes:
        sale_item_id: Unique identifier (primary key).
        sale_id: ID of the sale this line belongs to.
        product_id: ID of the product sold.
        quantity: Number of units sold; must be greater than zero.
        unit_price: Non-negative price charged per unit.
        subtotal: ``quantity * unit_price`` rounded to 2 decimals; always
            derived in ``__post_init__``, whatever value is passed in.
    """

    sale_item_id: int
    sale_id: int
    product_id: int
    quantity: int
    unit_price: float
    subtotal: float = 0.0

    def __post_init__(self) -> None:
        """Validate quantity/price and derive the subtotal."""
        self.sale_item_id = int(self.sale_item_id)
        self.sale_id = int(self.sale_id)
        self.product_id = int(self.product_id)
        self.quantity = int(self.quantity)
        self.unit_price = float(self.unit_price)
        if self.quantity <= 0:
            raise ValueError("Sale quantity must be greater than zero.")
        if self.unit_price < 0:
            raise ValueError("Unit price cannot be negative.")
        self.subtotal = round(self.quantity * self.unit_price, 2)

    def to_dict(self) -> dict[str, Any]:
        """Return this item as a plain dict, ready for JSON storage."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SaleItem:
        """Build (and validate) a sale item from a stored dict."""
        return cls(
            sale_item_id=int(data["sale_item_id"]),
            sale_id=int(data["sale_id"]),
            product_id=int(data["product_id"]),
            quantity=int(data["quantity"]),
            unit_price=float(data["unit_price"]),
            subtotal=float(data.get("subtotal", 0)),
        )
