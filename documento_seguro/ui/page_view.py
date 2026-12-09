"""Visor central: muestra la página con la protección aplicada y permite
dibujar recuadros de ocultamiento con el mouse."""
from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QGraphicsDropShadowEffect, QGraphicsPixmapItem, QGraphicsRectItem, QGraphicsScene, QGraphicsView


def pil_to_qpixmap(img: Image.Image) -> QPixmap:
    img = img.convert("RGB")
    data = img.tobytes("raw", "RGB")
    qimg = QImage(data, img.width, img.height, img.width * 3, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


class PageView(QGraphicsView):
    # Rectángulo normalizado (0..1) dibujado por el usuario
    redactionDrawn = Signal(tuple)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.setObjectName("canvas")
        self.setFrameShape(QFrame.Shape.NoFrame)
        # Fondo transparente: se ve el fondo con brillos de la ventana.
        self.setBackgroundBrush(Qt.BrushStyle.NoBrush)
        self.setStyleSheet("background: transparent;")
        self.viewport().setAutoFillBackground(False)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pixmap_item: QGraphicsPixmapItem | None = None
        self._redact_mode = False
        self._drag_start: QPointF | None = None
        self._rubber: QGraphicsRectItem | None = None
        self._fit = True
        self._page_rect = QRectF()

    # --- contenido ---------------------------------------------------------
    def set_image(self, img: Image.Image | None) -> None:
        scene = self.scene()
        scene.clear()
        self._pixmap_item = None
        self._rubber = None
        if img is None:
            return
        self._pixmap_item = scene.addPixmap(pil_to_qpixmap(img))
        self._pixmap_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        effect = QGraphicsDropShadowEffect()
        effect.setBlurRadius(40)
        effect.setOffset(0, 6)
        effect.setColor(QColor(16, 24, 40, 50))
        self._pixmap_item.setGraphicsEffect(effect)
        r = QRectF(self._pixmap_item.pixmap().rect())
        self._page_rect = r
        scene.setSceneRect(r.adjusted(-24, -24, 24, 24))  # igual que fit(): sin barra de desplazamiento
        if self._fit:
            self.fit()

    def fit(self) -> None:
        self._fit = True
        if self._pixmap_item:
            self.fitInView(self._page_rect.adjusted(-24, -24, 24, 24), Qt.AspectRatioMode.KeepAspectRatio)

    def zoom(self, factor: float) -> None:
        self._fit = False
        self.scale(factor, factor)

    def set_redact_mode(self, on: bool) -> None:
        self._redact_mode = on
        self.setCursor(Qt.CursorShape.CrossCursor if on else Qt.CursorShape.ArrowCursor)
        self.setDragMode(QGraphicsView.DragMode.NoDrag if on else QGraphicsView.DragMode.ScrollHandDrag)

    # --- eventos -----------------------------------------------------------
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._fit:
            self.fit()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._fit = False
            self.zoom(1.15 if event.angleDelta().y() > 0 else 1 / 1.15)
        else:
            super().wheelEvent(event)

    def mousePressEvent(self, event):
        if self._redact_mode and self._pixmap_item and event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = self.mapToScene(event.position().toPoint())
            pen = QPen(QColor("#ffcc00"), 0, Qt.PenStyle.DashLine)
            self._rubber = self.scene().addRect(QRectF(self._drag_start, self._drag_start), pen,
                                                QBrush(QColor(0, 0, 0, 160)))
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_start is not None and self._rubber is not None:
            current = self.mapToScene(event.position().toPoint())
            self._rubber.setRect(QRectF(self._drag_start, current).normalized())
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._drag_start is not None and self._rubber is not None and self._pixmap_item:
            page = self._page_rect
            rect = self._rubber.rect().intersected(page)
            self.scene().removeItem(self._rubber)
            self._rubber = None
            self._drag_start = None
            w, h = page.width(), page.height()
            if rect.width() > 3 and rect.height() > 3 and w > 0 and h > 0:
                self.redactionDrawn.emit((rect.left() / w, rect.top() / h, rect.right() / w, rect.bottom() / h))
            return
        super().mouseReleaseEvent(event)
