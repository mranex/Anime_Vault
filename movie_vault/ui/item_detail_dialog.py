"""Library item detail dialog and shared folder-opening helpers."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from movie_vault.core.db import (
    ITEM_TYPES,
    WATCH_STATUSES,
    get_library_item_by_id,
    get_tags_for_item,
    set_tags_for_item,
    update_library_item_metadata,
)
from movie_vault.core.scanner import build_item_path
from movie_vault.ui.components import PageHeader, SectionHeader, set_button_icon, set_button_variant


def _open_in_file_explorer(folder_path: Path) -> None:
    """Open a folder in the system file explorer."""
    if sys.platform.startswith("win"):
        os.startfile(str(folder_path))
        return
    if sys.platform == "darwin":
        subprocess.run(["open", str(folder_path)], check=False)
        return
    subprocess.run(["xdg-open", str(folder_path)], check=False)


def open_library_item_folder(
    parent: QWidget,
    item: Mapping[str, object],
) -> bool:
    """Open a library item's folder when the HDD is active and the path exists."""
    if not item["hdd_is_active"]:
        QMessageBox.warning(
            parent,
            "Open Folder",
            "This HDD is currently inactive, so the folder cannot be opened.",
        )
        return False

    if item["is_missing"]:
        QMessageBox.warning(
            parent,
            "Open Folder",
            "This item is marked missing, so its folder cannot be opened.",
        )
        return False

    mount_path = item["last_mount_path"]
    if not mount_path:
        QMessageBox.warning(
            parent,
            "Open Folder",
            "This item does not have a current mount path.",
        )
        return False

    folder_path = build_item_path(str(mount_path), str(item["relative_path"] or ""))
    if not folder_path.exists():
        QMessageBox.warning(
            parent,
            "Open Folder",
            f"The folder does not exist at the current mount path.\n\n{folder_path}",
        )
        return False

    try:
        _open_in_file_explorer(folder_path)
    except OSError as exc:
        QMessageBox.critical(
            parent,
            "Open Folder",
            f"Could not open the folder in the system file explorer.\n\n{exc}",
        )
        return False

    return True


class ItemDetailDialog(QDialog):
    """Dialog for editing user-controlled metadata on a library item."""

    def __init__(self, item_id: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._item_id = item_id
        self._item = get_library_item_by_id(item_id)
        if self._item is None:
            raise ValueError(f"Library item '{item_id}' does not exist.")

        self.setWindowTitle("Edit Library Item")
        self.resize(780, 660)
        self.setMinimumSize(700, 580)
        self.setModal(True)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(24, 24, 24, 24)
        root_layout.setSpacing(18)

        root_layout.addWidget(
            PageHeader(
                "edit",
                "Edit Library Item",
                "Update title, type, watch status, rating, notes, and tags without changing HDD identity or the stored relative path.",
            )
        )

        self.warning_label = QLabel()
        self.warning_label.setObjectName("warningLabel")
        self.warning_label.setWordWrap(True)
        self.warning_label.hide()
        root_layout.addWidget(self.warning_label)

        form_card = QFrame()
        form_card.setObjectName("card")
        form_card_layout = QVBoxLayout(form_card)
        form_card_layout.setContentsMargins(20, 20, 20, 20)
        form_card_layout.setSpacing(16)
        form_card_layout.addWidget(
            SectionHeader(
                "edit",
                "Item Metadata",
                "User edits are preserved during rescans. HDD identity and relative path stay read-only here.",
            )
        )

        form_layout = QFormLayout()
        form_layout.setHorizontalSpacing(16)
        form_layout.setVerticalSpacing(14)

        self.title_input = QLineEdit()

        self.hdd_label = self._build_read_only_label()
        self.path_label = self._build_read_only_label()

        self.item_type_combo = QComboBox()
        for item_type in ITEM_TYPES:
            self.item_type_combo.addItem(item_type, item_type)

        self.watch_status_combo = QComboBox()
        for watch_status in WATCH_STATUSES:
            self.watch_status_combo.addItem(watch_status, watch_status)

        self.rating_combo = QComboBox()
        self.rating_combo.addItem("Not set", None)
        for rating in range(1, 6):
            self.rating_combo.addItem(str(rating), rating)

        self.tags_input = QLineEdit()
        self.tags_input.setPlaceholderText("anime, comfort, sitcom")

        self.notes_input = QTextEdit()
        self.notes_input.setPlaceholderText("Optional notes about this item")
        self.notes_input.setMinimumHeight(220)
        self.notes_input.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        form_layout.addRow("Title", self.title_input)
        form_layout.addRow("HDD", self.hdd_label)
        form_layout.addRow("Path", self.path_label)
        form_layout.addRow("Item type", self.item_type_combo)
        form_layout.addRow("Watch status", self.watch_status_combo)
        form_layout.addRow("Rating", self.rating_combo)
        form_layout.addRow("Tags", self.tags_input)
        form_layout.addRow("Notes", self.notes_input)

        form_card_layout.addLayout(form_layout)

        button_layout = QHBoxLayout()
        button_layout.setSpacing(12)

        self.open_folder_button = QPushButton("Open Folder")
        set_button_variant(self.open_folder_button, "secondary")
        set_button_icon(self.open_folder_button, "folder-open")
        self.open_folder_button.clicked.connect(self.handle_open_folder)

        cancel_button = QPushButton("Cancel")
        set_button_variant(cancel_button, "secondary")
        cancel_button.clicked.connect(self.reject)

        save_button = QPushButton("Save")
        set_button_variant(save_button, "primary")
        set_button_icon(save_button, "save", color="#F8FAFC")
        save_button.clicked.connect(self.handle_save)

        button_layout.addWidget(self.open_folder_button)
        button_layout.addStretch()
        button_layout.addWidget(cancel_button)
        button_layout.addWidget(save_button)

        root_layout.addWidget(form_card, 1)
        root_layout.addLayout(button_layout)

        self._load_item()

    def _build_read_only_label(self) -> QLabel:
        """Create a selectable read-only label for fixed item fields."""
        label = QLabel("-")
        label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        label.setObjectName("detailValue")
        return label

    def _load_item(self) -> None:
        """Load the current library item values into the dialog widgets."""
        self._item = get_library_item_by_id(self._item_id)
        if self._item is None:
            raise ValueError(f"Library item '{self._item_id}' does not exist.")

        self.title_input.setText(str(self._item["title"] or ""))
        self.hdd_label.setText(str(self._item["hdd_display_name"] or "-"))
        self.path_label.setText(str(self._item["relative_path"] or "-"))

        item_type_index = self.item_type_combo.findData(self._item["item_type"])
        self.item_type_combo.setCurrentIndex(item_type_index if item_type_index >= 0 else 0)

        watch_status_index = self.watch_status_combo.findData(self._item["watch_status"])
        self.watch_status_combo.setCurrentIndex(
            watch_status_index if watch_status_index >= 0 else 0
        )

        rating_index = self.rating_combo.findData(self._item["rating"])
        self.rating_combo.setCurrentIndex(rating_index if rating_index >= 0 else 0)

        tags_text = ", ".join(get_tags_for_item(self._item_id))
        self.tags_input.setText(tags_text)
        self.notes_input.setPlainText(str(self._item["notes"] or ""))

        warnings: list[str] = []
        if self._item["is_missing"]:
            warnings.append(
                "This item is currently marked missing. Open Folder will stay blocked until the path exists again."
            )
        if not self._item["hdd_is_active"]:
            warnings.append(
                "This item's HDD is currently inactive, so folder access is not available right now."
            )

        if warnings:
            self.warning_label.setText("\n".join(warnings))
            self.warning_label.show()
        else:
            self.warning_label.hide()

    def handle_open_folder(self) -> None:
        """Open the current item's folder without changing the database."""
        item = get_library_item_by_id(self._item_id)
        if item is None:
            QMessageBox.warning(
                self,
                "Open Folder",
                "This library item is no longer available.",
            )
            return
        open_library_item_folder(self, item)

    def handle_save(self) -> None:
        """Validate and save user-editable metadata."""
        title = self.title_input.text()
        item_type = str(self.item_type_combo.currentData())
        watch_status = str(self.watch_status_combo.currentData())
        rating = self.rating_combo.currentData()
        notes = self.notes_input.toPlainText()
        tag_names = [tag.strip() for tag in self.tags_input.text().split(",")]

        try:
            update_library_item_metadata(
                item_id=self._item_id,
                title=title,
                item_type=item_type,
                watch_status=watch_status,
                rating=rating,
                notes=notes,
            )
            set_tags_for_item(self._item_id, tag_names)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Save Item Details",
                f"Could not save the item details.\n\n{exc}",
            )
            return

        self.accept()
