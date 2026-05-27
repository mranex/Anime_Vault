"""SQLite database helpers for Movie Vault Manager."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from movie_vault.core.paths import get_database_path


WATCH_STATUSES = ("unwatched", "watching", "watched", "dropped")
ITEM_TYPES = ("movie", "series", "season", "folder", "anime", "unknown")


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS hdds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hdd_uuid TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    last_mount_path TEXT,
    is_active INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    last_seen_at TEXT,
    visual_style TEXT DEFAULT 'cyberpunk'
);

CREATE TABLE IF NOT EXISTS library_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hdd_uuid TEXT NOT NULL,
    title TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    item_type TEXT DEFAULT 'unknown',
    parent_path TEXT,
    size_bytes INTEGER DEFAULT 0,
    file_count INTEGER DEFAULT 0,
    video_file_count INTEGER DEFAULT 0,
    last_scanned_at TEXT NOT NULL,
    is_missing INTEGER DEFAULT 0,
    notes TEXT,
    rating INTEGER,
    watch_status TEXT DEFAULT 'unwatched',
    cover_image_path TEXT,
    FOREIGN KEY (hdd_uuid) REFERENCES hdds(hdd_uuid)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_library_unique_path
ON library_items(hdd_uuid, relative_path);

CREATE INDEX IF NOT EXISTS idx_library_items_hdd_uuid
ON library_items(hdd_uuid);

CREATE INDEX IF NOT EXISTS idx_library_items_title
ON library_items(title);

CREATE INDEX IF NOT EXISTS idx_library_items_watch_status
ON library_items(watch_status);

CREATE INDEX IF NOT EXISTS idx_library_items_item_type
ON library_items(item_type);

CREATE INDEX IF NOT EXISTS idx_library_items_is_missing
ON library_items(is_missing);

CREATE INDEX IF NOT EXISTS idx_library_items_parent_path
ON library_items(hdd_uuid, parent_path);

CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tags_name
ON tags(name);

CREATE TABLE IF NOT EXISTS item_tags (
    item_id INTEGER NOT NULL,
    tag_id INTEGER NOT NULL,
    PRIMARY KEY (item_id, tag_id),
    FOREIGN KEY (item_id) REFERENCES library_items(id),
    FOREIGN KEY (tag_id) REFERENCES tags(id)
);

CREATE INDEX IF NOT EXISTS idx_item_tags_tag_id
ON item_tags(tag_id);

CREATE INDEX IF NOT EXISTS idx_item_tags_item_id
ON item_tags(item_id);

CREATE TABLE IF NOT EXISTS scan_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hdd_uuid TEXT NOT NULL,
    mount_path TEXT NOT NULL,
    scanned_at TEXT NOT NULL,
    items_found INTEGER DEFAULT 0,
    items_added INTEGER DEFAULT 0,
    items_updated INTEGER DEFAULT 0,
    items_missing INTEGER DEFAULT 0,
    FOREIGN KEY (hdd_uuid) REFERENCES hdds(hdd_uuid)
);

CREATE TABLE IF NOT EXISTS random_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL,
    picked_at TEXT NOT NULL,
    filters_json TEXT,
    action TEXT DEFAULT 'picked',
    FOREIGN KEY (item_id) REFERENCES library_items(id)
);

CREATE INDEX IF NOT EXISTS idx_random_history_item_id
ON random_history(item_id);

CREATE INDEX IF NOT EXISTS idx_random_history_picked_at
ON random_history(picked_at);
"""


def _utc_now_iso() -> str:
    """Return the current UTC time in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


def _normalize_watch_status(watch_status: str) -> str:
    """Normalize and validate a watch-status value."""
    normalized_status = watch_status.strip().lower()
    if normalized_status not in WATCH_STATUSES:
        allowed_values = ", ".join(WATCH_STATUSES)
        raise ValueError(
            f"Invalid watch status '{watch_status}'. Allowed values: {allowed_values}."
        )
    return normalized_status


def _normalize_item_type(item_type: str) -> str:
    """Normalize and validate an item-type value."""
    normalized_type = item_type.strip().lower()
    if normalized_type not in ITEM_TYPES:
        allowed_values = ", ".join(ITEM_TYPES)
        raise ValueError(
            f"Invalid item type '{item_type}'. Allowed values: {allowed_values}."
        )
    return normalized_type


def _normalize_rating(rating: int | str | None) -> int | None:
    """Normalize and validate a rating value."""
    if rating in (None, ""):
        return None

    if isinstance(rating, bool):
        raise ValueError("Rating must be None or an integer from 1 to 5.")

    if isinstance(rating, str):
        normalized_value = rating.strip()
        if not normalized_value:
            return None
        if not normalized_value.isdigit():
            raise ValueError("Rating must be None or an integer from 1 to 5.")
        rating_value = int(normalized_value)
    elif isinstance(rating, int):
        rating_value = rating
    else:
        raise ValueError("Rating must be None or an integer from 1 to 5.")

    if not 1 <= rating_value <= 5:
        raise ValueError("Rating must be None or an integer from 1 to 5.")

    return rating_value


def _require_library_item(connection: sqlite3.Connection, item_id: int) -> None:
    """Raise when a library item does not exist."""
    existing = connection.execute(
        "SELECT 1 FROM library_items WHERE id = ?",
        (item_id,),
    ).fetchone()
    if existing is None:
        raise ValueError(f"Library item '{item_id}' does not exist.")


def _normalize_tag_names(tag_names: Sequence[str] | str | None) -> list[str]:
    """Normalize comma-free tag names and remove case-insensitive duplicates."""
    if tag_names is None:
        return []

    raw_values: Sequence[str]
    if isinstance(tag_names, str):
        raw_values = [tag_names]
    else:
        raw_values = tag_names

    normalized_names: list[str] = []
    seen_keys: set[str] = set()

    for raw_value in raw_values:
        cleaned_name = str(raw_value).strip()
        if not cleaned_name:
            continue

        dedupe_key = cleaned_name.casefold()
        if dedupe_key in seen_keys:
            continue

        seen_keys.add(dedupe_key)
        normalized_names.append(cleaned_name)

    return normalized_names


def _normalize_required_text(value: object, field_name: str) -> str:
    """Normalize a required text field and raise when it is empty."""
    normalized_value = str(value or "").strip()
    if not normalized_value:
        raise ValueError(f"{field_name} cannot be empty.")
    return normalized_value


def _normalize_optional_text(value: object | None) -> str | None:
    """Normalize an optional text field to either stripped text or None."""
    if value is None:
        return None

    normalized_value = str(value).strip()
    return normalized_value or None


def _normalize_nonnegative_int(value: object | None, field_name: str) -> int:
    """Normalize a non-negative integer field."""
    if value in (None, ""):
        return 0

    try:
        normalized_value = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a non-negative integer.") from exc

    if normalized_value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer.")

    return normalized_value


def get_db_path() -> Path:
    """Return the path to the SQLite database file."""
    return get_database_path()


def get_connection() -> sqlite3.Connection:
    """Create a SQLite connection with sensible defaults."""
    connection = sqlite3.connect(get_db_path())
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON;")
    return connection


def init_db() -> Path:
    """Initialize the SQLite database schema."""
    db_path = get_db_path()

    with get_connection() as connection:
        connection.executescript(SCHEMA_SQL)
        
        # Self-healing migrations for Phase 2 columns
        try:
            connection.execute("ALTER TABLE library_items ADD COLUMN cover_image_path TEXT;")
        except sqlite3.OperationalError:
            pass  # Column already exists
            
        try:
            connection.execute("ALTER TABLE hdds ADD COLUMN visual_style TEXT DEFAULT 'cyberpunk';")
        except sqlite3.OperationalError:
            pass  # Column already exists

    return db_path


def upsert_hdd(
    hdd_uuid: str,
    display_name: str,
    mount_path: str | None = None,
    is_active: int = 0,
) -> None:
    """Insert or update an HDD record."""
    init_db()

    created_at = _utc_now_iso()
    last_seen_at = _utc_now_iso() if mount_path or is_active else None

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO hdds (
                hdd_uuid,
                display_name,
                last_mount_path,
                is_active,
                created_at,
                last_seen_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(hdd_uuid) DO UPDATE SET
                display_name = excluded.display_name,
                last_mount_path = COALESCE(excluded.last_mount_path, hdds.last_mount_path),
                is_active = excluded.is_active,
                last_seen_at = COALESCE(excluded.last_seen_at, hdds.last_seen_at)
            """,
            (hdd_uuid, display_name, mount_path, is_active, created_at, last_seen_at),
        )


def update_hdd_visual_style(hdd_uuid: str, visual_style: str) -> None:
    """Update the visual style of a registered HDD."""
    init_db()
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE hdds
            SET visual_style = ?
            WHERE hdd_uuid = ?
            """,
            (visual_style.strip(), hdd_uuid),
        )


def set_all_hdds_inactive() -> None:
    """Mark every HDD in the database as inactive."""
    init_db()

    with get_connection() as connection:
        connection.execute("UPDATE hdds SET is_active = 0")


def mark_hdd_active(hdd_uuid: str, mount_path: str) -> None:
    """Mark a single HDD as active at a specific mount path."""
    init_db()
    last_seen_at = _utc_now_iso()

    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE hdds
            SET is_active = 1,
                last_mount_path = ?,
                last_seen_at = ?
            WHERE hdd_uuid = ?
            """,
            (mount_path, last_seen_at, hdd_uuid),
        )

        if cursor.rowcount == 0:
            raise ValueError(f"HDD '{hdd_uuid}' is not registered in the database.")


def list_hdds() -> list[dict[str, object]]:
    """Return all registered HDDs as dictionaries."""
    init_db()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                display_name,
                hdd_uuid,
                is_active,
                last_mount_path,
                last_seen_at,
                visual_style
            FROM hdds
            ORDER BY display_name COLLATE NOCASE, hdd_uuid
            """
        ).fetchall()

    return [dict(row) for row in rows]


def list_all_hdds_as_dicts() -> list[dict[str, Any]]:
    """Return all HDD rows with database columns preserved for export."""
    init_db()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                id,
                hdd_uuid,
                display_name,
                last_mount_path,
                is_active,
                created_at,
                last_seen_at,
                visual_style
            FROM hdds
            ORDER BY id
            """
        ).fetchall()

    return [dict(row) for row in rows]


def count_hdds() -> int:
    """Return the total number of registered HDDs."""
    init_db()

    with get_connection() as connection:
        row = connection.execute("SELECT COUNT(*) AS count FROM hdds").fetchone()

    return int(row["count"])


def count_active_hdds() -> int:
    """Return the number of currently active HDDs."""
    init_db()

    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM hdds WHERE is_active = 1"
        ).fetchone()

    return int(row["count"])


def count_library_items() -> int:
    """Return the total number of library items."""
    init_db()

    with get_connection() as connection:
        row = connection.execute("SELECT COUNT(*) AS count FROM library_items").fetchone()

    return int(row["count"])


def list_active_hdds() -> list[dict[str, object]]:
    """Return active HDDs as dictionaries for dashboard and table views."""
    init_db()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                display_name,
                hdd_uuid,
                last_mount_path,
                last_seen_at
            FROM hdds
            WHERE is_active = 1
            ORDER BY display_name COLLATE NOCASE, hdd_uuid
            """
        ).fetchall()

    return [dict(row) for row in rows]


def get_active_hdds() -> list[dict[str, object]]:
    """Return active HDDs with mount paths for scan workflows."""
    return [
        {
            "display_name": hdd["display_name"],
            "hdd_uuid": hdd["hdd_uuid"],
            "mount_path": hdd["last_mount_path"],
            "last_seen_at": hdd["last_seen_at"],
        }
        for hdd in list_active_hdds()
    ]


def list_all_library_items_as_dicts() -> list[dict[str, Any]]:
    """Return all library item rows with database columns preserved for export."""
    init_db()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                id,
                hdd_uuid,
                title,
                relative_path,
                item_type,
                parent_path,
                size_bytes,
                file_count,
                video_file_count,
                last_scanned_at,
                is_missing,
                notes,
                rating,
                watch_status,
                cover_image_path
            FROM library_items
            ORDER BY id
            """
        ).fetchall()

    return [dict(row) for row in rows]


def list_all_tags_as_dicts() -> list[dict[str, Any]]:
    """Return all global tag rows for export."""
    init_db()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, name
            FROM tags
            ORDER BY id
            """
        ).fetchall()

    return [dict(row) for row in rows]


def list_all_item_tags_as_dicts() -> list[dict[str, Any]]:
    """Return all item-tag link rows for export."""
    init_db()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT item_id, tag_id
            FROM item_tags
            ORDER BY item_id, tag_id
            """
        ).fetchall()

    return [dict(row) for row in rows]


def list_all_scan_history_as_dicts() -> list[dict[str, Any]]:
    """Return all scan-history rows for export."""
    init_db()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                id,
                hdd_uuid,
                mount_path,
                scanned_at,
                items_found,
                items_added,
                items_updated,
                items_missing
            FROM scan_history
            ORDER BY id
            """
        ).fetchall()

    return [dict(row) for row in rows]


def list_all_random_history_as_dicts() -> list[dict[str, Any]]:
    """Return all random-history rows for export with stable item references."""
    init_db()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                rh.id,
                rh.item_id,
                rh.picked_at,
                rh.filters_json,
                rh.action,
                li.hdd_uuid AS item_hdd_uuid,
                li.relative_path AS item_relative_path
            FROM random_history AS rh
            LEFT JOIN library_items AS li
                ON li.id = rh.item_id
            ORDER BY rh.id
            """
        ).fetchall()

    return [dict(row) for row in rows]


def list_item_types() -> list[str]:
    """Return known item types plus distinct values stored in the database."""
    init_db()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT DISTINCT item_type
            FROM library_items
            WHERE item_type IS NOT NULL AND TRIM(item_type) != ''
            ORDER BY item_type COLLATE NOCASE
            """
        ).fetchall()

    known_types = list(ITEM_TYPES)
    extra_types = [
        str(row["item_type"])
        for row in rows
        if str(row["item_type"]) not in known_types
    ]
    return known_types + extra_types


def list_watch_statuses() -> list[str]:
    """Return the supported watch statuses."""
    return list(WATCH_STATUSES)


def _resolve_library_watch_statuses(
    watch_status: str | None,
    watch_statuses: Sequence[str] | None,
) -> list[str]:
    """Normalize watch-status filter inputs for library-item queries."""
    if watch_statuses is not None:
        return list(dict.fromkeys(_normalize_watch_status(value) for value in watch_statuses))
    if watch_status:
        return [_normalize_watch_status(watch_status)]
    return []


def _build_library_filter_sql(
    search_text: str | None = None,
    hdd_uuid: str | None = None,
    active_only: bool = False,
    watch_status: str | None = None,
    item_type: str | None = None,
    include_missing: bool = True,
    watch_statuses: Sequence[str] | None = None,
    tag_names: Sequence[str] | None = None,
    tag_match_mode: str = "any",
    exclude_tag_names: Sequence[str] | None = None,
    min_rating: int | None = None,
    require_videos: bool = False,
    exclude_item_ids: Sequence[int] | None = None,
) -> tuple[str, list[object]]:
    """Build SQL WHERE fragments and parameters for library-item filters."""
    where_clauses = ["1 = 1"]
    parameters: list[object] = []

    if search_text:
        where_clauses.append("li.title LIKE ?")
        parameters.append(f"%{search_text.strip()}%")

    if hdd_uuid:
        if isinstance(hdd_uuid, (list, tuple, set)):
            cleaned_uuids = [u for u in hdd_uuid if u]
            if cleaned_uuids:
                placeholders = ", ".join("?" for _ in cleaned_uuids)
                where_clauses.append(f"li.hdd_uuid IN ({placeholders})")
                parameters.extend(cleaned_uuids)
        else:
            where_clauses.append("li.hdd_uuid = ?")
            parameters.append(hdd_uuid)

    if active_only:
        where_clauses.append("h.is_active = 1")

    normalized_watch_statuses = _resolve_library_watch_statuses(
        watch_status=watch_status,
        watch_statuses=watch_statuses,
    )
    if normalized_watch_statuses:
        placeholders = ", ".join("?" for _ in normalized_watch_statuses)
        where_clauses.append(f"li.watch_status IN ({placeholders})")
        parameters.extend(normalized_watch_statuses)

    if item_type:
        where_clauses.append("li.item_type = ?")
        parameters.append(_normalize_item_type(item_type))

    if not include_missing:
        where_clauses.append("li.is_missing = 0")

    if require_videos:
        where_clauses.append("li.video_file_count > 0")

    if min_rating is not None:
        normalized_min_rating = _normalize_rating(min_rating)
        if normalized_min_rating is not None:
            where_clauses.append("li.rating IS NOT NULL AND li.rating >= ?")
            parameters.append(normalized_min_rating)

    normalized_tag_names = [tag.casefold() for tag in _normalize_tag_names(tag_names)]
    if normalized_tag_names:
        normalized_match_mode = tag_match_mode.strip().lower()
        if normalized_match_mode not in {"any", "all"}:
            raise ValueError("tag_match_mode must be either 'any' or 'all'.")

        if normalized_match_mode == "any":
            placeholders = ", ".join("?" for _ in normalized_tag_names)
            where_clauses.append(
                f"""
                EXISTS (
                    SELECT 1
                    FROM item_tags AS it
                    INNER JOIN tags AS t
                        ON t.id = it.tag_id
                    WHERE it.item_id = li.id
                      AND lower(t.name) IN ({placeholders})
                )
                """.strip()
            )
            parameters.extend(normalized_tag_names)
        else:
            for normalized_tag_name in normalized_tag_names:
                where_clauses.append(
                    """
                    EXISTS (
                        SELECT 1
                        FROM item_tags AS it
                        INNER JOIN tags AS t
                            ON t.id = it.tag_id
                        WHERE it.item_id = li.id
                          AND lower(t.name) = ?
                    )
                    """.strip()
                )
                parameters.append(normalized_tag_name)

    normalized_exclude_tags = [
        tag.casefold() for tag in _normalize_tag_names(exclude_tag_names)
    ]
    if normalized_exclude_tags:
        placeholders = ", ".join("?" for _ in normalized_exclude_tags)
        where_clauses.append(
            f"""
            NOT EXISTS (
                SELECT 1
                FROM item_tags AS it
                INNER JOIN tags AS t
                    ON t.id = it.tag_id
                WHERE it.item_id = li.id
                  AND lower(t.name) IN ({placeholders})
            )
            """.strip()
        )
        parameters.extend(normalized_exclude_tags)

    if exclude_item_ids:
        normalized_exclude_item_ids: list[int] = []
        seen_item_ids: set[int] = set()
        for raw_item_id in exclude_item_ids:
            try:
                normalized_item_id = int(raw_item_id)
            except (TypeError, ValueError) as exc:
                raise ValueError("exclude_item_ids values must be integers.") from exc
            if normalized_item_id in seen_item_ids:
                continue
            seen_item_ids.add(normalized_item_id)
            normalized_exclude_item_ids.append(normalized_item_id)

        if normalized_exclude_item_ids:
            placeholders = ", ".join("?" for _ in normalized_exclude_item_ids)
            where_clauses.append(f"li.id NOT IN ({placeholders})")
            parameters.extend(normalized_exclude_item_ids)

    return " AND ".join(where_clauses), parameters


def _query_library_items(
    search_text: str | None = None,
    hdd_uuid: str | None = None,
    active_only: bool = False,
    watch_status: str | None = None,
    item_type: str | None = None,
    include_missing: bool = True,
    watch_statuses: Sequence[str] | None = None,
    tag_names: Sequence[str] | None = None,
    tag_match_mode: str = "any",
    exclude_tag_names: Sequence[str] | None = None,
    min_rating: int | None = None,
    require_videos: bool = False,
    exclude_item_ids: Sequence[int] | None = None,
    limit: int | None = None,
    offset: int = 0,
    include_tags: bool = True,
) -> list[dict[str, Any]]:
    """Query library items with SQL-side filtering, optional paging, and aggregated tags."""
    init_db()
    where_sql, parameters = _build_library_filter_sql(
        search_text=search_text,
        hdd_uuid=hdd_uuid,
        active_only=active_only,
        watch_status=watch_status,
        item_type=item_type,
        include_missing=include_missing,
        watch_statuses=watch_statuses,
        tag_names=tag_names,
        tag_match_mode=tag_match_mode,
        exclude_tag_names=exclude_tag_names,
        min_rating=min_rating,
        require_videos=require_videos,
        exclude_item_ids=exclude_item_ids,
    )

    filtered_items_query = f"""
        WITH filtered_items AS (
            SELECT
                li.id,
                li.hdd_uuid,
                li.title,
                li.relative_path,
                li.item_type,
                li.parent_path,
                li.size_bytes,
                li.file_count,
                li.video_file_count,
                li.last_scanned_at,
                li.is_missing,
                li.notes,
                li.rating,
                li.watch_status,
                li.cover_image_path,
                h.display_name AS hdd_display_name,
                h.is_active AS hdd_is_active,
                h.last_mount_path
            FROM library_items AS li
            INNER JOIN hdds AS h
                ON h.hdd_uuid = li.hdd_uuid
            WHERE {where_sql}
            ORDER BY
                li.title COLLATE NOCASE,
                li.relative_path COLLATE NOCASE
        """
    query_parameters = list(parameters)
    if limit is not None:
        filtered_items_query += "\n            LIMIT ? OFFSET ?"
        query_parameters.extend([max(int(limit), 1), max(int(offset), 0)])
    filtered_items_query += "\n        )"

    tags_join = """
        LEFT JOIN (
            SELECT
                it.item_id,
                GROUP_CONCAT(t.name, ', ') AS tags_text
            FROM item_tags AS it
            INNER JOIN tags AS t
                ON t.id = it.tag_id
            WHERE it.item_id IN (SELECT id FROM filtered_items)
            GROUP BY it.item_id
        ) AS tags_agg
            ON tags_agg.item_id = fi.id
    """ if include_tags else ""

    tags_select = "tags_agg.tags_text AS tags_text," if include_tags else "NULL AS tags_text,"

    query = (
        filtered_items_query
        + f"""
        SELECT
            fi.id,
            fi.hdd_uuid,
            fi.title,
            fi.relative_path,
            fi.item_type,
            fi.parent_path,
            fi.size_bytes,
            fi.file_count,
            fi.video_file_count,
            fi.last_scanned_at,
            fi.is_missing,
            fi.notes,
            fi.rating,
            fi.watch_status,
            fi.cover_image_path,
            {tags_select}
            fi.hdd_display_name,
            fi.hdd_is_active,
            fi.last_mount_path
        FROM filtered_items AS fi
        {tags_join}
        ORDER BY
            fi.title COLLATE NOCASE,
            fi.relative_path COLLATE NOCASE
        """
    )

    with get_connection() as connection:
        rows = connection.execute(query, query_parameters).fetchall()

    return [dict(row) for row in rows]


def count_library_items_filtered(
    search_text: str | None = None,
    hdd_uuid: str | None = None,
    active_only: bool = False,
    watch_status: str | None = None,
    item_type: str | None = None,
    include_missing: bool = True,
    watch_statuses: Sequence[str] | None = None,
    tag_names: Sequence[str] | None = None,
    tag_match_mode: str = "any",
    exclude_tag_names: Sequence[str] | None = None,
    min_rating: int | None = None,
    require_videos: bool = False,
    exclude_item_ids: Sequence[int] | None = None,
) -> int:
    """Return the number of library items matching the supplied filters."""
    init_db()
    where_sql, parameters = _build_library_filter_sql(
        search_text=search_text,
        hdd_uuid=hdd_uuid,
        active_only=active_only,
        watch_status=watch_status,
        item_type=item_type,
        include_missing=include_missing,
        watch_statuses=watch_statuses,
        tag_names=tag_names,
        tag_match_mode=tag_match_mode,
        exclude_tag_names=exclude_tag_names,
        min_rating=min_rating,
        require_videos=require_videos,
        exclude_item_ids=exclude_item_ids,
    )

    with get_connection() as connection:
        row = connection.execute(
            f"""
            SELECT COUNT(*) AS count
            FROM library_items AS li
            INNER JOIN hdds AS h
                ON h.hdd_uuid = li.hdd_uuid
            WHERE {where_sql}
            """,
            parameters,
        ).fetchone()

    return int(row["count"] or 0)


def list_library_items(
    search_text: str | None = None,
    hdd_uuid: str | None = None,
    active_only: bool = False,
    watch_status: str | None = None,
    item_type: str | None = None,
    include_missing: bool = True,
    watch_statuses: Sequence[str] | None = None,
    tag_names: Sequence[str] | None = None,
    tag_match_mode: str = "any",
    exclude_tag_names: Sequence[str] | None = None,
    min_rating: int | None = None,
    require_videos: bool = False,
    exclude_item_ids: Sequence[int] | None = None,
) -> list[dict[str, Any]]:
    """Return all matching library items with optional filters and HDD metadata."""
    return _query_library_items(
        search_text=search_text,
        hdd_uuid=hdd_uuid,
        active_only=active_only,
        watch_status=watch_status,
        item_type=item_type,
        include_missing=include_missing,
        watch_statuses=watch_statuses,
        tag_names=tag_names,
        tag_match_mode=tag_match_mode,
        exclude_tag_names=exclude_tag_names,
        min_rating=min_rating,
        require_videos=require_videos,
        exclude_item_ids=exclude_item_ids,
        limit=None,
        offset=0,
        include_tags=True,
    )


def list_library_items_paged(
    search_text: str | None = None,
    hdd_uuid: str | None = None,
    active_only: bool = False,
    watch_status: str | None = None,
    item_type: str | None = None,
    include_missing: bool = True,
    watch_statuses: Sequence[str] | None = None,
    tag_names: Sequence[str] | None = None,
    tag_match_mode: str = "any",
    exclude_tag_names: Sequence[str] | None = None,
    min_rating: int | None = None,
    require_videos: bool = False,
    exclude_item_ids: Sequence[int] | None = None,
    limit: int = 250,
    offset: int = 0,
    include_tags: bool = True,
) -> list[dict[str, Any]]:
    """Return one page of library items with optional filters and aggregated tags."""
    return _query_library_items(
        search_text=search_text,
        hdd_uuid=hdd_uuid,
        active_only=active_only,
        watch_status=watch_status,
        item_type=item_type,
        include_missing=include_missing,
        watch_statuses=watch_statuses,
        tag_names=tag_names,
        tag_match_mode=tag_match_mode,
        exclude_tag_names=exclude_tag_names,
        min_rating=min_rating,
        require_videos=require_videos,
        exclude_item_ids=exclude_item_ids,
        limit=limit,
        offset=offset,
        include_tags=include_tags,
    )


def get_performance_summary() -> dict[str, Any]:
    """Return high-level database counts and parent-path distribution for diagnostics."""
    init_db()

    with get_connection() as connection:
        counts_row = connection.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM hdds) AS total_hdds,
                (SELECT COUNT(*) FROM library_items) AS total_library_items,
                (SELECT COUNT(*) FROM tags) AS total_tags,
                (SELECT COUNT(*) FROM item_tags) AS total_item_tags,
                (SELECT COUNT(*) FROM random_history) AS total_random_history
            """
        ).fetchone()
        parent_rows = connection.execute(
            """
            SELECT
                COALESCE(parent_path, '/') AS parent_path,
                COUNT(*) AS item_count
            FROM library_items
            GROUP BY COALESCE(parent_path, '/')
            ORDER BY item_count DESC, parent_path COLLATE NOCASE
            LIMIT 10
            """
        ).fetchall()

    db_path = get_db_path()
    return {
        "database_path": str(db_path),
        "database_size_bytes": db_path.stat().st_size if db_path.exists() else 0,
        "total_hdds": int(counts_row["total_hdds"] or 0),
        "total_library_items": int(counts_row["total_library_items"] or 0),
        "total_tags": int(counts_row["total_tags"] or 0),
        "total_item_tags": int(counts_row["total_item_tags"] or 0),
        "total_random_history": int(counts_row["total_random_history"] or 0),
        "top_parent_paths": [dict(row) for row in parent_rows],
    }
def upsert_library_item(
    hdd_uuid: str,
    title: str,
    relative_path: str,
    item_type: str = "folder",
    parent_path: str | None = None,
    size_bytes: int = 0,
    file_count: int = 0,
    video_file_count: int = 0,
    last_scanned_at: str | None = None,
    is_missing: int = 0,
    cover_image_path: str | None = None,
) -> str:
    """Insert or update a library item while preserving user-editable fields."""
    init_db()
    scanned_at = last_scanned_at or _utc_now_iso()
    normalized_title = title.strip()
    normalized_item_type = _normalize_item_type(item_type)

    with get_connection() as connection:
        existing = connection.execute(
            """
            SELECT id
            FROM library_items
            WHERE hdd_uuid = ? AND relative_path = ?
            """,
            (hdd_uuid, relative_path),
        ).fetchone()

        if existing is None:
            connection.execute(
                """
                INSERT INTO library_items (
                    hdd_uuid,
                    title,
                    relative_path,
                    item_type,
                    parent_path,
                    size_bytes,
                    file_count,
                    video_file_count,
                    last_scanned_at,
                    is_missing,
                    cover_image_path
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    hdd_uuid,
                    normalized_title or relative_path,
                    relative_path,
                    normalized_item_type,
                    parent_path,
                    size_bytes,
                    file_count,
                    video_file_count,
                    scanned_at,
                    is_missing,
                    cover_image_path,
                ),
            )
            return "inserted"

        connection.execute(
            """
            UPDATE library_items
            SET title = CASE
                    WHEN title IS NULL OR TRIM(title) = '' THEN ?
                    ELSE title
                END,
                item_type = CASE
                    WHEN item_type IS NULL OR TRIM(item_type) = '' THEN ?
                    ELSE item_type
                END,
                parent_path = ?,
                size_bytes = ?,
                file_count = ?,
                video_file_count = ?,
                last_scanned_at = ?,
                is_missing = ?,
                cover_image_path = COALESCE(?, cover_image_path)
            WHERE hdd_uuid = ? AND relative_path = ?
            """,
            (
                normalized_title or relative_path,
                normalized_item_type,
                parent_path,
                size_bytes,
                file_count,
                video_file_count,
                scanned_at,
                is_missing,
                cover_image_path,
                hdd_uuid,
                relative_path,
            ),
        )
        return "updated"


def mark_missing_items_for_parent(
    hdd_uuid: str,
    parent_path: str | None,
    seen_relative_paths: Sequence[str],
) -> int:
    """Mark items as missing when they were not seen during a rescan."""
    init_db()

    seen_paths = list(seen_relative_paths)
    query = """
        UPDATE library_items
        SET is_missing = 1
        WHERE hdd_uuid = ?
    """
    parameters: list[object] = [hdd_uuid]

    if parent_path is None:
        query += " AND parent_path IS NULL"
    else:
        query += " AND parent_path = ?"
        parameters.append(parent_path)

    query += " AND is_missing = 0"

    if seen_paths:
        placeholders = ", ".join("?" for _ in seen_paths)
        query += f" AND relative_path NOT IN ({placeholders})"
        parameters.extend(seen_paths)

    with get_connection() as connection:
        cursor = connection.execute(query, parameters)

    return max(cursor.rowcount, 0)


def insert_scan_history(
    hdd_uuid: str,
    mount_path: str,
    scanned_at: str,
    items_found: int,
    items_added: int,
    items_updated: int,
    items_missing: int,
) -> None:
    """Insert a scan history row for a completed scan."""
    init_db()

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO scan_history (
                hdd_uuid,
                mount_path,
                scanned_at,
                items_found,
                items_added,
                items_updated,
                items_missing
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                hdd_uuid,
                mount_path,
                scanned_at,
                items_found,
                items_added,
                items_updated,
                items_missing,
            ),
        )


def get_hdd_by_uuid(hdd_uuid: str) -> dict[str, Any] | None:
    """Return a single HDD row by UUID, or None if it does not exist."""
    init_db()

    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                display_name,
                hdd_uuid,
                is_active,
                last_mount_path,
                last_seen_at,
                visual_style
            FROM hdds
            WHERE hdd_uuid = ?
            """,
            (hdd_uuid,),
        ).fetchone()

    return dict(row) if row is not None else None


def count_library_items_for_hdd(hdd_uuid: str) -> int:
    """Return the number of library items for a specific HDD."""
    init_db()

    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM library_items WHERE hdd_uuid = ?",
            (hdd_uuid,),
        ).fetchone()

    return int(row["count"])


def count_scan_history_for_hdd(hdd_uuid: str) -> int:
    """Return the number of scan history rows for a specific HDD."""
    init_db()

    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM scan_history WHERE hdd_uuid = ?",
            (hdd_uuid,),
        ).fetchone()

    return int(row["count"])


def get_item_ids_recently_picked(limit: int = 20) -> list[int]:
    """Return recent unique item ids from random history, newest first."""
    init_db()
    normalized_limit = max(int(limit), 0)
    if normalized_limit == 0:
        return []

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT item_id
            FROM random_history
            ORDER BY picked_at DESC, id DESC
            LIMIT ?
            """,
            (normalized_limit,),
        ).fetchall()

    recent_ids: list[int] = []
    seen_ids: set[int] = set()
    for row in rows:
        item_id = int(row["item_id"])
        if item_id in seen_ids:
            continue
        seen_ids.add(item_id)
        recent_ids.append(item_id)

    return recent_ids


def insert_random_history(
    item_id: int,
    filters_dict: Mapping[str, Any] | None = None,
    action: str = "picked",
) -> int:
    """Insert one random-history row and return its database id."""
    init_db()
    normalized_action = _normalize_required_text(action, "Action")
    filters_json = (
        json.dumps(filters_dict, ensure_ascii=False)
        if filters_dict is not None
        else None
    )

    with get_connection() as connection:
        _require_library_item(connection, item_id)
        cursor = connection.execute(
            """
            INSERT INTO random_history (
                item_id,
                picked_at,
                filters_json,
                action
            )
            VALUES (?, ?, ?, ?)
            """,
            (item_id, _utc_now_iso(), filters_json, normalized_action),
        )

    return int(cursor.lastrowid)


def list_random_history(limit: int = 20) -> list[dict[str, Any]]:
    """Return recent random history joined with library item and HDD info."""
    init_db()
    normalized_limit = max(int(limit), 1)

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                rh.id,
                rh.item_id,
                li.title,
                li.hdd_uuid,
                h.display_name AS hdd_display_name,
                h.is_active AS hdd_is_active,
                li.relative_path,
                li.watch_status,
                li.item_type,
                li.rating,
                li.cover_image_path,
                rh.picked_at,
                rh.action
            FROM random_history AS rh
            INNER JOIN library_items AS li
                ON li.id = rh.item_id
            INNER JOIN hdds AS h
                ON h.hdd_uuid = li.hdd_uuid
            ORDER BY rh.picked_at DESC, rh.id DESC
            LIMIT ?
            """,
            (normalized_limit,),
        ).fetchall()

    return [dict(row) for row in rows]


def get_random_stats_for_item(item_id: int) -> dict[str, Any]:
    """Return random-pick stats for a single library item."""
    init_db()

    with get_connection() as connection:
        _require_library_item(connection, item_id)
        row = connection.execute(
            """
            SELECT
                COUNT(*) AS random_count,
                MAX(picked_at) AS last_picked_at
            FROM random_history
            WHERE item_id = ?
            """,
            (item_id,),
        ).fetchone()

    return {
        "random_count": int(row["random_count"] or 0),
        "last_picked_at": row["last_picked_at"],
    }


def remove_hdd(hdd_uuid: str) -> dict[str, int | str]:
    """Remove an HDD and its dependent app data from SQLite."""
    init_db()

    with get_connection() as connection:
        random_history_cursor = connection.execute(
            """
            DELETE FROM random_history
            WHERE item_id IN (
                SELECT id
                FROM library_items
                WHERE hdd_uuid = ?
            )
            """,
            (hdd_uuid,),
        )
        item_tags_cursor = connection.execute(
            """
            DELETE FROM item_tags
            WHERE item_id IN (
                SELECT id
                FROM library_items
                WHERE hdd_uuid = ?
            )
            """,
            (hdd_uuid,),
        )
        library_items_cursor = connection.execute(
            "DELETE FROM library_items WHERE hdd_uuid = ?",
            (hdd_uuid,),
        )
        scan_history_cursor = connection.execute(
            "DELETE FROM scan_history WHERE hdd_uuid = ?",
            (hdd_uuid,),
        )
        hdd_cursor = connection.execute(
            "DELETE FROM hdds WHERE hdd_uuid = ?",
            (hdd_uuid,),
        )

    return {
        "hdd_uuid": hdd_uuid,
        "removed_hdd_count": max(hdd_cursor.rowcount, 0),
        "removed_library_items_count": max(library_items_cursor.rowcount, 0),
        "removed_item_tag_links_count": max(item_tags_cursor.rowcount, 0),
        "removed_scan_history_count": max(scan_history_cursor.rowcount, 0),
        "removed_random_history_count": max(random_history_cursor.rowcount, 0),
    }


def get_library_item_by_id(item_id: int) -> dict[str, Any] | None:
    """Return one library item with joined HDD information, or None."""
    init_db()

    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                li.id,
                li.title,
                li.hdd_uuid,
                h.display_name AS hdd_display_name,
                h.is_active AS hdd_is_active,
                h.last_mount_path,
                li.relative_path,
                li.parent_path,
                li.item_type,
                li.watch_status,
                li.rating,
                li.notes,
                li.cover_image_path,
                (
                    SELECT GROUP_CONCAT(tag_name, ', ')
                    FROM (
                        SELECT t.name AS tag_name
                        FROM item_tags AS it
                        INNER JOIN tags AS t
                            ON t.id = it.tag_id
                        WHERE it.item_id = li.id
                        ORDER BY t.name COLLATE NOCASE
                    )
                ) AS tags_text,
                li.file_count,
                li.video_file_count,
                li.size_bytes,
                li.is_missing,
                li.last_scanned_at
            FROM library_items AS li
            INNER JOIN hdds AS h
                ON h.hdd_uuid = li.hdd_uuid
            WHERE li.id = ?
            """,
            (item_id,),
        ).fetchone()

    return dict(row) if row is not None else None


def update_library_item_watch_status(item_id: int, watch_status: str) -> None:
    """Update a library item's watch status after validation."""
    init_db()
    normalized_status = _normalize_watch_status(watch_status)

    with get_connection() as connection:
        _require_library_item(connection, item_id)
        connection.execute(
            """
            UPDATE library_items
            SET watch_status = ?
            WHERE id = ?
            """,
            (normalized_status, item_id),
        )


def update_library_item_rating(item_id: int, rating: int | None) -> None:
    """Update a library item's rating after validation."""
    init_db()
    normalized_rating = _normalize_rating(rating)

    with get_connection() as connection:
        _require_library_item(connection, item_id)
        connection.execute(
            """
            UPDATE library_items
            SET rating = ?
            WHERE id = ?
            """,
            (normalized_rating, item_id),
        )


def update_library_item_metadata(
    item_id: int,
    title: str,
    item_type: str,
    watch_status: str,
    rating: int | str | None,
    notes: str | None,
) -> None:
    """Update user-editable metadata for a library item."""
    init_db()

    normalized_title = title.strip()
    if not normalized_title:
        raise ValueError("Title cannot be empty.")

    normalized_item_type = _normalize_item_type(item_type)
    normalized_watch_status = _normalize_watch_status(watch_status)
    normalized_rating = _normalize_rating(rating)
    normalized_notes = (notes or "").strip() or None

    with get_connection() as connection:
        _require_library_item(connection, item_id)
        connection.execute(
            """
            UPDATE library_items
            SET title = ?,
                item_type = ?,
                watch_status = ?,
                rating = ?,
                notes = ?
            WHERE id = ?
            """,
            (
                normalized_title,
                normalized_item_type,
                normalized_watch_status,
                normalized_rating,
                normalized_notes,
                item_id,
            ),
        )


def update_library_item_cover(item_id: int, cover_image_path: str | None) -> None:
    """Update a library item's cover image path."""
    init_db()
    with get_connection() as connection:
        _require_library_item(connection, item_id)
        connection.execute(
            """
            UPDATE library_items
            SET cover_image_path = ?
            WHERE id = ?
            """,
            (cover_image_path, item_id),
        )


def _get_or_create_tag_id(connection: sqlite3.Connection, tag_name: str) -> int:
    """Return an existing tag id by case-insensitive name or create it."""
    normalized_name = _normalize_required_text(tag_name, "Tag name")

    existing = connection.execute(
        """
        SELECT id
        FROM tags
        WHERE lower(name) = lower(?)
        ORDER BY id
        LIMIT 1
        """,
        (normalized_name,),
    ).fetchone()
    if existing is not None:
        return int(existing["id"])

    cursor = connection.execute(
        "INSERT INTO tags (name) VALUES (?)",
        (normalized_name,),
    )
    return int(cursor.lastrowid)


def list_tags() -> list[str]:
    """Return all global tags in alphabetical order."""
    init_db()

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT name
            FROM tags
            ORDER BY name COLLATE NOCASE
            """
        ).fetchall()

    return [str(row["name"]) for row in rows]


def get_tags_for_item(item_id: int) -> list[str]:
    """Return tags linked to a single library item."""
    init_db()

    with get_connection() as connection:
        _require_library_item(connection, item_id)
        rows = connection.execute(
            """
            SELECT t.name
            FROM item_tags AS it
            INNER JOIN tags AS t
                ON t.id = it.tag_id
            WHERE it.item_id = ?
            ORDER BY t.name COLLATE NOCASE
            """,
            (item_id,),
        ).fetchall()

    return [str(row["name"]) for row in rows]


def set_tags_for_item(item_id: int, tag_names: Sequence[str] | str | None) -> list[str]:
    """Replace an item's tag links using normalized global tags."""
    init_db()
    normalized_tag_names = _normalize_tag_names(tag_names)

    with get_connection() as connection:
        _require_library_item(connection, item_id)
        resolved_tag_ids = [
            _get_or_create_tag_id(connection, tag_name)
            for tag_name in normalized_tag_names
        ]

        connection.execute("DELETE FROM item_tags WHERE item_id = ?", (item_id,))

        for tag_id in resolved_tag_ids:
            connection.execute(
                """
                INSERT INTO item_tags (item_id, tag_id)
                VALUES (?, ?)
                """,
                (item_id, tag_id),
            )

    return normalized_tag_names


def _ensure_hdd_exists(connection: sqlite3.Connection, hdd_uuid: str) -> None:
    """Ensure an HDD exists before importing dependent rows."""
    normalized_hdd_uuid = _normalize_required_text(hdd_uuid, "HDD UUID")
    existing = connection.execute(
        "SELECT 1 FROM hdds WHERE hdd_uuid = ?",
        (normalized_hdd_uuid,),
    ).fetchone()
    if existing is not None:
        return

    connection.execute(
        """
        INSERT INTO hdds (
            hdd_uuid,
            display_name,
            last_mount_path,
            is_active,
            created_at,
            last_seen_at
        )
        VALUES (?, ?, ?, 0, ?, NULL)
        """,
        (
            normalized_hdd_uuid,
            f"Imported HDD {normalized_hdd_uuid[:8]}",
            None,
            _utc_now_iso(),
        ),
    )


def _upsert_hdd_record(connection: sqlite3.Connection, record: Mapping[str, Any]) -> str:
    """Upsert an HDD row using full import/export fields."""
    hdd_uuid = _normalize_required_text(record.get("hdd_uuid"), "HDD UUID")
    display_name = _normalize_required_text(record.get("display_name"), "Display name")
    last_mount_path = _normalize_optional_text(record.get("last_mount_path"))
    is_active = 1 if bool(record.get("is_active")) else 0
    created_at = _normalize_optional_text(record.get("created_at")) or _utc_now_iso()
    last_seen_at = _normalize_optional_text(record.get("last_seen_at"))

    existing = connection.execute(
        "SELECT id FROM hdds WHERE hdd_uuid = ?",
        (hdd_uuid,),
    ).fetchone()

    connection.execute(
        """
        INSERT INTO hdds (
            hdd_uuid,
            display_name,
            last_mount_path,
            is_active,
            created_at,
            last_seen_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(hdd_uuid) DO UPDATE SET
            display_name = excluded.display_name,
            last_mount_path = COALESCE(excluded.last_mount_path, hdds.last_mount_path),
            is_active = excluded.is_active,
            last_seen_at = COALESCE(excluded.last_seen_at, hdds.last_seen_at)
        """,
        (
            hdd_uuid,
            display_name,
            last_mount_path,
            is_active,
            created_at,
            last_seen_at,
        ),
    )
    return "inserted" if existing is None else "updated"


def _upsert_library_item_record(
    connection: sqlite3.Connection,
    record: Mapping[str, Any],
) -> tuple[int, str]:
    """Upsert a full library item row for JSON import."""
    hdd_uuid = _normalize_required_text(record.get("hdd_uuid"), "HDD UUID")
    relative_path = _normalize_required_text(record.get("relative_path"), "Relative path")
    fallback_title = Path(relative_path).name or relative_path
    title = _normalize_optional_text(record.get("title")) or fallback_title
    item_type = _normalize_item_type(str(record.get("item_type") or "unknown"))
    parent_path = _normalize_optional_text(record.get("parent_path"))
    size_bytes = _normalize_nonnegative_int(record.get("size_bytes"), "size_bytes")
    file_count = _normalize_nonnegative_int(record.get("file_count"), "file_count")
    video_file_count = _normalize_nonnegative_int(
        record.get("video_file_count"),
        "video_file_count",
    )
    last_scanned_at = _normalize_optional_text(record.get("last_scanned_at")) or _utc_now_iso()
    is_missing = 1 if bool(record.get("is_missing")) else 0
    notes = record.get("notes")
    notes_text = None if notes is None else str(notes)
    rating = _normalize_rating(record.get("rating"))
    watch_status = _normalize_watch_status(str(record.get("watch_status") or "unwatched"))

    _ensure_hdd_exists(connection, hdd_uuid)
    existing = connection.execute(
        """
        SELECT id
        FROM library_items
        WHERE hdd_uuid = ? AND relative_path = ?
        """,
        (hdd_uuid, relative_path),
    ).fetchone()

    connection.execute(
        """
        INSERT INTO library_items (
            hdd_uuid,
            title,
            relative_path,
            item_type,
            parent_path,
            size_bytes,
            file_count,
            video_file_count,
            last_scanned_at,
            is_missing,
            notes,
            rating,
            watch_status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(hdd_uuid, relative_path) DO UPDATE SET
            title = excluded.title,
            item_type = excluded.item_type,
            parent_path = excluded.parent_path,
            size_bytes = excluded.size_bytes,
            file_count = excluded.file_count,
            video_file_count = excluded.video_file_count,
            last_scanned_at = excluded.last_scanned_at,
            is_missing = excluded.is_missing,
            notes = excluded.notes,
            rating = excluded.rating,
            watch_status = excluded.watch_status
        """,
        (
            hdd_uuid,
            title,
            relative_path,
            item_type,
            parent_path,
            size_bytes,
            file_count,
            video_file_count,
            last_scanned_at,
            is_missing,
            notes_text,
            rating,
            watch_status,
        ),
    )

    current = connection.execute(
        """
        SELECT id
        FROM library_items
        WHERE hdd_uuid = ? AND relative_path = ?
        """,
        (hdd_uuid, relative_path),
    ).fetchone()
    if current is None:
        raise ValueError(
            f"Could not resolve imported library item for {hdd_uuid} / {relative_path}."
        )

    return int(current["id"]), "inserted" if existing is None else "updated"


def _replace_item_tags_for_item(
    connection: sqlite3.Connection,
    item_id: int,
    tag_ids: Sequence[int],
) -> int:
    """Replace all item-tag links for a single library item."""
    unique_tag_ids = list(dict.fromkeys(int(tag_id) for tag_id in tag_ids))
    connection.execute("DELETE FROM item_tags WHERE item_id = ?", (item_id,))

    for tag_id in unique_tag_ids:
        connection.execute(
            """
            INSERT INTO item_tags (item_id, tag_id)
            VALUES (?, ?)
            """,
            (item_id, tag_id),
        )

    return len(unique_tag_ids)


def _upsert_scan_history_record(connection: sqlite3.Connection, record: Mapping[str, Any]) -> str:
    """Upsert one scan-history row using a natural key."""
    hdd_uuid = _normalize_required_text(record.get("hdd_uuid"), "HDD UUID")
    mount_path = _normalize_required_text(record.get("mount_path"), "Mount path")
    scanned_at = _normalize_required_text(record.get("scanned_at"), "Scanned at")
    items_found = _normalize_nonnegative_int(record.get("items_found"), "items_found")
    items_added = _normalize_nonnegative_int(record.get("items_added"), "items_added")
    items_updated = _normalize_nonnegative_int(record.get("items_updated"), "items_updated")
    items_missing = _normalize_nonnegative_int(record.get("items_missing"), "items_missing")

    _ensure_hdd_exists(connection, hdd_uuid)
    existing = connection.execute(
        """
        SELECT id
        FROM scan_history
        WHERE hdd_uuid = ? AND mount_path = ? AND scanned_at = ?
        ORDER BY id
        LIMIT 1
        """,
        (hdd_uuid, mount_path, scanned_at),
    ).fetchone()

    if existing is None:
        connection.execute(
            """
            INSERT INTO scan_history (
                hdd_uuid,
                mount_path,
                scanned_at,
                items_found,
                items_added,
                items_updated,
                items_missing
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                hdd_uuid,
                mount_path,
                scanned_at,
                items_found,
                items_added,
                items_updated,
                items_missing,
            ),
        )
        return "inserted"

    connection.execute(
        """
        UPDATE scan_history
        SET items_found = ?,
            items_added = ?,
            items_updated = ?,
            items_missing = ?
        WHERE id = ?
        """,
        (
            items_found,
            items_added,
            items_updated,
            items_missing,
            int(existing["id"]),
        ),
    )
    return "updated"


def _resolve_library_item_id(
    connection: sqlite3.Connection,
    hdd_uuid: str,
    relative_path: str,
) -> int | None:
    """Return a library item id by stable HDD UUID and relative path."""
    row = connection.execute(
        """
        SELECT id
        FROM library_items
        WHERE hdd_uuid = ? AND relative_path = ?
        """,
        (hdd_uuid, relative_path),
    ).fetchone()
    return int(row["id"]) if row is not None else None


def _upsert_random_history_record(
    connection: sqlite3.Connection,
    record: Mapping[str, Any],
    exported_item_id_map: Mapping[int, int],
) -> str:
    """Upsert one random-history row by stable item reference and timestamp."""
    item_hdd_uuid = _normalize_optional_text(record.get("item_hdd_uuid"))
    item_relative_path = _normalize_optional_text(record.get("item_relative_path"))
    current_item_id: int | None = None

    if item_hdd_uuid and item_relative_path:
        current_item_id = _resolve_library_item_id(connection, item_hdd_uuid, item_relative_path)

    if current_item_id is None:
        exported_item_id = record.get("item_id")
        if exported_item_id is not None:
            try:
                current_item_id = exported_item_id_map.get(int(exported_item_id))
            except (TypeError, ValueError) as exc:
                raise ValueError("Random history item_id values must be integers.") from exc

    if current_item_id is None:
        return "skipped"

    picked_at = _normalize_required_text(record.get("picked_at"), "picked_at")
    action = _normalize_optional_text(record.get("action")) or "picked"

    filters_json_value = record.get("filters_json")
    if filters_json_value is not None:
        filters_json = str(filters_json_value)
    else:
        filters_value = record.get("filters")
        filters_json = (
            json.dumps(filters_value, ensure_ascii=False)
            if filters_value is not None
            else None
        )

    existing = connection.execute(
        """
        SELECT id
        FROM random_history
        WHERE item_id = ? AND picked_at = ? AND action = ?
        ORDER BY id
        LIMIT 1
        """,
        (current_item_id, picked_at, action),
    ).fetchone()

    if existing is None:
        connection.execute(
            """
            INSERT INTO random_history (
                item_id,
                picked_at,
                filters_json,
                action
            )
            VALUES (?, ?, ?, ?)
            """,
            (current_item_id, picked_at, filters_json, action),
        )
        return "inserted"

    connection.execute(
        """
        UPDATE random_history
        SET filters_json = ?
        WHERE id = ?
        """,
        (filters_json, int(existing["id"])),
    )
    return "updated"


def merge_import_payload(payload: Mapping[str, Any]) -> dict[str, int]:
    """Merge an exported JSON payload into the current SQLite database."""
    init_db()

    hdd_rows = payload.get("hdds") or []
    library_item_rows = payload.get("library_items") or []
    tag_rows = payload.get("tags") or []
    item_tag_rows = payload.get("item_tags") or []
    scan_history_rows = payload.get("scan_history") or []
    random_history_rows = payload.get("random_history") or []

    for field_name, field_value in (
        ("hdds", hdd_rows),
        ("library_items", library_item_rows),
        ("tags", tag_rows),
        ("item_tags", item_tag_rows),
        ("scan_history", scan_history_rows),
        ("random_history", random_history_rows),
    ):
        if not isinstance(field_value, list):
            raise ValueError(f"Export field '{field_name}' must be a list.")

    with get_connection() as connection:
        hdds_imported = 0
        library_items_imported = 0
        tags_imported = 0
        item_tag_links_imported = 0
        scan_history_imported = 0
        random_history_imported = 0

        exported_tag_id_map: dict[int, int] = {}
        exported_item_id_map: dict[int, int] = {}
        imported_item_ids: set[int] = set()

        for hdd_row in hdd_rows:
            if not isinstance(hdd_row, Mapping):
                raise ValueError("Each exported HDD row must be an object.")
            _upsert_hdd_record(connection, hdd_row)
            hdds_imported += 1

        for tag_row in tag_rows:
            if not isinstance(tag_row, Mapping):
                raise ValueError("Each exported tag row must be an object.")
            tag_name = _normalize_required_text(tag_row.get("name"), "Tag name")
            imported_tag_id = _get_or_create_tag_id(connection, tag_name)
            exported_tag_id = tag_row.get("id")
            if exported_tag_id is not None:
                try:
                    exported_tag_id_map[int(exported_tag_id)] = imported_tag_id
                except (TypeError, ValueError) as exc:
                    raise ValueError("Tag id values must be integers.") from exc
            tags_imported += 1

        for library_item_row in library_item_rows:
            if not isinstance(library_item_row, Mapping):
                raise ValueError("Each exported library item row must be an object.")
            current_item_id, _operation = _upsert_library_item_record(connection, library_item_row)
            exported_item_id = library_item_row.get("id")
            if exported_item_id is not None:
                try:
                    exported_item_id_map[int(exported_item_id)] = current_item_id
                except (TypeError, ValueError) as exc:
                    raise ValueError("Library item id values must be integers.") from exc
            imported_item_ids.add(current_item_id)
            library_items_imported += 1

        links_by_item_id: dict[int, list[int]] = {item_id: [] for item_id in imported_item_ids}
        for item_tag_row in item_tag_rows:
            if not isinstance(item_tag_row, Mapping):
                raise ValueError("Each exported item_tags row must be an object.")

            try:
                exported_item_id = int(item_tag_row.get("item_id"))
                exported_tag_id = int(item_tag_row.get("tag_id"))
            except (TypeError, ValueError) as exc:
                raise ValueError("Item-tag links must use integer item_id and tag_id values.") from exc

            current_item_id = exported_item_id_map.get(exported_item_id)
            current_tag_id = exported_tag_id_map.get(exported_tag_id)
            if current_item_id is None or current_tag_id is None:
                continue

            links_by_item_id.setdefault(current_item_id, []).append(current_tag_id)

        for current_item_id in imported_item_ids:
            item_tag_links_imported += _replace_item_tags_for_item(
                connection,
                current_item_id,
                links_by_item_id.get(current_item_id, []),
            )

        for scan_history_row in scan_history_rows:
            if not isinstance(scan_history_row, Mapping):
                raise ValueError("Each exported scan_history row must be an object.")
            _upsert_scan_history_record(connection, scan_history_row)
            scan_history_imported += 1

        for random_history_row in random_history_rows:
            if not isinstance(random_history_row, Mapping):
                raise ValueError("Each exported random_history row must be an object.")
            result = _upsert_random_history_record(
                connection,
                random_history_row,
                exported_item_id_map,
            )
            if result != "skipped":
                random_history_imported += 1

    return {
        "hdds_imported": hdds_imported,
        "library_items_imported": library_items_imported,
        "tags_imported": tags_imported,
        "item_tag_links_imported": item_tag_links_imported,
        "scan_history_imported": scan_history_imported,
        "random_history_imported": random_history_imported,
    }
