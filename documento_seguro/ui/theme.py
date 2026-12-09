"""Colores, hoja de estilos y ayudas de dibujo.

Mismo estilo que Media Converter y Herramientas PDF: degradado violeta a cian,
tarjetas de vidrio translúcido sobre un fondo con brillos de color, y tema
claro u oscuro. Los valores de este módulo cambian al llamar a apply(); el
resto de la interfaz los lee cada vez que pinta.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPalette, QRadialGradient

ASSETS = Path(__file__).parent / "assets"

# Colores fijos del estilo
ACCENT = "#7C5CFF"
ACCENT2 = "#28C4F8"
PINK = "#EC4899"

FONT_FAMILIES = ["Segoe UI Variable Display", "Segoe UI Variable Text", "Segoe UI", "Inter", "Arial"]

LIGHT = True
# Se llenan en apply()
BASE = TEXT = MUTED = OK = DANGER = TITLE_A = TITLE_B = ICON = ""


def apply(light: bool) -> None:
    global LIGHT, BASE, TEXT, MUTED, OK, DANGER, TITLE_A, TITLE_B, ICON
    LIGHT = light
    if light:
        BASE, TEXT, MUTED = "#F0F3FA", "#161A2A", "#687087"
        OK, DANGER = "#0EAA76", "#DA3E3E"
        TITLE_A, TITLE_B = "#181C30", "#684AEB"
        ICON = "#3A4160"
    else:
        BASE, TEXT, MUTED = "#0A0C13", "#F1F3FB", "#8E96AF"
        OK, DANGER = "#34D399", "#FA7878"
        TITLE_A, TITLE_B = "#FFFFFF", "#BEB2FF"
        ICON = "#D5DAEA"


apply(True)


# --------------------------------------------------------------------------
# Colores con transparencia (igual que la clase UI del conversor)
# --------------------------------------------------------------------------
def fill(a: int) -> QColor:
    """Relleno suave de botones, pistas y campos."""
    return QColor(30, 40, 90, min(255, int(a * 0.5))) if LIGHT else QColor(255, 255, 255, min(255, a))


def line(a: int) -> QColor:
    """Bordes finos."""
    return QColor(30, 40, 90, min(255, int(a * 1.1))) if LIGHT else QColor(255, 255, 255, min(255, a))


def panel(a: int) -> QColor:
    """Fondo de tarjetas: blanco esmerilado o vidrio oscuro."""
    return QColor(255, 255, 255, min(255, a + 75)) if LIGHT else QColor(20, 23, 34, min(255, a))


def rgba(c: QColor | str) -> str:
    c = QColor(c)
    return f"rgba({c.red()},{c.green()},{c.blue()},{c.alpha()})"


def mix(a, b, t: float) -> QColor:
    a, b = QColor(a), QColor(b)
    t = max(0.0, min(1.0, t))
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t), int(a.alpha() + (b.alpha() - a.alpha()) * t))


def with_alpha(c, a: float) -> QColor:
    q = QColor(c)
    q.setAlpha(max(0, min(255, int(a))))
    return q


# --------------------------------------------------------------------------
# Ayudas de dibujo
# --------------------------------------------------------------------------
def rounded(r: QRectF, rad: float) -> QPainterPath:
    rad = min(rad, r.width() / 2, r.height() / 2)
    path = QPainterPath()
    path.addRoundedRect(r, rad, rad)
    return path


def gradient(r: QRectF, a=None, b=None) -> QLinearGradient:
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor(a if a is not None else ACCENT))
    g.setColorAt(1, QColor(b if b is not None else ACCENT2))
    return g


def gloss(p: QPainter, r: QRectF, path: QPainterPath, a: int = 46) -> None:
    """Reflejo blanco en la mitad de arriba."""
    p.save()
    p.setClipRect(QRectF(r.x(), r.y(), r.width(), r.height() / 2))
    g = QLinearGradient(r.topLeft(), QPointF(r.x(), r.y() + r.height() / 2))
    g.setColorAt(0, QColor(255, 255, 255, a))
    g.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillPath(path, g)
    p.restore()


def glow(p: QPainter, cx, cy, rx, ry, color, a: int) -> None:
    p.save()
    p.translate(cx, cy)
    p.scale(rx, ry)
    g = QRadialGradient(QPointF(0, 0), 1.0)
    g.setColorAt(0, with_alpha(color, a))
    g.setColorAt(1, with_alpha(color, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(0, 0), 1.0, 1.0)
    p.restore()


def painter(widget) -> QPainter:
    p = QPainter(widget)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    return p


def paint_background(p: QPainter, w: float, h: float) -> None:
    """Fondo de la ventana: color base con cuatro brillos suaves."""
    p.fillRect(QRectF(0, 0, w, h), QColor(BASE))
    if LIGHT:
        glow(p, w * 0.10, h * 0.02, w * 0.60, h * 0.45, ACCENT, 70)
        glow(p, w * 0.95, h * 0.15, w * 0.45, h * 0.32, PINK, 42)
        glow(p, w * 0.88, h * 1.00, w * 0.65, h * 0.48, ACCENT2, 75)
        glow(p, w * 0.05, h * 0.95, w * 0.32, h * 0.26, ACCENT, 38)
    else:
        glow(p, w * 0.12, h * 0.02, w * 0.55, h * 0.42, ACCENT, 105)
        glow(p, w * 0.95, h * 0.18, w * 0.40, h * 0.30, PINK, 50)
        glow(p, w * 0.88, h * 1.00, w * 0.60, h * 0.45, ACCENT2, 80)
        glow(p, w * 0.05, h * 0.95, w * 0.30, h * 0.25, ACCENT, 45)


def font(pt: float, weight=QFont.Weight.Normal) -> QFont:
    f = QFont()
    f.setFamilies(FONT_FAMILIES)
    f.setPointSizeF(pt)
    f.setWeight(weight)
    return f


def app_font() -> QFont:
    return font(9.75)


def app_palette() -> QPalette:
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(BASE))
    pal.setColor(QPalette.ColorRole.Base, panel(200) if LIGHT else QColor("#141722"))
    pal.setColor(QPalette.ColorRole.AlternateBase, fill(10))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    pal.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    pal.setColor(QPalette.ColorRole.Button, QColor(BASE))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.PlaceholderText, with_alpha(MUTED, 190))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(BASE))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor(TEXT))
    pal.setColor(QPalette.ColorRole.Link, QColor(ACCENT))
    return pal


def chevron() -> str:
    """Flecha de las listas desplegables, en el color del tema."""
    return (ASSETS / ("chevron-down.svg" if LIGHT else "chevron-down-dark.svg")).as_posix()


def stylesheet() -> str:
    grad = f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT}, stop:1 {ACCENT2})"
    grad_hover = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #9A80FF, stop:1 #5CD3FA)"
    grad_down = "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #634ACC, stop:1 #209DC6)"
    soft = rgba(with_alpha(ACCENT, 46 if LIGHT else 60))
    soft_border = rgba(with_alpha(ACCENT, 150))
    card = rgba(panel(150))
    card_line = rgba(line(34))
    field = rgba(panel(110) if LIGHT else fill(14))
    field_line = rgba(line(40))
    field_hover = rgba(line(70))
    menu_bg = "#FFFFFF" if LIGHT else "#141722"
    dialog_bg = BASE
    banner_bg = "rgba(245,158,11,40)" if LIGHT else "rgba(245,158,11,36)"
    banner_text = "#8A4B05" if LIGHT else "#FCD34D"
    return f"""
QMainWindow, #welcome, #editor, #background {{ background: transparent; }}
QDialog, QMessageBox, QInputDialog, QProgressDialog {{ background: {dialog_bg}; }}
QWidget {{ color: {TEXT}; }}
QLabel {{ background: transparent; }}

/* Encabezado del editor: vidrio */
#header {{ background: {rgba(panel(110))}; border-bottom: 1px solid {card_line}; }}

/* Tipografía */
#h1 {{ font-size: 30px; font-weight: 700; color: {TEXT}; }}
#lead {{ font-size: 15px; color: {MUTED}; }}
#cardTitle {{ font-size: 14px; font-weight: 700; color: {TEXT}; }}
#fieldLabel {{ font-size: 11px; font-weight: 700; color: {MUTED}; letter-spacing: 0.5px; }}
#muted, #hint {{ color: {MUTED}; font-size: 12px; }}
#trustTitle {{ font-weight: 700; color: {TEXT}; }}
#previewText {{ color: {MUTED}; font-size: 11px; background: {rgba(fill(12))};
                border: 1px solid {rgba(line(24))}; border-radius: 10px; padding: 8px 10px; }}

/* Tarjetas */
#card {{ background: {card}; border: 1px solid {card_line}; border-radius: 20px; }}
#trustCard {{ background: {rgba(panel(110))}; border: 1px solid {rgba(line(26))}; border-radius: 16px; }}
#panelFooter {{ background: {rgba(panel(120))}; border-top: 1px solid {card_line}; }}

/* Campos */
QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QDateEdit, QPlainTextEdit {{
    background: {field}; border: 1px solid {field_line}; border-radius: 12px;
    padding: 7px 11px; color: {TEXT}; selection-background-color: {ACCENT}; selection-color: white;
}}
QLineEdit:hover, QComboBox:hover, QDateEdit:hover, QPlainTextEdit:hover {{ border: 1px solid {field_hover}; }}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QPlainTextEdit:focus {{
    border: 1px solid {rgba(with_alpha(ACCENT, 220))};
}}
QLineEdit:disabled, QComboBox:disabled {{ color: {MUTED}; background: {rgba(fill(6))}; }}
QLineEdit#bigInput {{ font-size: 14px; padding: 10px 13px; }}
QLineEdit[error="true"] {{ border: 1px solid {DANGER}; background: {rgba(with_alpha(DANGER, 30))}; }}
QComboBox::drop-down, QDateEdit::drop-down {{ border: none; width: 26px; subcontrol-position: center right; }}
QComboBox::down-arrow, QDateEdit::down-arrow {{ image: url({chevron()}); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{ border: 1px solid {card_line}; border-radius: 10px; background: {menu_bg};
    color: {TEXT}; selection-background-color: {soft}; selection-color: {TEXT}; padding: 4px; outline: none; }}
#docSelect {{ border: 1px solid {rgba(line(26))}; background: {rgba(fill(12))}; font-weight: 600; min-width: 240px; }}
#docSelect:hover {{ border: 1px solid {field_hover}; }}
QCalendarWidget QWidget {{ background: {menu_bg}; color: {TEXT}; }}
QCalendarWidget QToolButton {{ color: {TEXT}; background: transparent; }}

/* Casillas */
QCheckBox {{ spacing: 8px; color: {TEXT}; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 6px; border: 1px solid {rgba(line(70))};
                        background: {field}; }}
QCheckBox::indicator:hover {{ border: 1px solid {soft_border}; }}
QCheckBox::indicator:checked {{ background: {grad}; border: 1px solid transparent;
                                image: url({(ASSETS / 'check-white.svg').as_posix()}); }}

/* Control segmentado */
#segmented {{ background: {rgba(panel(120) if LIGHT else fill(18))}; border: 1px solid {rgba(line(34))};
              border-radius: 17px; }}
#segment {{ background: transparent; border: none; border-radius: 14px;
            padding: 6px 8px; color: {MUTED}; font-weight: 700; }}
#segment:hover {{ color: {TEXT}; }}
#segment:checked {{ background: {grad}; color: white; }}
#segment:disabled {{ color: {rgba(with_alpha(MUTED, 110))}; }}

/* Chips de trámite (píldoras) */
#chip {{ background: {rgba(fill(16))}; border: 1px solid {rgba(line(30))}; border-radius: 15px;
         padding: 6px 14px; color: {rgba(mix(MUTED, TEXT, 0.4))}; font-weight: 700; }}
#chip:hover {{ background: {rgba(fill(36))}; border: 1px solid {rgba(line(60))}; color: {TEXT}; }}
#chip:checked {{ background: {grad}; border: 1px solid transparent; color: white; }}

/* Botones */
#primary {{ background: {grad}; color: white; border: none; border-radius: 13px;
            padding: 12px 18px; font-weight: 700; font-size: 14px; }}
#primary:hover {{ background: {grad_hover}; }}
#primary:pressed {{ background: {grad_down}; }}
#primary:disabled {{ background: {rgba(fill(14))}; color: {MUTED}; }}
#secondary {{ background: {rgba(fill(20))}; color: {TEXT}; border: 1px solid {rgba(line(34))}; border-radius: 12px;
              padding: 8px 14px; font-weight: 700; }}
#secondary:hover {{ background: {rgba(fill(46))}; border: 1px solid {rgba(line(64))}; }}
#secondary:checked {{ background: {soft}; border: 1px solid {soft_border}; }}
#ghost {{ background: transparent; color: {TEXT}; border: 1px solid transparent; border-radius: 12px;
          padding: 7px 12px; font-weight: 700; }}
#ghost:hover {{ background: {rgba(fill(26))}; border: 1px solid {rgba(line(34))}; }}
#ghost:disabled {{ color: {MUTED}; }}
#ghost:checked {{ background: {soft}; border: 1px solid {soft_border}; }}
#iconButton {{ background: transparent; border: 1px solid transparent; border-radius: 12px; padding: 7px; }}
#iconButton:hover {{ background: {rgba(fill(26))}; border: 1px solid {rgba(line(34))}; }}
#iconButton:disabled {{ background: transparent; }}
#link {{ background: transparent; border: none; color: {ACCENT if LIGHT else '#A996FF'}; font-weight: 700;
         padding: 4px 0; text-align: left; }}
#link:hover {{ color: {ACCENT2}; }}

/* Zonas principales */
#canvasArea {{ background: {rgba(fill(5) if LIGHT else QColor(0, 0, 0, 40))}; }}
#panelRoot {{ background: {rgba(panel(60))}; border-left: 1px solid {card_line}; }}
#panelContent, #panelViewport {{ background: transparent; }}

/* Lienzo y barra flotante */
#canvas {{ background: transparent; border: none; }}
#toolbarPill {{ background: {rgba(panel(170))}; border: 1px solid {card_line}; border-radius: 16px; }}
#pillSep {{ background: {rgba(line(34))}; min-width: 1px; max-width: 1px; }}
#banner {{ background: {banner_bg}; border: 1px solid rgba(245,158,11,110); border-radius: 12px;
           color: {banner_text}; padding: 8px 12px; font-weight: 600; }}
#pageStrip {{ background: {rgba(panel(60))}; border: none; border-right: 1px solid {card_line}; padding: 8px 4px; }}
#pageStrip::item {{ border-radius: 10px; padding: 4px; color: {MUTED}; border: 1px solid transparent; }}
#pageStrip::item:hover {{ background: {rgba(fill(20))}; }}
#pageStrip::item:selected {{ background: {soft}; border: 1px solid {soft_border}; color: {TEXT}; }}

/* Aviso flotante */
#toast {{ background: {'#161A2A' if LIGHT else '#F1F3FB'}; color: {'white' if LIGHT else '#161A2A'};
          border-radius: 14px; padding: 11px 18px; font-weight: 600; }}

/* Deslizadores */
QSlider::groove:horizontal {{ height: 6px; background: {rgba(fill(26))}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {grad}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: white; border: 4px solid {ACCENT}; width: 10px; height: 10px;
                              margin: -6px 0; border-radius: 9px; }}
QSlider::handle:horizontal:hover {{ border: 4px solid {ACCENT2}; }}

/* Barras de desplazamiento delgadas */
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {rgba(fill(50))}; border-radius: 3px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {rgba(fill(50))}; border-radius: 3px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

/* Tablas (historial) */
QTableWidget {{ background: {rgba(panel(150))}; border: 1px solid {card_line}; border-radius: 14px;
                gridline-color: {rgba(line(14))}; selection-background-color: {soft}; selection-color: {TEXT};
                alternate-background-color: {rgba(fill(6))}; }}
QHeaderView::section {{ background: transparent; color: {MUTED}; border: none; border-bottom: 1px solid {card_line};
                        padding: 9px; font-weight: 700; }}
QTableCornerButton::section {{ background: transparent; border: none; }}
QMessageBox QPushButton, QDialogButtonBox QPushButton, QInputDialog QPushButton, QProgressDialog QPushButton {{
    background: {rgba(fill(20))}; color: {TEXT}; border: 1px solid {rgba(line(34))};
    border-radius: 12px; padding: 7px 16px; min-width: 70px; font-weight: 700; }}
QMessageBox QPushButton:hover, QDialogButtonBox QPushButton:hover, QInputDialog QPushButton:hover {{
    background: {rgba(fill(46))}; }}
QProgressBar {{ background: {rgba(fill(18))}; border: none; border-radius: 4px; height: 8px; color: transparent; }}
QProgressBar::chunk {{ background: {grad}; border-radius: 4px; }}
QToolTip {{ background: {BASE}; color: {TEXT}; border: 1px solid {rgba(line(50))}; padding: 5px 8px; border-radius: 6px; }}
"""
