"""Supplier entity.

Fields: supplier_id (PK), supplier_name, contact_person, phone, email,
address.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

EMAIL_PATTERN: re.Pattern[str] = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass
class Supplier:
    """A supplier that products are purchased from.

    Attributes:
        supplier_id: Unique positive identifier (primary key).
        supplier_name: Non-empty display name (stored stripped).
        contact_person: Optional contact name (stored stripped).
        phone: Optional phone number (stored stripped).
        email: Optional email address; validated when given.
        address: Optional postal address (stored stripped).
    """

    supplier_id: int
    supplier_name: str
    contact_person: str = ""
    phone: str = ""
    email: str = ""
    address: str = ""

    def __post_init__(self) -> None:
        """Validate the ID, name and email, and strip text fields."""
        if not isinstance(self.supplier_id, int) or self.supplier_id <= 0:
            raise ValueError("Supplier ID must be a positive whole number.")
        self.supplier_name = str(self.supplier_name).strip()
        if not self.supplier_name:
            raise ValueError("Supplier name cannot be empty.")
        for field in ("contact_person", "phone", "email", "address"):
            setattr(self, field, str(getattr(self, field)).strip())
        if self.email and not EMAIL_PATTERN.match(self.email):
            raise ValueError("Supplier email is not in a valid format.")

    def to_dict(self) -> dict[str, Any]:
        """Return this supplier as a plain dict, ready for JSON storage."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Supplier:
        """Build (and validate) a supplier from a stored dict."""
        return cls(
            supplier_id=int(data["supplier_id"]),
            supplier_name=data["supplier_name"],
            contact_person=data.get("contact_person", ""),
            phone=data.get("phone", ""),
            email=data.get("email", ""),
            address=data.get("address", ""),
        )
