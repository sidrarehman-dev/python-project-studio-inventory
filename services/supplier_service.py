"""Supplier management: add, view, search, update, guarded delete."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from models.supplier import Supplier
from services.data_service import ensure_unique_id, find_by_id, atomic

if TYPE_CHECKING:
    from services.data_service import DataService

# A stored record is a plain dict (as produced by a model's to_dict());
# the store maps each entity name to its list of records.
Record = dict[str, Any]
Store = dict[str, list[Record]]


class SupplierService:
    """Create, read, update and delete suppliers in the shared store.

    Every change is persisted through ``data_service`` before returning.
    Records are returned as plain dicts, matching the stored format.
    """

    def __init__(self, store: Store, data_service: DataService) -> None:
        """Bind the service to the in-memory store and its saver."""
        self.store = store
        self.data_service = data_service

    @property
    def suppliers(self) -> list[Record]:
        """The live list of supplier records in the store."""
        return self.store["suppliers"]

    @atomic
    def add_supplier(
        self,
        supplier_id: int,
        supplier_name: str,
        contact_person: str = "",
        phone: str = "",
        email: str = "",
        address: str = "",
    ) -> Record:
        """Add a new supplier and return its stored record.

        Raises ValueError if the ID is already used or a field is invalid.
        """
        ensure_unique_id(self.suppliers, "supplier_id", supplier_id, "Supplier")
        supplier = Supplier(
            supplier_id, supplier_name, contact_person, phone, email, address
        )
        self.suppliers.append(supplier.to_dict())
        self.data_service.save_entity(self.store, "suppliers")
        return supplier.to_dict()

    def list_suppliers(self) -> list[Record]:
        """Return all suppliers, sorted by ID."""
        return sorted(self.suppliers, key=lambda s: s["supplier_id"])

    def get_supplier(self, supplier_id: int) -> Record | None:
        """Return the supplier with this ID, or None if there is none."""
        return find_by_id(self.suppliers, "supplier_id", supplier_id)

    def search_suppliers(self, keyword: str) -> list[Record]:
        """Search by ID or by (partial, case-insensitive) name."""
        keyword = str(keyword).strip().lower()
        return [
            supplier
            for supplier in self.suppliers
            if keyword == str(supplier["supplier_id"])
            or keyword in supplier["supplier_name"].lower()
        ]

    @atomic
    def update_supplier(self, supplier_id: int, **changes: Any) -> Record:
        """Update a supplier's fields and return the updated record.

        Accepted ``changes`` keys: supplier_name, contact_person, phone,
        email, address. A value of None (or a missing key) keeps the old
        value; unknown keys are ignored. Raises ValueError if the ID does
        not exist or a new value is invalid.
        """
        existing = self.get_supplier(supplier_id)
        if existing is None:
            raise ValueError(f"Supplier ID {supplier_id} does not exist.")
        merged = dict(existing)
        for field in ("supplier_name", "contact_person", "phone", "email", "address"):
            if changes.get(field) is not None:
                merged[field] = changes[field]
        updated = Supplier.from_dict(merged)  # re-validates every field
        existing.update(updated.to_dict())
        self.data_service.save_entity(self.store, "suppliers")
        return existing

    @atomic
    def delete_supplier(self, supplier_id: int) -> Record:
        """Delete a supplier and return the removed record.

        Raises ValueError if the ID does not exist, or if products or
        purchases still reference the supplier (referential integrity).
        """
        existing = self.get_supplier(supplier_id)
        if existing is None:
            raise ValueError(f"Supplier ID {supplier_id} does not exist.")
        # A supplier referenced by products or purchases cannot be deleted.
        product_refs = [
            p for p in self.store["products"] if p["supplier_id"] == supplier_id
        ]
        purchase_refs = [
            p for p in self.store["purchases"] if p["supplier_id"] == supplier_id
        ]
        if product_refs or purchase_refs:
            raise ValueError(
                f"Cannot delete supplier {supplier_id}: referenced by "
                f"{len(product_refs)} product(s) and "
                f"{len(purchase_refs)} purchase(s)."
            )
        self.suppliers.remove(existing)
        self.data_service.save_entity(self.store, "suppliers")
        return existing
