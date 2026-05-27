"""Backup, export, and import helpers for Movie Vault Manager."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from movie_vault.core.db import (
    get_db_path,
    init_db,
    list_all_hdds_as_dicts,
    list_all_item_tags_as_dicts,
    list_all_library_items_as_dicts,
    list_all_random_history_as_dicts,
    list_all_scan_history_as_dicts,
    list_all_tags_as_dicts,
    merge_import_payload,
)
from movie_vault.core.paths import get_backups_dir


APP_NAME = "Movie Vault Manager"
EXPORT_SCHEMA_VERSION = 2
SUPPORTED_IMPORT_SCHEMA_VERSIONS = {1, 2}


def _utc_now_iso() -> str:
    """Return the current UTC time in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


def _timestamp_slug() -> str:
    """Return a local timestamp suitable for filenames."""
    return datetime.now().strftime("%Y-%m-%d_%H%M%S")


def _normalize_path(path_value: str | Path) -> Path:
    """Normalize a filesystem path to an absolute Path."""
    path = Path(path_value).expanduser()
    return path if path.is_absolute() else path.absolute()


def backup_database(destination_path: str | Path) -> dict[str, Any]:
    """Create a full SQLite database backup at a user-selected path."""
    init_db()
    source_path = get_db_path()
    if not source_path.exists():
        raise FileNotFoundError(f"Database file does not exist: {source_path}")

    destination = _normalize_path(destination_path)
    if source_path.resolve() == destination.resolve():
        raise ValueError("Backup destination must be different from the current database path.")

    destination.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(source_path) as source_connection:
        with sqlite3.connect(destination) as destination_connection:
            source_connection.backup(destination_connection)

    size_bytes = destination.stat().st_size
    return {
        "source_path": str(source_path),
        "destination_path": str(destination),
        "size_bytes": size_bytes,
    }


def create_timestamped_backup(
    backup_dir: str | Path | None = None,
    reason: str = "manual",
) -> dict[str, Any]:
    """Create a timestamped backup file inside the configured backup directory."""
    reason_slug = "".join(
        character if character.isalnum() or character in {"-", "_"} else "_"
        for character in reason.strip().lower()
    ) or "manual"
    target_directory = (
        _normalize_path(backup_dir)
        if backup_dir is not None
        else get_backups_dir()
    )
    target_directory.mkdir(parents=True, exist_ok=True)

    filename = f"movie_vault_backup_{_timestamp_slug()}_{reason_slug}.db"
    summary = backup_database(target_directory / filename)
    summary["reason"] = reason_slug
    return summary


def export_library_to_json(destination_path: str | Path) -> dict[str, Any]:
    """Export the current app data to a UTF-8 JSON file."""
    init_db()
    destination = _normalize_path(destination_path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "schema_version": EXPORT_SCHEMA_VERSION,
        "app": APP_NAME,
        "exported_at": _utc_now_iso(),
        "hdds": list_all_hdds_as_dicts(),
        "library_items": list_all_library_items_as_dicts(),
        "tags": list_all_tags_as_dicts(),
        "item_tags": list_all_item_tags_as_dicts(),
        "scan_history": list_all_scan_history_as_dicts(),
        "random_history": list_all_random_history_as_dicts(),
    }

    destination.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return {
        "destination_path": str(destination),
        "size_bytes": destination.stat().st_size,
        "hdds_exported": len(payload["hdds"]),
        "library_items_exported": len(payload["library_items"]),
        "tags_exported": len(payload["tags"]),
        "item_tag_links_exported": len(payload["item_tags"]),
        "scan_history_exported": len(payload["scan_history"]),
        "random_history_exported": len(payload["random_history"]),
    }


def import_library_from_json(
    source_path: str | Path,
    merge_strategy: str = "upsert",
) -> dict[str, Any]:
    """Import a JSON export into the current database using safe upserts."""
    if merge_strategy != "upsert":
        raise ValueError("Only merge_strategy='upsert' is supported in this milestone.")

    source = _normalize_path(source_path)
    if not source.exists():
        raise FileNotFoundError(f"JSON import file does not exist: {source}")
    if not source.is_file():
        raise FileNotFoundError(f"JSON import path is not a file: {source}")

    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON file: {source}") from exc

    if not isinstance(payload, dict):
        raise ValueError("Import JSON must contain a top-level object.")

    schema_version = payload.get("schema_version")
    if schema_version not in SUPPORTED_IMPORT_SCHEMA_VERSIONS:
        raise ValueError(
            f"Unsupported schema_version '{schema_version}'. Expected one of {sorted(SUPPORTED_IMPORT_SCHEMA_VERSIONS)}."
        )

    app_name = payload.get("app")
    if app_name is not None and app_name != APP_NAME:
        raise ValueError(
            f"Unsupported app value '{app_name}'. Expected '{APP_NAME}'."
        )

    backup_summary = create_timestamped_backup(reason="pre_import")
    import_summary = merge_import_payload(payload)

    return {
        **import_summary,
        "backup_created": backup_summary,
        "source_path": str(source),
        "merge_strategy": merge_strategy,
    }
