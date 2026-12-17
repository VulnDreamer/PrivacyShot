"""PrivacyShot CLI: scan / redact / serve / demo."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image

from . import __version__
from .demo import generate_demo
from .detectors import detect, normalize_regions
from .ocr import extract_blocks, load_blocks_file, ocr_status
from .redact import STYLES, apply_redactions

EXIT_OK = 0
EXIT_OCR_UNAVAILABLE = 2


def _get_blocks(args, image):
    """Return (blocks, status_dict, used_ocr)."""
    if getattr(args, "blocks", None):
        return load_blocks_file(args.blocks), {
            "available": True, "backend": "supplied-blocks",
            "message": f"blocks loaded from {args.blocks}"}, False
    blocks, status = extract_blocks(image)
    return blocks, status, True


def _report(image_path, status, findings):
    return {"image": str(image_path), "ocr_status": status,
            "findings": [f.to_dict() for f in findings]}


def cmd_scan(args) -> int:
    image = Image.open(args.image)
    blocks, status, used_ocr = _get_blocks(args, image)
    if used_ocr and not status["available"]:
        print(f"warning: {status['message']}", file=sys.stderr)
        report = _report(args.image, status, [])
        _emit(report, args.output)
        return EXIT_OCR_UNAVAILABLE
    findings = detect(blocks, regions=args.regions)
    _emit(_report(args.image, status, findings), args.output)
    return EXIT_OK


def cmd_redact(args) -> int:
    src = Path(args.image)
    out = Path(args.output) if args.output else src.with_name(
        src.stem + "_redacted" + (src.suffix or ".png"))
    if out.resolve() == src.resolve():
        print("error: output must differ from the original (originals are "
              "never overwritten)", file=sys.stderr)
        return 1
    image = Image.open(src)
    blocks, status, used_ocr = _get_blocks(args, image)
    if used_ocr and not status["available"]:
        print(f"warning: {status['message']}", file=sys.stderr)
        print("no redaction performed (no findings without OCR or --blocks)",
              file=sys.stderr)
        return EXIT_OCR_UNAVAILABLE
    findings = detect(blocks, regions=args.regions)
    result = apply_redactions(image, [f.bbox for f in findings],
                               style=args.style, padding=args.padding)
    result.save(out)
    print(json.dumps({"output": str(out), "redacted_count": len(findings),
                      "findings": [f.to_dict() for f in findings]},
                     ensure_ascii=False, indent=2))
    return EXIT_OK


def cmd_demo(args) -> int:
    report = generate_demo(args.out, regions=args.regions, style=args.style)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"demo done: {len(report['findings'])} findings, "
          f"redacted image at {report['redacted']}")
    return EXIT_OK


def cmd_serve(args) -> int:
    from .web import serve
    serve(host=args.host, port=args.port)
    return EXIT_OK


def _emit(report, output):
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if output:
        Path(output).write_text(text, encoding="utf-8")
    else:
        print(text)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="privacyshot",
        description="Local-only screenshot privacy redaction. No upload, no network.")
    p.add_argument("--version", action="version", version=f"privacyshot {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("--blocks", metavar="FILE",
                        help="blocks JSON file (bypasses OCR)")
        sp.add_argument("--regions", default="all",
                        help="comma-separated regions: all, e164, cn, us, uk, "
                             "de, fr, jp, kr, in, au, generic (default: all)")

    sp = sub.add_parser("scan", help="detect sensitive text, print JSON report")
    sp.add_argument("image")
    sp.add_argument("-o", "--output", help="write report JSON to this file")
    common(sp)
    sp.set_defaults(func=cmd_scan)

    sp = sub.add_parser("redact", help="detect and cover sensitive text")
    sp.add_argument("image")
    sp.add_argument("-o", "--output",
                    help="output image (default: <name>_redacted.<ext>)")
    sp.add_argument("--style", choices=STYLES, default="black")
    sp.add_argument("--padding", type=int, default=4)
    common(sp)
    sp.set_defaults(func=cmd_redact)

    sp = sub.add_parser("demo", help="generate a synthetic sample and redact it")
    sp.add_argument("--out", default="demo_output")
    sp.add_argument("--style", choices=STYLES, default="black")
    sp.add_argument("--regions", default="all")
    sp.set_defaults(func=cmd_demo)

    sp = sub.add_parser("serve", help="start the local web UI")
    sp.add_argument("--host", default="127.0.0.1")
    sp.add_argument("--port", type=int, default=8765)
    sp.set_defaults(func=cmd_serve)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    args.regions = normalize_regions(getattr(args, "regions", "all"))
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
