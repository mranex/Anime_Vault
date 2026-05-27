"""Filesystem path helpers for Movie Vault Manager."""

from __future__ import annotations

import os
import sys
from pathlib import Path


APP_NAME = "Movie Vault Manager"
PORTABLE_MARKER_FILENAME = "movie_vault_portable.txt"
PORTABLE_DATA_DIRNAME = "MovieVaultData"


def is_frozen() -> bool:
    """Return True when running from a PyInstaller-frozen executable."""
    return bool(getattr(sys, "frozen", False))


def get_executable_dir() -> Path:
    """Return the executable directory for frozen mode, or the source root otherwise."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def get_project_root() -> Path:
    """Return the source project root or frozen resource bundle root."""
    if is_frozen():
        bundle_root = getattr(sys, "_MEIPASS", None)
        if bundle_root:
            return Path(bundle_root).resolve()
        return get_executable_dir()
    return Path(__file__).resolve().parents[2]


def get_user_data_dir() -> Path:
    """Return the persistent per-user data root for the current platform."""
    if sys.platform.startswith("win"):
        base_path = (
            os.environ.get("APPDATA")
            or os.environ.get("LOCALAPPDATA")
            or str(Path.home() / "AppData" / "Roaming")
        )
        return Path(base_path) / APP_NAME

    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME

    return Path.home() / ".local" / "share" / "movie-vault-manager"


def get_portable_marker_path() -> Path:
    """Return the marker path that enables frozen portable mode."""
    return get_executable_dir() / PORTABLE_MARKER_FILENAME


def is_portable_mode() -> bool:
    """Return True when running frozen and the portable marker is present."""
    return is_frozen() and get_portable_marker_path().exists()


def get_data_dir() -> Path:
    """Return the writable application data directory, creating it if needed."""
    if not is_frozen():
        data_dir = get_project_root() / "movie_vault" / "data"
    elif is_portable_mode():
        data_dir = get_executable_dir() / PORTABLE_DATA_DIRNAME
    else:
        data_dir = get_user_data_dir() / "data"

    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_database_path() -> Path:
    """Return the writable SQLite database path."""
    return get_data_dir() / "movie_vault.db"


def get_backups_dir() -> Path:
    """Return the writable backup directory, creating it if needed."""
    backups_dir = get_data_dir() / "backups"
    backups_dir.mkdir(parents=True, exist_ok=True)
    return backups_dir


def get_resource_path(relative_path: str | Path) -> Path:
    """Return a read-only bundled resource path for source or frozen mode."""
    resource_path = Path(relative_path)
    if resource_path.is_absolute():
        return resource_path

    base_dir = get_project_root()
    candidate = base_dir / resource_path
    if candidate.exists():
        return candidate

    if is_frozen():
        executable_candidate = get_executable_dir() / resource_path
        if executable_candidate.exists():
            return executable_candidate

    return candidate
