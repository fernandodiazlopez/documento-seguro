import io
from pathlib import Path

import pikepdf
import pymupdf
import pytest
from PIL import Image

from documento_seguro.core.document import PasswordRequired, load_document
from documento_seguro.core.exporter import (
    ExportOptions, ProtectionSettings, export_document, new_delivery_id,
)
from documento_seguro.core.history import History
from documento_seguro.core.watermark import WatermarkConfig, build_watermark_text


@pytest.fixture
def sample_pdf(tmp_path: Path) -> Path:
    doc = pymupdf.open()
    for n in range(2):
        page = doc.new_page()
        page.insert_text((72, 100), f"CEDULA 1.234.567 pagina {n + 1}", fontsize=20)
    doc.set_metadata({"author": "Persona Real", "creator": "Escaner XYZ"})
    path = tmp_path / "cedula.pdf"
    doc.save(path)
    doc.close()
    return path


@pytest.fixture
def sample_jpg(tmp_path: Path) -> Path:
    img = Image.new("RGB", (1200, 800), (240, 240, 240))
    exif = Image.Exif()
    exif[0x010F] = "MarcaCelular"  # Make
    exif[0x0110] = "ModeloCelular"  # Model
    path = tmp_path / "foto.jpg"
    img.save(path, exif=exif.tobytes())
    return path


def settings(**kw) -> ProtectionSettings:
    base = dict(recipient="Empresa S.A.S.", purpose="Proceso de contratación", date_str="30-11-2026")
    base.update(kw)
    return ProtectionSettings(**base, appearance=WatermarkConfig(text="", opacity=0.5))


def test_watermark_text():
    text = build_watermark_text("Empresa S.A.S.", "Proceso de contratación", "30-11-2026",
                                "No autorizado para otros fines", "DS-1")
    assert text == ("USO EXCLUSIVO PARA EMPRESA S.A.S. / PROCESO DE CONTRATACIÓN / "
                    "30-11-2026 / NO AUTORIZADO PARA OTROS FINES / ID DS-1")


def test_delivery_ids_are_unique():
    ids = {new_delivery_id() for _ in range(500)}
    assert len(ids) == 500


def test_export_pdf_flattened_without_metadata(sample_pdf, tmp_path):
    original = sample_pdf.read_bytes()
    doc = load_document(sample_pdf)
    doc.pages[0].redactions.append((0.0, 0.0, 1.0, 0.2))
    res = export_document(doc, settings(), ExportOptions(output_dir=tmp_path / "out", dpi=100))

    assert sample_pdf.read_bytes() == original  # el original no cambia
    out = res.files[0]
    assert res.delivery_id in out.name
    with pymupdf.open(out) as pdf:
        assert pdf.page_count == 2
        # Acoplado: no queda texto seleccionable, ni el ocultado ni la marca de agua
        assert all(p.get_text().strip() == "" for p in pdf)
        assert not any(v for v in pdf.metadata.values() if v and v != "PDF 1.7")
    with pikepdf.open(out) as pdf:
        assert "/Metadata" not in pdf.Root
        assert len(pdf.docinfo.keys()) == 0


def test_redaction_is_black(sample_pdf, tmp_path):
    doc = load_document(sample_pdf)
    doc.pages[0].redactions.append((0.1, 0.1, 0.5, 0.5))
    res = export_document(doc, settings(custom_text=""), ExportOptions(output_dir=tmp_path, fmt="png", dpi=72))
    img = Image.open(res.files[0]).convert("RGB")
    w, h = img.size
    assert img.getpixel((int(w * 0.3), int(h * 0.3))) == (0, 0, 0)


def test_encrypted_pdf_needs_password(sample_pdf, tmp_path):
    doc = load_document(sample_pdf)
    res = export_document(doc, settings(), ExportOptions(output_dir=tmp_path, password="clave123", dpi=72))
    assert res.encrypted
    with pytest.raises(pikepdf.PasswordError):
        pikepdf.open(res.files[0])
    with pikepdf.open(res.files[0], password="clave123") as pdf:
        assert len(pdf.pages) == 2
    # La app también pide contraseña al importar un PDF cifrado
    with pytest.raises(PasswordRequired):
        load_document(res.files[0])
    assert len(load_document(res.files[0], password="clave123").pages) == 2


def test_image_export_removes_exif(sample_jpg, tmp_path):
    assert Image.open(sample_jpg).getexif()  # la entrada sí tiene EXIF
    doc = load_document(sample_jpg)
    res = export_document(doc, settings(), ExportOptions(output_dir=tmp_path, fmt="jpg"))
    out = Image.open(res.files[0])
    assert not out.getexif()
    assert "exif" not in out.info


def test_watermark_changes_pixels(sample_jpg, tmp_path):
    doc = load_document(sample_jpg)
    res = export_document(doc, settings(), ExportOptions(output_dir=tmp_path, fmt="png"))
    out = Image.open(res.files[0]).convert("RGB")
    colors = out.getcolors(maxcolors=1_000_000)
    assert len(colors) > 2  # ya no es una imagen gris plana


def test_history_roundtrip(tmp_path):
    h = History(tmp_path / "h.db")
    h.add(delivery_id="DS-AAAA", document="cedula.pdf", recipient="Empresa", purpose="Contratación",
          output="x.pdf", pages=2, encrypted=True)
    h.add(delivery_id="DS-BBBB", document="diploma.pdf", recipient="Universidad", purpose="Matrícula",
          output="y.pdf", pages=1, encrypted=False)
    assert [e.delivery_id for e in h.list()] == ["DS-BBBB", "DS-AAAA"]
    found = h.list("AAAA")
    assert len(found) == 1 and found[0].recipient == "Empresa"
    h.delete([found[0].id])
    assert len(h.list()) == 1
    h.clear()
    assert h.list() == []
