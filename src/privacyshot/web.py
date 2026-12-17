"""Local web UI: stdlib http.server only. Everything stays on this machine."""
from __future__ import annotations

import base64
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PIL import Image

from .detectors import TextBlock, detect
from .ocr import extract_blocks, ocr_status
from .redact import apply_redactions


def _decode_image(b64: str) -> Image.Image:
    if "," in b64 and b64.strip().startswith("data:"):
        b64 = b64.split(",", 1)[1]
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")


def _encode_image(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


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
    findings = detect(tblocks, regions=payload.get("regions"))
    return {"findings": [f.to_dict() for f in findings],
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


HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>PrivacyShot — local redaction</title>
<style>
body{font-family:system-ui,sans-serif;margin:24px;color:#111;background:#fff}
h1{color:#002fa7} canvas{border:1px solid #111;max-width:100%;cursor:crosshair}
#drop{border:2px dashed #002fa7;padding:18px;text-align:center;margin-bottom:12px}
button{background:#002fa7;color:#fff;border:0;padding:8px 16px;cursor:pointer}
.note{color:#444;font-size:14px}
</style></head><body>
<h1>PrivacyShot</h1>
<p class="note">100% local. Your image never leaves this machine.</p>
<div id="drop">Drag &amp; drop a screenshot here, or <input type="file" id="file" accept="image/*"></div>
<label>Style:
<select id="style"><option value="black">Black</option>
<option value="mosaic">Mosaic</option><option value="blur">Blur</option></select></label>
<button id="detectBtn">Auto-detect</button>
<button id="exportBtn">Export redacted PNG</button>
<p id="status" class="note"></p>
<canvas id="cv" width="900" height="320"></canvas>
<p class="note">Click a detected box to remove it. Drag on the image to add a manual box.</p>
<script>
let img=new Image(), imgB64=null, boxes=[], dragStart=null;
const cv=document.getElementById('cv'), ctx=cv.getContext('2d');
const status=t=>document.getElementById('status').textContent=t;
function draw(){ctx.clearRect(0,0,cv.width,cv.height);
 if(imgB64){ctx.drawImage(img,0,0,cv.width,cv.height);}
 ctx.strokeStyle='#e00';ctx.lineWidth=2;
 boxes.forEach(b=>ctx.strokeRect(b[0],b[1],b[2]-b[0],b[3]-b[1]));}
function loadFile(f){const r=new FileReader();r.onload=()=>{imgB64=r.result;
 img.onload=()=>{cv.width=img.naturalWidth;cv.height=img.naturalHeight;draw();};
 img.src=r.result;};r.readAsDataURL(f);}
document.getElementById('file').addEventListener('change',e=>loadFile(e.target.files[0]));
const drop=document.getElementById('drop');
drop.addEventListener('dragover',e=>e.preventDefault());
drop.addEventListener('drop',e=>{e.preventDefault();loadFile(e.dataTransfer.files[0]);});
async function post(path,body){const r=await fetch(path,{method:'POST',
 headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 return r.json();}
document.getElementById('detectBtn').onclick=async()=>{
 if(!imgB64){status('Load an image first.');return;}
 const res=await post('/api/detect',{image_base64:imgB64});
 boxes=res.findings.map(f=>f.bbox);
 status(res.ocr_status.available?('Found '+boxes.length+' sensitive area(s).')
   :'OCR unavailable on this machine: '+res.ocr_status.message+' You can still draw boxes manually.');
 draw();};
document.getElementById('exportBtn').onclick=async()=>{
 if(!imgB64){status('Load an image first.');return;}
 const res=await post('/api/redact',{image_base64:imgB64,boxes:boxes,
   style:document.getElementById('style').value});
 const a=document.createElement('a');a.href='data:image/png;base64,'+res.image_base64;
 a.download='redacted.png';a.click();};
function pos(e){const r=cv.getBoundingClientRect();
 return [Math.round((e.clientX-r.left)*cv.width/r.width),
         Math.round((e.clientY-r.top)*cv.height/r.height)];}
cv.addEventListener('mousedown',e=>{dragStart=pos(e);});
cv.addEventListener('mouseup',e=>{if(!dragStart)return;const p=pos(e);
 const x0=Math.min(dragStart[0],p[0]),y0=Math.min(dragStart[1],p[1]);
 const x1=Math.max(dragStart[0],p[0]),y1=Math.max(dragStart[1],p[1]);
 if(x1-x0<4&&y1-y0<4){ // a click: toggle/remove the box under it
   const i=boxes.findIndex(b=>p[0]>=b[0]&&p[0]<=b[2]&&p[1]>=b[1]&&p[1]<=b[3]);
   if(i>=0)boxes.splice(i,1);
 }else{boxes.push([x0,y0,x1,y1]);}
 dragStart=null;draw();});
</script></body></html>"""


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep console quiet
        pass

    def do_GET(self):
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
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length) or b"{}")
            if self.path == "/api/detect":
                result = api_detect(payload)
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
        except Exception as exc:  # surface the error honestly, no fake success
            body = json.dumps({"error": str(exc)}).encode("utf-8")
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)


def serve(host: str = "127.0.0.1", port: int = 8765):
    server = ThreadingHTTPServer((host, port), _Handler)
    print(f"PrivacyShot UI at http://{host}:{port}  (local only, Ctrl+C to stop)")
    print("OCR:", ocr_status()["message"])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
    return server
