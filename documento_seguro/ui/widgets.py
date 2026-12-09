"""Componentes reutilizables de la interfaz (estilo Media Converter)."""
from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import (QEasingCurve, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer,
                            QVariantAnimation, Signal)
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton, QButtonGroup, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QLayout,
    QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from . import theme
from .icons import bind


def shadow(widget: QWidget, blur: int = 24, alpha: int = 16, dy: int = 2, color=(16, 24, 40)) -> None:
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, dy)
    effect.setColor(QColor(*color, alpha))
    widget.setGraphicsEffect(effect)


def accent_glow(widget: QWidget) -> None:
    """Brillo de color debajo del botón principal, como en el conversor."""
    shadow(widget, blur=30, alpha=120, dy=6, color=(96, 140, 252))


def label(text: str, name: str | None = None, wrap: bool = False) -> QLabel:
    lbl = QLabel(text)
    if name:
        lbl.setObjectName(name)
    lbl.setWordWrap(wrap)
    return lbl


def icon_label(name: str, role: str = "muted", size: int = 18) -> QLabel:
    lbl = QLabel()
    lbl.setFixedSize(size, size)
    bind(lbl, name, role, size)
    return lbl


class Animated:
    """Mezcla: valor 0..1 animado (para pasar el mouse o encender)."""

    def _init_anim(self, ms: int = 180):
        self.t = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(ms)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._step)

    def _step(self, v):
        self.t = float(v)
        self.update()

    def animate_to(self, value: float):
        self._anim.stop()
        self._anim.setStartValue(self.t)
        self._anim.setEndValue(float(value))
        self._anim.start()


class FlowLayout(QLayout):
    """Acomoda los elementos en filas y salta de línea cuando no caben."""

    def __init__(self, parent=None, spacing: int = 6):
        super().__init__(parent)
        self._items: list = []
        self._spacing = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0, 0, width, 0), test=True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, test=False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _do_layout(self, rect: QRect, test: bool) -> int:
        x, y, line_h = rect.x(), rect.y(), 0
        for item in self._items:
            hint = item.sizeHint()
            if x + hint.width() > rect.right() + 1 and line_h > 0:
                x = rect.x()
                y += line_h + self._spacing
                line_h = 0
            if not test:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._spacing
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y()


class SegmentedControl(QFrame):
    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]], current: str | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("segmented")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        self._group = QButtonGroup(self)
        self._buttons: dict[str, QPushButton] = {}
        for key, text in options:
            btn = QPushButton(text, objectName="segment", checkable=True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.setMinimumHeight(28)
            self._group.addButton(btn)
            self._buttons[key] = btn
            btn.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            lay.addWidget(btn)
        if current:
            self.set_value(current)

    def value(self) -> str | None:
        for key, btn in self._buttons.items():
            if btn.isChecked():
                return key
        return None

    def set_value(self, key: str | None) -> None:
        if key in self._buttons:
            self._buttons[key].setChecked(True)
        else:
            self._group.setExclusive(False)
            for btn in self._buttons.values():
                btn.setChecked(False)
            self._group.setExclusive(True)

    def set_enabled_option(self, key: str, enabled: bool) -> None:
        self._buttons[key].setEnabled(enabled)


class ChipGroup(QWidget):
    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        flow = FlowLayout(self, spacing=7)
        self._group = QButtonGroup(self)
        self._buttons: dict[str, QPushButton] = {}
        for key, text in options:
            btn = QPushButton(text, objectName="chip", checkable=True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._group.addButton(btn)
            self._buttons[key] = btn
            btn.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            flow.addWidget(btn)

    def value(self) -> str | None:
        for key, btn in self._buttons.items():
            if btn.isChecked():
                return key
        return None

    def set_value(self, key: str) -> None:
        if key in self._buttons:
            self._buttons[key].setChecked(True)


class Swatch(QAbstractButton, Animated):
    def __init__(self, color: str, tooltip: str, parent=None):
        super().__init__(parent)
        self._init_anim()
        self.color = QColor(color)
        self.setCheckable(True)
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(32, 32)

    def enterEvent(self, e):
        self.animate_to(1)

    def leaveEvent(self, e):
        self.animate_to(0)

    def paintEvent(self, _):
        p = theme.painter(self)
        c = QPointF(16, 16)
        if self.isChecked():
            ring = QRectF(2, 2, 28, 28)
            pen = QPen(QBrush(theme.gradient(ring)), 2.4)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(ring)
        r = 8 + 1.2 * self.t
        p.setPen(QPen(theme.line(60 if theme.LIGHT else 110), 1.2))
        p.setBrush(self.color)
        p.drawEllipse(c, r, r)


class ColorSwatches(QWidget):
    changed = Signal(QColor)

    def __init__(self, colors: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self._group = QButtonGroup(self)
        self._swatches: list[Swatch] = []
        for color, name in colors:
            sw = Swatch(color, name)
            self._group.addButton(sw)
            self._swatches.append(sw)
            sw.clicked.connect(lambda _=False, s=sw: self.changed.emit(s.color))
            lay.addWidget(sw)
        lay.addStretch()

    def set_color(self, color: QColor) -> None:
        for sw in self._swatches:
            if sw.color.name().lower() == color.name().lower():
                sw.setChecked(True)
                return
        self._group.setExclusive(False)
        for sw in self._swatches:
            sw.setChecked(False)
        self._group.setExclusive(True)


class Switch(QAbstractButton):
    """Interruptor con pista en degradado y perilla que se desliza."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(42, 24)
        self.pos_ = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(lambda v: (setattr(self, "pos_", float(v)), self.update()))
        self.toggled.connect(self._move)

    def _move(self, on: bool):
        if not self.isVisible():
            self.pos_ = 1.0 if on else 0.0
            return
        self._anim.stop()
        self._anim.setStartValue(self.pos_)
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def paintEvent(self, _):
        p = theme.painter(self)
        pos = self.pos_
        track = QRectF(0.5, 0.5, 41, 23)
        path = theme.rounded(track, 11.5)
        dim = 1.0 if self.isEnabled() else 0.45
        p.fillPath(path, theme.fill(24))
        if pos > 0.01:
            p.fillPath(path, theme.gradient(track, theme.with_alpha(theme.ACCENT, 255 * pos * dim),
                                            theme.with_alpha(theme.ACCENT2, 255 * pos * dim)))
        p.setPen(QPen(theme.line(int(40 * (1 - pos))), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        k = 16
        kx = 4 + (42 - k - 8) * pos
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawEllipse(QRectF(kx, 5, k, k))
        p.setBrush(theme.mix(theme.MUTED, "#FFFFFF", pos) if self.isEnabled() else theme.with_alpha(theme.MUTED, 120))
        p.drawEllipse(QRectF(kx, 4, k, k))


class SwitchRow(QWidget):
    """Fila con ícono, título, explicación corta e interruptor."""

    def __init__(self, icon_name: str, title: str, subtitle: str, checked: bool = False, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(10)
        lay.addWidget(icon_label(icon_name, "icon"), 0, Qt.AlignmentFlag.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        self.title = label(title, "trustTitle")
        self.subtitle = label(subtitle, "muted", wrap=True)
        texts.addWidget(self.title)
        texts.addWidget(self.subtitle)
        lay.addLayout(texts, 1)
        self.switch = Switch()
        self.switch.setChecked(checked)
        lay.addWidget(self.switch, 0, Qt.AlignmentFlag.AlignVCenter)

    def mouseReleaseEvent(self, event):
        if self.switch.isEnabled() and event.button() == Qt.MouseButton.LeftButton:
            self.switch.toggle()
        super().mouseReleaseEvent(event)

    def setEnabled(self, enabled: bool) -> None:  # noqa: N802
        self.switch.setEnabled(enabled)
        self.title.setEnabled(enabled)
        self.switch.update()


class StepNumber(QWidget):
    """Número del paso dentro de un círculo con degradado."""

    def __init__(self, number: int, parent=None):
        super().__init__(parent)
        self.number = number
        self.setFixedSize(28, 28)

    def paintEvent(self, _):
        p = theme.painter(self)
        r = QRectF(0, 0, 28, 28)
        path = QPainterPath()
        path.addEllipse(r)
        p.fillPath(path, theme.gradient(r))
        theme.gloss(p, r, path, 50)
        p.setPen(QColor("#FFFFFF"))
        p.setFont(theme.font(9.5, QFont.Weight.Bold))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, str(self.number))


class StepCard(QFrame):
    def __init__(self, number: int, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 18)
        outer.setSpacing(12)
        head = QHBoxLayout()
        head.setSpacing(12)
        head.addWidget(StepNumber(number), 0, Qt.AlignmentFlag.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addWidget(label(title, "cardTitle"))
        if subtitle:
            titles.addWidget(label(subtitle, "muted", wrap=True))
        head.addLayout(titles, 1)
        outer.addLayout(head)
        self.body = QVBoxLayout()
        self.body.setSpacing(10)
        outer.addLayout(self.body)


class Collapsible(QWidget):
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.toggle = QToolButton(text=title, objectName="link", checkable=True)
        self.toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle.toggled.connect(self._on_toggled)
        lay.addWidget(self.toggle)
        self.content = QWidget()
        self.body = QVBoxLayout(self.content)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(10)
        lay.addWidget(self.content)
        self._on_toggled(False)

    def _on_toggled(self, on: bool):
        bind(self.toggle, "chevron_down" if on else "chevron_right", "accent", 16)
        self.content.setVisible(on)


# --------------------------------------------------------------------------
# Marca, tema y fondo
# --------------------------------------------------------------------------
def paint_shield_logo(p: QPainter, r: QRectF) -> None:
    """Cuadro con degradado y un escudo blanco con visto bueno."""
    path = theme.rounded(r, r.width() * 0.29)
    p.fillPath(path, theme.gradient(r))
    theme.gloss(p, r, path, 40)
    s = r.width() / 24.0
    p.save()
    p.translate(r.x(), r.y())
    p.scale(s, s)
    escudo = QPainterPath()
    escudo.moveTo(12, 4.6)
    escudo.lineTo(18, 6.9)
    escudo.lineTo(18, 11.4)
    escudo.cubicTo(18, 15.4, 15.4, 17.9, 12, 19.2)
    escudo.cubicTo(8.6, 17.9, 6, 15.4, 6, 11.4)
    escudo.lineTo(6, 6.9)
    escudo.closeSubpath()
    p.fillPath(escudo, QColor("#FFFFFF"))
    pen = QPen(QBrush(theme.gradient(QRectF(9, 9, 6, 6))), 1.7)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    visto = QPainterPath()
    visto.moveTo(9.3, 11.9)
    visto.lineTo(11.2, 13.8)
    visto.lineTo(14.9, 9.9)
    p.drawPath(visto)
    p.restore()


def logo_pixmap(size: int) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint_shield_logo(p, QRectF(0, 0, size, size))
    p.end()
    return pm


class Brand(QWidget):
    """Logo y nombre con degradado. big=True para la pantalla de inicio."""

    def __init__(self, name: str, subtitle: str = "", big: bool = False, parent=None):
        super().__init__(parent)
        self.name, self.subtitle, self.big = name, subtitle, big
        self.logo = 48 if big else 34
        self.title_font = theme.font(20 if big else 13.5, QFont.Weight.Bold)
        w = QFontMetricsF(self.title_font).horizontalAdvance(name)
        sub_w = QFontMetricsF(theme.font(10)).horizontalAdvance(subtitle) if subtitle else 0
        self.setFixedHeight(64 if big else 40)
        self.setMinimumWidth(int(self.logo + 16 + max(w, sub_w) + 8))

    def paintEvent(self, _):
        p = theme.painter(self)
        s = self.logo
        r = QRectF(2, (self.height() - s) / 2, s, s)
        theme.glow(p, r.center().x(), r.center().y() + 4, s * 0.85, s * 0.7, theme.ACCENT, 30 if theme.LIGHT else 50)
        paint_shield_logo(p, r)
        tx = r.right() + (16 if self.big else 12)
        p.setFont(self.title_font)
        ancho = QFontMetricsF(self.title_font).horizontalAdvance(self.name)
        g = QLinearGradient(QPointF(tx, 0), QPointF(tx + ancho, 0))
        g.setColorAt(0, QColor(theme.TITLE_A))
        g.setColorAt(0.5, QColor(theme.TITLE_A))
        g.setColorAt(1, QColor(theme.TITLE_B))
        p.setPen(QPen(QBrush(g), 1))
        if self.subtitle:
            p.drawText(QRectF(tx, 0, self.width() - tx, 38), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom,
                       self.name)
            p.setPen(QColor(theme.MUTED))
            p.setFont(theme.font(10))
            p.drawText(QRectF(tx + 1, 38, self.width() - tx, 22),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.subtitle)
        else:
            p.drawText(QRectF(tx, 0, self.width() - tx, self.height()),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.name)


class ThemeButton(QAbstractButton, Animated):
    """Sol o luna para cambiar entre tema claro y oscuro."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_anim()
        self.setFixedSize(40, 40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Cambiar tema claro / oscuro")

    def enterEvent(self, e):
        self.animate_to(1)

    def leaveEvent(self, e):
        self.animate_to(0)

    def paintEvent(self, _):
        p = theme.painter(self)
        r = QRectF(0.5, 0.5, 39, 39)
        path = theme.rounded(r, 19.5)
        p.fillPath(path, theme.panel(120) if theme.LIGHT else theme.fill(int(20 + 26 * self.t)))
        p.setPen(QPen(theme.line(int(34 + 30 * self.t)), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        cx, cy, s = 20.0, 20.0, 40 * 0.17
        if theme.LIGHT:  # luna: pasar a oscuro
            luna = QPainterPath()
            luna.addEllipse(QPointF(cx, cy), s * 1.2, s * 1.2)
            corte = QPainterPath()
            corte.addEllipse(QRectF(cx - s * 0.2, cy - s * 1.6, s * 2.2, s * 2.2))
            p.fillPath(luna.subtracted(corte), QColor(theme.ACCENT))
        else:  # sol: pasar a claro
            sol = QColor(250, 204, 21)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(sol)
            p.drawEllipse(QPointF(cx, cy), s, s)
            pen = QPen(sol, 1.8)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            for i in range(8):
                a = i * math.pi / 4
                p.drawLine(QPointF(cx + math.cos(a) * s * 1.55, cy + math.sin(a) * s * 1.55),
                           QPointF(cx + math.cos(a) * s * 2.05, cy + math.sin(a) * s * 2.05))


class GlowBackground(QWidget):
    """Contenedor que pinta el fondo con brillos (se guarda por tamaño)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("background")
        self._cache: QPixmap | None = None
        self._key = None

    def invalidate(self):
        self._cache = None
        self.update()

    def paintEvent(self, _):
        key = (self.width(), self.height(), theme.LIGHT, self.devicePixelRatioF())
        if self._cache is None or self._key != key:
            dpr = self.devicePixelRatioF()
            pm = QPixmap(int(self.width() * dpr) or 1, int(self.height() * dpr) or 1)
            pm.setDevicePixelRatio(dpr)
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            theme.paint_background(p, self.width(), self.height())
            p.end()
            self._cache, self._key = pm, key
        QPainter(self).drawPixmap(0, 0, self._cache)


class GradientBadge(QWidget):
    """Círculo con degradado, anillos de brillo y un ícono blanco (flecha o visto bueno)."""

    def __init__(self, kind: str = "upload", diameter: int = 52, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.d = diameter
        self.t = 0.0
        pad = 22
        self.setFixedSize(diameter + pad * 2, diameter + pad * 2)

    def paintEvent(self, _):
        p = theme.painter(self)
        d, t = self.d, self.t
        cx, cy = self.width() / 2, self.height() / 2
        p.setPen(Qt.PenStyle.NoPen)
        for i in (3, 2, 1):
            rr = d / 2 + i * 6 * (0.4 + t)
            p.setBrush(theme.with_alpha(theme.ACCENT2, (10 + 28 * t) / i))
            p.drawEllipse(QPointF(cx, cy), rr, rr)
        circle = QRectF(cx - d / 2, cy - d / 2, d, d)
        p.setBrush(theme.gradient(circle))
        p.drawEllipse(circle)
        pen = QPen(QColor("#FFFFFF"), 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        s = d * 0.2
        if self.kind == "check":
            path = QPainterPath()
            path.moveTo(cx - s, cy + 0.5)
            path.lineTo(cx - s * 0.25, cy + s * 0.8)
            path.lineTo(cx + s * 1.05, cy - s * 0.75)
            p.drawPath(path)
        else:
            bob = -t * 1.5
            p.drawLine(QPointF(cx, cy - s - 1 + bob), QPointF(cx, cy + s + bob))
            path = QPainterPath()
            path.moveTo(cx - s, cy + bob)
            path.lineTo(cx, cy + s + bob)
            path.lineTo(cx + s, cy + bob)
            p.drawPath(path)


class DropZone(QFrame, Animated):
    filesDropped = Signal(list)
    browse = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_anim()
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(270)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.over = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 22, 32, 30)
        lay.setSpacing(8)
        lay.addStretch()
        self.badge = GradientBadge("upload", 52)
        lay.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignHCenter)
        self.title = label("Arrastra aquí tu documento", "cardTitle")
        self.title.setStyleSheet("font-size: 16px;")
        lay.addWidget(self.title, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addWidget(label("Cédula, pasaporte, diploma, certificado… en PDF, JPG o PNG", "muted"),
                      0, Qt.AlignmentFlag.AlignHCenter)
        btn = QPushButton("Elegir archivo", objectName="primary")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFixedWidth(190)
        btn.clicked.connect(self.browse.emit)
        accent_glow(btn)
        lay.addSpacing(10)
        lay.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch()

    def _step(self, v):
        super()._step(v)
        self.badge.t = self.t
        self.badge.update()

    def enterEvent(self, e):
        self.animate_to(1)

    def leaveEvent(self, e):
        if not self.over:
            self.animate_to(0)

    def paintEvent(self, _):
        p = theme.painter(self)
        t = self.t
        r = QRectF(self.rect()).adjusted(1, 1, -1.5, -1.5)
        path = theme.rounded(r, 22)
        p.fillPath(path, theme.panel(90))
        p.fillPath(path, theme.mix(theme.fill(14), theme.with_alpha(theme.ACCENT, 50), t))
        g = theme.gradient(r, theme.with_alpha(theme.ACCENT, 70 + 185 * t), theme.with_alpha(theme.ACCENT2, 70 + 185 * t))
        pen = QPen(QBrush(g), 1.6)
        pen.setStyle(Qt.PenStyle.CustomDashLine)
        pen.setDashPattern([4, 3])
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.browse.emit()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            self.over = True
            self.title.setText("Suelta para agregar")
            self.animate_to(1)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.over = False
        self.title.setText("Arrastra aquí tu documento")
        self.animate_to(0)

    def dropEvent(self, event):
        self.dragLeaveEvent(event)
        paths = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        files = [p for p in paths if p.is_file()]
        if files:
            self.filesDropped.emit(files)
            event.acceptProposedAction()


class Toast(QLabel):
    """Aviso corto que aparece abajo y se oculta solo."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("toast")
        self.hide()
        self._timer = QTimer(self, singleShot=True)
        self._timer.timeout.connect(self.hide)
        shadow(self, blur=30, alpha=50, dy=6)

    def show_message(self, text: str, ms: int = 3500) -> None:
        self.setText(text)
        self.adjustSize()
        parent = self.parentWidget()
        self.move((parent.width() - self.width()) // 2, parent.height() - self.height() - 28)
        self.raise_()
        self.show()
        self._timer.start(ms)


class Separator(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("pillSep")
        self.setFixedHeight(20)


def tool_button(icon_name: str, tooltip: str, text: str = "", checkable: bool = False) -> QPushButton:
    btn = QPushButton(text, objectName="ghost" if text else "iconButton", checkable=checkable)
    bind(btn, icon_name, "icon", 18)
    btn.setIconSize(QSize(18, 18))
    btn.setToolTip(tooltip)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    return btn


__all__ = [
    "Brand", "ChipGroup", "Collapsible", "ColorSwatches", "DropZone", "FlowLayout", "GlowBackground",
    "GradientBadge", "SegmentedControl", "Separator", "StepCard", "Switch", "SwitchRow", "ThemeButton",
    "Toast", "accent_glow", "icon_label", "label", "logo_pixmap", "shadow", "tool_button",
]
