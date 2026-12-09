"""Íconos de línea en SVG, dibujados en el color que se pida.

bind() conecta un ícono a un widget con un "papel" de color (icon, muted,
accent, white). Al cambiar de tema, refresh() los vuelve a pintar.
"""
from __future__ import annotations

import weakref
from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_PATHS = {
    "upload": '<path d="M12 15V4M7 9l5-5 5 5"/><path d="M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "history": '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l3 2"/>',
    "download": '<path d="M12 4v11M7 10l5 5 5-5"/><path d="M4 20h16"/>',
    "redact": '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M7 12h10" stroke-width="4"/>',
    "undo": '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
    "zoom_in": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5M11 8v6M8 11h6"/>',
    "zoom_out": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5M8 11h6"/>',
    "fit": '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
    "shield": '<path d="M12 3 20 6v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="m9 12 2 2 4-4"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "file": '<path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8z"/><path d="M14 3v5h5"/>',
    "trash": '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    "wifi_off": '<path d="m3 3 18 18"/><path d="M8.5 16.5a5 5 0 0 1 7 0M5 13a10 10 0 0 1 5-2.8M19 13a10 10 0 0 0-2.4-1.7'
                'M2 8.8a15 15 0 0 1 4.2-2.6M22 8.8A15 15 0 0 0 10.7 5"/><path d="M12 20h.01"/>',
    "user_off": '<circle cx="10" cy="8" r="4"/><path d="M3 21v-1a6 6 0 0 1 10-4.5"/><path d="m16 16 5 5M21 16l-5 5"/>',
    "copy": '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
    "chevron_down": '<path d="m6 9 6 6 6-6"/>',
    "chevron_right": '<path d="m9 6 6 6-6 6"/>',
    "check": '<path d="m5 12 5 5L20 7"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
}


def _svg(name: str, color: str, width: float) -> bytes:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
        f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">{_PATHS[name]}</svg>'
    ).encode()


@lru_cache(maxsize=256)
def pixmap(name: str, color: str = "#344054", size: int = 18, width: float = 1.8) -> QPixmap:
    ratio = 2
    pm = QPixmap(size * ratio, size * ratio)
    pm.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(QByteArray(_svg(name, color, width)))
    painter = QPainter(pm)
    renderer.render(painter, QRectF(0, 0, size * ratio, size * ratio))
    painter.end()
    pm.setDevicePixelRatio(ratio)
    return pm


def icon(name: str, color: str = "#344054", size: int = 18) -> QIcon:
    return QIcon(pixmap(name, color, size))


# --------------------------------------------------------------------------
# Íconos que siguen el tema
# --------------------------------------------------------------------------
_BOUND: list[tuple] = []


def role_color(role: str) -> str:
    from . import theme
    return {"icon": theme.ICON, "muted": theme.MUTED, "accent": theme.ACCENT if theme.LIGHT else "#A996FF",
            "white": "#FFFFFF", "text": theme.TEXT}.get(role, role)


def _apply(widget, name, role, size, width):
    color = role_color(role)
    if hasattr(widget, "setIcon"):
        widget.setIcon(icon(name, color, size) if width == 1.8 else QIcon(pixmap(name, color, size, width)))
    else:
        widget.setPixmap(pixmap(name, color, size, width))


def bind(widget, name: str, role: str = "icon", size: int = 18, width: float = 1.8):
    """Pone el ícono ahora y lo repinta en cada cambio de tema."""
    _apply(widget, name, role, size, width)
    _BOUND.append((weakref.ref(widget), name, role, size, width))
    return widget


def refresh() -> None:
    vivos = []
    for ref, name, role, size, width in _BOUND:
        w = ref()
        if w is None:
            continue
        try:
            _apply(w, name, role, size, width)
        except RuntimeError:  # el widget de Qt ya se destruyó
            continue
        vivos.append((ref, name, role, size, width))
    _BOUND[:] = vivos
