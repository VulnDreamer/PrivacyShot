"""Redaction rendering with Pillow: black / mosaic / blur."""
from __future__ import annotations

from PIL import Image, ImageDraw, ImageFilter

STYLES = ("black", "mosaic", "blur")


def normalize_box(box, width: int, height: int, padding: int = 0):
    x0, y0, x1, y1 = (int(round(float(v))) for v in box)
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    x0 = max(0, x0 - padding)
    y0 = max(0, y0 - padding)
    x1 = min(width, x1 + padding)
    y1 = min(height, y1 + padding)
    if x1 <= x0 or y1 <= y0:
        return None
    return (x0, y0, x1, y1)


def apply_redactions(image: Image.Image, boxes, style: str = "black",
                     padding: int = 4) -> Image.Image:
    """Return a NEW image with boxes covered. The input is never modified."""
    if style not in STYLES:
        raise ValueError(f"unknown style {style!r}, expected one of {STYLES}")
    out = image.convert("RGB").copy()
    w, h = out.size
    for raw in boxes:
        box = normalize_box(raw, w, h, padding)
        if box is None:
            continue
        x0, y0, x1, y1 = box
        if style == "black":
            ImageDraw.Draw(out).rectangle([x0, y0, x1 - 1, y1 - 1], fill=(0, 0, 0))
        elif style == "mosaic":
            region = out.crop(box)
            bw = max(1, (x1 - x0) // 12)
            bh = max(1, (y1 - y0) // 12)
            small = region.resize((bw, bh), Image.BILINEAR)
            out.paste(small.resize((x1 - x0, y1 - y0), Image.NEAREST), (x0, y0))
        elif style == "blur":
            region = out.crop(box)
            radius = max(4, min(x1 - x0, y1 - y0) // 4)
            out.paste(region.filter(ImageFilter.GaussianBlur(radius)), (x0, y0))
    return out
