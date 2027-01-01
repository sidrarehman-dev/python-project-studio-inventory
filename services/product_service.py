"""Product management with category/supplier foreign-key checks."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from models.product import Product
from models.stock_movement import StockMovement
from services.data_service import ensure_unique_id, find_by_id, next_id, atomic

if TYPE_CHECKING:
    from services.data_service import DataService

# A stored record is a plain dict (as produced by a model's to_dict());
# the store maps each entity name to its list of records.
Record = dict[str, Any]
Store = dict[str, list[Record]]


def stock_status(quantity: int, reorder_level: int) -> str:
    """Return 'Out of Stock', 'Low Stock' or 'In Stock' for a quantity.

    Zero is out of stock; a positive quantity at or below the reorder
    level is low stock; anything above it is in stock.
    """
    if quantity == 0:
        return "Out of Stock"
    if quantity <= reorder_level:
        return "Low Stock"
    return "In Stock"


class ProductService:
    """Create, read, update and delete products in the shared store.

    Category and supplier IDs are checked against the store (foreign
    keys), opening stock is recorded as an IN stock movement, and every
    change is persisted through ``data_service`` before returning.
    Records are returned as plain dicts, matching the stored format.
    """

    def __init__(self, store: Store, data_service: DataService) -> None:
        """Bind the service to the in-memory store and its saver."""
        self.store = store
        self.data_service = data_service

    @property
    def products(self) -> list[Record]:
        """The live list of product records in the store."""
        return self.store["products"]

    # ------------------------------------------------------------------
    def _check_foreign_keys(self, category_id: int, supplier_id: int) -> None:
        """Raise ValueError unless both referenced records exist."""
        if find_by_id(self.store["categories"], "category_id", category_id) is None:
            raise ValueError(f"Category ID {category_id} does not exist.")
        if find_by_id(self.store["suppliers"], "supplier_id", supplier_id) is None:
            raise ValueError(f"Supplier ID {supplier_id} does not exist.")

    @atomic
    def add_product(
        self,
        product_id: int,
        product_name: str,
        category_id: int,
        supplier_id: int,
        purchase_price: float,
        selling_price: float,
        quantity: int = 0,
        reorder_level: int = 0,
        created_at: str = "",
    ) -> Record:
        """Add a new product and return its stored record.

        A positive opening ``quantity`` also records an IN stock
        movement. Raises ValueError if the ID is already used, the
        category/supplier does not exist, or a field is invalid.
        """
        ensure_unique_id(self.products, "product_id", product_id, "Product")
        self._check_foreign_keys(category_id, supplier_id)
        product = Product(
            product_id,
            product_name,
            category_id,
            supplier_id,
            purchase_price,
            selling_price,
            quantity,
            reorder_level,
            created_at,
        )
        self.products.append(product.to_dict())
        if product.quantity > 0:
            # Opening stock is a stock change too, so record it.
            movement = StockMovement(
                movement_id=next_id(self.store["stock_movements"], "movement_id"),
                product_id=product.product_id,
                movement_type="IN",
                quantity=product.quantity,
                reference_id=0,
                remarks="Opening stock",
            )
            self.store["stock_movements"].append(movement.to_dict())
        self.data_service.save_all(self.store)
        return product.to_dict()

    def list_products(self) -> list[Record]:
        """Return all products, sorted by ID."""
        return sorted(self.products, key=lambda p: p["product_id"])

    def get_product(self, product_id: int) -> Record | None:
        """Return the product with this ID, or None if there is none."""
        return find_by_id(self.products, "product_id", product_id)

    def search_products(self, keyword: str) -> list[Record]:
        """Search by ID or by (partial, case-insensitive) name."""
        keyword = str(keyword).strip().lower()
        return [
            product
            for product in self.products
            if keyword == str(product["product_id"])
            or keyword in product["product_name"].lower()
        ]

    def product_details(self, product_id: int) -> Record:
        """Join-like view: product plus its category and supplier names.

        Also adds a computed ``stock_status``. Raises ValueError if the
        product does not exist.
        """
        product = self.get_product(product_id)
        if product is None:
            raise ValueError(f"Product ID {product_id} does not exist.")
        category = find_by_id(
            self.store["categories"], "category_id", product["category_id"]
        )
        supplier = find_by_id(
            self.store["suppliers"], "supplier_id", product["supplier_id"]
        )
        details = dict(product)
        details["category_name"] = category["category_name"] if category else "Unknown"
        details["supplier_name"] = supplier["supplier_name"] if supplier else "Unknown"
        details["stock_status"] = stock_status(
            product["quantity"], product["reorder_level"]
        )
        return details

    @atomic
    def update_product(self, product_id: int, **changes: Any) -> Record:
        """Update a product's fields and return the updated record.

        Accepted ``changes`` keys: product_name, category_id,
        supplier_id, purchase_price, selling_price, reorder_level. A
        value of None (or a missing key) keeps the old value; unknown
        keys are ignored. Quantity cannot be edited here (see below).
        Raises ValueError if the product, category or supplier does not
        exist, or a new value is invalid.
        """
        existing = self.get_product(product_id)
        if existing is None:
            raise ValueError(f"Product ID {product_id} does not exist.")
        merged = dict(existing)
        allowed = (
            "product_name",
            "category_id",
            "supplier_id",
            "purchase_price",
            "selling_price",
            "reorder_level",
        )
        for field in allowed:
            if changes.get(field) is not None:
                merged[field] = changes[field]
        # Quantity is deliberately not edited here: stock changes must go
        # through purchases, sales or stock adjustment so that a stock
        # movement record is always created.
        self._check_foreign_keys(merged["category_id"], merged["supplier_id"])
        updated = Product.from_dict(merged)
        existing.update(updated.to_dict())
        self.data_service.save_entity(self.store, "products")
        return existing

    def has_transaction_history(self, product_id: int) -> bool:
        """Return True if any purchase/sale item or movement uses it."""
        return any(
            item["product_id"] == product_id
            for item in self.store["purchase_items"] + self.store["sale_items"]
        ) or any(
            movement["product_id"] == product_id
            for movement in self.store["stock_movements"]
        )

    @atomic
    def delete_product(self, product_id: int) -> Record:
        """Delete a product and return the removed record.

        Raises ValueError if the ID does not exist, or if the product
        has purchase, sale or stock-movement history.
        """
        existing = self.get_product(product_id)
        if existing is None:
            raise ValueError(f"Product ID {product_id} does not exist.")
        if self.has_transaction_history(product_id):
            raise ValueError(
                f"Cannot delete product {product_id}: it has purchase, sale "
                "or stock-movement history."
            )
        self.products.remove(existing)
        self.data_service.save_entity(self.store, "products")
        return existing
