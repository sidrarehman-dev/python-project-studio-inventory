"""JSON persistence for all eight entities.

Each entity is stored in its own file inside ``data/`` as a list of
dictionaries. Files are created automatically when missing. If a file is
corrupted, it is backed up (renamed with a ``.corrupted.bak`` suffix), a
warning is shown and that entity starts empty instead of crashing.
"""

from __future__ import annotations

import json
import os
import shutil
from datetime import datetime
from typing import Any

Store = dict[str, list[dict[str, Any]]]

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
        store = {}
        for entity, (filename, _pk) in ENTITIES.items():
            store[entity] = self._load_file(filename)
        return store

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
            backup_path = path + ".corrupted.bak"
            try:
                shutil.copyfile(path, backup_path)
            except OSError:
                backup_path = "(backup failed)"
            message = (
                f"Warning: {filename} was corrupted ({error}). "
                f"Original backed up to {os.path.basename(backup_path)} "
                "and the list was started empty."
            )
            self.warnings.append(message)
            print(message)
            self._write_file(path, [])
            return []

    # ------------------------------------------------------------------
    # Saving
    # ------------------------------------------------------------------
    def save_all(self, store: Store) -> None:
        """Save every entity to its JSON file."""
        os.makedirs(self.data_dir, exist_ok=True)
        for entity, (filename, _pk) in ENTITIES.items():
            self._write_file(os.path.join(self.data_dir, filename), store[entity])

    def save_entity(self, store: Store, entity: str) -> None:
        """Save one entity to its JSON file."""
        filename = ENTITIES[entity][0]
        os.makedirs(self.data_dir, exist_ok=True)
        self._write_file(os.path.join(self.data_dir, filename), store[entity])

    @staticmethod
    def _write_file(path: str, records: list[dict[str, Any]]) -> None:
        # Write to a temporary file first, then replace, so an interrupted
        # save cannot leave a half-written JSON file behind.
        temp_path = path + ".tmp"
        with open(temp_path, "w", encoding="utf-8") as handle:
            json.dump(records, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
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
        os.makedirs(self.data_dir, exist_ok=True)
        for entity, (filename, _pk) in ENTITIES.items():
            self._write_file(os.path.join(self.data_dir, filename), validated[entity])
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
