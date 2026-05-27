"""Helpers for creating and discovering HDD identity files."""

from __future__ import annotations

import json
import platform
import string
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from movie_vault.core.db import mark_hdd_active, set_all_hdds_inactive, upsert_hdd


APP_NAME = "Movie Vault Manager"
IDENTITY_FILENAME = ".movie_vault_hdd.json"


class IdentityFileError(ValueError):
    """Raised when an HDD identity file is missing or invalid."""


def _utc_now_iso() -> str:
    """Return the current UTC time in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


def _normalize_root_path(root_path: str | Path) -> Path:
    """Validate and normalize a root path."""
    root = Path(root_path).expanduser()
    if not root.is_absolute():
        root = root.absolute()

    if not root.exists():
        raise FileNotFoundError(f"Root path does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Root path is not a directory: {root}")

    return root


def _get_identity_path(root_path: str | Path) -> Path:
    """Return the full path to an HDD identity file."""
    return _normalize_root_path(root_path) / IDENTITY_FILENAME


def create_identity_file(root_path: str | Path, display_name: str) -> dict[str, str]:
    """Create an HDD identity file if missing, or return the existing identity."""
    identity_path = _get_identity_path(root_path)

    if identity_path.exists():
        return read_identity_file(root_path)

    identity = {
        "hdd_id": str(uuid.uuid4()),
        "name": display_name,
        "created_at": _utc_now_iso(),
        "app": APP_NAME,
    }

    identity_path.write_text(
        json.dumps(identity, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return identity


def read_identity_file(root_path: str | Path) -> dict[str, str]:
    """Read and validate an HDD identity file from a root path."""
    identity_path = _get_identity_path(root_path)

    if not identity_path.exists():
        raise FileNotFoundError(f"Identity file not found: {identity_path}")

    try:
        raw_data = json.loads(identity_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise IdentityFileError(f"Identity file is not valid JSON: {identity_path}") from exc

    required_fields = ("hdd_id", "name", "created_at", "app")
    missing_fields = [field for field in required_fields if not raw_data.get(field)]
    if missing_fields:
        missing = ", ".join(missing_fields)
        raise IdentityFileError(f"Identity file is missing required fields: {missing}")

    if raw_data["app"] != APP_NAME:
        raise IdentityFileError(
            f"Identity file app must be '{APP_NAME}', got '{raw_data['app']}'."
        )

    try:
        uuid.UUID(str(raw_data["hdd_id"]))
    except ValueError as exc:
        raise IdentityFileError("Identity file contains an invalid hdd_id UUID.") from exc

    try:
        datetime.fromisoformat(str(raw_data["created_at"]))
    except ValueError as exc:
        raise IdentityFileError("Identity file contains an invalid created_at timestamp.") from exc

    return {
        "hdd_id": str(raw_data["hdd_id"]),
        "name": str(raw_data["name"]),
        "created_at": str(raw_data["created_at"]),
        "app": str(raw_data["app"]),
    }


def register_hdd_root(
    root_path: str | Path,
    display_name: str | None = None,
    create_if_missing: bool = False,
) -> dict[str, Any]:
    """Register an HDD root in SQLite, creating an identity file only when requested.

    When `create_if_missing` is True, a new identity file is created if needed.
    When `create_if_missing` is False, the root must already contain a valid
    `.movie_vault_hdd.json` file.
    """
    root = _normalize_root_path(root_path)
    identity_path = root / IDENTITY_FILENAME
    created = False

    if identity_path.exists():
        identity = read_identity_file(root)
    else:
        if not create_if_missing:
            raise FileNotFoundError(f"Identity file not found: {identity_path}")
        if display_name is None or not display_name.strip():
            raise ValueError("Display name is required to create a new HDD identity.")

        identity = create_identity_file(root, display_name.strip())
        created = True

    mount_path = str(root)
    upsert_hdd(
        hdd_uuid=identity["hdd_id"],
        display_name=identity["name"],
        mount_path=mount_path,
        is_active=1,
    )
    mark_hdd_active(identity["hdd_id"], mount_path)

    return {
        "created": created,
        "mount_path": mount_path,
        "identity_path": str(identity_path),
        "identity": identity,
    }


def is_hdd_root(root_path: str | Path) -> bool:
    """Return True when a path contains a valid Movie Vault identity file."""
    try:
        read_identity_file(root_path)
    except (FileNotFoundError, NotADirectoryError, IdentityFileError, OSError):
        return False
    return True


def discover_candidate_roots() -> list[Path]:
    """Return best-effort candidate mount roots for external drives."""
    candidates: list[Path] = []
    system_name = platform.system().lower()

    if system_name == "windows":
        for drive_letter in string.ascii_uppercase:
            root = Path(f"{drive_letter}:\\")
            if root.exists():
                candidates.append(root)
    else:
        for base_root in (Path("/Volumes"), Path("/media"), Path("/mnt")):
            if not base_root.exists() or not base_root.is_dir():
                continue

            candidates.append(base_root)
            for child in base_root.iterdir():
                if child.is_dir():
                    candidates.append(child)

    unique_candidates = sorted({Path(str(path)) for path in candidates}, key=str)
    return unique_candidates


def extract_subfolder_and_root(mount_path_str: str) -> tuple[str, str]:
    """
    Extracts the drive root (or mount point) and the relative subfolder path from a mount path.
    Example:
      "F:\\Anime" -> ("F:\\", "Anime")
      "F:\\" -> ("F:\\", "")
      "/media/user/DriveA/Anime" -> ("/media/user/DriveA", "Anime")
    """
    path = Path(mount_path_str)
    system_name = platform.system().lower()
    
    if system_name == "windows":
        anchor = path.anchor # E.g., "F:\\"
        if not anchor:
            return mount_path_str, ""
        try:
            rel = path.relative_to(anchor)
            return anchor, str(rel)
        except ValueError:
            return mount_path_str, ""
    else:
        # On Unix-like systems, mount points are usually in /media/*/*, /Volumes/*, or /mnt/*
        parts = path.parts
        if len(parts) >= 4 and parts[1] in ("media", "Volumes", "mnt"):
            if parts[1] == "Volumes":
                mount_point = Path("/").joinpath(*parts[1:3])
                subparts = parts[3:]
            elif parts[1] == "media":
                mount_point = Path("/").joinpath(*parts[1:4])
                subparts = parts[4:]
            else:
                mount_point = Path("/").joinpath(*parts[1:3])
                subparts = parts[3:]
            return str(mount_point), "/".join(subparts)
        else:
            return mount_path_str, ""


def discover_active_hdds() -> list[dict[str, Any]]:
    """Discover currently mounted HDDs that contain a valid identity file.
    Supports scanning drive roots, custom subfolders, and multi-drive letter shifts.
    """
    active_hdds: list[dict[str, Any]] = []
    seen_uuids: set[str] = set()

    # 1. Gather all unique subfolders that have been registered in the database
    subfolders: set[str] = {""}
    try:
        from movie_vault.core.db import list_hdds
        registered_hdds = list_hdds()
        for hdd in registered_hdds:
            mount_path_str = hdd.get("last_mount_path")
            if mount_path_str:
                _, subfolder = extract_subfolder_and_root(mount_path_str)
                if subfolder:
                    subfolders.add(subfolder)
    except Exception as e:
        print(f"Non-fatal error reading subfolders from DB: {e}")

    # 2. Get standard candidate drive roots (letters on Windows)
    candidate_roots = discover_candidate_roots()

    # 3. For each drive root, check the root itself and any registered subfolders
    for root in candidate_roots:
        for sub in subfolders:
            # Build target path
            if sub:
                target_dir = root / sub
            else:
                target_dir = root

            if not target_dir.exists() or not target_dir.is_dir():
                continue

            try:
                identity = read_identity_file(target_dir)
                hdd_uuid = identity["hdd_id"]
                
                # Deduplicate in case a drive is mounted multiple times
                if hdd_uuid in seen_uuids:
                    continue
                seen_uuids.add(hdd_uuid)

                active_hdds.append(
                    {
                        "hdd_uuid": hdd_uuid,
                        "display_name": identity["name"],
                        "mount_path": str(target_dir),
                        "raw_identity": identity,
                    }
                )
            except Exception:
                continue

    return active_hdds


def refresh_active_hdds_in_db() -> list[dict[str, Any]]:
    """Refresh the database view of currently active Movie Vault HDDs."""
    set_all_hdds_inactive()
    active_hdds = discover_active_hdds()

    for hdd in active_hdds:
        upsert_hdd(
            hdd_uuid=hdd["hdd_uuid"],
            display_name=hdd["display_name"],
            mount_path=hdd["mount_path"],
            is_active=1,
        )
        mark_hdd_active(hdd["hdd_uuid"], hdd["mount_path"])

    return active_hdds
