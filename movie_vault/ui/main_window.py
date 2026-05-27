"""Main application window for Movie Vault Manager."""

from __future__ import annotations

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation
from PyQt6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from movie_vault.core.paths import get_resource_path
from movie_vault.ui.components import set_button_icon
from movie_vault.ui.dashboard_page import DashboardPage
from movie_vault.ui.hdd_page import HDDPage
from movie_vault.ui.icons import get_pixmap
from movie_vault.ui.library_page import LibraryPage
from movie_vault.ui.maintenance_page import MaintenancePage
from movie_vault.ui.random_page import RandomPage


class MainWindow(QMainWindow):
    """Primary shell window with sidebar navigation and stacked pages."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Movie Vault Manager")
        self.resize(1180, 760)
        self.setMinimumSize(1060, 700)

        self._button_group = QButtonGroup(self)
        self._button_group.setExclusive(True)
        self._nav_buttons: dict[str, QPushButton] = {}
        self._pages: dict[str, QWidget] = {}
        self._dirty_pages: dict[str, bool] = {}
        self._page_fade_animation: QPropertyAnimation | None = None
        self._page_fade_effect: QGraphicsOpacityEffect | None = None

        self._build_ui()
        self._load_stylesheet()
        self.switch_page("dashboard")

    def _build_ui(self) -> None:
        """Create the main window layout and pages."""
        central_widget = QWidget()
        root_layout = QHBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(232)

        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(18, 22, 18, 22)
        sidebar_layout.setSpacing(14)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(0, 0, 0, 0)
        brand_row.setSpacing(12)

        brand_icon = QLabel()
        brand_icon.setObjectName("appLogo")
        brand_icon.setPixmap(get_pixmap("film", color="#38BDF8", size=28))
        brand_icon.setFixedSize(32, 32)

        brand_text_layout = QVBoxLayout()
        brand_text_layout.setContentsMargins(0, 0, 0, 0)
        brand_text_layout.setSpacing(2)

        title_label = QLabel("Movie Vault Manager")
        title_label.setObjectName("appTitle")

        subtitle_label = QLabel("Offline Library")
        subtitle_label.setObjectName("appSubtitle")

        brand_text_layout.addWidget(title_label)
        brand_text_layout.addWidget(subtitle_label)

        brand_row.addWidget(brand_icon, 0)
        brand_row.addLayout(brand_text_layout, 1)

        sidebar_layout.addLayout(brand_row)

        nav_hint = QLabel("Browse pages, manage drives, and keep your vault organized.")
        nav_hint.setObjectName("sidebarHint")
        nav_hint.setWordWrap(True)
        sidebar_layout.addWidget(nav_hint)

        nav_section = QLabel("Workspace")
        nav_section.setObjectName("sidebarSection")
        sidebar_layout.addWidget(nav_section)

        self.stack = QStackedWidget()
        self.stack.setObjectName("contentArea")
        self.stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        status_callback = self.show_status_message
        dashboard_page = DashboardPage(
            navigate_to_hdd_manager=lambda: self.switch_page("hdds"),
            on_hdd_refresh=lambda: self.mark_pages_dirty(
                "hdds",
                "library",
                "random",
                "maintenance",
            ),
            status_message_callback=status_callback,
        )
        hdd_page = HDDPage(
            on_hdd_refresh=lambda: self.mark_pages_dirty(
                "dashboard",
                "library",
                "random",
                "maintenance",
            ),
            status_message_callback=status_callback,
        )
        library_page = LibraryPage(
            on_library_changed=lambda: self.mark_pages_dirty(
                "dashboard",
                "random",
                "maintenance",
            ),
            status_message_callback=status_callback,
        )
        random_page = RandomPage(
            on_library_changed=lambda: self.mark_pages_dirty(
                "dashboard",
                "library",
                "maintenance",
            ),
            status_message_callback=status_callback,
        )
        maintenance_page = MaintenancePage(
            on_data_changed=lambda: self.mark_pages_dirty(
                "dashboard",
                "hdds",
                "library",
                "random",
            ),
            status_message_callback=status_callback,
        )

        page_specs = [
            ("dashboard", "Dashboard", "dashboard", dashboard_page),
            ("hdds", "HDD Manager", "drive", hdd_page),
            ("library", "Library", "library", library_page),
            ("random", "Random Picker", "random", random_page),
            ("maintenance", "Maintenance", "maintenance", maintenance_page),
        ]

        for key, label, icon_name, page in page_specs:
            self._pages[key] = page
            self._dirty_pages[key] = True
            self.stack.addWidget(page)
            sidebar_layout.addWidget(self._create_nav_button(key, label, icon_name))

        sidebar_layout.addStretch()

        footer_label = QLabel("Stable local-first media tracking")
        footer_label.setObjectName("sidebarFooter")
        footer_label.setWordWrap(True)
        sidebar_layout.addWidget(footer_label)

        root_layout.addWidget(sidebar)
        root_layout.addWidget(self.stack, 1)

        self.setCentralWidget(central_widget)

        status_bar = QStatusBar()
        status_bar.setObjectName("appStatusBar")
        status_bar.showMessage("Ready")
        self.setStatusBar(status_bar)

    def _create_nav_button(self, key: str, label: str, icon_name: str) -> QPushButton:
        """Create a styled sidebar navigation button."""
        button = QPushButton(label)
        button.setObjectName("navButton")
        button.setCheckable(True)
        set_button_icon(button, icon_name, color="#B6C2D2", size=18)
        button.clicked.connect(lambda checked=False, page_key=key: self.switch_page(page_key))
        self._button_group.addButton(button)
        self._nav_buttons[key] = button
        return button

    def _load_stylesheet(self) -> None:
        """Load the bundled QSS stylesheet if available."""
        stylesheet_path = get_resource_path("movie_vault/ui/styles.qss")
        if not stylesheet_path.exists():
            return

        try:
            self.setStyleSheet(stylesheet_path.read_text(encoding="utf-8"))
        except OSError:
            pass

    def _clear_page_fade_effect(self) -> None:
        """Remove any existing page fade effect cleanly."""
        animation = self._page_fade_animation
        effect = self._page_fade_effect
        self._page_fade_animation = None
        self._page_fade_effect = None

        if animation is not None:
            try:
                animation.finished.disconnect()
            except TypeError:
                pass
            animation.stop()
            animation.deleteLater()

        if effect is not None:
            try:
                target_widget = effect.parent()
            except RuntimeError:
                return

            if isinstance(target_widget, QWidget):
                try:
                    target_widget.setGraphicsEffect(None)
                except RuntimeError:
                    pass

            try:
                effect.deleteLater()
            except RuntimeError:
                pass

    def _animate_page_fade_in(self, page: QWidget) -> None:
        """Apply a subtle fade-in to the newly shown page."""
        self._clear_page_fade_effect()

        effect = QGraphicsOpacityEffect(page)
        effect.setOpacity(0.0)
        page.setGraphicsEffect(effect)

        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(160)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.InOutQuad)

        def cleanup() -> None:
            try:
                page.setGraphicsEffect(None)
            except RuntimeError:
                return

            if self._page_fade_effect is effect:
                self._page_fade_effect = None
            if self._page_fade_animation is animation:
                self._page_fade_animation = None

            try:
                effect.deleteLater()
            except RuntimeError:
                pass
            animation.deleteLater()

        animation.finished.connect(cleanup)

        self._page_fade_effect = effect
        self._page_fade_animation = animation
        animation.start()

    def switch_page(self, key: str) -> None:
        """Switch the stacked widget to a named page."""
        page = self._pages[key]
        self.stack.setCurrentWidget(page)
        self._nav_buttons[key].setChecked(True)

        if self._dirty_pages.get(key, True):
            refresh_method = getattr(page, "refresh_data", None)
            if callable(refresh_method):
                refresh_method()
            else:
                reload_method = getattr(page, "reload_table", None)
                if callable(reload_method):
                    reload_method()
            self._dirty_pages[key] = False

        self._animate_page_fade_in(page)

    def show_status_message(self, message: str, timeout: int = 3200) -> None:
        """Show a short non-blocking status message."""
        status_bar = self.statusBar()
        if status_bar is not None:
            status_bar.showMessage(message, timeout)

    def mark_pages_dirty(self, *page_keys: str) -> None:
        """Mark specific pages dirty so they refresh once when revisited."""
        if not page_keys:
            page_keys = tuple(self._pages.keys())

        for page_key in page_keys:
            if page_key in self._dirty_pages:
                self._dirty_pages[page_key] = True
