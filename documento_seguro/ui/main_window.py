from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QDate, QSettings, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QDialog, QFileDialog, QFormLayout,
    QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem,
    QMainWindow, QMessageBox, QPlainTextEdit, QProgressDialog, QPushButton, QScrollArea, QSizePolicy, QSlider,
    QStackedWidget, QVBoxLayout, QWidget,
)

from .. import APP_NAME, __version__
from ..core.document import (
    IMAGE_EXTS, PDF_EXTS, DocumentLoadError, PasswordRequired, SourceDocument, load_document,
)
from ..core.exporter import ExportOptions, ProtectionSettings, export_document
from ..core.history import History
from ..core.watermark import WatermarkConfig, compose_page
from . import theme
from .history_dialog import HistoryDialog
from .icons import bind, icon, refresh as refresh_icons
from .page_view import PageView, pil_to_qpixmap
from .widgets import (
    Brand, ChipGroup, Collapsible, ColorSwatches, DropZone, GlowBackground, GradientBadge, SegmentedControl,
    Separator, StepCard, SwitchRow, ThemeButton, Toast, accent_glow, icon_label, label, logo_pixmap, tool_button,
)

TAGLINE = "Protege tus documentos antes de compartirlos. Todo se queda en tu PC."


def color_title_bar(window, light: bool) -> None:
    """Barra de título de Windows con el color del tema (Windows 10 y 11)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        hwnd = int(window.winId())
        dwm = ctypes.windll.dwmapi
        dark = ctypes.c_int(0 if light else 1)
        for attr in (20, 19):
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(dark), 4)
        base, text = QColor(theme.BASE), QColor(theme.TEXT)
        cap = ctypes.c_int(base.red() | (base.green() << 8) | (base.blue() << 16))
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(cap), 4)
        txt = ctypes.c_int(text.red() | (text.green() << 8) | (text.blue() << 16))
        dwm.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(txt), 4)
    except Exception:  # noqa: BLE001
        pass

PREVIEW_DPI = 100
THUMB_DPI = 24
PREVIEW_ID = "DS-XXXX-XXXX-XXXX"

PURPOSES = [
    ("contratacion", "Contratación", "Proceso de contratación"),
    ("matricula", "Matrícula", "Matrícula"),
    ("credito", "Crédito", "Solicitud de crédito"),
    ("arriendo", "Arriendo", "Arrendamiento"),
    ("banco", "Banco", "Trámite bancario"),
    ("otro", "Otro", ""),
]
PURPOSE_TEXT = {key: text for key, _, text in PURPOSES}

# Intensidad = opacidad + tamaño de letra (relativo al ancho de la página)
INTENSITY = {"suave": (18, 26), "equilibrada": (30, 32), "fuerte": (45, 38)}

COLORS = [
    ("#BE1414", "Rojo"),
    ("#1D4ED8", "Azul"),
    ("#0E9384", "Verde azulado"),
    ("#475467", "Gris"),
    ("#111827", "Negro"),
]

TRUST = [
    ("wifi_off", "Sin Internet", "Funciona sin conexión."),
    ("user_off", "Sin cuenta", "No pide registro ni datos."),
    ("shield", "Nada sale de tu equipo", "Los archivos no se suben a ningún servidor."),
    ("copy", "El original queda intacto", "Siempre se crea una copia nueva."),
]

LIMITATIONS = (
    "Ninguna marca de agua es imposible de quitar, pero deja claro a quién se entregó la copia. "
    "Una contraseña no impide que el destinatario autorizado copie el contenido. El identificador "
    "permite reconocer la copia, pero no demuestra quién la filtró. Comprueba siempre que quien "
    "te pide el documento sea quien dice ser, y envía solo lo necesario."
)


class SuccessDialog(QDialog):
    def __init__(self, folder: str, lines: list[str], password: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Copia lista")
        self.setMinimumWidth(440)
        self.open_folder = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 28, 28, 22)
        lay.setSpacing(10)
        lay.addWidget(GradientBadge("check", 50), 0, Qt.AlignmentFlag.AlignHCenter)
        title = label("Tu copia protegida está lista", "cardTitle")
        title.setStyleSheet("font-size: 17px;")
        lay.addWidget(title, 0, Qt.AlignmentFlag.AlignHCenter)
        sub = label(f"Guardada en {folder}", "muted", wrap=True)
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)
        ids = label("\n".join(lines), "previewText", wrap=True)
        ids.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(ids)
        if password:
            tip = label("Envía la contraseña por un canal distinto al del archivo "
                        "(por ejemplo, el archivo por correo y la clave por llamada).", "muted", wrap=True)
            lay.addWidget(tip)
        lay.addSpacing(6)
        row = QHBoxLayout()
        open_btn = QPushButton("Abrir carpeta", objectName="secondary")
        bind(open_btn, "folder", "icon")
        open_btn.clicked.connect(self._open)
        done = QPushButton("Listo", objectName="primary")
        done.clicked.connect(self.accept)
        accent_glow(done)
        row.addWidget(open_btn)
        row.addWidget(done, 1)
        lay.addLayout(row)

    def _open(self):
        self.open_folder = True
        self.accept()

    def showEvent(self, event):
        color_title_bar(self, theme.LIGHT)
        super().showEvent(event)


class MainWindow(QMainWindow):
    def __init__(self, store: QSettings | None = None, history: History | None = None):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1360, 860)
        self.setMinimumSize(1080, 680)
        self.setAcceptDrops(True)

        self.store = store or QSettings("DocumentoSeguro", "DocumentoSeguro")
        self.history = history or History()
        self.documents: list[SourceDocument] = []
        self.color = QColor(COLORS[0][0])
        self._applying_preset = False

        self._preview_timer = QTimer(self, singleShot=True, interval=120)
        self._preview_timer.timeout.connect(self.refresh_preview)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_welcome())
        self.stack.addWidget(self._build_editor())
        self.background = GlowBackground()
        bg = QVBoxLayout(self.background)
        bg.setContentsMargins(0, 0, 0, 0)
        bg.addWidget(self.stack)
        self.setCentralWidget(self.background)
        self.toast = Toast(self.stack)

        QShortcut(QKeySequence.StandardKey.Open, self, activated=self.import_files)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.export)
        QShortcut(QKeySequence("Ctrl+H"), self, activated=self.show_history)
        QShortcut(QKeySequence("Escape"), self, activated=lambda: self.btn_redact.setChecked(False))

        self._restore_settings()
        self._update_state()

    # ======================================================================
    # Pantalla de bienvenida
    # ======================================================================
    def _build_welcome(self) -> QWidget:
        page = QWidget(objectName="welcome")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(30, 20, 30, 24)

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(Brand(APP_NAME, TAGLINE, big=True))
        top.addStretch()
        hist = tool_button("history", "Ver a quién entregaste cada copia", "Historial")
        hist.clicked.connect(self.show_history)
        about = tool_button("info", "Cómo funciona y sus límites", "Acerca de")
        about.clicked.connect(self.show_about)
        top.addWidget(hist)
        top.addWidget(about)
        top.addSpacing(4)
        top.addWidget(self._theme_button())
        outer.addLayout(top)
        outer.addStretch(1)

        col = QWidget()
        col.setMaximumWidth(700)
        c = QVBoxLayout(col)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(14)
        h1 = label("Tus documentos, tus datos, tus condiciones.", "h1", wrap=True)
        h1.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lead = label("Marca cada copia con el destinatario y la finalidad, oculta lo que no hace falta "
                     "y descarga un archivo nuevo para compartir.", "lead", wrap=True)
        lead.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c.addWidget(h1)
        c.addWidget(lead)
        c.addSpacing(10)
        drop = DropZone()
        drop.filesDropped.connect(self.add_files)
        drop.browse.connect(self.import_files)
        c.addWidget(drop)
        c.addSpacing(10)

        trust = QHBoxLayout()
        trust.setSpacing(12)
        for icon_name, title, text in TRUST:
            card = QFrame(objectName="trustCard")
            item = QVBoxLayout(card)
            item.setContentsMargins(14, 13, 14, 14)
            item.setSpacing(4)
            item.addWidget(icon_label(icon_name, "accent", 20))
            item.addSpacing(2)
            item.addWidget(label(title, "trustTitle", wrap=True))
            item.addWidget(label(text, "muted", wrap=True))
            item.addStretch()
            trust.addWidget(card, 1)
        c.addLayout(trust)

        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(col, 10)
        row.addStretch()
        outer.addLayout(row)
        outer.addStretch(2)
        return page

    def _theme_button(self) -> ThemeButton:
        btn = ThemeButton()
        btn.clicked.connect(lambda: self.set_theme(not theme.LIGHT))
        return btn

    # ======================================================================
    # Editor
    # ======================================================================
    def _build_editor(self) -> QWidget:
        page = QWidget(objectName="editor")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.page_strip = QListWidget(objectName="pageStrip")
        self.page_strip.setViewMode(QListWidget.ViewMode.IconMode)
        self.page_strip.setFlow(QListView.Flow.TopToBottom)
        self.page_strip.setWrapping(False)
        self.page_strip.setMovement(QListView.Movement.Static)
        self.page_strip.setIconSize(QSize(96, 124))
        self.page_strip.setSpacing(6)
        self.page_strip.setFixedWidth(136)
        self.page_strip.currentRowChanged.connect(lambda _: self.refresh_preview())
        body.addWidget(self.page_strip)
        body.addWidget(self._build_canvas(), 1)
        body.addWidget(self._build_panel())
        lay.addLayout(body, 1)
        return page

    def _build_header(self) -> QWidget:
        header = QFrame(objectName="header")
        header.setFixedHeight(64)
        lay = QHBoxLayout(header)
        lay.setContentsMargins(18, 8, 16, 8)
        lay.setSpacing(6)
        lay.addWidget(Brand(APP_NAME))
        lay.addSpacing(18)
        self.doc_select = QComboBox(objectName="docSelect")
        self.doc_select.currentIndexChanged.connect(self._on_document_selected)
        lay.addWidget(self.doc_select)
        add = tool_button("plus", "Añadir otro documento (Ctrl+O)", "Añadir")
        add.clicked.connect(self.import_files)
        self.btn_remove = tool_button("trash", "Quitar este documento de la lista")
        self.btn_remove.clicked.connect(self.remove_current_document)
        lay.addWidget(add)
        lay.addWidget(self.btn_remove)
        lay.addStretch()
        hist = tool_button("history", "Ver a quién entregaste cada copia (Ctrl+H)", "Historial")
        hist.clicked.connect(self.show_history)
        about = tool_button("info", "Cómo funciona y sus límites")
        about.clicked.connect(self.show_about)
        lay.addWidget(hist)
        lay.addWidget(about)
        lay.addSpacing(4)
        lay.addWidget(self._theme_button())
        return header

    def _build_canvas(self) -> QWidget:
        w = QWidget(objectName="canvasArea")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 14)
        lay.setSpacing(10)

        self.banner = label("Arrastra sobre los datos que quieras tapar. Pulsa Esc o «Listo» para terminar.",
                            "banner", wrap=True)
        self.banner.hide()
        lay.addWidget(self.banner)

        self.view = PageView()
        self.view.redactionDrawn.connect(self._on_redaction_drawn)
        lay.addWidget(self.view, 1)

        pill = QFrame(objectName="toolbarPill")
        pill.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        p = QHBoxLayout(pill)
        p.setContentsMargins(6, 4, 6, 4)
        p.setSpacing(2)
        zoom_out = tool_button("zoom_out", "Alejar")
        zoom_out.clicked.connect(lambda: self.view.zoom(1 / 1.2))
        fit = tool_button("fit", "Ajustar a la ventana")
        fit.clicked.connect(self.view.fit)
        zoom_in = tool_button("zoom_in", "Acercar (también Ctrl + rueda)")
        zoom_in.clicked.connect(lambda: self.view.zoom(1.2))
        self.btn_redact = tool_button("redact", "Dibuja recuadros negros sobre los datos que no quieres compartir",
                                      "Ocultar datos", checkable=True)
        self.btn_redact.toggled.connect(self._on_redact_toggled)
        self.btn_undo = tool_button("undo", "Deshacer el último recuadro")
        self.btn_undo.clicked.connect(self.undo_redaction)
        self.page_label = label("", "muted")
        for wdg in (zoom_out, fit, zoom_in, Separator(), self.btn_redact, self.btn_undo, Separator()):
            p.addWidget(wdg)
        p.addSpacing(6)
        p.addWidget(self.page_label)
        p.addSpacing(8)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(pill)
        row.addStretch()
        lay.addLayout(row)
        return w

    def _build_panel(self) -> QWidget:
        panel = QFrame(objectName="panelRoot")
        panel.setFixedWidth(400)
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        content = QWidget(objectName="panelContent")
        lay = QVBoxLayout(content)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(14)
        lay.addWidget(self._step_recipient())
        lay.addWidget(self._step_watermark())
        lay.addWidget(self._step_protection())
        lay.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        scroll.viewport().setObjectName("panelViewport")
        outer.addWidget(scroll, 1)

        footer = QFrame(objectName="panelFooter")
        f = QVBoxLayout(footer)
        f.setContentsMargins(16, 12, 16, 14)
        f.setSpacing(10)
        fmt_row = QHBoxLayout()
        fmt_row.addWidget(label("Formato", "fieldLabel"))
        self.seg_format = SegmentedControl([("pdf", "PDF"), ("jpg", "JPG"), ("png", "PNG")], "pdf")
        self.seg_format.changed.connect(lambda _: self._update_state())
        fmt_row.addWidget(self.seg_format, 1)
        f.addLayout(fmt_row)
        self.btn_export = QPushButton("Descargar copia protegida", objectName="primary")
        self.btn_export.setIcon(icon("download", "#FFFFFF", 18))
        self.btn_export.setIconSize(QSize(18, 18))
        self.btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export.setToolTip("Ctrl+S")
        self.btn_export.clicked.connect(self.export)
        accent_glow(self.btn_export)
        f.addWidget(self.btn_export)
        outer.addWidget(footer)
        return panel

    # --- Paso 1 -------------------------------------------------------------
    def _step_recipient(self) -> QWidget:
        card = StepCard(1, "¿Para quién es?", "Quien recibe el documento y para qué lo va a usar.")
        self.in_recipient = QLineEdit(objectName="bigInput", placeholderText="Ej.: Empresa S.A.S., Banco, Universidad")
        self.in_recipient.textChanged.connect(self._on_recipient_changed)
        card.body.addWidget(self.in_recipient)
        card.body.addWidget(label("Trámite", "fieldLabel"))
        self.chips_purpose = ChipGroup([(k, t) for k, t, _ in PURPOSES])
        self.chips_purpose.changed.connect(self._on_purpose_changed)
        card.body.addWidget(self.chips_purpose)
        self.in_purpose_other = QLineEdit(placeholderText="Escribe la finalidad")
        self.in_purpose_other.textChanged.connect(self._on_fields_changed)
        self.in_purpose_other.hide()
        card.body.addWidget(self.in_purpose_other)
        self.lbl_text = label("", "previewText", wrap=True)
        card.body.addWidget(self.lbl_text)
        return card

    # --- Paso 2 -------------------------------------------------------------
    def _step_watermark(self) -> QWidget:
        card = StepCard(2, "Marca de agua", "Los valores sugeridos sirven para casi todo.")
        form = QFormLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.seg_intensity = SegmentedControl(
            [("suave", "Suave"), ("equilibrada", "Equilibrada"), ("fuerte", "Fuerte")], "equilibrada")
        self.seg_intensity.changed.connect(self._on_intensity)
        self.seg_style = SegmentedControl([("repetida", "Repetida"), ("una", "Una sola")], "repetida")
        self.seg_style.changed.connect(lambda _: self._on_style_changed())
        self.swatches = ColorSwatches(COLORS)
        self.swatches.changed.connect(self._on_color)
        form.addRow(label("Intensidad", "fieldLabel"), self.seg_intensity)
        form.addRow(label("Estilo", "fieldLabel"), self.seg_style)
        form.addRow(label("Color", "fieldLabel"), self.swatches)
        card.body.addLayout(form)

        adv = Collapsible("Ajustes avanzados")
        af = QFormLayout()
        af.setHorizontalSpacing(12)
        af.setVerticalSpacing(10)
        self.in_position = QComboBox()
        for key, text in (("centro", "Centro"), ("superior", "Arriba"), ("inferior", "Abajo")):
            self.in_position.addItem(text, key)
        self.in_position.currentIndexChanged.connect(self.schedule_preview)
        self.in_angle = self._slider(-90, 90, 30)
        self.in_angle.setToolTip("Inclinación del texto en grados")
        self.in_angle.valueChanged.connect(self.schedule_preview)
        self.sl_opacity = self._slider(5, 90, 30)
        self.sl_size = self._slider(10, 80, 32)
        self.sl_spacing = self._slider(30, 300, 100)
        for sl in (self.sl_opacity, self.sl_size):
            sl.valueChanged.connect(self._on_fine_tune)
        self.sl_spacing.valueChanged.connect(self.schedule_preview)
        self.in_date = QDateEdit(QDate.currentDate(), calendarPopup=True, displayFormat="dd-MM-yyyy")
        self.in_date.dateChanged.connect(self._on_fields_changed)
        self.in_restriction = QLineEdit()
        self.in_restriction.textChanged.connect(self._on_fields_changed)
        self.in_quality = QComboBox()
        for dpi, text in ((150, "Normal"), (200, "Alta"), (300, "Muy alta")):
            self.in_quality.addItem(text, dpi)
        self.in_quality.setCurrentIndex(1)
        af.addRow(label("Ubicación", "fieldLabel"), self.in_position)
        af.addRow(label("Rotación", "fieldLabel"), self.in_angle)
        af.addRow(label("Opacidad", "fieldLabel"), self.sl_opacity)
        af.addRow(label("Tamaño", "fieldLabel"), self.sl_size)
        af.addRow(label("Separación", "fieldLabel"), self.sl_spacing)
        af.addRow(label("Fecha", "fieldLabel"), self.in_date)
        af.addRow(label("Restricción", "fieldLabel"), self.in_restriction)
        af.addRow(label("Calidad", "fieldLabel"), self.in_quality)
        adv.body.addLayout(af)
        self.chk_custom = QCheckBox("Escribir el texto de la marca a mano")
        self.chk_custom.toggled.connect(self._on_custom_toggled)
        self.in_text = QPlainTextEdit()
        self.in_text.setMaximumHeight(70)
        self.in_text.textChanged.connect(lambda: self.chk_custom.isChecked() and self.schedule_preview())
        self.in_text.hide()
        self.chk_id_in_wm = QCheckBox("Incluir el identificador en la marca", checked=True)
        self.chk_footer = QCheckBox("Sello con el identificador en una esquina", checked=True)
        for chk in (self.chk_id_in_wm, self.chk_footer):
            chk.toggled.connect(self.schedule_preview)
        for wdg in (self.chk_custom, self.in_text, self.chk_id_in_wm, self.chk_footer):
            adv.body.addWidget(wdg)
        card.body.addWidget(adv)
        return card

    # --- Paso 3 -------------------------------------------------------------
    def _step_protection(self) -> QWidget:
        card = StepCard(3, "Protección extra", "Opcional.")

        redact = QWidget()
        r = QHBoxLayout(redact)
        r.setContentsMargins(0, 2, 0, 2)
        r.setSpacing(10)
        r.addWidget(icon_label("redact", "icon"), 0, Qt.AlignmentFlag.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(label("Ocultar datos", "trustTitle"))
        self.lbl_redactions = label("Tapa números o datos que no hacen falta.", "muted", wrap=True)
        texts.addWidget(self.lbl_redactions)
        r.addLayout(texts, 1)
        self.btn_redact_panel = QPushButton("Seleccionar", objectName="secondary", checkable=True)
        self.btn_redact_panel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_redact_panel.toggled.connect(lambda on: self.btn_redact.setChecked(on))
        r.addWidget(self.btn_redact_panel, 0, Qt.AlignmentFlag.AlignVCenter)
        card.body.addWidget(redact)

        self.row_password = SwitchRow("lock", "Contraseña", "Pide una clave para abrir el PDF.")
        self.row_password.switch.toggled.connect(lambda _: self._update_state())
        card.body.addWidget(self.row_password)
        self.pw_box = QWidget()
        pw = QVBoxLayout(self.pw_box)
        pw.setContentsMargins(28, 0, 0, 0)
        pw.setSpacing(6)
        self.in_pw = QLineEdit(echoMode=QLineEdit.EchoMode.Password, placeholderText="Contraseña (mínimo 4 caracteres)")
        self.in_pw2 = QLineEdit(echoMode=QLineEdit.EchoMode.Password, placeholderText="Repite la contraseña")
        pw.addWidget(self.in_pw)
        pw.addWidget(self.in_pw2)
        card.body.addWidget(self.pw_box)

        self.row_batch = SwitchRow("copy", "Aplicar a todos", "")
        card.body.addWidget(self.row_batch)
        self.row_history = SwitchRow("history", "Guardar en el historial",
                                     "Solo en este equipo y sin el documento.", checked=True)
        card.body.addWidget(self.row_history)

        note = QHBoxLayout()
        note.setSpacing(8)
        note.addWidget(icon_label("shield", "accent", 16), 0, Qt.AlignmentFlag.AlignTop)
        note.addWidget(label("Siempre se quitan los metadatos y la ubicación GPS. El original no se modifica.",
                             "muted", wrap=True), 1)
        card.body.addLayout(note)
        return card

    @staticmethod
    def _slider(lo: int, hi: int, value: int) -> QSlider:
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(lo, hi)
        s.setValue(value)
        return s

    # ======================================================================
    # Estado
    # ======================================================================
    def purpose_text(self) -> str:
        key = self.chips_purpose.value()
        if key == "otro":
            return self.in_purpose_other.text()
        return PURPOSE_TEXT.get(key or "", "")

    def current_settings(self) -> ProtectionSettings:
        layout = "mosaico" if self.seg_style.value() == "repetida" else self.in_position.currentData()
        appearance = WatermarkConfig(
            text="",
            color=(self.color.red(), self.color.green(), self.color.blue()),
            opacity=self.sl_opacity.value() / 100,
            font_scale=self.sl_size.value() / 1000,
            angle=self.in_angle.value(),
            layout=layout,
            spacing=self.sl_spacing.value() / 100,
        )
        return ProtectionSettings(
            recipient=self.in_recipient.text(),
            purpose=self.purpose_text(),
            date_str=self.in_date.date().toString("dd-MM-yyyy"),
            restriction=self.in_restriction.text(),
            custom_text=self.in_text.toPlainText() if self.chk_custom.isChecked() else None,
            include_id_in_watermark=self.chk_id_in_wm.isChecked(),
            footer_id=self.chk_footer.isChecked(),
            appearance=appearance,
        )

    def _update_state(self):
        has_docs = bool(self.documents)
        self.stack.setCurrentIndex(1 if has_docs else 0)
        is_pdf = self.seg_format.value() == "pdf"
        self.row_password.setEnabled(is_pdf)
        self.row_password.subtitle.setText("Pide una clave para abrir el PDF." if is_pdf
                                           else "Solo disponible al descargar en PDF.")
        self.pw_box.setVisible(is_pdf and self.row_password.switch.isChecked())
        n = len(self.documents)
        self.row_batch.setVisible(n > 1)
        self.row_batch.subtitle.setText(f"Descarga los {n} documentos con esta misma configuración.")
        self.btn_export.setText("Descargar copias protegidas"
                                if (n > 1 and self.row_batch.switch.isChecked()) else "Descargar copia protegida")
        doc = self.current_document()
        self.page_strip.setVisible(bool(doc and len(doc.pages) > 1))
        page = self.current_page()
        count = len(page.redactions) if page else 0
        self.lbl_redactions.setText(f"{count} área(s) tapada(s) en esta página." if count
                                    else "Tapa números o datos que no hacen falta.")
        self.btn_undo.setEnabled(count > 0)

    def _on_recipient_changed(self, *_):
        self.in_recipient.setProperty("error", False)
        self.in_recipient.style().unpolish(self.in_recipient)
        self.in_recipient.style().polish(self.in_recipient)
        self._on_fields_changed()

    def _on_purpose_changed(self, key: str):
        self.in_purpose_other.setVisible(key == "otro")
        if key == "otro":
            self.in_purpose_other.setFocus()
        self._on_fields_changed()

    def _on_fields_changed(self, *_):
        s = self.current_settings()
        text = s.watermark_text(None) or "Escribe el destinatario para ver el texto de la marca."
        self.lbl_text.setText(text)
        if not self.chk_custom.isChecked():
            self.in_text.blockSignals(True)
            self.in_text.setPlainText(s.watermark_text(None))
            self.in_text.blockSignals(False)
        self.schedule_preview()

    def _on_custom_toggled(self, on: bool):
        self.in_text.setVisible(on)
        if not on:
            self._on_fields_changed()
        self.schedule_preview()

    def _on_intensity(self, key: str):
        opacity, size = INTENSITY[key]
        self._applying_preset = True
        self.sl_opacity.setValue(opacity)
        self.sl_size.setValue(size)
        self._applying_preset = False
        self.schedule_preview()

    def _on_fine_tune(self, *_):
        if not self._applying_preset:
            current = (self.sl_opacity.value(), self.sl_size.value())
            match = next((k for k, v in INTENSITY.items() if v == current), None)
            self.seg_intensity.set_value(match)
        self.schedule_preview()

    def _on_style_changed(self):
        self.in_position.setEnabled(self.seg_style.value() == "una")
        self.schedule_preview()

    def _on_color(self, color: QColor):
        self.color = color
        self.schedule_preview()

    # ======================================================================
    # Documentos
    # ======================================================================
    def current_document(self) -> SourceDocument | None:
        i = self.doc_select.currentIndex()
        return self.documents[i] if 0 <= i < len(self.documents) else None

    def current_page(self):
        doc = self.current_document()
        if not doc:
            return None
        row = max(0, self.page_strip.currentRow())
        return doc.pages[row] if row < len(doc.pages) else None

    def import_files(self):
        last_dir = self.store.value("last_import_dir", str(Path.home()))
        exts = " ".join(f"*{e}" for e in sorted(PDF_EXTS | IMAGE_EXTS))
        paths, _ = QFileDialog.getOpenFileNames(self, "Elegir documentos", last_dir, f"Documentos ({exts})")
        if paths:
            self.store.setValue("last_import_dir", str(Path(paths[0]).parent))
            self.add_files([Path(p) for p in paths])

    def add_files(self, paths: list[Path]):
        errors, added = [], 0
        for path in paths:
            try:
                doc = self._load_with_password(path)
            except DocumentLoadError as exc:
                errors.append(str(exc))
                continue
            if doc is None:
                continue
            self.documents.append(doc)
            pages = len(doc.pages)
            self.doc_select.addItem(icon("file", "#8E96AF"), f"{doc.path.name}  ·  {pages} pág." if pages > 1 else doc.path.name)
            added += 1
        if added:
            self.doc_select.setCurrentIndex(len(self.documents) - 1)
            self._update_state()
            self.toast.show_message(f"{added} documento(s) listo(s). Ahora escribe para quién es.")
            self.in_recipient.setFocus()
        if errors:
            QMessageBox.warning(self, "No se pudieron abrir algunos archivos", "\n".join(errors))

    def _load_with_password(self, path: Path) -> SourceDocument | None:
        password = None
        while True:
            try:
                return load_document(path, password)
            except PasswordRequired:
                password, ok = QInputDialog.getText(
                    self, "PDF con contraseña", f"«{path.name}» tiene contraseña. Escríbela para abrirlo:",
                    QLineEdit.EchoMode.Password)
                if not ok:
                    return None

    def remove_current_document(self):
        i = self.doc_select.currentIndex()
        if i < 0:
            return
        self.documents.pop(i)
        self.doc_select.removeItem(i)
        if not self.documents:
            self.btn_redact.setChecked(False)
            self.view.set_image(None)
        self._update_state()

    def _on_document_selected(self, _index: int):
        self.page_strip.blockSignals(True)
        self.page_strip.clear()
        doc = self.current_document()
        if doc:
            for page in doc.pages:
                self.page_strip.addItem(QListWidgetItem(QIcon(pil_to_qpixmap(page.render(THUMB_DPI))),
                                                        str(page.index + 1)))
            self.page_strip.setCurrentRow(0)
        self.page_strip.blockSignals(False)
        self._update_state()
        self.refresh_preview()
        self.view.fit()

    # ======================================================================
    # Ocultamiento
    # ======================================================================
    def _on_redact_toggled(self, on: bool):
        self.view.set_redact_mode(on)
        self.banner.setVisible(on)
        self.btn_redact_panel.blockSignals(True)
        self.btn_redact_panel.setChecked(on)
        self.btn_redact_panel.setText("Listo" if on else "Seleccionar")
        self.btn_redact_panel.blockSignals(False)

    def _on_redaction_drawn(self, rect):
        page = self.current_page()
        if page:
            page.redactions.append(rect)
            self.refresh_preview()

    def undo_redaction(self):
        page = self.current_page()
        if page and page.redactions:
            page.redactions.pop()
            self.refresh_preview()

    # ======================================================================
    # Vista previa
    # ======================================================================
    def schedule_preview(self, *_):
        self._preview_timer.start()

    def refresh_preview(self):
        doc, page = self.current_document(), self.current_page()
        if not doc or not page:
            self.view.set_image(None)
            return
        cfg = self.current_settings().watermark_for(PREVIEW_ID)
        self.view.set_image(compose_page(page.render(PREVIEW_DPI), page.redactions, cfg))
        self.page_label.setText(f"Página {page.index + 1} de {len(doc.pages)}")
        self._update_state()

    # ======================================================================
    # Exportación
    # ======================================================================
    def _flag_error(self, field: QLineEdit, message: str):
        field.setProperty("error", True)
        field.style().unpolish(field)
        field.style().polish(field)
        field.setFocus()
        self.toast.show_message(message)

    def export(self):
        if not self.documents:
            return
        settings = self.current_settings()
        if not settings.recipient.strip() and not self.chk_custom.isChecked():
            self._flag_error(self.in_recipient, "Escribe para quién es el documento.")
            return
        if not settings.watermark_text(None).strip():
            self.toast.show_message("La marca de agua no tiene texto.")
            return
        fmt = self.seg_format.value() or "pdf"
        password = None
        if fmt == "pdf" and self.row_password.switch.isChecked():
            password = self.in_pw.text()
            if len(password) < 4:
                self._flag_error(self.in_pw, "La contraseña debe tener al menos 4 caracteres.")
                return
            if password != self.in_pw2.text():
                self._flag_error(self.in_pw2, "Las contraseñas no coinciden.")
                return

        batch = len(self.documents) > 1 and self.row_batch.switch.isChecked()
        docs = self.documents if batch else [self.current_document()]
        default_dir = self.store.value("last_export_dir", str(docs[0].path.parent))
        out_dir = QFileDialog.getExistingDirectory(self, "¿Dónde guardar la copia?", default_dir)
        if not out_dir:
            return
        self.store.setValue("last_export_dir", out_dir)

        options = ExportOptions(output_dir=Path(out_dir), fmt=fmt, password=password,
                                dpi=self.in_quality.currentData())
        total = sum(len(d.pages) for d in docs)
        progress = QProgressDialog("Creando la copia protegida…", "Cancelar", 0, total, self)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(400)

        done, results, errors = 0, [], []
        for doc in docs:
            if progress.wasCanceled():
                break

            def on_page(i, _n, base=done):
                progress.setValue(base + i)
                QApplication.processEvents()

            try:
                res = export_document(doc, settings, options, progress=on_page)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{doc.path.name}: {exc}")
                continue
            done += len(doc.pages)
            results.append(res)
            if self.row_history.switch.isChecked():
                self.history.add(
                    delivery_id=res.delivery_id, document=res.document_name, recipient=settings.recipient,
                    purpose=settings.purpose, output=", ".join(str(f) for f in res.files),
                    pages=res.pages, encrypted=res.encrypted)
        progress.setValue(total)
        self._save_settings()

        if errors:
            QMessageBox.critical(self, "No se pudo crear la copia", "\n".join(errors))
        if results:
            lines = [f"{r.document_name}  →  {r.delivery_id}" for r in results]
            dlg = SuccessDialog(out_dir, lines, bool(password), self)
            dlg.exec()
            if dlg.open_folder:
                QDesktopServices.openUrl(QUrl.fromLocalFile(out_dir))

    # ======================================================================
    # Otros
    # ======================================================================
    def show_history(self):
        HistoryDialog(self.history, self).exec()

    def show_about(self):
        QMessageBox.about(
            self, f"Acerca de {APP_NAME}",
            f"<h3>{APP_NAME} {__version__}</h3>"
            "<p>Protección preventiva de documentos personales. Funciona sin Internet y sin cuenta; "
            "los documentos no salen de este equipo y el original nunca se modifica.</p>"
            f"<p><b>Límites.</b> {LIMITATIONS}</p>")

    def set_theme(self, light: bool, save: bool = True) -> None:
        theme.apply(light)
        app = QApplication.instance()
        app.setPalette(theme.app_palette())
        app.setStyleSheet(theme.stylesheet())
        refresh_icons()
        self.background.invalidate()
        color_title_bar(self, light)
        if save:
            self.store.setValue("light", light)
        for w in self.findChildren(QWidget):
            w.update()

    def showEvent(self, event):
        color_title_bar(self, theme.LIGHT)
        super().showEvent(event)

    def _save_settings(self):
        s = self.store
        s.setValue("restriction", self.in_restriction.text())
        s.setValue("color", self.color.name())
        s.setValue("opacity", self.sl_opacity.value())
        s.setValue("size", self.sl_size.value())
        s.setValue("spacing", self.sl_spacing.value())
        s.setValue("angle", self.in_angle.value())
        s.setValue("style", self.seg_style.value())
        s.setValue("position", self.in_position.currentData())
        s.setValue("format", self.seg_format.value())
        s.setValue("quality", self.in_quality.currentData())

    def _restore_settings(self):
        s = self.store
        self.in_restriction.setText(s.value("restriction", "No autorizado para otros fines"))
        self.color = QColor(s.value("color", COLORS[0][0]))
        self.swatches.set_color(self.color)
        self.sl_opacity.setValue(int(s.value("opacity", INTENSITY["equilibrada"][0])))
        self.sl_size.setValue(int(s.value("size", INTENSITY["equilibrada"][1])))
        self.sl_spacing.setValue(int(s.value("spacing", 100)))
        self.in_angle.setValue(int(float(s.value("angle", 30))))
        self.seg_style.set_value(s.value("style", "repetida"))
        self.seg_format.set_value(s.value("format", "pdf"))
        idx = self.in_position.findData(s.value("position", "centro"))
        self.in_position.setCurrentIndex(max(0, idx))
        idx = self.in_quality.findData(int(s.value("quality", 200)))
        self.in_quality.setCurrentIndex(max(0, idx))
        self.chips_purpose.set_value("contratacion")
        self._on_fine_tune()
        self._on_style_changed()
        self._on_fields_changed()

    def closeEvent(self, event):
        self._save_settings()
        super().closeEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.toast.isVisible():
            self.toast.move((self.stack.width() - self.toast.width()) // 2,
                            self.stack.height() - self.toast.height() - 28)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        files = [p for p in paths if p.is_file()]
        if files:
            self.add_files(files)


def run() -> int:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DocumentoSeguro.App")
        except Exception:  # noqa: BLE001
            pass
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    app.setFont(theme.app_font())
    store = QSettings("DocumentoSeguro", "DocumentoSeguro")
    light = str(store.value("light", True)).lower() not in ("false", "0")
    theme.apply(light)
    app.setPalette(theme.app_palette())
    app.setStyleSheet(theme.stylesheet())
    win_icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        win_icon.addPixmap(logo_pixmap(size))
    app.setWindowIcon(win_icon)
    win = MainWindow(store)
    win.show()
    args = [Path(a) for a in sys.argv[1:] if os.path.isfile(a)]
    if args:
        win.add_files(args)
    return app.exec()
