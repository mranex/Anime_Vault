"""Dashboard page for Movie Vault Manager."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from movie_vault.core.db import (
    count_active_hdds,
    count_hdds,
    count_library_items,
    list_active_hdds,
)
from movie_vault.core.hdd_identifier import refresh_active_hdds_in_db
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


class StatCard(QFrame):
    """Card widget for one dashboard metric."""

    def __init__(
        self,
        icon_name: str,
        title: str,
        subtitle: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("statCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(10)

        icon_badge = QFrame()
        icon_badge.setObjectName("miniIconBadge")
        icon_badge.setFixedSize(36, 36)

        icon_layout = QVBoxLayout(icon_badge)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_label = QLabel()
        icon_label.setPixmap(get_pixmap(icon_name, color="#7DD3FC", size=18))
        icon_layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignCenter)

        title_label = QLabel(title)
        title_label.setObjectName("cardTitle")

        top_row.addWidget(icon_badge, 0)
        top_row.addWidget(title_label, 1, Qt.AlignmentFlag.AlignVCenter)

        self.value_label = QLabel("0")
        self.value_label.setObjectName("cardValue")

        subtitle_label = QLabel(subtitle)
        subtitle_label.setObjectName("sectionSubtitle")
        subtitle_label.setWordWrap(True)

        layout.addLayout(top_row)
        layout.addWidget(self.value_label)
        layout.addWidget(subtitle_label)
        layout.addStretch()

    def set_value(self, value: int) -> None:
        """Update the displayed value."""
        self.value_label.setText(str(value))


class DashboardPage(QWidget):
    """Dashboard page that summarizes current database state."""

    def __init__(
        self,
        navigate_to_hdd_manager: Callable[[], None] | None = None,
        on_hdd_refresh: Callable[[], None] | None = None,
        status_message_callback: Callable[[str, int], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._navigate_to_hdd_manager = navigate_to_hdd_manager
        self._on_hdd_refresh = on_hdd_refresh
        self._status_message_callback = status_message_callback

        root_layout = create_scrollable_page(self, spacing=22)

        root_layout.addWidget(
            PageHeader(
                "dashboard",
                "Dashboard",
                "Overview of your registered drives, active mounts, and the current size of your offline vault.",
            )
        )

        stats_row = QHBoxLayout()
        stats_row.setSpacing(16)

        self.total_hdds_card = StatCard(
            "drive",
            "Registered HDDs",
            "Tracked drives known to Movie Vault Manager.",
        )
        self.active_hdds_card = StatCard(
            "spark",
            "Active HDDs",
            "Drives currently detected at a mounted root.",
        )
        self.total_items_card = StatCard(
            "library",
            "Library Items",
            "Scanned folders stored by relative path and HDD identity.",
        )

        stats_row.addWidget(self.total_hdds_card)
        stats_row.addWidget(self.active_hdds_card)
        stats_row.addWidget(self.total_items_card)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(12)

        refresh_button = QPushButton("Refresh Active HDDs")
        set_button_variant(refresh_button, "primary")
        set_button_icon(refresh_button, "refresh", color="#F8FAFC")
        refresh_button.clicked.connect(self.handle_refresh_active_hdds)

        open_hdd_manager_button = QPushButton("Open HDD Manager")
        set_button_variant(open_hdd_manager_button, "secondary")
        set_button_icon(open_hdd_manager_button, "drive")
        open_hdd_manager_button.clicked.connect(self.handle_open_hdd_manager)

        actions_row.addWidget(refresh_button)
        actions_row.addWidget(open_hdd_manager_button)
        actions_row.addStretch()

        active_panel = QFrame()
        active_panel.setObjectName("card")
        active_panel_layout = QVBoxLayout(active_panel)
        active_panel_layout.setContentsMargins(22, 22, 22, 22)
        active_panel_layout.setSpacing(16)

        active_panel_layout.addWidget(
            SectionHeader(
                "drive",
                "Active HDDs",
                "These are the registered drives currently detected on this machine.",
            )
        )

        self.active_hdds_table = QTableWidget(0, 4)
        self.active_hdds_table.setHorizontalHeaderLabels(
            ["Name", "UUID", "Mount Path", "Last Seen"]
        )
        self.active_hdds_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        configure_table(self.active_hdds_table)
        self.active_hdds_table.setMinimumHeight(250)
        header = self.active_hdds_table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, header.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, header.ResizeMode.Stretch)
        header.setSectionResizeMode(2, header.ResizeMode.Stretch)
        header.setSectionResizeMode(3, header.ResizeMode.ResizeToContents)

        self.active_empty_state = EmptyStateCard(
            "drive",
            "No active HDDs detected",
            "Plug in a registered drive or refresh detection to update the current mount status.",
            action_text="Refresh Active HDDs",
            action_callback=self.handle_refresh_active_hdds,
        )

        active_panel_layout.addWidget(self.active_empty_state)
        active_panel_layout.addWidget(self.active_hdds_table)

        root_layout.addLayout(stats_row)
        root_layout.addLayout(actions_row)
        root_layout.addWidget(active_panel)
        root_layout.addStretch()

        self.refresh_data()

    def _show_status(self, message: str, timeout: int = 3200) -> None:
        """Show a short status-bar message when the shell provides one."""
        if self._status_message_callback is not None:
            self._status_message_callback(message, timeout)

    def handle_open_hdd_manager(self) -> None:
        """Switch to the HDD Manager page when requested."""
        if self._navigate_to_hdd_manager is not None:
            self._navigate_to_hdd_manager()
            self._show_status("Switched to HDD Manager.")

    def handle_refresh_active_hdds(self) -> None:
        """Refresh active HDDs using the backend discovery helper."""
        try:
            active_hdds = refresh_active_hdds_in_db()
            self.refresh_data()
            if self._on_hdd_refresh is not None:
                self._on_hdd_refresh()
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

    def refresh_data(self) -> None:
        """Reload dashboard statistics and active HDD rows."""
        self.total_hdds_card.set_value(count_hdds())
        self.active_hdds_card.set_value(count_active_hdds())
        self.total_items_card.set_value(count_library_items())

        active_hdds = list_active_hdds()
        self.active_hdds_table.setRowCount(len(active_hdds))

        for row_index, hdd in enumerate(active_hdds):
            row_values = [
                hdd["display_name"] or "",
                hdd["hdd_uuid"] or "",
                hdd["last_mount_path"] or "",
                hdd["last_seen_at"] or "",
            ]

            for column_index, value in enumerate(row_values):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setToolTip(str(value))
                self.active_hdds_table.setItem(row_index, column_index, item)

        has_rows = bool(active_hdds)
        self.active_hdds_table.setVisible(has_rows)
        self.active_empty_state.setVisible(not has_rows)
