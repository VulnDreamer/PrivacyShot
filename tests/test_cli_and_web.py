import base64
import io
import json

from PIL import Image

from privacyshot.cli import main
from privacyshot.web import api_detect, api_redact


def test_demo_end_to_end(tmp_path, capsys):
    out = tmp_path / "demo"
    rc = main(["demo", "--out", str(out)])
    assert rc == 0
    assert (out / "sample.png").exists()
    assert (out / "sample_redacted.png").exists()
    report = json.loads((out / "sample_report.json").read_text(encoding="utf-8"))
    kinds = {f["kind"] for f in report["findings"]}
    assert {"phone", "email", "bank_card", "ipv4", "secret", "address"} <= kinds
    # redacted image differs from the sample
    a = Image.open(out / "sample.png").convert("RGB")
    b = Image.open(out / "sample_redacted.png").convert("RGB")
    assert a.tobytes() != b.tobytes()


def test_scan_with_blocks(tmp_path, capsys):
    demo_dir = tmp_path / "demo"
    assert main(["demo", "--out", str(demo_dir)]) == 0
    capsys.readouterr()
    rc = main(["scan", str(demo_dir / "sample.png"),
               "--blocks", str(demo_dir / "sample_blocks.json"),
               "--regions", "cn,us"])
    assert rc == 0
    report = json.loads(capsys.readouterr().out)
    assert report["findings"], "expected findings from supplied blocks"
    assert report["ocr_status"]["backend"] == "supplied-blocks"


def test_scan_without_ocr_or_blocks_exit_2(tmp_path, capsys, monkeypatch):
    import privacyshot.cli as cli
    monkeypatch.setattr(cli, "extract_blocks",
                        lambda img: ([], {"available": False, "backend": None,
                                          "message": "OCR unavailable (test)"}))
    img = tmp_path / "x.png"
    Image.new("RGB", (10, 10)).save(img)
    rc = main(["scan", str(img)])
    assert rc == 2
    report = json.loads(capsys.readouterr().out)
    assert report["findings"] == []
    assert report["ocr_status"]["available"] is False


def test_redact_cli_never_overwrites(tmp_path):
    demo_dir = tmp_path / "demo"
    assert main(["demo", "--out", str(demo_dir)]) == 0
    sample = demo_dir / "sample.png"
    before = sample.read_bytes()
    rc = main(["redact", str(sample), "--blocks", str(demo_dir / "sample_blocks.json")])
    assert rc == 0
    assert sample.read_bytes() == before
    assert (demo_dir / "sample_redacted_1.png").exists()
    out = tmp_path / "custom.png"
    rc = main(["redact", str(sample), "--blocks", str(demo_dir / "sample_blocks.json"),
               "-o", str(out)])
    assert rc == 0 and out.exists()
    # refusing to write over the original
    rc = main(["redact", str(sample), "--blocks", str(demo_dir / "sample_blocks.json"),
               "-o", str(sample)])
    assert rc == 1


def _b64(img):
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def test_web_api_detect_and_redact():
    img = Image.new("RGB", (800, 40), (255, 255, 255))
    payload = {"image_base64": _b64(img),
               "blocks": [{"text": "Call 13812345678 now",
                           "bbox": [0, 0, 800, 40], "confidence": 0.99}],
               "regions": "cn"}
    res = api_detect(payload)
    assert res["ocr_status"]["backend"] == "supplied-blocks"
    assert any(f["kind"] == "phone" for f in res["findings"])
    box = [f["bbox"] for f in res["findings"] if f["kind"] == "phone"][0]
    out = api_redact({"image_base64": _b64(img), "boxes": [box], "style": "black"})
    red = Image.open(io.BytesIO(base64.b64decode(out["image_base64"]))).convert("RGB")
    cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
    assert red.getpixel((cx, cy)) == (0, 0, 0)


def test_web_api_detect_reports_ocr_unavailable(monkeypatch):
    import privacyshot.web as web
    monkeypatch.setattr(web, "extract_blocks",
                        lambda img: ([], {"available": False, "backend": None,
                                          "message": "OCR unavailable (test)"}))
    img = Image.new("RGB", (10, 10))
    res = api_detect({"image_base64": _b64(img)})
    assert res["findings"] == []
    assert res["ocr_status"]["available"] is False


def test_version(capsys):
    import pytest
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    from privacyshot import __version__
    assert capsys.readouterr().out.strip() == f"privacyshot {__version__}"
