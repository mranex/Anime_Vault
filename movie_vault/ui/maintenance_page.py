"""Maintenance page for backups, JSON export, and JSON import."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from movie_vault.core.backup import (
    backup_database,
    export_library_to_json,
    import_library_from_json,
)
from movie_vault.core.paths import get_backups_dir, get_data_dir, get_database_path
from movie_vault.ui.components import (
    PageHeader,
    SectionHeader,
    create_scrollable_page,
    set_button_icon,
    set_button_variant,
)
from movie_vault.ui.icons import get_pixmap


def _format_size(size_bytes: int) -> str:
    """Format a byte size in a human-readable form."""
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(size_bytes)

    for unit in units:
        if value < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024

    return f"{size_bytes} B"


def _timestamp_slug() -> str:
    """Return a local timestamp suitable for suggested filenames."""
    return datetime.now().strftime("%Y-%m-%d_%H%M%S")


def _open_in_file_explorer(folder_path: Path) -> None:
    """Open a folder in the system file explorer."""
    if sys.platform.startswith("win"):
        os.startfile(str(folder_path))
        return
    if sys.platform == "darwin":
        subprocess.run(["open", str(folder_path)], check=False)
        return
    subprocess.run(["xdg-open", str(folder_path)], check=False)


class MaintenancePage(QWidget):
    """Page for database backup and JSON export/import workflows."""

    def __init__(
        self,
        on_data_changed: Callable[[], None] | None = None,
        status_message_callback: Callable[[str, int], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_data_changed = on_data_changed
        self._status_message_callback = status_message_callback

        root_layout = create_scrollable_page(self, spacing=22)
        root_layout.addWidget(
            PageHeader(
                "maintenance",
                "Maintenance",
                "Protect your Movie Vault Manager data with full database backups, portable JSON exports, and safe merge imports.",
            )
        )

        root_layout.addWidget(
            self._build_data_location_card()
        )
        root_layout.addWidget(
            self._build_action_card(
                icon_name="database",
                title="Database Backup",
                description=(
                    "Create a full copy of the SQLite database. This is the most complete backup and preserves the app exactly as stored today."
                ),
                button_label="Backup Database",
                button_icon="database",
                click_handler=self.handle_backup_database,
                primary=True,
            )
        )
        root_layout.addWidget(
            self._build_action_card(
                icon_name="export",
                title="Export Library JSON",
                description=(
                    "Export HDDs, library items, tags, metadata, scan history, and random history to a portable UTF-8 JSON file."
                ),
                button_label="Export JSON",
                button_icon="export",
                click_handler=self.handle_export_json,
            )
        )
        root_layout.addWidget(
            self._build_action_card(
                icon_name="import",
                title="Import Library JSON",
                description=(
                    "Merge a previous JSON export into the current database. Existing rows are kept, and a timestamped database backup is created first."
                ),
                button_label="Import JSON",
                button_icon="import",
                click_handler=self.handle_import_json,
            )
        )

        note_card = QFrame()
        note_card.setObjectName("card")
        note_layout = QVBoxLayout(note_card)
        note_layout.setContentsMargins(20, 20, 20, 20)
        note_layout.setSpacing(10)
        note_layout.addWidget(
            SectionHeader(
                "warning",
                "What Changes And What Does Not",
                "Backups and imports only affect the local app database. HDD identity files on disk and movie folders are never created, overwritten, or deleted here.",
            )
        )

        root_layout.addWidget(note_card)
        root_layout.addStretch()

        self.refresh_data()

    def _show_status(self, message: str, timeout: int = 3200) -> None:
        """Show a short status-bar message when available."""
        if self._status_message_callback is not None:
            self._status_message_callback(message, timeout)

    def _build_action_card(
        self,
        icon_name: str,
        title: str,
        description: str,
        button_label: str,
        button_icon: str,
        click_handler: Callable[[], None],
        primary: bool = False,
    ) -> QFrame:
        """Build one maintenance action card."""
        card = QFrame()
        card.setObjectName("card")

        layout = QHBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(18)

        icon_label = QLabel()
        icon_label.setObjectName("cardHeroIcon")
        icon_label.setPixmap(get_pixmap(icon_name, color="#7DD3FC", size=28))
        icon_label.setFixedSize(36, 36)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")

        description_label = QLabel(description)
        description_label.setObjectName("maintenanceNote")
        description_label.setWordWrap(True)

        button = QPushButton(button_label)
        set_button_variant(button, "primary" if primary else "secondary")
        set_button_icon(button, button_icon, color="#F8FAFC" if primary else "#CBD5E1")
        button.clicked.connect(click_handler)

        text_layout.addWidget(title_label)
        text_layout.addWidget(description_label)

        layout.addWidget(icon_label, 0)
        layout.addLayout(text_layout, 1)
        layout.addWidget(button)

        return card

    def _build_data_location_card(self) -> QFrame:
        """Build the card that explains where the active database lives."""
        card = QFrame()
        card.setObjectName("card")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        layout.addWidget(
            SectionHeader(
                "database",
                "Current App Data",
                "The SQLite database and automatic backups live outside the EXE in frozen mode so your data survives restarts and app updates.",
            )
        )

        path_row = QHBoxLayout()
        path_row.setContentsMargins(0, 0, 0, 0)
        path_row.setSpacing(12)

        path_text_layout = QVBoxLayout()
        path_text_layout.setContentsMargins(0, 0, 0, 0)
        path_text_layout.setSpacing(6)

        path_label = QLabel("Current database path")
        path_label.setObjectName("cardTitle")

        self.database_path_label = QLabel("-")
        self.database_path_label.setObjectName("detailValue")
        self.database_path_label.setWordWrap(True)
        self.database_path_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        self.backups_path_label = QLabel("-")
        self.backups_path_label.setObjectName("maintenanceNote")
        self.backups_path_label.setWordWrap(True)
        self.backups_path_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        path_text_layout.addWidget(path_label)
        path_text_layout.addWidget(self.database_path_label)
        path_text_layout.addWidget(self.backups_path_label)

        open_folder_button = QPushButton("Open Data Folder")
        set_button_variant(open_folder_button, "secondary")
        set_button_icon(open_folder_button, "folder-open")
        open_folder_button.clicked.connect(self.handle_open_data_folder)

        path_row.addLayout(path_text_layout, 1)
        path_row.addWidget(open_folder_button, 0)

        layout.addLayout(path_row)
        return card

    def refresh_data(self) -> None:
        """Maintenance has no live table data but supports shell refresh hooks."""
        self.database_path_label.setText(str(get_database_path()))
        self.backups_path_label.setText(f"Automatic backups: {get_backups_dir()}")

    def handle_backup_database(self) -> None:
        """Create a full SQLite database backup at a chosen path."""
        suggested_path = get_backups_dir() / f"movie_vault_backup_{_timestamp_slug()}.db"
        destination_path, _selected_filter = QFileDialog.getSaveFileName(
            self,
            "Save Database Backup",
            str(suggested_path),
            "SQLite Database (*.db);;All Files (*)",
        )
        if not destination_path:
            return

        try:
            summary = backup_database(destination_path)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Backup Database",
                f"Could not create the database backup.\n\n{exc}",
            )
            return

        self._show_status("Database backup created successfully.")
        QMessageBox.information(
            self,
            "Backup Database",
            "\n".join(
                [
                    "Database backup created successfully.",
                    "",
                    f"Destination: {summary['destination_path']}",
                    f"Size: {_format_size(int(summary['size_bytes']))}",
                ]
            ),
        )

    def handle_export_json(self) -> None:
        """Export the current app data to a JSON file."""
        suggested_path = get_data_dir() / f"movie_vault_export_{_timestamp_slug()}.json"
        destination_path, _selected_filter = QFileDialog.getSaveFileName(
            self,
            "Export Library JSON",
            str(suggested_path),
            "JSON Files (*.json);;All Files (*)",
        )
        if not destination_path:
            return

        try:
            summary = export_library_to_json(destination_path)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Export JSON",
                f"Could not export the library data.\n\n{exc}",
            )
            return

        self._show_status("Library JSON exported successfully.")
        QMessageBox.information(
            self,
            "Export JSON",
            "\n".join(
                [
                    "Library JSON exported successfully.",
                    "",
                    f"Destination: {summary['destination_path']}",
                    f"Size: {_format_size(int(summary['size_bytes']))}",
                    f"HDDs: {summary['hdds_exported']}",
                    f"Library items: {summary['library_items_exported']}",
                    f"Tags: {summary['tags_exported']}",
                    f"Item-tag links: {summary['item_tag_links_exported']}",
                    f"Scan history rows: {summary['scan_history_exported']}",
                    f"Random history rows: {summary['random_history_exported']}",
                ]
            ),
        )

    def handle_import_json(self) -> None:
        """Import a previous JSON export into the current database."""
        source_path, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Import Library JSON",
            str(get_data_dir()),
            "JSON Files (*.json);;All Files (*)",
        )
        if not source_path:
            return

        confirmation = QMessageBox.question(
            self,
            "Import Library JSON",
            "\n".join(
                [
                    "Import this JSON export into the current database?",
                    "",
                    "This will merge data into the current SQLite database.",
                    "Existing data will not be deleted.",
                    "A timestamped database backup will be created first.",
                    "HDD identity files on disk will not be changed.",
                ]
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if confirmation != QMessageBox.StandardButton.Yes:
            return

        try:
            summary = import_library_from_json(source_path)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Import JSON",
                f"Could not import the JSON export.\n\n{exc}",
            )
            return

        if self._on_data_changed is not None:
            self._on_data_changed()

        backup_summary = summary["backup_created"]
        self._show_status("JSON import completed and app data refreshed.")
        QMessageBox.information(
            self,
            "Import JSON",
            "\n".join(
                [
                    "Library JSON imported successfully.",
                    "",
                    f"Automatic backup: {backup_summary['destination_path']}",
                    f"HDDs imported: {summary['hdds_imported']}",
                    f"Library items imported: {summary['library_items_imported']}",
                    f"Tags imported: {summary['tags_imported']}",
                    f"Item-tag links imported: {summary['item_tag_links_imported']}",
                    f"Scan history imported: {summary['scan_history_imported']}",
                    f"Random history imported: {summary['random_history_imported']}",
                ]
            ),
        )

    def handle_open_data_folder(self) -> None:
        """Open the current writable app data directory in the file explorer."""
        data_dir = get_data_dir()
        try:
            _open_in_file_explorer(data_dir)
        except OSError as exc:
            QMessageBox.critical(
                self,
                "Open Data Folder",
                f"Could not open the app data folder.\n\n{exc}",
            )
            return

        self._show_status("Opened the current app data folder.")
