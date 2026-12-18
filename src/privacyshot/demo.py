"""Synthetic demo: draw a fake screenshot with Pillow at known positions,
write a blocks JSON sidecar (bypassing OCR), then detect + redact."""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .detectors import TextBlock, detect
from .redact import apply_redactions

_LINES = [
    "Name: Zhang Wei  Phone: 13812345678",
    "Email: zhang.wei@example.com",
    "Card: 4111111111111111",
    "IP: 192.168.1.100  Password: hunter2-demo",
    "Address: 123 Example Road, Springfield",
]


def _font(size=22):
    for candidate in ("DejaVuSans.ttf", "consola.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except Exception:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def generate_demo(out_dir, regions=None, style="black") -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if any((out / name).exists() for name in
           ("sample.png", "sample_redacted.png", "sample_report.json", "sample_blocks.json")):
        # Keep previous demos and any pre-existing photos intact.
        import tempfile
        out = Path(tempfile.mkdtemp(prefix="demo-", dir=out))
    img = Image.new("RGB", (900, 320), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    font = _font()
    blocks = []
    y = 30
    for line in _LINES:
        draw.text((30, y), line, fill=(20, 20, 20), font=font)
        try:
            bbox = draw.textbbox((30, y), line, font=font)
        except Exception:
            bbox = (30, y, 30 + 12 * len(line), y + 26)
        blocks.append(TextBlock(text=line, bbox=list(bbox), confidence=0.99))
        y += 55
    sample = out / "sample.png"
    img.save(sample)
    blocks_path = out / "sample_blocks.json"
    blocks_path.write_text(json.dumps(
        [{"text": b.text, "bbox": b.bbox, "confidence": b.confidence} for b in blocks],
        ensure_ascii=False, indent=2), encoding="utf-8")
    findings = detect(blocks, regions=regions)
    redacted = apply_redactions(img, [f.bbox for f in findings], style=style)
    redacted_path = out / "sample_redacted.png"
    redacted.save(redacted_path)
    report = {
        "sample": str(sample), "blocks": str(blocks_path),
        "redacted": str(redacted_path),
        "findings": [f.to_dict() for f in findings],
    }
    (out / "sample_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
