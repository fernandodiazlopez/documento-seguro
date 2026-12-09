"""Carga de documentos (PDF e imágenes) sin modificar los archivos originales.

El archivo original se lee una sola vez a memoria. Las páginas se renderizan
bajo demanda a la resolución que se pida, para no ocupar demasiada RAM con
documentos largos.
"""
from __future__ import annotations

import io
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
PDF_EXTS = {".pdf"}
SUPPORTED_EXTS = IMAGE_EXTS | PDF_EXTS

# Las fotos de celular pueden tener 4000+ px; se limitan para trabajar fluido.
MAX_IMAGE_SIDE = 3500
A4_W_PT, A4_H_PT = 595.0, 842.0

# Rectángulo normalizado (0..1) relativo al tamaño de la página: x0, y0, x1, y1
NormRect = tuple[float, float, float, float]


class DocumentLoadError(Exception):
    pass


class PasswordRequired(DocumentLoadError):
    """El PDF está cifrado y hace falta la contraseña para abrirlo."""


@dataclass
class Page:
    document: "SourceDocument"
    index: int
    width_pt: float
    height_pt: float
    redactions: list[NormRect] = field(default_factory=list)

    def render(self, dpi: int) -> Image.Image:
        return self.document.render_page(self.index, dpi)


class SourceDocument:
    def __init__(self, path: Path, data: bytes, kind: str, password: str | None = None):
        self.path = path
        self.kind = kind  # "pdf" | "imagen"
        self._data = data
        self._password = password
        self._image: Image.Image | None = None
        self._cache: OrderedDict[tuple[int, int], Image.Image] = OrderedDict()
        self.pages: list[Page] = []

    @property
    def name(self) -> str:
        return self.path.stem

    # --- carga -----------------------------------------------------------
    def _open_pdf(self) -> pymupdf.Document:
        doc = pymupdf.open(stream=self._data, filetype="pdf")
        if doc.needs_pass and not doc.authenticate(self._password or ""):
            doc.close()
            raise PasswordRequired(f"«{self.path.name}» está protegido con contraseña.")
        return doc

    def _load_pages(self) -> None:
        if self.kind == "pdf":
            with self._open_pdf() as doc:
                if doc.page_count == 0:
                    raise DocumentLoadError(f"«{self.path.name}» no tiene páginas.")
                for i, p in enumerate(doc):
                    r = p.rect
                    self.pages.append(Page(self, i, r.width, r.height))
        else:
            img = _open_image(self._data, self.path.name)
            self._image = img
            w, h = img.size
            # Las imágenes se ubican en una página tamaño A4 (vertical u horizontal)
            if w >= h:
                width_pt = A4_H_PT
            else:
                width_pt = A4_W_PT
            self.pages.append(Page(self, 0, width_pt, width_pt * h / w))

    # --- renderizado -----------------------------------------------------
    def render_page(self, index: int, dpi: int) -> Image.Image:
        key = (index, dpi)
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        if self.kind == "pdf":
            with self._open_pdf() as doc:
                pix = doc[index].get_pixmap(dpi=dpi, alpha=False)
                img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        else:
            assert self._image is not None
            page = self.pages[0]
            target_w = max(1, round(page.width_pt / 72 * dpi))
            img = self._image
            if target_w < img.width:
                target_h = max(1, round(img.height * target_w / img.width))
                img = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
        self._cache[key] = img
        while len(self._cache) > 6:
            self._cache.popitem(last=False)
        return img


def _open_image(data: bytes, name: str) -> Image.Image:
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as exc:  # noqa: BLE001
        raise DocumentLoadError(f"No se pudo abrir la imagen «{name}»: {exc}") from exc
    # Respetar la orientación de la cámara antes de descartar el EXIF
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.getchannel("A"))
        img = bg
    else:
        img = img.convert("RGB")
    img.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE), Image.Resampling.LANCZOS)
    # Se descarta toda la información asociada (EXIF, GPS, dispositivo, etc.)
    img.info = {}
    return img


def load_document(path: str | Path, password: str | None = None) -> SourceDocument:
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTS:
        raise DocumentLoadError(f"Formato no compatible: {path.suffix or path.name}")
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise DocumentLoadError(f"No se pudo leer «{path.name}»: {exc}") from exc
    kind = "pdf" if ext in PDF_EXTS else "imagen"
    doc = SourceDocument(path, data, kind, password)
    try:
        doc._load_pages()
    except DocumentLoadError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise DocumentLoadError(f"No se pudo abrir «{path.name}»: {exc}") from exc
    return doc
