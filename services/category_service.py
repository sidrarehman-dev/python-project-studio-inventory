"""Category management: add, view, search, update, guarded delete."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from models.category import Category
from services.data_service import ensure_unique_id, find_by_id, atomic

if TYPE_CHECKING:
    from services.data_service import DataService

# A stored record is a plain dict (as produced by a model's to_dict());
# the store maps each entity name to its list of records.
Record = dict[str, Any]
Store = dict[str, list[Record]]


class CategoryService:
    """Create, read, update and delete categories in the shared store.

    Every change is persisted through ``data_service`` before returning.
    Records are returned as plain dicts, matching the stored format.
    """

    def __init__(self, store: Store, data_service: DataService) -> None:
        """Bind the service to the in-memory store and its saver."""
        self.store = store
        self.data_service = data_service

    @property
    def categories(self) -> list[Record]:
        """The live list of category records in the store."""
        return self.store["categories"]

    @atomic
    def add_category(
        self, category_id: int, category_name: str, description: str = ""
    ) -> Record:
        """Add a new category and return its stored record.

        Raises ValueError if the ID is already used or a field is invalid.
        """
        ensure_unique_id(self.categories, "category_id", category_id, "Category")
        self._check_unique_name(category_name)
        category = Category(category_id, category_name, description)
        self.categories.append(category.to_dict())
        self.data_service.save_entity(self.store, "categories")
        return category.to_dict()

    def _check_unique_name(self, name: str, exclude_id: int | None = None) -> None:
        """Block duplicate names, ignoring case and surrounding spaces."""
        wanted = str(name).strip().casefold()
        for category in self.categories:
            if category["category_id"] == exclude_id:
                continue
            if category["category_name"].strip().casefold() == wanted:
                raise ValueError(
                    f"Category name '{str(name).strip()}' already exists "
                    f"(ID {category['category_id']})."
                )

    def list_categories(self) -> list[Record]:
        """Return all categories, sorted by ID."""
        return sorted(self.categories, key=lambda c: c["category_id"])

    def get_category(self, category_id: int) -> Record | None:
        """Return the category with this ID, or None if there is none."""
        return find_by_id(self.categories, "category_id", category_id)

    def search_categories(self, keyword: str) -> list[Record]:
        """Search by ID or by (partial, case-insensitive) name."""
        keyword = str(keyword).strip().lower()
        results = []
        for category in self.categories:
            if keyword == str(category["category_id"]) or keyword in category[
                "category_name"
            ].lower():
                results.append(category)
        return results

    @atomic
    def update_category(
        self,
        category_id: int,
        category_name: str | None = None,
        description: str | None = None,
    ) -> Record:
        """Update a category's name/description; None keeps the old value.

        Returns the updated record. Raises ValueError if the ID does not
        exist or a new value is invalid.
        """
        existing = self.get_category(category_id)
        if existing is None:
            raise ValueError(f"Category ID {category_id} does not exist.")
        if category_name is not None:
            self._check_unique_name(category_name, exclude_id=category_id)
        updated = Category(
            category_id=category_id,
            category_name=(
                existing["category_name"] if category_name is None else category_name
            ),
            description=(
                existing["description"] if description is None else description
            ),
        )
        existing.update(updated.to_dict())
        self.data_service.save_entity(self.store, "categories")
        return existing

    @atomic
    def delete_category(self, category_id: int) -> Record:
        """Delete a category and return the removed record.

        Raises ValueError if the ID does not exist, or if products still
        belong to the category (referential integrity).
        """
        existing = self.get_category(category_id)
        if existing is None:
            raise ValueError(f"Category ID {category_id} does not exist.")
        # Referential integrity: a category with products cannot be deleted.
        linked = [
            p for p in self.store["products"] if p["category_id"] == category_id
        ]
        if linked:
            raise ValueError(
                f"Cannot delete category {category_id}: "
                f"{len(linked)} product(s) still belong to it."
            )
        self.categories.remove(existing)
        self.data_service.save_entity(self.store, "categories")
        return existing
