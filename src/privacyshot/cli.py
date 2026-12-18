"""PrivacyShot CLI: scan / redact / serve / demo."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageOps

from . import __version__
from .demo import generate_demo
from .detectors import detect, normalize_regions
from .rules import RuleError, load_rules
from .ocr import extract_blocks, load_blocks_file
from .redact import STYLES, apply_redactions

EXIT_OK = 0
EXIT_OCR_UNAVAILABLE = 2


def _get_blocks(args, image):
    """Return (blocks, status_dict, used_ocr)."""
    if getattr(args, "blocks", None):
        return load_blocks_file(args.blocks), {
            "available": True, "backend": "supplied-blocks",
            "message": "supplied text blocks"}, False
    blocks, status = extract_blocks(image)
    return blocks, status, True


def _report(image_path, status, findings):
    return {"image": str(image_path), "ocr_status": status,
            "findings": [f.to_dict() for f in findings]}


def cmd_scan(args) -> int:
    image = ImageOps.exif_transpose(Image.open(args.image))
    blocks, status, used_ocr = _get_blocks(args, image)
    if used_ocr and not status["available"]:
        print(f"warning: {status['message']}", file=sys.stderr)
        report = _report("[local]" if args.rules else args.image, status, [])
        _emit(report, args.output)
        return EXIT_OCR_UNAVAILABLE
    findings = detect(blocks, regions=args.regions, rules=args.rules)
    _emit(_report("[local]" if args.rules else args.image, status, findings), args.output)
    return EXIT_OK


def cmd_redact(args) -> int:
    src = Path(args.image)
    out = Path(args.output) if args.output else src.with_name(
        ("PrivacyShot" if args.rules else src.stem) + "_redacted" + (src.suffix or ".png"))
    image = ImageOps.exif_transpose(Image.open(src))
    blocks, status, used_ocr = _get_blocks(args, image)
    if used_ocr and not status["available"]:
        print(f"warning: {status['message']}", file=sys.stderr)
        print("no redaction performed (no findings without OCR or --blocks)",
              file=sys.stderr)
        return EXIT_OCR_UNAVAILABLE
    findings = detect(blocks, regions=args.regions, rules=args.rules)
    result = apply_redactions(image, [f.bbox for f in findings],
                               style=args.style, padding=args.padding)
    # Exclusive creation protects the source even through hard links or a race.
    result.info.clear()
    ext = out.suffix.lower()
    fmt = Image.registered_extensions().get(ext)
    if fmt is None:
        print("error: unknown image extension", file=sys.stderr)
        return 1
    candidate = out
    index = 0
    while True:
        try:
            with candidate.open("xb") as stream:
                result.save(stream, format=fmt)
            out = candidate
            break
        except FileExistsError:
            if args.output:
                raise
            index += 1
            candidate = out.with_name(f"{out.stem}_{index}{ext}")
    print(json.dumps({"output": "[local]" if args.rules else str(out), "redacted_count": len(findings),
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
    serve(host=args.host, port=args.port, open_browser=args.open_browser)
    return EXIT_OK


def _emit(report, output):
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if output:
        with Path(output).open("x", encoding="utf-8") as stream:
            stream.write(text)
    else:
        print(text)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="privacyshot",
        description="Local-only screenshot privacy redaction. No upload, no network.")
    p.add_argument("--version", action="version", version=f"privacyshot {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("--rules", metavar="FILE", help="local JSON rules (default ~/.privacyshot/rules.json)")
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
    sp.add_argument("--host", choices=("127.0.0.1", "localhost"), default="127.0.0.1")
    sp.add_argument("--open-browser", action="store_true")
    sp.add_argument("--port", type=int, default=8765)
    sp.set_defaults(func=cmd_serve)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    args.regions = normalize_regions(getattr(args, "regions", "all"))
    try:
        if hasattr(args, "rules"):
            args.rules = load_rules(args.rules)
            if args.rules and args.output:
                from .rules import matches
                if any(matches(Path(args.output).name, [dict(r, enabled=True) for r in args.rules])):
                    raise RuleError()
        return args.func(args)
    except FileExistsError:
        print("error: output already exists. Choose a new filename.", file=sys.stderr)
        return 1
    except RuleError:
        print("error: check your local rules file and regex syntax.", file=sys.stderr)
        return 1
    except (OSError, ValueError):
        print("error: cannot process input or output.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
