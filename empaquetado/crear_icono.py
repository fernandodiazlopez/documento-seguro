"""Dibuja el logo (el mismo de la ventana) y lo guarda como icono.ico."""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PIL import Image  # noqa: E402
from PySide6.QtCore import QBuffer, QIODevice  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from documento_seguro.ui.widgets import logo_pixmap  # noqa: E402

app = QApplication([])
buf = QBuffer()
buf.open(QIODevice.OpenModeFlag.WriteOnly)
logo_pixmap(256).save(buf, "PNG")
img = Image.open(io.BytesIO(bytes(buf.data())))
destino = Path(__file__).with_name("icono.ico")
img.save(destino, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icono:", destino)
