"""Optional OCR adapter. Never fakes success.

RapidOCR uses only the ONNX files shipped in its wheel. Without that extra,
source installations use pytesseract or the tesseract CLI as before.
"""
from __future__ import annotations

import io
import json
import math
import shutil
import subprocess
import tempfile
import threading
from functools import lru_cache
from importlib.util import find_spec
from pathlib import Path

from PIL import Image

from .detectors import TextBlock


BACKENDS = ("auto", "rapidocr", "tesseract")
_inference = threading.Lock()


@lru_cache(maxsize=1)
def _engine():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=3, inter_op_num_threads=1)


def _rapid_blocks(image):
    if image.height <= 2400:
        return _rapid_tile(image)
    blocks = []
    seen = set()
    # Overlap tiles so a line on the seam can be recognized in full.
    for y in range(0, image.height, 1856):
        end = min(y + 2048, image.height)
        with image.crop((0, y, image.width, end)) as tile:
            for block in _rapid_tile(tile):
                x, top, right, bottom = block.bbox
                rect = (x, top + y, right, bottom + y)
                key = (block.text, rect)
                if key not in seen:
                    seen.add(key)
                    blocks.append(TextBlock(block.text, list(rect), block.confidence))
        if end == image.height:
            break
    return blocks


def _rapid_tile(image):
    # Serialize access to the cached sessions shared by the HTTP threads.
    with _inference:
        rows, _ = _engine()(image.convert("RGB"))
    blocks = []
    for points, text, score in rows or []:
        if not text.strip():
            continue
        xs, ys = zip(*points)
        bbox = [max(0, math.floor(min(xs))), max(0, math.floor(min(ys))),
                min(image.width, math.ceil(max(xs))), min(image.height, math.ceil(max(ys)))]
        if bbox[0] < bbox[2] and bbox[1] < bbox[3]:
            blocks.append(TextBlock(text, bbox, float(score)))
    return blocks


def _unavailable(message):
    return {"available": False, "backend": None,
            "message": "OCR unavailable: " + message + ". Supply --blocks or draw boxes manually."}


def ocr_status(backend="auto") -> dict:
    if backend not in BACKENDS:
        raise ValueError("unknown OCR backend")
    if backend != "tesseract" and find_spec("rapidocr_onnxruntime") is not None:
        return {"available": True, "backend": "rapidocr",
                "message": "RapidOCR (local ONNX models)"}
    if backend == "rapidocr":
        return _unavailable("RapidOCR is not installed")
    binary = shutil.which("tesseract")
    if not binary:
        return _unavailable("tesseract executable not found")
    try:
        import pytesseract  # noqa: F401
        has_pt = True
    except Exception:
        has_pt = False
    if has_pt:
        return {"available": True, "backend": "pytesseract",
                "message": f"tesseract at {binary}"}
    return {"available": True, "backend": "tesseract-cli",
            "message": f"tesseract at {binary}"}


def extract_blocks(image: Image.Image, backend="auto"):
    """Return (blocks, status). blocks is [] when OCR is unavailable."""
    status = ocr_status(backend)
    if not status["available"]:
        return [], status
    if status["backend"] == "rapidocr":
        try:
            return _rapid_blocks(image), status
        except Exception as exc:
            msg = f"RapidOCR failed ({type(exc).__name__})"
            if backend != "auto":
                return [], _unavailable(msg)
            status = ocr_status("tesseract")
            if not status["available"]:
                return [], _unavailable(msg + " and tesseract was not found")
            status["message"] = msg + ". Using " + status["message"]
    try:
        return _tesseract(image, status)
    except Exception as exc:
        return [], _unavailable(f"tesseract failed ({type(exc).__name__})")


def _tesseract(image, status):
    if status["backend"] == "pytesseract":
        import pytesseract
        data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
        blocks = []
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
