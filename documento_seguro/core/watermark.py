"""Marcas de agua y ocultamiento aplicados directamente sobre la imagen de la página.

Todo se dibuja sobre los píxeles (acoplamiento), así que la marca de agua y los
recuadros de ocultamiento no quedan como objetos independientes en el archivo final.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from .document import NormRect

LAYOUTS = {
    "mosaico": "Mosaico (repetida)",
    "centro": "Una vez, al centro",
    "superior": "Una vez, arriba",
    "inferior": "Una vez, abajo",
}

FONT_CANDIDATES = [
    "arialbd.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "arial.ttf",
]


@lru_cache(maxsize=32)
def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


@dataclass(frozen=True)
class WatermarkConfig:
    text: str
    color: tuple[int, int, int] = (190, 20, 20)
    opacity: float = 0.30          # 0..1
    font_scale: float = 0.030      # tamaño de letra relativo al ancho de la página
    angle: float = 30.0            # grados, sentido antihorario
    layout: str = "mosaico"
    spacing: float = 1.0           # multiplicador de la separación en el mosaico
    footer: str | None = None      # texto pequeño en el borde inferior (ID de entrega)

    def with_text(self, text: str) -> "WatermarkConfig":
        return replace(self, text=text)


def build_watermark_text(
    recipient: str = "",
    purpose: str = "",
    date_str: str = "",
    restriction: str = "",
    delivery_id: str | None = None,
) -> str:
    parts: list[str] = []
    if recipient.strip():
        parts.append(f"USO EXCLUSIVO PARA {recipient.strip().upper()}")
    if purpose.strip():
        parts.append(purpose.strip().upper())
    if date_str.strip():
        parts.append(date_str.strip())
    if restriction.strip():
        parts.append(restriction.strip().upper())
    if delivery_id:
        parts.append(f"ID {delivery_id}")
    return " / ".join(parts)


def apply_redactions(img: Image.Image, rects: list[NormRect]) -> Image.Image:
    """Cubre las zonas con negro sólido. Como la página es una imagen, el
    contenido que había debajo desaparece de la copia exportada."""
    if not rects:
        return img
    out = img.copy()
    draw = ImageDraw.Draw(out)
    w, h = out.size
    for x0, y0, x1, y1 in rects:
        box = (
            round(min(x0, x1) * w), round(min(y0, y1) * h),
            round(max(x0, x1) * w), round(max(y0, y1) * h),
        )
        draw.rectangle(box, fill=(0, 0, 0))
    return out


def _wrap(text: str, font, max_width: float) -> list[str]:
    measure = ImageDraw.Draw(Image.new("L", (1, 1))).textlength
    lines: list[str] = []
    current = ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if current and measure(trial, font=font) > max_width:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines or [""]


def _mosaic_mask(size: tuple[int, int], cfg: WatermarkConfig, font, font_px: int) -> Image.Image:
    w, h = size
    diag = int((w * w + h * h) ** 0.5) + font_px * 4
    mask = Image.new("L", (diag, diag), 0)
    draw = ImageDraw.Draw(mask)
    text_w = draw.textlength(cfg.text, font=font)
    gap_x = font_px * 3 * cfg.spacing
    step_x = text_w + gap_x
    step_y = font_px * (1.4 + 2.2 * cfg.spacing)
    row = 0
    y = 0.0
    while y < diag:
        x = -(row % 2) * step_x / 2
        while x < diag:
            draw.text((x, y), cfg.text, font=font, fill=255)
            x += step_x
        y += step_y
        row += 1
    mask = mask.rotate(cfg.angle, resample=Image.Resampling.BICUBIC)
    left = (diag - w) // 2
    top = (diag - h) // 2
    return mask.crop((left, top, left + w, top + h))


def _single_mask(size: tuple[int, int], cfg: WatermarkConfig, font, font_px: int) -> Image.Image:
    w, h = size
    lines = _wrap(cfg.text, font, w * 0.8)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    text = "\n".join(lines)
    l, t, r, b = probe.multiline_textbbox((0, 0), text, font=font, align="center", spacing=font_px // 3)
    block = Image.new("L", (int(r - l) + 4, int(b - t) + 4), 0)
    ImageDraw.Draw(block).multiline_text(
        (-l + 2, -t + 2), text, font=font, fill=255, align="center", spacing=font_px // 3
    )
    block = block.rotate(cfg.angle, resample=Image.Resampling.BICUBIC, expand=True)
    mask = Image.new("L", size, 0)
    bw, bh = block.size
    margin = int(h * 0.04)
    x = (w - bw) // 2
    if cfg.layout == "superior":
        y = margin
    elif cfg.layout == "inferior":
        y = h - bh - margin
    else:
        y = (h - bh) // 2
    mask.paste(block, (x, y), block)
    return mask


def apply_watermark(img: Image.Image, cfg: WatermarkConfig) -> Image.Image:
    base = img.convert("RGB")
    w, h = base.size
    if cfg.text.strip():
        font_px = max(6, int(w * cfg.font_scale))
        font = load_font(font_px)
        if cfg.layout == "mosaico":
            mask = _mosaic_mask(base.size, cfg, font, font_px)
        else:
            mask = _single_mask(base.size, cfg, font, font_px)
        opacity = max(0.0, min(1.0, cfg.opacity))
        mask = mask.point(lambda v: int(v * opacity))
        color = Image.new("RGB", base.size, cfg.color)
        base = Image.composite(color, base, mask)
    if cfg.footer:
        base = _draw_footer(base, cfg.footer)
    return base


def _draw_footer(img: Image.Image, text: str) -> Image.Image:
    out = img.copy()
    w, h = out.size
    font_px = max(6, int(w * 0.012))
    font = load_font(font_px)
    draw = ImageDraw.Draw(out)
    l, t, r, b = draw.textbbox((0, 0), text, font=font)
    pad = font_px // 2
    x1 = w - pad * 2
    x0 = x1 - (r - l) - pad * 2
    y1 = h - pad * 2
    y0 = y1 - (b - t) - pad * 2
    draw.rectangle((x0, y0, x1, y1), fill=(255, 255, 255), outline=(120, 120, 120))
    draw.text((x0 + pad - l, y0 + pad - t), text, font=font, fill=(30, 30, 30))
    return out


def compose_page(img: Image.Image, redactions: list[NormRect], cfg: WatermarkConfig) -> Image.Image:
    """Orden: primero se oculta, luego se pone la marca de agua."""
    return apply_watermark(apply_redactions(img, redactions), cfg)
