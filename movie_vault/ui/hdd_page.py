"""HDD Manager page for Movie Vault Manager."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from movie_vault.core.db import (
    count_library_items_for_hdd,
    count_scan_history_for_hdd,
    get_hdd_by_uuid,
    list_hdds,
    remove_hdd,
)
from movie_vault.core.hdd_identifier import (
    IDENTITY_FILENAME,
    IdentityFileError,
    refresh_active_hdds_in_db,
    register_hdd_root,
)
from movie_vault.ui.components import (
    EmptyStateCard,
    PageHeader,
    SectionHeader,
    configure_table,
    create_scrollable_page,
    set_button_icon,
    set_button_variant,
)


class HDDPage(QWidget):
    """Read-only table view for registered HDDs."""

    def __init__(
        self,
        on_hdd_refresh: Callable[[], None] | None = None,
        status_message_callback: Callable[[str, int], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_hdd_refresh = on_hdd_refresh
        self._status_message_callback = status_message_callback
        self._current_hdds: list[dict[str, object]] = []

        root_layout = create_scrollable_page(self, spacing=22)

        root_layout.addWidget(
            PageHeader(
                "drive",
                "HDD Manager",
                "Register, import, refresh, and safely remove drive records from the app database without touching files on disk.",
            )
        )

        actions_panel = QFrame()
        actions_panel.setObjectName("card")
        actions_layout = QHBoxLayout(actions_panel)
        actions_layout.setContentsMargins(20, 20, 20, 20)
        actions_layout.setSpacing(12)

        register_button = QPushButton("Register New HDD")
        set_button_variant(register_button, "primary")
        set_button_icon(register_button, "plus", color="#F8FAFC")
        register_button.clicked.connect(self.handle_register_new_hdd)

        import_button = QPushButton("Import Existing HDD")
        set_button_variant(import_button, "secondary")
        set_button_icon(import_button, "import")
        import_button.clicked.connect(self.handle_import_existing_hdd)

        refresh_button = QPushButton("Refresh Active HDDs")
        set_button_variant(refresh_button, "secondary")
        set_button_icon(refresh_button, "refresh")
        refresh_button.clicked.connect(self.handle_refresh_active_hdds)

        self.remove_button = QPushButton("Remove HDD")
        set_button_variant(self.remove_button, "danger")
        set_button_icon(self.remove_button, "trash", color="#FFE4E6")
        self.remove_button.setEnabled(False)
        self.remove_button.clicked.connect(self.handle_remove_hdd)

        reload_button = QPushButton("Reload Table")
        set_button_variant(reload_button, "secondary")
        set_button_icon(reload_button, "refresh")
        reload_button.clicked.connect(self.reload_table)

        actions_layout.addWidget(register_button)
        actions_layout.addWidget(import_button)
        actions_layout.addWidget(refresh_button)
        actions_layout.addWidget(self.remove_button)
        actions_layout.addWidget(reload_button)
        actions_layout.addStretch()

        table_panel = QFrame()
        table_panel.setObjectName("card")
        table_panel_layout = QVBoxLayout(table_panel)
        table_panel_layout.setContentsMargins(22, 22, 22, 22)
        table_panel_layout.setSpacing(16)

        table_panel_layout.addWidget(
            SectionHeader(
                "drive",
                "Registered HDDs",
                "Each drive is tracked by its stable HDD identity file instead of by drive letter.",
            )
        )

        self.empty_state = EmptyStateCard(
            "drive",
            "No registered HDDs yet",
            "Register a new drive or import an existing HDD identity file to start tracking storage locations in the vault.",
            action_text="Register New HDD",
            action_callback=self.handle_register_new_hdd,
        )

        self.hdd_table = QTableWidget(0, 5)
        self.hdd_table.setHorizontalHeaderLabels(
            ["Name", "UUID", "Status", "Last Mount Path", "Last Seen"]
        )
        configure_table(self.hdd_table)
        self.hdd_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.hdd_table.setMinimumHeight(360)
        self.hdd_table.itemSelectionChanged.connect(self._update_remove_button_state)
        header = self.hdd_table.horizontalHeader()
        header.setSectionResizeMode(0, header.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, header.ResizeMode.Stretch)
        header.setSectionResizeMode(2, header.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, header.ResizeMode.Stretch)
        header.setSectionResizeMode(4, header.ResizeMode.ResizeToContents)

        table_panel_layout.addWidget(self.empty_state)
        table_panel_layout.addWidget(self.hdd_table)

        safety_note = QFrame()
        safety_note.setObjectName("card")
        safety_layout = QVBoxLayout(safety_note)
        safety_layout.setContentsMargins(18, 18, 18, 18)
        safety_layout.setSpacing(8)
        safety_layout.addWidget(
            SectionHeader(
                "warning",
                "Safety Note",
                "Removing an HDD here only clears Movie Vault Manager database records. It does not delete files or .movie_vault_hdd.json on the drive.",
            )
        )

        root_layout.addWidget(actions_panel)
        root_layout.addWidget(table_panel)
        root_layout.addWidget(safety_note)
        root_layout.addStretch()

        self.reload_table()

    def _show_status(self, message: str, timeout: int = 3200) -> None:
        """Show a short status-bar message when available."""
        if self._status_message_callback is not None:
            self._status_message_callback(message, timeout)

    def _choose_root_folder(self, title: str) -> Path | None:
        """Open a folder picker and return the selected path."""
        selected_folder = QFileDialog.getExistingDirectory(self, title, str(Path.home()))
        if not selected_folder:
            return None
        return Path(selected_folder)

    def _suggest_display_name(self, root_path: Path) -> str:
        """Suggest a display name based on the selected root path."""
        if root_path.name:
            return root_path.name
        if root_path.drive:
            return root_path.drive.rstrip("\\/")
        return str(root_path)

    def _refresh_views_after_change(self) -> None:
        """Reload the local table and notify other views to refresh."""
        self.reload_table()
        if self._on_hdd_refresh is not None:
            self._on_hdd_refresh()

    def _selected_hdd_uuid(self) -> str | None:
        """Return the selected HDD UUID from the current row selection."""
        selected_rows = self.hdd_table.selectionModel().selectedRows()
        if not selected_rows:
            return None

        row_index = selected_rows[0].row()
        item = self.hdd_table.item(row_index, 0)
        if item is None:
            return None

        hdd_uuid = item.data(Qt.ItemDataRole.UserRole)
        return str(hdd_uuid) if hdd_uuid else None

    def _update_remove_button_state(self) -> None:
        """Enable or disable the remove button based on selection state."""
        self.remove_button.setEnabled(self._selected_hdd_uuid() is not None)

    def handle_register_new_hdd(self) -> None:
        """Create a new HDD identity file or safely reuse an existing one."""
        root_path = self._choose_root_folder("Select HDD Root Folder")
        if root_path is None:
            return

        display_name, accepted = QInputDialog.getText(
            self,
            "Register New HDD",
            "Display name:",
            text=self._suggest_display_name(root_path),
        )
        if not accepted:
            return

        display_name = display_name.strip()
        if not display_name:
            QMessageBox.warning(
                self,
                "Register New HDD",
                "Display name cannot be empty.",
            )
            return

        try:
            result = register_hdd_root(
                root_path=root_path,
                display_name=display_name,
                create_if_missing=True,
            )
        except FileNotFoundError:
            QMessageBox.critical(
                self,
                "Register New HDD",
                "The selected folder does not exist anymore.",
            )
            return
        except PermissionError as exc:
            QMessageBox.critical(
                self,
                "Register New HDD",
                f"Could not create identity file. Check folder permissions.\n\n{exc}",
            )
            return
        except IdentityFileError as exc:
            identity_path = root_path / IDENTITY_FILENAME
            if identity_path.exists():
                QMessageBox.critical(
                    self,
                    "Register New HDD",
                    f"This folder already contains an invalid {IDENTITY_FILENAME} file.\n\n"
                    f"It was not overwritten.\n\n{exc}",
                )
            else:
                QMessageBox.critical(
                    self,
                    "Register New HDD",
                    f"Could not create or read the HDD identity file.\n\n{exc}",
                )
            return
        except OSError as exc:
            QMessageBox.critical(
                self,
                "Register New HDD",
                f"Could not create identity file. Check folder permissions.\n\n{exc}",
            )
            return
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Register New HDD",
                f"Could not register the HDD.\n\n{exc}",
            )
            return

        self._refresh_views_after_change()

        if result["created"]:
            self._show_status("HDD registered and identity file created.")
            QMessageBox.information(
                self,
                "Register New HDD",
                f"HDD registered successfully.\n\n"
                f"Identity file created at:\n{result['identity_path']}",
            )
            return

        self._show_status("Existing HDD identity imported without overwriting.")
        QMessageBox.warning(
            self,
            "Register New HDD",
            f"This folder already has an HDD identity file.\n\n"
            f"The existing identity was imported and kept unchanged.\n\n"
            f"If you only want to reuse an existing identity, you can also use "
            f"Import Existing HDD.",
        )

    def handle_import_existing_hdd(self) -> None:
        """Import an existing HDD identity file from a selected root folder."""
        root_path = self._choose_root_folder("Select HDD Root Folder With Existing Identity")
        if root_path is None:
            return

        try:
            result = register_hdd_root(root_path=root_path, create_if_missing=False)
        except FileNotFoundError:
            if not root_path.exists():
                message = "The selected folder does not exist anymore."
            else:
                message = f"This folder does not contain a valid {IDENTITY_FILENAME} file."
            QMessageBox.critical(self, "Import Existing HDD", message)
            return
        except IdentityFileError as exc:
            QMessageBox.critical(
                self,
                "Import Existing HDD",
                f"This folder does not contain a valid {IDENTITY_FILENAME} file.\n\n{exc}",
            )
            return
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Import Existing HDD",
                f"Could not import the HDD identity.\n\n{exc}",
            )
            return

        self._refresh_views_after_change()
        self._show_status("Existing HDD identity imported into the app database.")
        QMessageBox.information(
            self,
            "Import Existing HDD",
            f"HDD imported successfully.\n\n"
            f"Identity file:\n{result['identity_path']}",
        )

    def handle_refresh_active_hdds(self) -> None:
        """Refresh active HDDs via the backend discovery routine."""
        try:
            active_hdds = refresh_active_hdds_in_db()
            self._refresh_views_after_change()
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Refresh Active HDDs",
                f"Could not refresh active HDDs.\n\n{exc}",
            )
            return

        self._show_status(
            f"Active HDDs refreshed. {len(active_hdds)} currently detected."
        )

    def handle_remove_hdd(self) -> None:
        """Remove the selected HDD and its dependent app data from SQLite."""
        selected_hdd_uuid = self._selected_hdd_uuid()
        if selected_hdd_uuid is None:
            QMessageBox.warning(
                self,
                "Remove HDD",
                "Select an HDD row before trying to remove it.",
            )
            return

        hdd = get_hdd_by_uuid(selected_hdd_uuid)
        if hdd is None:
            QMessageBox.warning(
                self,
                "Remove HDD",
                "The selected HDD no longer exists in the app database.",
            )
            self.reload_table()
            return

        library_item_count = count_library_items_for_hdd(selected_hdd_uuid)
        scan_history_count = count_scan_history_for_hdd(selected_hdd_uuid)
        confirmation_message = "\n".join(
            [
                "Remove HDD from Movie Vault Manager?",
                "",
                f"HDD: {hdd['display_name']}",
                f"UUID: {hdd['hdd_uuid']}",
                "",
                "This will remove this HDD record, its library items, tag links, "
                "and scan history from the app database.",
                "",
                f"Library items in app database: {library_item_count}",
                f"Scan history rows in app database: {scan_history_count}",
                "",
                "This will NOT delete files from the HDD.",
                f"This will NOT delete {IDENTITY_FILENAME}.",
                "",
                "If this HDD is still plugged in, Refresh Active HDDs may discover "
                "it again later.",
                "You can import this HDD again later.",
            ]
        )

        confirmation = QMessageBox.question(
            self,
            "Remove HDD",
            confirmation_message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirmation != QMessageBox.StandardButton.Yes:
            return

        try:
            summary = remove_hdd(selected_hdd_uuid)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Remove HDD",
                f"Could not remove the HDD from the app database.\n\n{exc}",
            )
            return

        if summary["removed_hdd_count"] == 0:
            QMessageBox.warning(
                self,
                "Remove HDD",
                "The selected HDD was not found in the app database.",
            )
            self.reload_table()
            return

        self._refresh_views_after_change()
        self._show_status("HDD removed from the app database.")
        QMessageBox.information(
            self,
            "Remove HDD",
            "\n".join(
                [
                    "HDD removed from Movie Vault Manager.",
                    "",
                    f"HDD: {hdd['display_name']}",
                    f"UUID: {summary['hdd_uuid']}",
                    "",
                    f"Removed library items: {summary['removed_library_items_count']}",
                    f"Removed item-tag links: {summary['removed_item_tag_links_count']}",
                    f"Removed scan history rows: {summary['removed_scan_history_count']}",
                    f"Removed random history rows: {summary['removed_random_history_count']}",
                    "",
                    "Files on the HDD were not deleted.",
                    f"{IDENTITY_FILENAME} was not deleted.",
                ]
            ),
        )

    def refresh_data(self) -> None:
        """Refresh the HDD table."""
        self.reload_table()

    def reload_table(self) -> None:
        """Reload the table using registered HDD records from SQLite."""
        self._current_hdds = list_hdds()
        self.hdd_table.clearSelection()
        self.hdd_table.setRowCount(len(self._current_hdds))

        for row_index, hdd in enumerate(self._current_hdds):
            row_values = [
                hdd["display_name"] or "",
                hdd["hdd_uuid"] or "",
                "Active" if hdd["is_active"] else "Inactive",
                hdd["last_mount_path"] or "",
                hdd["last_seen_at"] or "",
            ]

            for column_index, value in enumerate(row_values):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setToolTip(str(value))
                if column_index == 0:
                    item.setData(Qt.ItemDataRole.UserRole, hdd["hdd_uuid"])
                self.hdd_table.setItem(row_index, column_index, item)

        has_rows = bool(self._current_hdds)
        self.hdd_table.setVisible(has_rows)
        self.empty_state.setVisible(not has_rows)
        self._update_remove_button_state()
