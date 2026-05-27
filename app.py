"""CLI and GUI entrypoint for Movie Vault Manager."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from movie_vault.core.backup import (
    backup_database,
    export_library_to_json,
    import_library_from_json,
)
from movie_vault.core.db import (
    get_performance_summary,
    get_db_path,
    init_db,
    list_hdds,
    mark_hdd_active,
    upsert_hdd,
)
from movie_vault.core.hdd_identifier import create_identity_file, refresh_active_hdds_in_db


def _print_json(data: object) -> None:
    """Pretty-print JSON to stdout."""
    print(json.dumps(data, indent=2, ensure_ascii=False))


def _normalize_mount_path(root_path: str) -> str:
    """Return a user-supplied mount path as an absolute string."""
    path = Path(root_path).expanduser()
    return str(path if path.is_absolute() else path.absolute())


def handle_init_db(_: argparse.Namespace) -> int:
    """Initialize the SQLite database."""
    init_db()
    print(f"Database initialized at: {get_db_path()}")
    return 0


def handle_create_hdd_identity(args: argparse.Namespace) -> int:
    """Create or reuse an HDD identity file and register it in the database."""
    init_db()

    identity = create_identity_file(args.root_path, args.display_name)
    mount_path = _normalize_mount_path(args.root_path)

    upsert_hdd(
        hdd_uuid=identity["hdd_id"],
        display_name=identity["name"],
        mount_path=mount_path,
        is_active=1,
    )
    mark_hdd_active(identity["hdd_id"], mount_path)

    print("HDD identity ready:")
    _print_json(identity)
    return 0


def handle_discover_hdds(_: argparse.Namespace) -> int:
    """Discover active Movie Vault HDDs and sync them to the database."""
    init_db()
    active_hdds = refresh_active_hdds_in_db()

    if not active_hdds:
        print("No active Movie Vault HDDs were discovered.")
        return 0

    print("Active HDDs:")
    _print_json(active_hdds)
    return 0


def handle_list_hdds(_: argparse.Namespace) -> int:
    """List registered HDDs from the database."""
    init_db()
    hdds = list_hdds()

    if not hdds:
        print("No HDDs are registered in the database.")
        return 0

    print("Registered HDDs:")
    _print_json(hdds)
    return 0


def handle_backup_db(args: argparse.Namespace) -> int:
    """Create a full SQLite database backup at a chosen path."""
    init_db()
    summary = backup_database(args.destination_path)
    print("Database backup created:")
    _print_json(summary)
    return 0


def handle_export_json(args: argparse.Namespace) -> int:
    """Export the current app data to a JSON file."""
    init_db()
    summary = export_library_to_json(args.destination_path)
    print("Library JSON exported:")
    _print_json(summary)
    return 0


def handle_import_json(args: argparse.Namespace) -> int:
    """Import a JSON export into the current database with a pre-import backup."""
    init_db()
    summary = import_library_from_json(args.source_path)
    print("Library JSON imported:")
    _print_json(summary)
    return 0


def handle_perf_summary(_: argparse.Namespace) -> int:
    """Print a lightweight performance summary for the current database."""
    init_db()
    summary = get_performance_summary()
    print("Performance summary:")
    _print_json(summary)
    return 0


def launch_gui() -> int:
    """Launch the PyQt6 desktop shell."""
    from PyQt6.QtWidgets import QApplication, QMessageBox

    from movie_vault.ui.main_window import MainWindow

    app = QApplication([sys.argv[0]])
    app.setApplicationName("Movie Vault Manager")

    try:
        init_db()
        window = MainWindow()
    except Exception as exc:  # pragma: no cover - interactive GUI error path
        QMessageBox.critical(
            None,
            "Movie Vault Manager",
            f"Failed to start Movie Vault Manager.\n\n{exc}",
        )
        return 1

    window.show()
    return app.exec()


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""
    parser = argparse.ArgumentParser(description="Movie Vault Manager")
    subparsers = parser.add_subparsers(dest="command")

    gui_parser = subparsers.add_parser("gui", help="Launch the PyQt6 desktop shell")
    gui_parser.set_defaults(func=lambda _: launch_gui())

    init_db_parser = subparsers.add_parser("init-db", help="Initialize the SQLite database")
    init_db_parser.set_defaults(func=handle_init_db)

    create_identity_parser = subparsers.add_parser(
        "create-hdd-identity",
        help="Create or reuse an HDD identity file and register it in the database",
    )
    create_identity_parser.add_argument("root_path", help="Root path of the external HDD")
    create_identity_parser.add_argument("display_name", help="Display name for the HDD")
    create_identity_parser.set_defaults(func=handle_create_hdd_identity)

    discover_hdds_parser = subparsers.add_parser(
        "discover-hdds",
        help="Discover active HDDs by scanning likely mount roots",
    )
    discover_hdds_parser.set_defaults(func=handle_discover_hdds)

    list_hdds_parser = subparsers.add_parser(
        "list-hdds",
        help="List registered HDDs from the SQLite database",
    )
    list_hdds_parser.set_defaults(func=handle_list_hdds)

    backup_db_parser = subparsers.add_parser(
        "backup-db",
        help="Create a full SQLite database backup at the selected destination",
    )
    backup_db_parser.add_argument(
        "destination_path",
        help="Destination path for the backup .db file",
    )
    backup_db_parser.set_defaults(func=handle_backup_db)

    export_json_parser = subparsers.add_parser(
        "export-json",
        help="Export HDDs, library items, tags, and scan history to JSON",
    )
    export_json_parser.add_argument(
        "destination_path",
        help="Destination path for the exported .json file",
    )
    export_json_parser.set_defaults(func=handle_export_json)

    import_json_parser = subparsers.add_parser(
        "import-json",
        help="Import a JSON export into the current SQLite database",
    )
    import_json_parser.add_argument(
        "source_path",
        help="Path to a previously exported .json file",
    )
    import_json_parser.set_defaults(func=handle_import_json)

    perf_summary_parser = subparsers.add_parser(
        "perf-summary",
        help="Print high-level counts and parent-path stats for performance diagnostics",
    )
    perf_summary_parser.set_defaults(func=handle_perf_summary)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the Movie Vault Manager CLI or launch the GUI."""
    argv = list(sys.argv[1:] if argv is None else argv)

    if not argv:
        return launch_gui()

    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if not hasattr(args, "func"):
            parser.print_help()
            return 1
        return args.func(args)
    except Exception as exc:  # pragma: no cover - error path for CLI usability
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
