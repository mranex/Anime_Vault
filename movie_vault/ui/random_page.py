"""Advanced Random Picker page for Movie Vault Manager."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from movie_vault.core.db import (
    get_library_item_by_id,
    get_random_stats_for_item,
    list_hdds,
    list_item_types,
    list_random_history,
    list_watch_statuses,
    update_library_item_watch_status,
)
from movie_vault.core.randomizer import pick_random_item
from movie_vault.core.scanner import build_item_path
from movie_vault.ui.components import (
    EmptyStateCard,
    PageHeader,
    SectionHeader,
    configure_table,
    create_scrollable_page,
    set_button_icon,
    set_button_variant,
)
from movie_vault.ui.icons import get_pixmap
from movie_vault.ui.item_detail_dialog import ItemDetailDialog, open_library_item_folder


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


def _parse_tag_input(raw_value: str) -> list[str]:
    """Convert a comma-separated tag string into a normalized list."""
    normalized_tags: list[str] = []
    seen_keys: set[str] = set()

    for fragment in raw_value.split(","):
        cleaned_fragment = fragment.strip()
        if not cleaned_fragment:
            continue
        dedupe_key = cleaned_fragment.casefold()
        if dedupe_key in seen_keys:
            continue
        seen_keys.add(dedupe_key)
        normalized_tags.append(cleaned_fragment)

    return normalized_tags


class RandomPage(QWidget):
    """Advanced random selection page for library items."""

    def __init__(
        self,
        on_library_changed: Callable[[], None] | None = None,
        status_message_callback: Callable[[str, int], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_library_changed = on_library_changed
        self._status_message_callback = status_message_callback
        self._selected_item_id: int | None = None
        self._current_candidate_count: int | None = None
        self._current_fallback_used = False
        self._history_rows: list[dict[str, object]] = []
        self._watch_status_checkboxes: dict[str, QCheckBox] = {}

        root_layout = create_scrollable_page(self, spacing=22)
        root_layout.addWidget(
            PageHeader(
                "random",
                "Random Picker",
                "Use focused filters, avoid recent repeats, and keep a quick trail of what the vault has already surfaced for you.",
            )
        )

        filters_panel = QFrame()
        filters_panel.setObjectName("card")
        filters_panel_layout = QVBoxLayout(filters_panel)
        filters_panel_layout.setContentsMargins(22, 22, 22, 22)
        filters_panel_layout.setSpacing(16)
        filters_panel_layout.addWidget(
            SectionHeader(
                "random",
                "Advanced Filters",
                "Tune the source, status, tags, quality, and recent-pick rules before asking the vault for a random suggestion.",
            )
        )

        self.hdd_combo = QComboBox()
        self.item_type_combo = QComboBox()
        self.min_rating_combo = QComboBox()
        self.min_rating_combo.addItem("Any rating", None)
        for rating_value in range(1, 6):
            self.min_rating_combo.addItem(f"{rating_value}+", rating_value)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Title contains...")

        self.include_tags_input = QLineEdit()
        self.include_tags_input.setPlaceholderText("anime, comfort")

        self.exclude_tags_input = QLineEdit()
        self.exclude_tags_input.setPlaceholderText("horror, dropped-mood")

        self.tag_match_mode_combo = QComboBox()
        self.tag_match_mode_combo.addItem("Match any tag", "any")
        self.tag_match_mode_combo.addItem("Match all tags", "all")

        self.active_only_checkbox = QCheckBox("Active HDDs only")
        self.active_only_checkbox.setChecked(True)

        self.include_missing_checkbox = QCheckBox("Include missing")
        self.require_videos_checkbox = QCheckBox("Require video files")

        self.avoid_recent_checkbox = QCheckBox("Avoid recently picked")
        self.avoid_recent_checkbox.setChecked(True)

        self.avoid_recent_spinbox = QSpinBox()
        self.avoid_recent_spinbox.setRange(1, 500)
        self.avoid_recent_spinbox.setValue(20)

        filter_grid = QGridLayout()
        filter_grid.setHorizontalSpacing(16)
        filter_grid.setVerticalSpacing(16)

        source_card, source_layout = self._build_filter_card(
            "drive",
            "Source",
            "Choose where random picks may come from.",
        )
        source_layout.addWidget(QLabel("HDD"), 0, 0)
        source_layout.addWidget(self.hdd_combo, 0, 1)
        source_layout.addWidget(QLabel("Search"), 1, 0)
        source_layout.addWidget(self.search_input, 1, 1)
        source_layout.addWidget(QLabel("Item type"), 2, 0)
        source_layout.addWidget(self.item_type_combo, 2, 1)
        source_layout.addWidget(self.active_only_checkbox, 3, 0)
        source_layout.addWidget(self.include_missing_checkbox, 3, 1)

        status_card, status_layout = self._build_filter_card(
            "watch",
            "Status",
            "Default picks focus on items that are not finished yet.",
        )
        row_index = 0
        for watch_status in list_watch_statuses():
            checkbox = QCheckBox(watch_status.capitalize())
            checkbox.setChecked(watch_status in {"unwatched", "watching"})
            self._watch_status_checkboxes[watch_status] = checkbox
            status_layout.addWidget(checkbox, row_index // 2, row_index % 2)
            row_index += 1

        tags_card, tags_layout = self._build_filter_card(
            "tag",
            "Tags",
            "Include and exclude tags with comma-separated text filters.",
        )
        tags_layout.addWidget(QLabel("Include tags"), 0, 0)
        tags_layout.addWidget(self.include_tags_input, 0, 1)
        tags_layout.addWidget(QLabel("Exclude tags"), 1, 0)
        tags_layout.addWidget(self.exclude_tags_input, 1, 1)
        tags_layout.addWidget(QLabel("Match mode"), 2, 0)
        tags_layout.addWidget(self.tag_match_mode_combo, 2, 1)

        quality_card, quality_layout = self._build_filter_card(
            "spark",
            "Quality & History",
            "Control rating, video requirements, and how strongly recent picks are avoided.",
        )
        quality_layout.addWidget(QLabel("Minimum rating"), 0, 0)
        quality_layout.addWidget(self.min_rating_combo, 0, 1)
        quality_layout.addWidget(self.require_videos_checkbox, 1, 0, 1, 2)
        quality_layout.addWidget(self.avoid_recent_checkbox, 2, 0)
        quality_layout.addWidget(self.avoid_recent_spinbox, 2, 1)

        filter_grid.addWidget(source_card, 0, 0)
        filter_grid.addWidget(status_card, 0, 1)
        filter_grid.addWidget(tags_card, 1, 0)
        filter_grid.addWidget(quality_card, 1, 1)

        filters_panel_layout.addLayout(filter_grid)

        action_row = QHBoxLayout()
        action_row.setSpacing(12)

        self.random_pick_button = QPushButton("Random Pick")
        set_button_variant(self.random_pick_button, "primary")
        set_button_icon(self.random_pick_button, "random", color="#F8FAFC")
        self.random_pick_button.clicked.connect(self.handle_random_pick)

        self.random_again_button = QPushButton("Random Again")
        set_button_variant(self.random_again_button, "secondary")
        set_button_icon(self.random_again_button, "spark")
        self.random_again_button.clicked.connect(self.handle_random_pick)

        clear_filters_button = QPushButton("Clear Filters")
        set_button_variant(clear_filters_button, "secondary")
        set_button_icon(clear_filters_button, "refresh")
        clear_filters_button.clicked.connect(self.handle_clear_filters)

        action_row.addStretch()
        action_row.addWidget(self.random_pick_button)
        action_row.addWidget(self.random_again_button)
        action_row.addWidget(clear_filters_button)
        filters_panel_layout.addLayout(action_row)

        self.avoid_recent_checkbox.toggled.connect(self.avoid_recent_spinbox.setEnabled)

        self.result_card = QFrame()
        self.result_card.setObjectName("resultCard")
        result_layout = QVBoxLayout(self.result_card)
        result_layout.setContentsMargins(22, 22, 22, 22)
        result_layout.setSpacing(16)
        result_layout.addWidget(
            SectionHeader(
                "spark",
                "Selection Result",
                "The chosen item appears here with quick actions and the latest random stats.",
            )
        )

        self.result_notice_label = QLabel("")
        self.result_notice_label.setObjectName("warningLabel")
        self.result_notice_label.setWordWrap(True)
        self.result_notice_label.hide()

        self.result_stack = QStackedWidget()
        self.result_placeholder = self._build_result_placeholder()
        self.result_details_widget = self._build_result_details_widget()
        self.result_stack.addWidget(self.result_placeholder)
        self.result_stack.addWidget(self.result_details_widget)

        result_layout.addWidget(self.result_notice_label)
        result_layout.addWidget(self.result_stack)

        history_panel = QFrame()
        history_panel.setObjectName("card")
        history_layout = QVBoxLayout(history_panel)
        history_layout.setContentsMargins(22, 22, 22, 22)
        history_layout.setSpacing(16)
        history_layout.addWidget(
            SectionHeader(
                "random",
                "Recent Random History",
                "Newest picks appear first. Double-click any row to load it back into the result panel.",
            )
        )

        self.history_empty_state = EmptyStateCard(
            "random",
            "No recent picks yet",
            "Once you start using Random Pick, the latest results will appear here and help the app avoid quick repeats.",
        )

        self.history_table = QTableWidget(0, 6)
        self.history_table.setHorizontalHeaderLabels(
            ["Picked at", "Title", "HDD", "Status", "Type", "Rating"]
        )
        configure_table(self.history_table)
        self.history_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.history_table.setMinimumHeight(280)
        self.history_table.cellDoubleClicked.connect(self.handle_history_row_double_clicked)

        history_header = self.history_table.horizontalHeader()
        history_header.setSectionResizeMode(0, history_header.ResizeMode.ResizeToContents)
        history_header.setSectionResizeMode(1, history_header.ResizeMode.Stretch)
        history_header.setSectionResizeMode(2, history_header.ResizeMode.ResizeToContents)
        history_header.setSectionResizeMode(3, history_header.ResizeMode.ResizeToContents)
        history_header.setSectionResizeMode(4, history_header.ResizeMode.ResizeToContents)
        history_header.setSectionResizeMode(5, history_header.ResizeMode.ResizeToContents)

        history_layout.addWidget(self.history_empty_state)
        history_layout.addWidget(self.history_table)

        root_layout.addWidget(filters_panel)
        root_layout.addWidget(self.result_card)
        root_layout.addWidget(history_panel)
        root_layout.addStretch()

        self._reset_filters(announce=False)
        self.refresh_data()

    def _show_status(self, message: str, timeout: int = 3200) -> None:
        """Show a short status-bar message when available."""
        if self._status_message_callback is not None:
            self._status_message_callback(message, timeout)

    def _build_filter_card(
        self,
        icon_name: str,
        title: str,
        subtitle: str,
    ) -> tuple[QFrame, QGridLayout]:
        """Create a compact filter card with a section header."""
        card = QFrame()
        card.setObjectName("filterCard")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)
        layout.addWidget(SectionHeader(icon_name, title, subtitle))

        form_layout = QGridLayout()
        form_layout.setHorizontalSpacing(12)
        form_layout.setVerticalSpacing(10)
        layout.addLayout(form_layout)
        return card, form_layout

    def _build_result_placeholder(self) -> QWidget:
        """Create the empty state shown before or instead of a pick."""
        placeholder = QWidget()
        layout = QVBoxLayout(placeholder)
        layout.setContentsMargins(0, 12, 0, 12)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_label = QLabel()
        icon_label.setPixmap(get_pixmap("random", color="#60A5FA", size=42))
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.placeholder_title_label = QLabel("No selection yet")
        self.placeholder_title_label.setObjectName("emptyStateTitle")
        self.placeholder_title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.placeholder_message_label = QLabel(
            "Click Random Pick to choose something from the current filters."
        )
        self.placeholder_message_label.setObjectName("emptyStateText")
        self.placeholder_message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder_message_label.setWordWrap(True)

        layout.addWidget(icon_label)
        layout.addWidget(self.placeholder_title_label)
        layout.addWidget(self.placeholder_message_label)
        return placeholder

    def _build_result_details_widget(self) -> QWidget:
        """Create the populated result view for a picked item."""
        details_widget = QWidget()
        layout = QVBoxLayout(details_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        self.result_title_label = QLabel("No Selection")
        self.result_title_label.setObjectName("resultItemTitle")

        self.result_hint_label = QLabel("")
        self.result_hint_label.setObjectName("pageText")
        self.result_hint_label.setWordWrap(True)

        details_grid = QGridLayout()
        details_grid.setHorizontalSpacing(14)
        details_grid.setVerticalSpacing(8)

        self.hdd_value = QLabel("-")
        self.hdd_status_value = QLabel("-")
        self.relative_path_value = QLabel("-")
        self.absolute_path_value = QLabel("-")
        self.watch_status_value = QLabel("-")
        self.type_value = QLabel("-")
        self.rating_value = QLabel("-")
        self.tags_value = QLabel("-")
        self.files_value = QLabel("-")
        self.videos_value = QLabel("-")
        self.size_value = QLabel("-")
        self.missing_value = QLabel("-")
        self.random_count_value = QLabel("-")
        self.last_picked_value = QLabel("-")
        self.candidate_count_value = QLabel("-")
        self.last_scanned_value = QLabel("-")
        self.notes_value = QLabel("-")

        detail_rows = [
            ("HDD", self.hdd_value),
            ("HDD status", self.hdd_status_value),
            ("Relative path", self.relative_path_value),
            ("Resolved path", self.absolute_path_value),
            ("Watch status", self.watch_status_value),
            ("Type", self.type_value),
            ("Rating", self.rating_value),
            ("Tags", self.tags_value),
            ("Files", self.files_value),
            ("Videos", self.videos_value),
            ("Size", self.size_value),
            ("Missing", self.missing_value),
            ("Random count", self.random_count_value),
            ("Last picked at", self.last_picked_value),
            ("Candidate count", self.candidate_count_value),
            ("Last scanned", self.last_scanned_value),
            ("Notes", self.notes_value),
        ]

        for row_index, (label_text, value_label) in enumerate(detail_rows):
            label = QLabel(label_text)
            label.setObjectName("detailCaption")
            value_label.setObjectName("detailValue")
            value_label.setWordWrap(True)
            if row_index in {2, 3, 7, 16}:
                value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            details_grid.addWidget(label, row_index, 0, Qt.AlignmentFlag.AlignTop)
            details_grid.addWidget(value_label, row_index, 1)

        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(12)

        self.open_folder_button = QPushButton("Open Folder")
        set_button_variant(self.open_folder_button, "secondary")
        set_button_icon(self.open_folder_button, "folder-open")
        self.open_folder_button.clicked.connect(self.handle_open_folder)

        self.edit_details_button = QPushButton("Edit Details")
        set_button_variant(self.edit_details_button, "secondary")
        set_button_icon(self.edit_details_button, "edit")
        self.edit_details_button.clicked.connect(self.handle_edit_details)

        self.mark_watching_button = QPushButton("Mark as Watching")
        set_button_variant(self.mark_watching_button, "secondary")
        set_button_icon(self.mark_watching_button, "watch")
        self.mark_watching_button.clicked.connect(
            lambda: self.handle_set_watch_status("watching")
        )

        self.mark_watched_button = QPushButton("Mark as Watched")
        set_button_variant(self.mark_watched_button, "secondary")
        set_button_icon(self.mark_watched_button, "watch")
        self.mark_watched_button.clicked.connect(
            lambda: self.handle_set_watch_status("watched")
        )

        self.mark_unwatched_button = QPushButton("Mark as Unwatched")
        set_button_variant(self.mark_unwatched_button, "secondary")
        set_button_icon(self.mark_unwatched_button, "refresh")
        self.mark_unwatched_button.clicked.connect(
            lambda: self.handle_set_watch_status("unwatched")
        )

        actions_layout.addWidget(self.open_folder_button)
        actions_layout.addWidget(self.edit_details_button)
        actions_layout.addWidget(self.mark_watching_button)
        actions_layout.addWidget(self.mark_watched_button)
        actions_layout.addWidget(self.mark_unwatched_button)
        actions_layout.addStretch()

        layout.addWidget(self.result_title_label)
        layout.addWidget(self.result_hint_label)
        layout.addLayout(details_grid)
        layout.addLayout(actions_layout)
        return details_widget

    def _populate_hdd_combo(self) -> None:
        """Load registered HDDs into the picker filter combo box."""
        current_hdd_uuid = self.hdd_combo.currentData()
        self.hdd_combo.blockSignals(True)
        self.hdd_combo.clear()
        self.hdd_combo.addItem("All HDDs", None)

        for hdd in list_hdds():
            status = "Active" if hdd["is_active"] else "Inactive"
            label = f"{hdd['display_name']} ({status})"
            self.hdd_combo.addItem(label, hdd["hdd_uuid"])

        index = self.hdd_combo.findData(current_hdd_uuid)
        self.hdd_combo.setCurrentIndex(index if index >= 0 else 0)
        self.hdd_combo.blockSignals(False)

    def _populate_item_type_combo(self) -> None:
        """Load known and stored item types into the filter combo box."""
        current_item_type = self.item_type_combo.currentData()
        self.item_type_combo.blockSignals(True)
        self.item_type_combo.clear()
        self.item_type_combo.addItem("Any type", None)

        for item_type in list_item_types():
            self.item_type_combo.addItem(item_type, item_type)

        index = self.item_type_combo.findData(current_item_type)
        self.item_type_combo.setCurrentIndex(index if index >= 0 else 0)
        self.item_type_combo.blockSignals(False)

    def _selected_watch_statuses(self) -> list[str]:
        """Return the currently selected watch-status filters."""
        return [
            watch_status
            for watch_status, checkbox in self._watch_status_checkboxes.items()
            if checkbox.isChecked()
        ]

    def _current_filters(self) -> dict[str, object]:
        """Return the current advanced random-pick filters from the UI."""
        return {
            "hdd_uuid": self.hdd_combo.currentData(),
            "active_only": self.active_only_checkbox.isChecked(),
            "include_missing": self.include_missing_checkbox.isChecked(),
            "search_text": self.search_input.text().strip() or None,
            "item_type": self.item_type_combo.currentData(),
            "watch_statuses": self._selected_watch_statuses(),
            "tag_names": _parse_tag_input(self.include_tags_input.text()),
            "tag_match_mode": self.tag_match_mode_combo.currentData(),
            "exclude_tag_names": _parse_tag_input(self.exclude_tags_input.text()),
            "min_rating": self.min_rating_combo.currentData(),
            "require_videos": self.require_videos_checkbox.isChecked(),
            "avoid_recent": self.avoid_recent_checkbox.isChecked(),
            "avoid_recent_limit": self.avoid_recent_spinbox.value(),
            "record_history": True,
        }

    def _set_selected_item(
        self,
        item: dict[str, object] | None,
        message: str | None = None,
        candidate_count: int | None = None,
        fallback_used: bool = False,
    ) -> None:
        """Render the selected random item or a placeholder message."""
        self._current_candidate_count = candidate_count
        self._current_fallback_used = fallback_used

        if item is None:
            self._selected_item_id = None
            self.result_stack.setCurrentWidget(self.result_placeholder)
            self.placeholder_title_label.setText(
                "No matching items"
                if message and "No " in message
                else "No selection yet"
            )
            self.placeholder_message_label.setText(
                message or "Click Random Pick to choose something from the current filters."
            )
            self.result_notice_label.clear()
            self.result_notice_label.hide()
            self._update_action_buttons()
            return

        self._selected_item_id = int(item["id"])
        self.result_stack.setCurrentWidget(self.result_details_widget)
        self.result_title_label.setText(str(item["title"]))
        hint_message = message or "Random selection ready."
        if fallback_used and "recently picked" in hint_message:
            hint_message = "Random selection ready."
        self.result_hint_label.setText(hint_message)

        if fallback_used:
            self.result_notice_label.setText(
                "All matching items were recently picked, so the result was selected without the recent-pick exclusion."
            )
            self.result_notice_label.show()
        else:
            self.result_notice_label.clear()
            self.result_notice_label.hide()

        self.hdd_value.setText(str(item["hdd_display_name"] or "-"))
        self.hdd_status_value.setText("Active" if item["hdd_is_active"] else "Inactive")
        self.relative_path_value.setText(str(item["relative_path"] or "-"))

        absolute_path_text = "Unavailable while HDD is inactive."
        mount_path = item["last_mount_path"]
        if item["hdd_is_active"] and mount_path:
            absolute_path_text = str(
                build_item_path(str(mount_path), str(item["relative_path"] or ""))
            )
        self.absolute_path_value.setText(absolute_path_text)

        self.watch_status_value.setText(str(item["watch_status"] or "-"))
        self.type_value.setText(str(item["item_type"] or "-"))
        self.rating_value.setText(str(item["rating"]) if item["rating"] is not None else "-")
        self.tags_value.setText(str(item.get("tags_text") or "-"))
        self.files_value.setText(str(item["file_count"] or 0))
        self.videos_value.setText(str(item["video_file_count"] or 0))
        self.size_value.setText(_format_size(int(item["size_bytes"] or 0)))
        self.missing_value.setText("Yes" if item["is_missing"] else "No")
        self.last_scanned_value.setText(str(item["last_scanned_at"] or "-"))
        self.notes_value.setText(str(item["notes"] or "-"))
        self.candidate_count_value.setText(
            str(candidate_count) if candidate_count is not None else "-"
        )

        random_stats = get_random_stats_for_item(self._selected_item_id)
        self.random_count_value.setText(str(random_stats["random_count"]))
        self.last_picked_value.setText(str(random_stats["last_picked_at"] or "-"))

        self._update_action_buttons()

    def _update_action_buttons(self) -> None:
        """Enable or disable result actions based on the current selection."""
        has_item = self._selected_item_id is not None
        self.random_again_button.setEnabled(has_item)
        self.edit_details_button.setEnabled(has_item)
        self.mark_watching_button.setEnabled(has_item)
        self.mark_watched_button.setEnabled(has_item)
        self.mark_unwatched_button.setEnabled(has_item)

        item = self.selected_item
        can_open = bool(
            item
            and item["hdd_is_active"]
            and not item["is_missing"]
            and item["last_mount_path"]
        )
        self.open_folder_button.setEnabled(can_open)

    @property
    def selected_item(self) -> dict[str, object] | None:
        """Return the currently selected item if still available."""
        if self._selected_item_id is None:
            return None
        return get_library_item_by_id(self._selected_item_id)

    def refresh_history_table(self) -> None:
        """Reload the recent random history table."""
        self._history_rows = list_random_history(limit=10)
        self.history_table.setRowCount(len(self._history_rows))

        for row_index, history_row in enumerate(self._history_rows):
            row_values = [
                history_row["picked_at"] or "",
                history_row["title"] or "",
                history_row["hdd_display_name"] or "",
                history_row["watch_status"] or "",
                history_row["item_type"] or "",
                history_row["rating"] if history_row["rating"] is not None else "",
            ]
            for column_index, value in enumerate(row_values):
                cell_item = QTableWidgetItem(str(value))
                cell_item.setFlags(cell_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                cell_item.setToolTip(str(value))
                if column_index == 0:
                    cell_item.setData(Qt.ItemDataRole.UserRole, int(history_row["item_id"]))
                self.history_table.setItem(row_index, column_index, cell_item)

        has_rows = bool(self._history_rows)
        self.history_empty_state.setVisible(not has_rows)
        self.history_table.setVisible(has_rows)

    def refresh_data(self) -> None:
        """Refresh filter options, recent history, and selected-item details."""
        self._populate_hdd_combo()
        self._populate_item_type_combo()
        self.refresh_history_table()

        if self._selected_item_id is None:
            self._update_action_buttons()
            return

        item = get_library_item_by_id(self._selected_item_id)
        if item is None:
            self._set_selected_item(None, "The selected item is no longer available.")
            return

        self._set_selected_item(
            item,
            candidate_count=self._current_candidate_count,
            fallback_used=self._current_fallback_used,
        )

    def _reset_filters(self, announce: bool = True) -> None:
        """Reset advanced random-picker filters to their default values."""
        self.hdd_combo.setCurrentIndex(0)
        self.active_only_checkbox.setChecked(True)
        self.include_missing_checkbox.setChecked(False)
        self.search_input.clear()
        self.item_type_combo.setCurrentIndex(0)
        self.include_tags_input.clear()
        self.exclude_tags_input.clear()
        self.tag_match_mode_combo.setCurrentIndex(0)
        self.min_rating_combo.setCurrentIndex(0)
        self.require_videos_checkbox.setChecked(False)
        self.avoid_recent_checkbox.setChecked(True)
        self.avoid_recent_spinbox.setValue(20)

        for watch_status, checkbox in self._watch_status_checkboxes.items():
            checkbox.setChecked(watch_status in {"unwatched", "watching"})

        self._set_selected_item(None, "Filters cleared. Click Random Pick to choose one.")
        if announce:
            self._show_status("Random filters reset to their default values.")

    def handle_clear_filters(self) -> None:
        """Reset advanced random-picker filters to their default values."""
        self._reset_filters(announce=True)

    def handle_random_pick(self) -> None:
        """Pick a random library item using the current advanced filters."""
        try:
            pick_result = pick_random_item(**self._current_filters())
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Random Picker",
                f"Could not select a random item.\n\n{exc}",
            )
            return

        selected_item = pick_result.get("item")
        if selected_item is None:
            self._set_selected_item(
                None,
                str(
                    pick_result.get("message")
                    or "No matching items found with the current filters."
                ),
            )
            self.refresh_history_table()
            self._show_status("No matching random item found for the current filters.")
            return

        full_item = get_library_item_by_id(int(selected_item["id"]))
        self._set_selected_item(
            full_item or selected_item,
            message=str(pick_result.get("message") or "Random selection ready."),
            candidate_count=int(pick_result.get("candidate_count") or 0),
            fallback_used=bool(pick_result.get("fallback_used")),
        )
        self.refresh_history_table()
        self._show_status("Random item picked.")

    def handle_history_row_double_clicked(self, row: int, _column: int) -> None:
        """Load a recent history item into the result card."""
        if row < 0 or row >= len(self._history_rows):
            return

        item_id = int(self._history_rows[row]["item_id"])
        item = get_library_item_by_id(item_id)
        if item is None:
            QMessageBox.warning(
                self,
                "Recent History",
                "This history item is no longer available.",
            )
            self.refresh_history_table()
            return

        self._set_selected_item(
            item,
            message="Loaded from recent random history.",
            candidate_count=None,
            fallback_used=False,
        )
        self._show_status("Loaded item from recent random history.")

    def handle_open_folder(self) -> None:
        """Open the currently selected item's folder if possible."""
        item = self.selected_item
        if item is None:
            QMessageBox.warning(
                self,
                "Open Folder",
                "Pick an item before trying to open its folder.",
            )
            return

        if open_library_item_folder(self, item):
            self._show_status("Opened random pick folder in the system file explorer.")

    def handle_edit_details(self) -> None:
        """Open the shared item-detail dialog for the selected random item."""
        if self._selected_item_id is None:
            QMessageBox.warning(
                self,
                "Edit Details",
                "Pick an item before editing its details.",
            )
            return

        try:
            dialog = ItemDetailDialog(self._selected_item_id, self)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Edit Details",
                f"Could not load the item details.\n\n{exc}",
            )
            return

        if dialog.exec():
            refreshed_item = get_library_item_by_id(self._selected_item_id)
            self.refresh_data()
            self._set_selected_item(
                refreshed_item,
                message="Item details updated.",
                candidate_count=self._current_candidate_count,
                fallback_used=self._current_fallback_used,
            )
            self._show_status("Random pick details updated.")
            if self._on_library_changed is not None:
                self._on_library_changed()

    def handle_set_watch_status(self, watch_status: str) -> None:
        """Update the selected item's watch status in SQLite."""
        if self._selected_item_id is None:
            QMessageBox.warning(
                self,
                "Update Watch Status",
                "Pick an item before changing its watch status.",
            )
            return

        try:
            update_library_item_watch_status(self._selected_item_id, watch_status)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Update Watch Status",
                f"Could not update the watch status.\n\n{exc}",
            )
            return

        refreshed_item = get_library_item_by_id(self._selected_item_id)
        self.refresh_history_table()
        self._set_selected_item(
            refreshed_item,
            message=f"Watch status updated to {watch_status}.",
            candidate_count=self._current_candidate_count,
            fallback_used=self._current_fallback_used,
        )
        self._show_status(f"Random pick marked as {watch_status}.")
        if self._on_library_changed is not None:
            self._on_library_changed()
