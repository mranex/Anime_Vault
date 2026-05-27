"""Inline SVG icon helpers for Movie Vault Manager."""

from __future__ import annotations

from functools import lru_cache

from PyQt6.QtCore import QByteArray, QSize, Qt
from PyQt6.QtGui import QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer


ICON_BODIES: dict[str, str] = {
    "dashboard": """
        <rect x="3" y="3" width="7" height="7" rx="1.6"/>
        <rect x="14" y="3" width="7" height="4.5" rx="1.6"/>
        <rect x="14" y="10" width="7" height="11" rx="1.6"/>
        <rect x="3" y="12" width="7" height="9" rx="1.6"/>
    """,
    "drive": """
        <rect x="3" y="7" width="18" height="10" rx="2.2"/>
        <path d="M6 17v1.5M18 17v1.5"/>
        <circle cx="17.5" cy="12" r="0.9" fill="{color}" stroke="none"/>
        <circle cx="14.5" cy="12" r="0.9" fill="{color}" stroke="none"/>
    """,
    "library": """
        <path d="M6.5 4.5h10A2.5 2.5 0 0 1 19 7v11.5H8A2.5 2.5 0 0 0 5.5 21V7A2.5 2.5 0 0 1 8 4.5Z"/>
        <path d="M8 7.5h7M8 11h7M8 14.5h5"/>
    """,
    "random": """
        <path d="M16 4h4v4"/>
        <path d="M20 4l-5.3 5.3a3 3 0 0 1-4.2 0L4 3"/>
        <path d="M4 21l6.5-6.5a3 3 0 0 1 4.2 0L20 20"/>
        <path d="M16 20h4v-4"/>
    """,
    "maintenance": """
        <path d="M4 6h10"/>
        <path d="M4 18h16"/>
        <path d="M10 6a2 2 0 1 0 4 0 2 2 0 0 0-4 0Z"/>
        <path d="M14 18a2 2 0 1 0 4 0 2 2 0 0 0-4 0Z"/>
        <path d="M18 6h2"/>
        <path d="M4 18h6"/>
    """,
    "refresh": """
        <path d="M20 11a8 8 0 1 0 2 5.3"/>
        <path d="M20 4v7h-7"/>
    """,
    "plus": """
        <path d="M12 5v14"/>
        <path d="M5 12h14"/>
    """,
    "import": """
        <path d="M12 4v10"/>
        <path d="M8 10l4 4 4-4"/>
        <path d="M5 19h14"/>
    """,
    "export": """
        <path d="M12 20V10"/>
        <path d="M8 14l4-4 4 4"/>
        <path d="M5 5h14"/>
    """,
    "trash": """
        <path d="M4 7h16"/>
        <path d="M9 7V4h6v3"/>
        <path d="M7 7l1 12h8l1-12"/>
        <path d="M10 11v5M14 11v5"/>
    """,
    "folder-open": """
        <path d="M3.5 8.5V7A2.5 2.5 0 0 1 6 4.5h4l2 2H18A2.5 2.5 0 0 1 20.5 9v1"/>
        <path d="M3.5 10.5h17l-2.2 7.3A2.5 2.5 0 0 1 15.9 19.5H6.1A2.5 2.5 0 0 1 3.7 17.8l-.2-.6Z"/>
    """,
    "edit": """
        <path d="M4 20l4.2-.9L19 8.3 15.7 5 4.9 15.8 4 20Z"/>
        <path d="M13.8 6.9l3.3 3.3"/>
    """,
    "save": """
        <path d="M5 4.5h11l3 3V19a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 5 19V4.5Z"/>
        <path d="M8 4.5v5h7v-5"/>
        <path d="M8 20.5v-6h8v6"/>
    """,
    "tag": """
        <path d="M12 4.5h6.2a1.3 1.3 0 0 1 1.3 1.3V12l-8 8-7-7 8-8Z"/>
        <circle cx="16.5" cy="7.8" r="0.8" fill="{color}" stroke="none"/>
    """,
    "star": """
        <path d="m12 3 2.7 5.5 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1L3.2 9.4l6.1-.9L12 3Z"/>
    """,
    "watch": """
        <path d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z"/>
        <path d="m8.7 12.2 2.3 2.3 4.5-4.8"/>
    """,
    "database": """
        <ellipse cx="12" cy="5.5" rx="6.5" ry="2.8"/>
        <path d="M5.5 5.5v6c0 1.6 2.9 2.8 6.5 2.8s6.5-1.2 6.5-2.8v-6"/>
        <path d="M5.5 11.5v6c0 1.6 2.9 2.8 6.5 2.8s6.5-1.2 6.5-2.8v-6"/>
    """,
    "warning": """
        <path d="M12 4 21 19H3L12 4Z"/>
        <path d="M12 9v5"/>
        <path d="M12 17h.01"/>
    """,
    "film": """
        <rect x="4" y="5" width="16" height="14" rx="2"/>
        <path d="M8 5v14M16 5v14M4 9h4M4 15h4M16 9h4M16 15h4"/>
    """,
    "scan": """
        <path d="M3.5 8V6.8A2.3 2.3 0 0 1 5.8 4.5h4l1.8 1.8H18A2.5 2.5 0 0 1 20.5 8.8V10"/>
        <circle cx="11" cy="14" r="3.5"/>
        <path d="m13.6 16.6 3.2 3.2"/>
    """,
    "spark": """
        <path d="M12 3.5 13.9 8l4.6 1.3-4.6 1.3L12 15l-1.9-4.4-4.6-1.3L10.1 8 12 3.5Z"/>
        <path d="M18.5 15.5 19.2 17l1.5.7-1.5.7-.7 1.5-.7-1.5-1.5-.7 1.5-.7.7-1.5Z"/>
    """,
}


def _build_svg(name: str, color: str) -> str:
    """Return a full SVG string for a named icon."""
    icon_body = ICON_BODIES.get(name)
    if icon_body is None:
        raise KeyError(f"Unknown icon name: {name}")
    return f"""
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
             fill="none" stroke="{color}" stroke-width="1.8"
             stroke-linecap="round" stroke-linejoin="round">
            {icon_body.format(color=color)}
        </svg>
    """


@lru_cache(maxsize=256)
def _render_pixmap(name: str, color: str, size: int) -> QPixmap:
    """Render an SVG icon to a cached pixmap."""
    svg_bytes = QByteArray(_build_svg(name, color).encode("utf-8"))
    renderer = QSvgRenderer(svg_bytes)
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap


def get_icon(name: str, color: str = "#CBD5E1", size: int = 24) -> QIcon:
    """Create a themed QIcon from an inline SVG asset."""
    return QIcon(_render_pixmap(name, color, size))


def get_pixmap(name: str, color: str = "#CBD5E1", size: int = 24) -> QPixmap:
    """Create a themed QPixmap from an inline SVG asset."""
    return _render_pixmap(name, color, size)


def get_icon_size(size: int = 20) -> QSize:
    """Return a QSize helper for icon dimensions."""
    return QSize(size, size)
