"""JSON persistence for all eight entities.

Each entity is stored in its own file inside ``data/`` as a list of
dictionaries. Files are created automatically when missing. If a file is
corrupted, a timestamped backup copy is saved, the original is left
untouched, and loading stops with a clear ``DataError`` -- corrupted data
is never silently replaced with an empty list.
"""

from __future__ import annotations

import copy
import functools
import json
import os
import shutil
from datetime import datetime
from typing import Any

from models.category import Category
from models.product import Product
from models.purchase import Purchase, PurchaseItem
from models.sale import Sale, SaleItem
from models.stock_movement import StockMovement
from models.supplier import Supplier

Store = dict[str, list[dict[str, Any]]]


class DataError(ValueError):
    """Stored data is corrupted or invalid; loading must stop.

    Subclasses ValueError so existing menu error handling shows the
    message cleanly, without a traceback.
    """

# entity name -> (file name, primary key field)
ENTITIES = {
    "categories": ("categories.json", "category_id"),
    "suppliers": ("suppliers.json", "supplier_id"),
    "products": ("products.json", "product_id"),
    "purchases": ("purchases.json", "purchase_id"),
    "purchase_items": ("purchase_items.json", "purchase_item_id"),
    "sales": ("sales.json", "sale_id"),
    "sale_items": ("sale_items.json", "sale_item_id"),
    "stock_movements": ("stock_movements.json", "movement_id"),
}

MODELS = {
    "categories": Category,
    "suppliers": Supplier,
    "products": Product,
    "purchases": Purchase,
    "purchase_items": PurchaseItem,
    "sales": Sale,
    "sale_items": SaleItem,
    "stock_movements": StockMovement,
}

# entity -> [(field, referenced entity)] true foreign keys only.
# stock_movements.reference_id is polymorphic (purchase OR sale OR none),
# so it is deliberately not enforced as a foreign key.
FOREIGN_KEYS = {
    "products": [("category_id", "categories"), ("supplier_id", "suppliers")],
    "purchases": [("supplier_id", "suppliers")],
    "purchase_items": [("purchase_id", "purchases"), ("product_id", "products")],
    "sale_items": [("sale_id", "sales"), ("product_id", "products")],
    "stock_movements": [("product_id", "products")],
}


class DataService:
    """Loads and saves the whole data store (dict of lists of dicts)."""

    def __init__(self, data_dir: str | None = None) -> None:
        if data_dir is None:
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            data_dir = os.path.join(project_root, "data")
        self.data_dir = data_dir
        self.warnings: list[str] = []

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------
    def load_all(self) -> Store:
        """Return the store, creating any missing files as empty lists."""
        os.makedirs(self.data_dir, exist_ok=True)
        self._recover_interrupted_save()
        store = {}
        for entity, (filename, _pk) in ENTITIES.items():
            store[entity] = self._load_file(filename)
        return self.validate_store(store, warn_duplicate_categories=True)

    def _load_file(self, filename: str) -> list[dict[str, Any]]:
        path = os.path.join(self.data_dir, filename)
        if not os.path.exists(path):
            self._write_file(path, [])
            return []
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if not isinstance(data, list):
                raise ValueError("top-level JSON value is not a list")
            return data
        except (json.JSONDecodeError, ValueError, OSError) as error:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = f"{path}.corrupted_{stamp}.bak"
            counter = 1
            while os.path.exists(backup_path):
                backup_path = f"{path}.corrupted_{stamp}_{counter}.bak"
                counter += 1
            try:
                shutil.copyfile(path, backup_path)
                backup_note = f"a timestamped backup was saved as {os.path.basename(backup_path)}"
            except OSError:
                backup_note = "a backup copy could not be saved"
            message = (
                f"Data file {filename} is corrupted ({error}); "
                f"{backup_note} and the original file was left untouched. "
                "Fix or restore the file, then start again. "
                "No data was loaded or overwritten."
            )
            self.warnings.append(message)
            raise DataError(message) from error

    def validate_store(self, store: Store, warn_duplicate_categories: bool = False) -> Store:
        """Validate every record through its model; return normalised store.

        Checks duplicate primary keys and foreign keys. Any problem
        raises DataError naming the file and the record (index and ID),
        so callers can show it without a traceback. Missing optional
        fields take model defaults (the migration path for old data).
        """
        normalised: Store = {}
        for entity, (filename, pk) in ENTITIES.items():
            records = store.get(entity)
            if not isinstance(records, list):
                raise DataError(f"{filename}: expected a list of records.")
            seen: set[Any] = set()
            checked: list[dict[str, Any]] = []
            for index, record in enumerate(records):
                where = f"{filename} record #{index + 1}"
                if isinstance(record, dict) and pk in record:
                    where += f" ({pk}={record[pk]!r})"
                if not isinstance(record, dict):
                    raise DataError(f"{where}: record is not an object.")
                if isinstance(record.get(pk), bool):
                    raise DataError(f"{where}: {pk} must be a whole number.")
                try:
                    model = MODELS[entity].from_dict(record)
                except (KeyError, TypeError, ValueError, OverflowError) as error:
                    raise DataError(f"{where}: {error}") from error
                record_id = getattr(model, pk)
                if record_id in seen:
                    raise DataError(f"{where}: duplicate {pk} {record_id}.")
                seen.add(record_id)
                checked.append(model.to_dict())
            normalised[entity] = checked
        if warn_duplicate_categories:
            seen_names: dict[str, int] = {}
            for category in normalised["categories"]:
                key = category["category_name"].strip().casefold()
                if key in seen_names:
                    message = (
                        "Warning: duplicate category name "
                        f"'{category['category_name']}' (IDs "
                        f"{seen_names[key]} and {category['category_id']}) "
                        "found in existing data; nothing was deleted. "
                        "Rename one category to fix it."
                    )
                    if message not in self.warnings:
                        self.warnings.append(message)
                else:
                    seen_names[key] = category["category_id"]
        ids = {
            entity: {r[ENTITIES[entity][1]] for r in normalised[entity]}
            for entity in ENTITIES
        }
        for entity, fks in FOREIGN_KEYS.items():
            filename, pk = ENTITIES[entity]
            for index, record in enumerate(normalised[entity]):
                for field, target in fks:
                    if record[field] not in ids[target]:
                        raise DataError(
                            f"{filename} record #{index + 1} "
                            f"({pk}={record[pk]}): {field}={record[field]} "
                            f"does not exist in {ENTITIES[target][0]}."
                        )
        return normalised

    # ------------------------------------------------------------------
    # Saving
    # ------------------------------------------------------------------
    @property
    def _journal_path(self) -> str:
        return os.path.join(self.data_dir, ".save_journal.json")

    def _recover_interrupted_save(self) -> None:
        """Roll a crashed multi-file save forward to a consistent state.

        save_all writes every new file to a temp name first, then a
        journal, then replaces the real files. If a crash happens
        during the replaces, the journal + remaining temps let the
        next load finish the same save, so sales/stock/movements can
        never be left half-old, half-new.
        """
        if not os.path.exists(self._journal_path):
            return
        try:
            with open(self._journal_path, encoding="utf-8") as handle:
                journal = json.load(handle)
            for filename, temp_name in journal.items():
                temp_path = os.path.join(self.data_dir, temp_name)
                if os.path.exists(temp_path):
                    os.replace(temp_path, os.path.join(self.data_dir, filename))
        except (OSError, ValueError) as error:
            raise DataError(
                f"An interrupted save could not be recovered ({error}); "
                "no data was loaded."
            ) from error
        os.remove(self._journal_path)

    def save_all(self, store: Store) -> None:
        """Save all eight files as one journalled, recoverable unit."""
        os.makedirs(self.data_dir, exist_ok=True)
        self._recover_interrupted_save()
        validated = self.validate_store(store)
        # Keep in-memory records normalised exactly as written.
        for entity in ENTITIES:
            store[entity][:] = validated[entity]
        stamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
        temps: dict[str, str] = {}
        try:
            for entity, (filename, _pk) in ENTITIES.items():
                temp_name = f".{filename}.{stamp}.tmp"
                self._write_temp(
                    os.path.join(self.data_dir, temp_name), validated[entity]
                )
                temps[filename] = temp_name
            journal_temp = self._journal_path + ".tmp"
            with open(journal_temp, "w", encoding="utf-8") as handle:
                json.dump(temps, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(journal_temp, self._journal_path)
            for filename, temp_name in temps.items():
                os.replace(
                    os.path.join(self.data_dir, temp_name),
                    os.path.join(self.data_dir, filename),
                )
            os.remove(self._journal_path)
        except BaseException:
            # If the journal exists, recovery will roll forward on next
            # load; otherwise remove orphan temps, originals intact.
            if not os.path.exists(self._journal_path):
                for temp_name in temps.values():
                    try:
                        os.remove(os.path.join(self.data_dir, temp_name))
                    except OSError:
                        pass
            raise

    def save_entity(self, store: Store, entity: str) -> None:
        """Save the whole store (kept for API compatibility).

        Saving only one file could leave related files inconsistent,
        so this now delegates to the journalled save_all.
        """
        self.save_all(store)

    @staticmethod
    def _write_temp(path: str, records: list[dict[str, Any]]) -> None:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(records, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

    @staticmethod
    def _write_file(path: str, records: list[dict[str, Any]]) -> None:
        temp_path = path + ".tmp"
        DataService._write_temp(temp_path, records)
        os.replace(temp_path, path)

    # ------------------------------------------------------------------
    # Backup and restore
    # ------------------------------------------------------------------
    @property
    def backup_root(self) -> str:
        """Folder that holds timestamped backups (next to ``data/``)."""
        return os.path.join(
            os.path.dirname(os.path.abspath(self.data_dir)), "backups"
        )

    def backup_data(self, backup_dir: str | None = None) -> str:
        """Copy all eight JSON files into a new timestamped backup folder.

        Returns the backup folder path. Existing backups are never
        overwritten.
        """
        if backup_dir is None:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_dir = os.path.join(self.backup_root, f"backup_{stamp}")
            counter = 1
            while os.path.exists(backup_dir):
                backup_dir = os.path.join(
                    self.backup_root, f"backup_{stamp}_{counter}"
                )
                counter += 1
        os.makedirs(backup_dir, exist_ok=True)
        for filename, _pk in ENTITIES.values():
            source = os.path.join(self.data_dir, filename)
            if not os.path.exists(source):
                self._write_file(source, [])
            shutil.copyfile(source, os.path.join(backup_dir, filename))
        return backup_dir

    def list_backups(self) -> list[str]:
        """Return backup folder paths, oldest first."""
        if not os.path.isdir(self.backup_root):
            return []
        return sorted(
            os.path.join(self.backup_root, name)
            for name in os.listdir(self.backup_root)
            if name.startswith("backup_")
            and os.path.isdir(os.path.join(self.backup_root, name))
        )

    def restore_backup(self, backup_dir: str) -> Store:
        """Restore all JSON files from ``backup_dir`` and return the store.

        Every backup file is validated (exists, valid JSON, top-level
        list) *before* anything is replaced, so a damaged backup can
        never destroy the current data.
        """
        validated: Store = {}
        for entity, (filename, _pk) in ENTITIES.items():
            path = os.path.join(backup_dir, filename)
            if not os.path.exists(path):
                raise ValueError(f"Backup is missing {filename}; restore cancelled.")
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
            except (json.JSONDecodeError, OSError) as error:
                raise ValueError(
                    f"Backup file {filename} is not valid JSON ({error}); "
                    "restore cancelled."
                ) from error
            if not isinstance(data, list):
                raise ValueError(
                    f"Backup file {filename} does not contain a list; "
                    "restore cancelled."
                )
            validated[entity] = data
        # Full model / duplicate-ID / foreign-key validation before
        # anything is replaced; a bad backup leaves current data intact.
        validated = self.validate_store(validated, warn_duplicate_categories=True)
        self.save_all(validated)
        return validated

    def restore_latest_backup(self) -> tuple[str, Store]:
        """Restore the newest backup; return ``(backup_path, store)``."""
        backups = self.list_backups()
        if not backups:
            raise ValueError("No backup found. Create a backup first.")
        latest = backups[-1]
        return latest, self.restore_backup(latest)


# ----------------------------------------------------------------------
# Small shared helpers used by the other services
# ----------------------------------------------------------------------
def find_by_id(records: list[dict[str, Any]], pk_field: str, record_id: Any) -> dict[str, Any] | None:
    """Return the record dict with the given primary key, or None."""
    for record in records:
        if record.get(pk_field) == record_id:
            return record
    return None


def next_id(records: list[dict[str, Any]], pk_field: str) -> int:
    """Return the next free primary key (max existing + 1)."""
    if not records:
        return 1
    return max(int(record[pk_field]) for record in records) + 1


def ensure_unique_id(records: list[dict[str, Any]], pk_field: str, record_id: Any, label: str) -> None:
    """Raise ValueError if ``record_id`` is already used."""
    if find_by_id(records, pk_field, record_id) is not None:
        raise ValueError(f"{label} ID {record_id} already exists.")


def atomic(method: Any) -> Any:
    """Roll in-memory store back if a mutating service method fails.

    The service must expose ``store``. On any exception the store is
    restored in place to its pre-call snapshot, so a failed operation
    (validation or save) leaves memory exactly as it was.
    """
    @functools.wraps(method)
    def wrapper(self: Any, *args: Any, **kwargs: Any) -> Any:
        snapshot = copy.deepcopy(self.store)
        try:
            return method(self, *args, **kwargs)
        except BaseException:
            self.store.clear()
            self.store.update(snapshot)
            raise
    return wrapper
