"""Optional OCR adapter. Never fakes success.

Backends, in order: pytesseract (if installed AND the tesseract binary is
present), else the ``tesseract`` CLI directly. If neither is available the
status is ``available: False`` and callers must say so honestly — detection
can still run on user-supplied blocks JSON.
"""
from __future__ import annotations

import io
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from .detectors import TextBlock


def ocr_status() -> dict:
    binary = shutil.which("tesseract")
    try:
        import pytesseract  # noqa: F401
        has_pt = True
    except Exception:
        has_pt = False
    if binary and has_pt:
        return {"available": True, "backend": "pytesseract",
                "message": f"tesseract at {binary}"}
    if binary:
        return {"available": True, "backend": "tesseract-cli",
                "message": f"tesseract at {binary}"}
    return {"available": False, "backend": None,
            "message": "OCR unavailable: tesseract binary not found and "
                       "pytesseract not installed. Install tesseract "
                       "(e.g. apt install tesseract-ocr / brew install "
                       "tesseract) or supply --blocks blocks.json."}


def extract_blocks(image: Image.Image):
    """Return (blocks, status). blocks is [] when OCR is unavailable."""
    status = ocr_status()
    if not status["available"]:
        return [], status
    if status["backend"] == "pytesseract":
        import pytesseract
        data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
        blocks, current = [], {}
        n = len(data.get("text", []))
        # group words by (block_num, par_num, line_num)
        lines: dict = {}
        for i in range(n):
            word = (data["text"][i] or "").strip()
            if not word:
                continue
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            x, y = data["left"][i], data["top"][i]
            x1, y1 = x + data["width"][i], y + data["height"][i]
            conf = float(data["conf"][i] or 0) / 100.0
            if key not in lines:
                lines[key] = {"words": [], "bbox": [x, y, x1, y1], "conf": []}
            lines[key]["words"].append(word)
            b = lines[key]["bbox"]
            b[0], b[1] = min(b[0], x), min(b[1], y)
            b[2], b[3] = max(b[2], x1), max(b[3], y1)
            lines[key]["conf"].append(conf)
        for ln in lines.values():
            blocks.append(TextBlock(text=" ".join(ln["words"]), bbox=ln["bbox"],
                                    confidence=sum(ln["conf"]) / max(1, len(ln["conf"]))))
        return blocks, status
    # tesseract CLI, TSV output
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "img.png"
        image.save(p)
        subprocess.run(["tesseract", str(p), str(Path(td) / "out"), "tsv"],
                       check=True, capture_output=True)
        tsv = (Path(td) / "out.tsv").read_text(encoding="utf-8", errors="replace")
    rows = [line.split("\t") for line in tsv.splitlines()[1:] if line.strip()]
    lines: dict = {}
    for r in rows:
        if len(r) < 12 or not r[11].strip():
            continue
        key = (r[2], r[3], r[4])
        x, y, w, h = int(r[6]), int(r[7]), int(r[8]), int(r[9])
        entry = lines.setdefault(key, {"words": [], "bbox": [x, y, x + w, y + h]})
        entry["words"].append(r[11])
        b = entry["bbox"]
        b[0], b[1] = min(b[0], x), min(b[1], y)
        b[2], b[3] = max(b[2], x + w), max(b[3], y + h)
    return [TextBlock(text=" ".join(v["words"]), bbox=v["bbox"]) for v in lines.values()], status


def load_blocks_file(path) -> list[TextBlock]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("blocks", [])
    return [TextBlock.from_dict(d) for d in data]


def image_from_bytes(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))
