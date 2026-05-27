"""Folder scanning helpers for Movie Vault Manager."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from movie_vault.core.db import (
    insert_scan_history,
    mark_missing_items_for_parent,
    upsert_library_item,
)


VIDEO_EXTENSIONS = {
    ".mkv",
    ".mp4",
    ".avi",
    ".mov",
    ".wmv",
    ".m4v",
    ".ts",
    ".webm",
}


def _utc_now_iso() -> str:
    """Return the current UTC time in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


def _resolve_existing_path(path_value: str | Path) -> Path:
    """Normalize a path and ensure it exists."""
    path = Path(path_value).expanduser()
    normalized = path if path.is_absolute() else path.absolute()

    if not normalized.exists():
        raise FileNotFoundError(f"Path does not exist: {normalized}")
    if not normalized.is_dir():
        raise NotADirectoryError(f"Path is not a directory: {normalized}")
    return normalized


def _relative_path_text(base_path: Path, target_path: Path) -> str:
    """Return a target path relative to a base path using forward slashes."""
    relative_path = target_path.relative_to(base_path)
    return relative_path.as_posix() if relative_path.parts else ""


def _collect_folder_stats(folder_path: Path) -> dict[str, int]:
    """Collect recursive file statistics for a folder without following symlinks."""
    size_bytes = 0
    file_count = 0
    video_file_count = 0

    for current_root, dirnames, filenames in os.walk(
        folder_path,
        topdown=True,
        onerror=lambda _exc: None,
        followlinks=False,
    ):
        filtered_dirnames: list[str] = []
        for dirname in dirnames:
            directory_path = Path(current_root) / dirname
            try:
                if directory_path.is_symlink():
                    continue
            except OSError:
                continue
            filtered_dirnames.append(dirname)
        dirnames[:] = filtered_dirnames

        for filename in filenames:
            file_path = Path(current_root) / filename
            try:
                if file_path.is_symlink():
                    continue
                stat_result = file_path.stat()
            except OSError:
                continue

            size_bytes += stat_result.st_size
            file_count += 1
            if file_path.suffix.lower() in VIDEO_EXTENSIONS:
                video_file_count += 1

    return {
        "size_bytes": size_bytes,
        "file_count": file_count,
        "video_file_count": video_file_count,
    }


def scan_direct_child_folders(
    hdd_uuid: str,
    mount_path: str | Path,
    scan_root: str | Path,
) -> dict[str, Any]:
    """Scan direct child folders under a selected scan root on an active HDD."""
    mount_root = _resolve_existing_path(mount_path)
    selected_scan_root = _resolve_existing_path(scan_root)
    resolved_mount_root = mount_root.resolve()
    resolved_scan_root = selected_scan_root.resolve()

    try:
        resolved_scan_root.relative_to(resolved_mount_root)
    except ValueError as exc:
        raise ValueError("The selected scan folder must be inside the active HDD mount path.") from exc

    scanned_at = _utc_now_iso()
    parent_path = _relative_path_text(mount_root, selected_scan_root)
    seen_relative_paths: list[str] = []
    items_found = 0
    items_added = 0
    items_updated = 0

    try:
        child_paths = sorted(selected_scan_root.iterdir(), key=lambda path: path.name.lower())
    except OSError as exc:
        raise OSError(f"Could not read the selected scan folder: {selected_scan_root}") from exc

    for child_path in child_paths:
        try:
            if child_path.is_symlink() or not child_path.is_dir():
                continue
        except OSError:
            continue

        items_found += 1
        relative_path = _relative_path_text(mount_root, child_path)
        seen_relative_paths.append(relative_path)

        # Case-insensitive cover image auto-detection inside folder
        cover_image_path = None
        try:
            for item in child_path.iterdir():
                if item.is_file() and item.name.lower() in {"cover.jpg", "cover.png", "cover.jpeg", "cover.webp"}:
                    cover_image_path = f"{relative_path}/{item.name}"
                    break
        except Exception:
            pass

        folder_stats = _collect_folder_stats(child_path)
        result = upsert_library_item(
            hdd_uuid=hdd_uuid,
            title=child_path.name,
            relative_path=relative_path,
            item_type="folder",
            parent_path=parent_path,
            size_bytes=folder_stats["size_bytes"],
            file_count=folder_stats["file_count"],
            video_file_count=folder_stats["video_file_count"],
            last_scanned_at=scanned_at,
            is_missing=0,
            cover_image_path=cover_image_path,
        )

        if result == "inserted":
            items_added += 1
        else:
            items_updated += 1

    items_missing = mark_missing_items_for_parent(
        hdd_uuid=hdd_uuid,
        parent_path=parent_path,
        seen_relative_paths=seen_relative_paths,
    )
    insert_scan_history(
        hdd_uuid=hdd_uuid,
        mount_path=str(mount_root),
        scanned_at=scanned_at,
        items_found=items_found,
        items_added=items_added,
        items_updated=items_updated,
        items_missing=items_missing,
    )

    return {
        "hdd_uuid": hdd_uuid,
        "mount_path": str(mount_root),
        "scan_root": str(selected_scan_root),
        "parent_path": parent_path,
        "items_found": items_found,
        "items_added": items_added,
        "items_updated": items_updated,
        "items_missing": items_missing,
    }


def build_item_path(mount_path: str | Path, relative_path: str) -> Path:
    """Build an absolute item path from a mount path and stored relative path."""
    relative_parts = PurePosixPath(relative_path).parts
    return Path(mount_path).joinpath(*relative_parts)
