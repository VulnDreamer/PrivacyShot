"""Local web UI: stdlib http.server only. Everything stays on this machine."""
from __future__ import annotations

import base64
import io
import zipfile
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pathlib import Path

from PIL import Image, ImageOps

from .detectors import TextBlock, detect
from .ocr import extract_blocks, ocr_status
from .rules import RuleError, load_rules, save_rules
from .redact import apply_redactions


def _decode_image(b64: str) -> Image.Image:
    if "," in b64 and b64.strip().startswith("data:"):
        b64 = b64.split(",", 1)[1]
    raw = Image.open(io.BytesIO(base64.b64decode(b64, validate=True)))
    if raw.width * raw.height > 32_000_000:
        raise ValueError("Image is over 32 megapixels")
    return ImageOps.exif_transpose(raw).convert("RGB")


def _encode_image(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.info.clear()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def qr_boxes(img):
    """Locate QR corners only. Do not decode or follow the contents."""
    try:
        import cv2
        import numpy as np
        gray = np.asarray(img.convert("L"))
        detector = cv2.QRCodeDetector()
        ok, points = detector.detectMulti(gray)
        if not ok:
            ok, points = detector.detect(gray)
        if not ok:
            return []
        return [[max(0, int(x)), max(0, int(y)), min(img.width, int(r)),
                 min(img.height, int(b))]
                for quad in points
                for x, y in [np.floor(quad.min(axis=0))]
                for r, b in [np.ceil(quad.max(axis=0))]]
    except Exception:
        return None


def api_archive(payload):
    images = payload["images"]
    if not 1 <= len(images) <= 20:
        raise ValueError("Invalid count")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for i, data in enumerate(images, 1):
            raw = base64.b64decode(data, validate=True)
            if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Expected PNG")
            archive.writestr(f"PrivacyShot-{i:02}.png", raw)
    return {"archive": base64.b64encode(buf.getvalue()).decode("ascii")}


def api_detect(payload: dict) -> dict:
    """Core of POST /api/detect — testable without a server."""
    img = _decode_image(payload["image_base64"])
    blocks = payload.get("blocks")
    if blocks:
        tblocks = [TextBlock.from_dict(b) for b in blocks]
        status = {"available": True, "backend": "supplied-blocks",
                  "message": "blocks supplied by caller; OCR not used"}
    else:
        tblocks, status = extract_blocks(img)
    findings = detect(tblocks, regions=payload.get("regions"), rules=load_rules())
    return {"qr": qr_boxes(img) if payload.get("qr") else [],
            "findings": [f.to_dict() for f in findings],
            "ocr_status": status,
            "width": img.width, "height": img.height}


def api_redact(payload: dict) -> dict:
    """Core of POST /api/redact — testable without a server."""
    img = _decode_image(payload["image_base64"])
    boxes = payload.get("boxes", [])
    style = payload.get("style", "black")
    padding = int(payload.get("padding", 4))
    out = apply_redactions(img, boxes, style=style, padding=padding)
    return {"image_base64": _encode_image(out)}


HTML = Path(__file__).with_name("index.html").read_text(encoding="utf-8")


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep console quiet
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; connect-src 'self'; img-src data: blob:; "
                         "script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        super().end_headers()

    def _local(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        if host not in hosts or (origin and origin != f"http://{host}"):
            self.send_error(403)
            return False
        return True

    def do_GET(self):
        if not self._local():
            return
        if self.path in ("/", "/index.html"):
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def do_POST(self):
        if not self._local():
            return
        if self.headers.get_content_type() != "application/json":
            self.send_error(415)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 48 * 1024 * 1024:
                self.send_error(413)
                return
            payload = json.loads(self.rfile.read(length) or b"{}")
            if self.path == "/api/rules":
                if self.headers.get("Origin") != "http://" + self.headers.get("Host", ""):
                    self.send_error(403)
                    return
                if "rules" in payload:
                    save_rules(payload["rules"])
                    result = {"saved": True}
                else:
                    result = {"rules": load_rules()}
            elif self.path == "/api/detect":
                result = api_detect(payload)
            elif self.path == "/api/archive":
                result = api_archive(payload)
            elif self.path == "/api/redact":
                result = api_redact(payload)
            else:
                self.send_error(404)
                return
            body = json.dumps(result).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as exc:
            body = b'{"error":"invalid rules"}' if isinstance(exc, RuleError) else b'{"error":"processing failed"}'
            self.send_response(422 if isinstance(exc, RuleError) else 500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)


def serve(host: str = "127.0.0.1", port: int = 8765, open_browser=False):
    if host not in ("localhost", "127.0.0.1"):
        raise ValueError("PrivacyShot only supports loopback")
    with ThreadingHTTPServer(("127.0.0.1", port), _Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"PrivacyShot UI at {url}  (local only, Ctrl+C to stop)", flush=True)
        print("OCR:", ocr_status()["message"], flush=True)
        if open_browser:
            import webbrowser
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return server
