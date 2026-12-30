"""Category entity: category_id (PK), category_name, description."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class Category:
    """A product category.

    Attributes:
        category_id: Unique positive identifier (primary key).
        category_name: Non-empty display name (stored stripped).
        description: Optional free-text description (stored stripped).
    """

    category_id: int
    category_name: str
    description: str = ""

    def __post_init__(self) -> None:
        """Validate the ID and name, and strip surrounding whitespace."""
        if not isinstance(self.category_id, int) or self.category_id <= 0:
            raise ValueError("Category ID must be a positive whole number.")
        self.category_name = str(self.category_name).strip()
        if not self.category_name:
            raise ValueError("Category name cannot be empty.")
        self.description = str(self.description).strip()

    def to_dict(self) -> dict[str, Any]:
        """Return this category as a plain dict, ready for JSON storage."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Category:
        """Build (and validate) a category from a stored dict."""
        return cls(
            category_id=int(data["category_id"]),
            category_name=data["category_name"],
            description=data.get("description", ""),
        )
