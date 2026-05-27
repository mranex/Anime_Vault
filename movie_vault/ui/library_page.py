"""Library page for folder scanning and item browsing."""

from __future__ import annotations

from collections.abc import Callable
from time import perf_counter

from PyQt6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QObject,
    QThread,
    QTimer,
    Qt,
    pyqtSignal,
    pyqtSlot,
)
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from movie_vault.core.db import (
    count_library_items_filtered,
    get_active_hdds,
    list_hdds,
    list_library_items_paged,
    update_library_item_watch_status,
)
from movie_vault.core.scanner import scan_direct_child_folders
from movie_vault.ui.components import (
    EmptyStateCard,
    PageHeader,
    SectionHeader,
    configure_table,
    create_scrollable_page,
    set_button_icon,
    set_button_variant,
)
from movie_vault.ui.item_detail_dialog import ItemDetailDialog, open_library_item_folder


PAGE_SIZE_OPTIONS = (100, 250, 500, 1000)
DEFAULT_PAGE_SIZE = 250
SEARCH_DEBOUNCE_MS = 300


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


class LibraryTableModel(QAbstractTableModel):
    """Qt table model for paged library results."""

    HEADERS = [
        "Title",
        "HDD",
        "Status",
        "Rating",
        "Tags",
        "Path",
        "Type",
        "Files",
        "Videos",
        "Size",
        "Missing",
        "Last scanned",
    ]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rows: list[dict[str, object]] = []

    def set_rows(self, rows: list[dict[str, object]]) -> None:
        """Replace the current model rows."""
        self.beginResetModel()
        self._rows = list(rows)
        self.endResetModel()

    def rows(self) -> list[dict[str, object]]:
        """Return the currently loaded rows."""
        return self._rows

    def row_at(self, row_index: int) -> dict[str, object] | None:
        """Return the row data for a visible row index."""
        if 0 <= row_index < len(self._rows):
            return self._rows[row_index]
        return None

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        if parent.isValid():
            return 0
        return len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        if parent.isValid():
            return 0
        return len(self.HEADERS)

    def headerData(  # noqa: N802
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return self.HEADERS[section]
        return str(section + 1)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        if not index.isValid():
            return None

        row = self._rows[index.row()]
        column = index.column()
        display_value = self._display_value(row, column)

        if role == Qt.ItemDataRole.DisplayRole:
            return display_value
        if role == Qt.ItemDataRole.ToolTipRole:
            return str(display_value)
        if role == Qt.ItemDataRole.TextAlignmentRole:
            if column in {7, 8, 9}:
                return int(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
            return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        return None

    def _display_value(self, row: dict[str, object], column: int) -> object:
        """Return the display value for one table cell."""
        if column == 0:
            return row["title"] or ""
        if column == 1:
            return row["hdd_display_name"] or ""
        if column == 2:
            return row["watch_status"] or ""
        if column == 3:
            return row["rating"] or ""
        if column == 4:
            return row["tags_text"] or ""
        if column == 5:
            return row["relative_path"] or ""
        if column == 6:
            return row["item_type"] or ""
        if column == 7:
            return str(row["file_count"] or 0)
        if column == 8:
            return str(row["video_file_count"] or 0)
        if column == 9:
            return _format_size(int(row["size_bytes"] or 0))
        if column == 10:
            return "Yes" if row["is_missing"] else "No"
        if column == 11:
            return row["last_scanned_at"] or ""
        return ""


class ScanWorker(QObject):
    """Background worker for folder scanning."""

    finished = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, hdd_uuid: str, mount_path: str, scan_root: str) -> None:
        super().__init__()
        self._hdd_uuid = hdd_uuid
        self._mount_path = mount_path
        self._scan_root = scan_root

    @pyqtSlot()
    def run(self) -> None:
        """Run the scan operation and emit the result."""
        try:
            summary = scan_direct_child_folders(
                hdd_uuid=self._hdd_uuid,
                mount_path=self._mount_path,
                scan_root=self._scan_root,
            )
        except (FileNotFoundError, NotADirectoryError, ValueError) as exc:
            self.failed.emit(str(exc))
            return
        except OSError as exc:
            self.failed.emit(f"Could not scan the selected folder.\n\n{exc}")
            return
        except Exception as exc:  # pragma: no cover - worker error path
            self.failed.emit(f"Unexpected scan error.\n\n{exc}")
            return

        self.finished.emit(summary)


class LibraryPage(QWidget):
    """Library page for scanning folders and browsing stored library items."""

    def __init__(
        self,
        on_library_changed: Callable[[], None] | None = None,
        status_message_callback: Callable[[str, int], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_library_changed = on_library_changed
        self._status_message_callback = status_message_callback
        self._current_items: list[dict[str, object]] = []
        self._current_page = 1
        self._total_results = 0
        self._last_load_seconds = 0.0
        self._last_query_signature: tuple[object, ...] | None = None
        self._scan_thread: QThread | None = None
        self._scan_worker: ScanWorker | None = None
        self._scan_progress_dialog: QProgressDialog | None = None

        self._search_timer = QTimer(self)
        self._search_timer.setInterval(SEARCH_DEBOUNCE_MS)
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(self._apply_debounced_search)

        root_layout = create_scrollable_page(self, spacing=22)

        root_layout.addWidget(
            PageHeader(
                "library",
                "Library",
                "Large Library Mode keeps browsing responsive by loading one page at a time while preserving the full editing and scanning workflow.",
            )
        )

        filter_panel = QFrame()
        filter_panel.setObjectName("card")
        filter_layout = QGridLayout(filter_panel)
        filter_layout.setContentsMargins(22, 22, 22, 22)
        filter_layout.setHorizontalSpacing(14)
        filter_layout.setVerticalSpacing(12)
        filter_layout.addWidget(
            SectionHeader(
                "library",
                "Browse & Filter",
                "Search is debounced, filters stay in SQL, and results load page by page instead of rebuilding the full vault at once.",
            ),
            0,
            0,
            1,
            4,
        )

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by title")
        self.search_input.textChanged.connect(self._handle_search_text_changed)

        self.hdd_filter_combo = QComboBox()
        self.hdd_filter_combo.currentIndexChanged.connect(self._handle_filter_changed)

        self.active_only_checkbox = QCheckBox("Active HDDs only")
        self.active_only_checkbox.stateChanged.connect(self._handle_filter_changed)

        self.include_missing_checkbox = QCheckBox("Include missing")
        self.include_missing_checkbox.setChecked(True)
        self.include_missing_checkbox.stateChanged.connect(self._handle_filter_changed)

        self.page_size_combo = QComboBox()
        for page_size in PAGE_SIZE_OPTIONS:
            self.page_size_combo.addItem(str(page_size), page_size)
        default_index = self.page_size_combo.findData(DEFAULT_PAGE_SIZE)
        self.page_size_combo.setCurrentIndex(default_index if default_index >= 0 else 1)
        self.page_size_combo.currentIndexChanged.connect(self._handle_page_size_changed)

        self.reload_button = QPushButton("Reload")
        set_button_variant(self.reload_button, "secondary")
        set_button_icon(self.reload_button, "refresh")
        self.reload_button.clicked.connect(self.refresh_data)

        filter_layout.addWidget(QLabel("Search"), 1, 0)
        filter_layout.addWidget(self.search_input, 1, 1)
        filter_layout.addWidget(QLabel("HDD"), 1, 2)
        filter_layout.addWidget(self.hdd_filter_combo, 1, 3)
        filter_layout.addWidget(self.active_only_checkbox, 2, 0)
        filter_layout.addWidget(self.include_missing_checkbox, 2, 1)
        filter_layout.addWidget(QLabel("Page size"), 2, 2)
        filter_layout.addWidget(self.page_size_combo, 2, 3)
        filter_layout.addWidget(self.reload_button, 3, 3)

        scan_panel = QFrame()
        scan_panel.setObjectName("card")
        scan_layout = QGridLayout(scan_panel)
        scan_layout.setContentsMargins(22, 22, 22, 22)
        scan_layout.setHorizontalSpacing(14)
        scan_layout.setVerticalSpacing(12)

        scan_layout.addWidget(
            SectionHeader(
                "scan",
                "Scan Active HDD",
                "Scanning now runs in the background so the app stays responsive while counting files, videos, and folder sizes.",
            ),
            0,
            0,
            1,
            3,
        )

        scan_layout.addWidget(QLabel("Active HDD"), 1, 0)
        self.scan_hdd_combo = QComboBox()
        scan_layout.addWidget(self.scan_hdd_combo, 1, 1)

        self.scan_button = QPushButton("Scan Folder")
        set_button_variant(self.scan_button, "primary")
        set_button_icon(self.scan_button, "scan", color="#F8FAFC")
        self.scan_button.clicked.connect(self.handle_scan_folder)
        scan_layout.addWidget(self.scan_button, 1, 2)

        self.scan_status_label = QLabel("")
        self.scan_status_label.setObjectName("pageText")
        self.scan_status_label.setWordWrap(True)
        scan_layout.addWidget(self.scan_status_label, 2, 0, 1, 3)

        table_panel = QFrame()
        table_panel.setObjectName("card")
        table_panel_layout = QVBoxLayout(table_panel)
        table_panel_layout.setContentsMargins(22, 22, 22, 22)
        table_panel_layout.setSpacing(16)

        table_panel_layout.addWidget(
            SectionHeader(
                "library",
                "Library Items",
                "Only the current page is loaded into the table. Double-click a row to edit details and keep using the same item actions as before.",
            )
        )

        action_row = QHBoxLayout()
        action_row.setSpacing(12)

        self.edit_details_button = QPushButton("Edit Details")
        set_button_variant(self.edit_details_button, "secondary")
        set_button_icon(self.edit_details_button, "edit")
        self.edit_details_button.clicked.connect(self.handle_edit_selected_item)

        self.open_folder_button = QPushButton("Open Folder")
        set_button_variant(self.open_folder_button, "secondary")
        set_button_icon(self.open_folder_button, "folder-open")
        self.open_folder_button.clicked.connect(self.handle_open_selected_folder)

        self.mark_watched_button = QPushButton("Mark Watched")
        set_button_variant(self.mark_watched_button, "secondary")
        set_button_icon(self.mark_watched_button, "watch")
        self.mark_watched_button.clicked.connect(
            lambda: self.handle_mark_selected_status("watched")
        )

        self.mark_unwatched_button = QPushButton("Mark Unwatched")
        set_button_variant(self.mark_unwatched_button, "secondary")
        set_button_icon(self.mark_unwatched_button, "refresh")
        self.mark_unwatched_button.clicked.connect(
            lambda: self.handle_mark_selected_status("unwatched")
        )

        action_row.addWidget(self.edit_details_button)
        action_row.addWidget(self.open_folder_button)
        action_row.addWidget(self.mark_watched_button)
        action_row.addWidget(self.mark_unwatched_button)
        action_row.addStretch()

        paging_row = QHBoxLayout()
        paging_row.setSpacing(12)

        self.previous_page_button = QPushButton("Previous Page")
        set_button_variant(self.previous_page_button, "secondary")
        set_button_icon(self.previous_page_button, "library")
        self.previous_page_button.clicked.connect(self.handle_previous_page)

        self.next_page_button = QPushButton("Next Page")
        set_button_variant(self.next_page_button, "secondary")
        set_button_icon(self.next_page_button, "library")
        self.next_page_button.clicked.connect(self.handle_next_page)

        self.page_label = QLabel("Page 0 / 0")
        self.page_label.setObjectName("sectionSubtitle")

        self.result_count_label = QLabel("Showing 0 of 0")
        self.result_count_label.setObjectName("sectionSubtitle")

        paging_row.addWidget(self.previous_page_button)
        paging_row.addWidget(self.next_page_button)
        paging_row.addWidget(self.page_label)
        paging_row.addWidget(self.result_count_label)
        paging_row.addStretch()

        self.load_status_label = QLabel("Library has not been loaded yet.")
        self.load_status_label.setObjectName("pageText")
        self.load_status_label.setWordWrap(True)

        self.empty_state = EmptyStateCard(
            "library",
            "No library items yet",
            "Scan a folder from an active HDD to build your vault. If you already scanned items, adjust the filters above to bring them back into view.",
            action_text="Scan Folder",
            action_callback=self.handle_scan_folder,
        )

        self.library_model = LibraryTableModel(self)
        self.library_table = QTableView()
        self.library_table.setModel(self.library_model)
        configure_table(self.library_table)
        self.library_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.library_table.setMinimumHeight(420)
        self.library_table.setSortingEnabled(False)
        self.library_table.setWordWrap(False)
        self.library_table.doubleClicked.connect(self.handle_row_double_clicked)
        self.library_table.selectionModel().selectionChanged.connect(
            lambda _selected, _deselected: self._update_selection_actions()
        )

        header = self.library_table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, header.ResizeMode.Stretch)
        header.setSectionResizeMode(1, header.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, header.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, header.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, header.ResizeMode.Interactive)
        header.setSectionResizeMode(5, header.ResizeMode.Stretch)
        header.setSectionResizeMode(6, header.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(7, header.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(8, header.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(9, header.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(10, header.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(11, header.ResizeMode.ResizeToContents)
        self.library_table.setColumnWidth(4, 220)
        self.library_table.setColumnWidth(5, 280)

        table_panel_layout.addLayout(action_row)
        table_panel_layout.addLayout(paging_row)
        table_panel_layout.addWidget(self.load_status_label)
        table_panel_layout.addWidget(self.empty_state)
        table_panel_layout.addWidget(self.library_table)

        root_layout.addWidget(filter_panel)
        root_layout.addWidget(scan_panel)
        root_layout.addWidget(table_panel)
        root_layout.addStretch()

        self._update_selection_actions()
        self._set_loading_state(False)

    def _show_status(self, message: str, timeout: int = 3200) -> None:
        """Show a short status-bar message when the shell provides one."""
        if self._status_message_callback is not None:
            self._status_message_callback(message, timeout)

    def _selected_item(self) -> dict[str, object] | None:
        """Return the currently selected library item row, if any."""
        current_index = self.library_table.currentIndex()
        if not current_index.isValid():
            return None
        return self.library_model.row_at(current_index.row())

    def _update_selection_actions(self) -> None:
        """Enable or disable row actions based on the current selection."""
        has_item = self._selected_item() is not None
        self.edit_details_button.setEnabled(has_item)
        self.open_folder_button.setEnabled(has_item)
        self.mark_watched_button.setEnabled(has_item)
        self.mark_unwatched_button.setEnabled(has_item)

    def _current_page_size(self) -> int:
        """Return the active page size."""
        return int(self.page_size_combo.currentData() or DEFAULT_PAGE_SIZE)

    def _set_loading_state(self, is_loading: bool, message: str | None = None) -> None:
        """Update UI controls to reflect a library load in progress."""
        self.reload_button.setEnabled(not is_loading)
        self.previous_page_button.setEnabled(False if is_loading else self.previous_page_button.isEnabled())
        self.next_page_button.setEnabled(False if is_loading else self.next_page_button.isEnabled())
        self.library_table.setEnabled(not is_loading)
        if message:
            self.load_status_label.setText(message)

    def _update_pagination_labels(self) -> None:
        """Refresh page and result-count labels."""
        if self._total_results <= 0:
            self.page_label.setText("Page 0 / 0")
            self.result_count_label.setText("Showing 0 of 0")
            self.previous_page_button.setEnabled(False)
            self.next_page_button.setEnabled(False)
            return

        page_size = self._current_page_size()
        total_pages = max((self._total_results + page_size - 1) // page_size, 1)
        page_start = ((self._current_page - 1) * page_size) + 1
        page_end = min(page_start + len(self._current_items) - 1, self._total_results)

        self.page_label.setText(f"Page {self._current_page} / {total_pages}")
        self.result_count_label.setText(
            f"Showing {page_start}-{page_end} of {self._total_results:,}"
        )
        self.previous_page_button.setEnabled(self._current_page > 1)
        self.next_page_button.setEnabled(self._current_page < total_pages)

    def _restore_selection(self, item_id: int | None) -> None:
        """Restore the visible-table selection to a specific item id if present."""
        if item_id is None:
            self.library_table.clearSelection()
            self._update_selection_actions()
            return

        for row_index, item in enumerate(self._current_items):
            if int(item["id"]) != item_id:
                continue
            self.library_table.selectRow(row_index)
            self.library_table.scrollTo(self.library_model.index(row_index, 0))
            self._update_selection_actions()
            return

        self.library_table.clearSelection()
        self._update_selection_actions()

    def _current_query_filters(self) -> dict[str, object]:
        """Return the current filter state used for paged library queries."""
        return {
            "search_text": self.search_input.text().strip() or None,
            "hdd_uuid": self.hdd_filter_combo.currentData(),
            "active_only": self.active_only_checkbox.isChecked(),
            "include_missing": self.include_missing_checkbox.isChecked(),
        }

    def _current_query_signature(self, filters: dict[str, object]) -> tuple[object, ...]:
        """Return a stable signature for the active library filters."""
        return (
            filters["search_text"],
            filters["hdd_uuid"],
            filters["active_only"],
            filters["include_missing"],
            self._current_page_size(),
        )

    def _set_empty_state_for_filters(self) -> None:
        """Set the most helpful empty-state message for the current filters."""
        filters = self._current_query_filters()
        has_active_filter = bool(
            filters["search_text"]
            or filters["hdd_uuid"]
            or filters["active_only"]
            or not filters["include_missing"]
        )
        if has_active_filter:
            self.empty_state.set_content(
                "No matching items",
                "No items match the current filters. Try clearing search text, changing HDD filters, or allowing missing items to appear.",
            )
            return

        self.empty_state.set_content(
            "No library items yet",
            "Scan a folder from an active HDD to build your vault. If you already scanned items, reload the page after the scan finishes.",
        )

    def _populate_hdd_filter_combo(self) -> None:
        """Load registered HDDs into the filter combo box."""
        current_hdd_uuid = self.hdd_filter_combo.currentData()
        self.hdd_filter_combo.blockSignals(True)
        self.hdd_filter_combo.clear()
        self.hdd_filter_combo.addItem("All HDDs", None)

        for hdd in list_hdds():
            status = "Active" if hdd["is_active"] else "Inactive"
            label = f"{hdd['display_name']} ({status})"
            self.hdd_filter_combo.addItem(label, hdd["hdd_uuid"])

        index = self.hdd_filter_combo.findData(current_hdd_uuid)
        self.hdd_filter_combo.setCurrentIndex(index if index >= 0 else 0)
        self.hdd_filter_combo.blockSignals(False)

    def _populate_scan_hdd_combo(self) -> None:
        """Load active HDDs into the scan combo box."""
        current_hdd_uuid = self.scan_hdd_combo.currentData()
        active_hdds = get_active_hdds()

        self.scan_hdd_combo.blockSignals(True)
        self.scan_hdd_combo.clear()

        if not active_hdds:
            self.scan_hdd_combo.addItem("No active HDDs available", None)
            self.scan_button.setEnabled(False)
            self.scan_status_label.setText(
                "Plug in a registered drive or refresh active HDD detection before scanning."
            )
        else:
            for hdd in active_hdds:
                label = f"{hdd['display_name']} ({hdd['mount_path']})"
                self.scan_hdd_combo.addItem(label, hdd["hdd_uuid"])
            self.scan_button.setEnabled(self._scan_thread is None)
            index = self.scan_hdd_combo.findData(current_hdd_uuid)
            self.scan_hdd_combo.setCurrentIndex(index if index >= 0 else 0)
            self.scan_status_label.setText(
                "Choose a mounted drive and scan a parent folder. Direct child folders become library items."
            )

        self.scan_hdd_combo.blockSignals(False)

    def _selected_scan_hdd(self) -> dict[str, object] | None:
        """Return the currently selected active HDD for scanning."""
        selected_hdd_uuid = self.scan_hdd_combo.currentData()
        if selected_hdd_uuid is None:
            return None

        for hdd in get_active_hdds():
            if hdd["hdd_uuid"] == selected_hdd_uuid:
                return hdd
        return None

    def _handle_search_text_changed(self) -> None:
        """Debounce typed search input before reloading the current page."""
        self._current_page = 1
        self._search_timer.start()
        self.load_status_label.setText("Waiting for search input to settle...")

    def _apply_debounced_search(self) -> None:
        """Apply the pending debounced search reload."""
        self._load_current_page(force_recount=True)

    def _handle_filter_changed(self) -> None:
        """Reload results immediately when a non-text filter changes."""
        self._current_page = 1
        self._search_timer.stop()
        self._load_current_page(force_recount=True)

    def _handle_page_size_changed(self) -> None:
        """Reset to the first page when page size changes."""
        self._current_page = 1
        self._load_current_page(force_recount=True)

    def _open_item_detail_dialog(self, item_id: int) -> None:
        """Open the shared item-detail dialog for a library row."""
        try:
            dialog = ItemDetailDialog(item_id, self)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Edit Details",
                f"Could not load the item details.\n\n{exc}",
            )
            return

        if dialog.exec():
            self._load_current_page(preserve_item_id=item_id)
            self._show_status("Library item details updated.")
            if self._on_library_changed is not None:
                self._on_library_changed()

    def _load_current_page(
        self,
        preserve_item_id: int | None = None,
        force_recount: bool = False,
    ) -> None:
        """Load the current page of library items using paged SQL queries."""
        filters = self._current_query_filters()
        query_signature = self._current_query_signature(filters)
        page_size = self._current_page_size()
        selected_item_id = preserve_item_id
        if selected_item_id is None:
            current_item = self._selected_item()
            selected_item_id = int(current_item["id"]) if current_item is not None else None

        start_time = perf_counter()
        self._set_loading_state(True, "Loading library items...")
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)

        try:
            should_recount = force_recount or query_signature != self._last_query_signature
            total_results = (
                count_library_items_filtered(**filters)
                if should_recount
                else self._total_results
            )
            if total_results <= 0:
                self._total_results = 0
                self._last_query_signature = query_signature
                self._current_items = []
                self.library_model.set_rows([])
                self._set_empty_state_for_filters()
                self.empty_state.setVisible(True)
                self.library_table.setVisible(False)
                self._last_load_seconds = perf_counter() - start_time
                self._update_pagination_labels()
                self.load_status_label.setText(
                    f"Loaded 0 items in {self._last_load_seconds:.2f}s."
                )
                self._restore_selection(None)
                return

            total_pages = max((total_results + page_size - 1) // page_size, 1)
            if self._current_page > total_pages:
                self._current_page = total_pages

            offset = (self._current_page - 1) * page_size
            page_rows = list_library_items_paged(
                **filters,
                limit=page_size,
                offset=offset,
                include_tags=True,
            )

            self._total_results = total_results
            self._last_query_signature = query_signature
            self._current_items = page_rows
            self.library_model.set_rows(page_rows)
            self.empty_state.setVisible(False)
            self.library_table.setVisible(True)
            self._last_load_seconds = perf_counter() - start_time
            self._update_pagination_labels()
            self.load_status_label.setText(
                f"Loaded {len(page_rows)} of {self._total_results:,} items in {self._last_load_seconds:.2f}s."
            )
            self._restore_selection(selected_item_id)
        except Exception as exc:
            self._total_results = 0
            self._last_query_signature = None
            self._current_items = []
            self.library_model.set_rows([])
            self.empty_state.set_content(
                "Could not load library items",
                "The library query failed. Fix the problem and try reloading the page again.",
            )
            self.empty_state.setVisible(True)
            self.library_table.setVisible(False)
            self.load_status_label.setText("Could not load library items.")
            self._restore_selection(None)
            QMessageBox.critical(
                self,
                "Library",
                f"Could not load library items.\n\n{exc}",
            )
        finally:
            QApplication.restoreOverrideCursor()
            self._set_loading_state(False)
            self._update_pagination_labels()

    def _cleanup_scan_worker(self) -> None:
        """Release thread/worker/progress references after a scan completes."""
        if self._scan_progress_dialog is not None:
            self._scan_progress_dialog.close()
            self._scan_progress_dialog.deleteLater()
            self._scan_progress_dialog = None

        self._scan_thread = None
        self._scan_worker = None
        self._populate_scan_hdd_combo()
        self.scan_hdd_combo.setEnabled(True)

    def _start_scan_worker(self, hdd_uuid: str, mount_path: str, scan_root: str) -> None:
        """Start the background worker that scans one selected folder tree."""
        self.scan_button.setEnabled(False)
        self.scan_hdd_combo.setEnabled(False)
        self.scan_status_label.setText("Scanning folder in the background...")

        progress_dialog = QProgressDialog("Scanning folder...", "", 0, 0, self)
        progress_dialog.setWindowTitle("Scan Folder")
        progress_dialog.setCancelButton(None)
        progress_dialog.setMinimumDuration(0)
        progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        progress_dialog.show()
        self._scan_progress_dialog = progress_dialog

        worker = ScanWorker(hdd_uuid=hdd_uuid, mount_path=mount_path, scan_root=scan_root)
        thread = QThread(self)
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.finished.connect(self._handle_scan_finished)
        worker.failed.connect(self._handle_scan_failed)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        worker.failed.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)

        self._scan_worker = worker
        self._scan_thread = thread
        thread.start()

    def handle_scan_folder(self) -> None:
        """Scan a selected folder on the chosen active HDD."""
        if self._scan_thread is not None:
            QMessageBox.information(
                self,
                "Scan Folder",
                "A library scan is already in progress.",
            )
            return

        selected_hdd = self._selected_scan_hdd()
        if selected_hdd is None:
            QMessageBox.warning(
                self,
                "Scan Folder",
                "No active HDDs are available for scanning.",
            )
            return

        mount_path = str(selected_hdd["mount_path"] or "")
        if not mount_path:
            QMessageBox.critical(
                self,
                "Scan Folder",
                "The selected HDD does not have a current mount path.",
            )
            return

        scan_root = QFileDialog.getExistingDirectory(
            self,
            "Select Folder To Scan",
            mount_path,
        )
        if not scan_root:
            return

        self._start_scan_worker(
            hdd_uuid=str(selected_hdd["hdd_uuid"]),
            mount_path=mount_path,
            scan_root=scan_root,
        )

    @pyqtSlot(dict)
    def _handle_scan_finished(self, summary: dict[str, object]) -> None:
        """Handle a completed background scan."""
        self._cleanup_scan_worker()
        self.scan_status_label.setText(
            f"Scan completed for {summary['parent_path'] or '/'}."
        )
        self._load_current_page(force_recount=True)
        self._show_status(
            f"Scan completed: {summary['items_found']} item(s) found in {summary['parent_path'] or '/'}."
        )
        if self._on_library_changed is not None:
            self._on_library_changed()

        QMessageBox.information(
            self,
            "Scan Folder",
            "\n".join(
                [
                    "Scan completed successfully.",
                    "",
                    f"Parent path: {summary['parent_path'] or '/'}",
                    f"Items found: {summary['items_found']}",
                    f"Items added: {summary['items_added']}",
                    f"Items updated: {summary['items_updated']}",
                    f"Items marked missing: {summary['items_missing']}",
                ]
            ),
        )

    @pyqtSlot(str)
    def _handle_scan_failed(self, message: str) -> None:
        """Handle a failed background scan."""
        self._cleanup_scan_worker()
        self.scan_status_label.setText("Scan did not complete.")
        QMessageBox.critical(self, "Scan Folder", message)

    def handle_row_double_clicked(self, index: QModelIndex) -> None:
        """Open the item-detail dialog from a double-clicked library row."""
        if not index.isValid():
            return

        item = self.library_model.row_at(index.row())
        if item is None:
            return
        self._open_item_detail_dialog(int(item["id"]))

    def handle_edit_selected_item(self) -> None:
        """Open the detail dialog for the currently selected row."""
        item = self._selected_item()
        if item is None:
            QMessageBox.warning(
                self,
                "Edit Details",
                "Select a library item before editing its details.",
            )
            return

        self._open_item_detail_dialog(int(item["id"]))

    def handle_open_selected_folder(self) -> None:
        """Open the folder for the currently selected row."""
        item = self._selected_item()
        if item is None:
            QMessageBox.warning(
                self,
                "Open Folder",
                "Select a library item before opening its folder.",
            )
            return

        if open_library_item_folder(self, item):
            self._show_status("Opened library item folder in the system file explorer.")

    def handle_mark_selected_status(self, watch_status: str) -> None:
        """Update the watch status for the currently selected row."""
        item = self._selected_item()
        if item is None:
            QMessageBox.warning(
                self,
                "Update Watch Status",
                "Select a library item before changing its watch status.",
            )
            return

        item_id = int(item["id"])
        try:
            update_library_item_watch_status(item_id, watch_status)
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Update Watch Status",
                f"Could not update the watch status.\n\n{exc}",
            )
            return

        self._load_current_page(preserve_item_id=item_id)
        self._show_status(f"Watch status updated to {watch_status}.")
        if self._on_library_changed is not None:
            self._on_library_changed()

    def handle_previous_page(self) -> None:
        """Move to the previous visible result page."""
        if self._current_page <= 1:
            return
        self._current_page -= 1
        self._load_current_page(preserve_item_id=None)

    def handle_next_page(self) -> None:
        """Move to the next visible result page."""
        page_size = self._current_page_size()
        total_pages = max((self._total_results + page_size - 1) // page_size, 1)
        if self._current_page >= total_pages:
            return
        self._current_page += 1
        self._load_current_page(preserve_item_id=None)

    def refresh_data(self) -> None:
        """Refresh filter options and reload the current library page."""
        self._populate_hdd_filter_combo()
        self._populate_scan_hdd_combo()
        self._search_timer.stop()
        self._load_current_page(force_recount=True)

    def reload_table(self) -> None:
        """Reload the current page using existing filter and page state."""
        self._search_timer.stop()
        self._load_current_page(force_recount=True)
