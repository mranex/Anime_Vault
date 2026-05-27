"""Reusable UI helpers for polished Movie Vault Manager pages."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from movie_vault.ui.icons import get_icon, get_icon_size, get_pixmap


def set_button_variant(button: QPushButton, variant: str) -> None:
    """Apply a named visual variant to a button."""
    button.setProperty("variant", variant)
    button.style().unpolish(button)
    button.style().polish(button)


def set_button_icon(
    button: QPushButton,
    icon_name: str,
    color: str = "#CBD5E1",
    size: int = 18,
) -> None:
    """Apply a themed inline icon to a button."""
    button.setIcon(get_icon(icon_name, color=color, size=size))
    button.setIconSize(get_icon_size(size))


def configure_table(table: QTableWidget) -> None:
    """Apply shared table defaults."""
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.setWordWrap(False)
    table.setFrameShape(QFrame.Shape.NoFrame)
    table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(36)


def create_scrollable_page(
    target: QWidget,
    margins: tuple[int, int, int, int] = (28, 28, 28, 28),
    spacing: int = 20,
) -> QVBoxLayout:
    """Create a scrollable content layout for a page widget."""
    outer_layout = QVBoxLayout(target)
    outer_layout.setContentsMargins(0, 0, 0, 0)
    outer_layout.setSpacing(0)

    scroll_area = QScrollArea()
    scroll_area.setWidgetResizable(True)
    scroll_area.setFrameShape(QFrame.Shape.NoFrame)

    content_widget = QWidget()
    content_layout = QVBoxLayout(content_widget)
    content_layout.setContentsMargins(*margins)
    content_layout.setSpacing(spacing)

    scroll_area.setWidget(content_widget)
    outer_layout.addWidget(scroll_area)
    return content_layout


class PageHeader(QFrame):
    """Reusable icon/title/subtitle header for app pages."""

    def __init__(
        self,
        icon_name: str,
        title: str,
        subtitle: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("pageHeader")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        icon_badge = QFrame()
        icon_badge.setObjectName("headerIconBadge")
        icon_badge.setFixedSize(52, 52)
        icon_layout = QVBoxLayout(icon_badge)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_label = QLabel()
        icon_label.setPixmap(get_pixmap(icon_name, color="#7DD3FC", size=28))
        icon_layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignCenter)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(4)

        title_label = QLabel(title)
        title_label.setObjectName("pageTitle")

        subtitle_label = QLabel(subtitle)
        subtitle_label.setObjectName("pageText")
        subtitle_label.setWordWrap(True)

        text_layout.addWidget(title_label)
        text_layout.addWidget(subtitle_label)

        layout.addWidget(icon_badge, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(text_layout, 1)


class SectionHeader(QWidget):
    """Compact section header with icon and title."""

    def __init__(
        self,
        icon_name: str,
        title: str,
        subtitle: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(10)

        icon_label = QLabel()
        icon_label.setPixmap(get_pixmap(icon_name, color="#A78BFA", size=18))
        icon_label.setFixedSize(20, 20)

        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")

        top_row.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignVCenter)
        top_row.addWidget(title_label, 0, Qt.AlignmentFlag.AlignVCenter)
        top_row.addStretch()

        layout.addLayout(top_row)

        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setObjectName("sectionSubtitle")
            subtitle_label.setWordWrap(True)
            layout.addWidget(subtitle_label)


class EmptyStateCard(QFrame):
    """Friendly card shown when a page section has no rows to display."""

    def __init__(
        self,
        icon_name: str,
        title: str,
        message: str,
        action_text: str | None = None,
        action_callback: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("emptyStateCard")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_label = QLabel()
        icon_label.setPixmap(get_pixmap(icon_name, color="#60A5FA", size=38))
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("emptyStateTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.message_label = QLabel(message)
        self.message_label.setObjectName("emptyStateText")
        self.message_label.setWordWrap(True)
        self.message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(icon_label)
        layout.addWidget(self.title_label)
        layout.addWidget(self.message_label)

        if action_text and action_callback:
            action_button = QPushButton(action_text)
            set_button_variant(action_button, "primary")
            action_button.clicked.connect(action_callback)
            layout.addWidget(action_button, 0, Qt.AlignmentFlag.AlignCenter)

    def set_content(self, title: str, message: str) -> None:
        """Update the empty-state title and message."""
        self.title_label.setText(title)
        self.message_label.setText(message)


def build_action_row(widgets: Sequence[QWidget]) -> QWidget:
    """Return a horizontal row widget for action buttons."""
    container = QWidget()
    layout = QHBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(12)

    for widget in widgets:
        layout.addWidget(widget)
    layout.addStretch()
    return container
