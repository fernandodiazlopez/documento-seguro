"""Exportación de copias protegidas.

Cada página se exporta como imagen acoplada (marca de agua + ocultamientos
integrados en los píxeles). El PDF resultante se arma desde cero, sin los
metadatos del original, y opcionalmente se cifra con contraseña (AES-256).
No se escriben archivos temporales: todo pasa por memoria.
"""
from __future__ import annotations

import io
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pikepdf
import pymupdf

from .document import SourceDocument
from .watermark import WatermarkConfig, build_watermark_text, compose_page

EXPORT_FORMATS = {"pdf": "PDF", "jpg": "Imagen JPG", "png": "Imagen PNG"}
DEFAULT_EXPORT_DPI = 200


def new_delivery_id() -> str:
    h = uuid.uuid4().hex.upper()
    return f"DS-{h[:4]}-{h[4:8]}-{h[8:12]}"


@dataclass
class ProtectionSettings:
    recipient: str = ""
    purpose: str = ""
    date_str: str = ""
    restriction: str = "NO AUTORIZADO PARA OTROS FINES"
    custom_text: str | None = None      # si se define, reemplaza el texto generado
    include_id_in_watermark: bool = True
    footer_id: bool = True
    appearance: WatermarkConfig = field(default_factory=lambda: WatermarkConfig(text=""))

    def watermark_text(self, delivery_id: str | None) -> str:
        if self.custom_text is not None:
            text = self.custom_text.strip()
            if delivery_id and self.include_id_in_watermark:
                text = f"{text} / ID {delivery_id}" if text else f"ID {delivery_id}"
            return text
        return build_watermark_text(
            self.recipient, self.purpose, self.date_str, self.restriction,
            delivery_id if self.include_id_in_watermark else None,
        )

    def watermark_for(self, delivery_id: str | None) -> WatermarkConfig:
        footer = f"ID de entrega: {delivery_id}" if (delivery_id and self.footer_id) else None
        return WatermarkConfig(
            text=self.watermark_text(delivery_id),
            color=self.appearance.color,
            opacity=self.appearance.opacity,
            font_scale=self.appearance.font_scale,
            angle=self.appearance.angle,
            layout=self.appearance.layout,
            spacing=self.appearance.spacing,
            footer=footer,
        )


@dataclass
class ExportOptions:
    output_dir: Path
    fmt: str = "pdf"
    password: str | None = None
    dpi: int = DEFAULT_EXPORT_DPI
    jpeg_quality: int = 85


@dataclass
class ExportResult:
    document_name: str
    delivery_id: str
    files: list[Path]
    pages: int
    encrypted: bool


def _safe_stem(name: str) -> str:
    keep = "".join(c if (c.isalnum() or c in "-_ ") else "_" for c in name).strip()
    return keep or "documento"


def _unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    n = 2
    while True:
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        if not candidate.exists():
            return candidate
        n += 1


def build_pdf_bytes(images_and_sizes, jpeg_quality: int = 85) -> bytes:
    out = pymupdf.open()
    try:
        for img, width_pt, height_pt in images_and_sizes:
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=jpeg_quality, optimize=True)
            page = out.new_page(width=width_pt, height=height_pt)
            page.insert_image(page.rect, stream=buf.getvalue())
        out.set_metadata({})
        return out.tobytes(garbage=4, deflate=True)
    finally:
        out.close()


def finalize_pdf(pdf_bytes: bytes, dest: Path, password: str | None) -> None:
    """Limpia metadatos y, si hay contraseña, cifra con AES-256."""
    with pikepdf.open(io.BytesIO(pdf_bytes)) as pdf:
        if "/Info" in pdf.trailer:
            del pdf.trailer["/Info"]
        if "/Metadata" in pdf.Root:
            del pdf.Root["/Metadata"]
        encryption: pikepdf.Encryption | bool = False
        if password:
            encryption = pikepdf.Encryption(
                user=password,
                owner=secrets.token_urlsafe(32),
                R=6,
                allow=pikepdf.Permissions(
                    accessibility=True,
                    extract=False,
                    modify_annotation=False,
                    modify_assembly=False,
                    modify_form=False,
                    modify_other=False,
                    print_lowres=True,
                    print_highres=True,
                ),
            )
        pdf.save(dest, encryption=encryption, deterministic_id=False)


def export_document(
    doc: SourceDocument,
    settings: ProtectionSettings,
    options: ExportOptions,
    delivery_id: str | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> ExportResult:
    delivery_id = delivery_id or new_delivery_id()
    cfg = settings.watermark_for(delivery_id)
    options.output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{_safe_stem(doc.name)}_protegido_{delivery_id}"
    total = len(doc.pages)

    composed = []
    for i, page in enumerate(doc.pages):
        img = compose_page(page.render(options.dpi), page.redactions, cfg)
        composed.append((img, page.width_pt, page.height_pt))
        if progress:
            progress(i + 1, total)

    files: list[Path] = []
    if options.fmt == "pdf":
        dest = _unique_path(options.output_dir / f"{stem}.pdf")
        finalize_pdf(build_pdf_bytes(composed, options.jpeg_quality), dest, options.password)
        files.append(dest)
    elif options.fmt in ("jpg", "png"):
        for i, (img, _, _) in enumerate(composed):
            suffix = f"_p{i + 1:02d}" if total > 1 else ""
            dest = _unique_path(options.output_dir / f"{stem}{suffix}.{options.fmt}")
            clean = img.copy()
            clean.info = {}
            if options.fmt == "jpg":
                clean.save(dest, format="JPEG", quality=options.jpeg_quality, optimize=True)
            else:
                clean.save(dest, format="PNG", optimize=True)
            files.append(dest)
    else:
        raise ValueError(f"Formato desconocido: {options.fmt}")

    return ExportResult(
        document_name=doc.path.name,
        delivery_id=delivery_id,
        files=files,
        pages=total,
        encrypted=bool(options.password) and options.fmt == "pdf",
    )
