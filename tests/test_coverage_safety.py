"""Regression tests for the v0.1.0 visual-QA findings.

Two real leaks were caught by eye on the demo output:
1. Labelled Latin names were truncated to the first word ("Zhang" instead
   of "Zhang Wei"), leaving the rest of the name visible.
2. Proportional sub-box estimation drifted on proportional fonts, leaving
   the first character of phone/card/IP/secret values peeking out from
   behind the black bar. Sub-boxes must therefore be safety-expanded.
"""
from privacyshot.detectors import TextBlock, detect, _sub_box


def _find(blocks, kind):
    return [f for f in detect(blocks) if f.kind == kind]


def test_full_latin_name_is_captured():
    blocks = [TextBlock("Name: Zhang Wei  Phone: 13812345678", [0, 0, 700, 30])]
    names = _find(blocks, "name")
    assert names and names[0].text == "Zhang Wei"


def test_ocr_joined_field_preserves_last_name():
    blocks = [TextBlock("Name:Zhang WeiPhone:13812345678", [29, 28, 451, 52])]
    names = _find(blocks, "name")
    assert [n.text for n in names] == ["Zhang Wei"]
    assert names[0].bbox[2] >= 210


def test_name_stops_before_next_field():
    blocks = [TextBlock("Name: Mary Jane Watson Email: mary@example.com", [0, 0, 800, 30])]
    names = _find(blocks, "name")
    assert names and names[0].text == "Mary Jane Watson"


def test_cjk_name_still_captured():
    blocks = [TextBlock("姓名：王小明 电话 13812345678", [0, 0, 500, 30])]
    names = _find(blocks, "name")
    assert names and names[0].text == "王小明"


def test_sub_box_is_safety_expanded():
    # Raw proportional box for span 10..15 of a 20-char block on [0,0,200,20]
    # would be exactly [100, 0, 150, 20]; the returned box must be wider on
    # BOTH sides so edge characters cannot peek out.
    box = _sub_box([0, 0, 200, 20], 20, 10, 15)
    assert box[0] < 100
    assert box[2] > 150


def test_demo_redaction_covers_value_edges(tmp_path):
    """End-to-end: in the redacted demo image, every finding's box must be
    solid inside, and the name finding must cover the full name span."""
    from privacyshot.demo import generate_demo
    from PIL import Image

    report = generate_demo(tmp_path)
    names = [f for f in report["findings"] if f["kind"] == "name"]
    assert names and names[0]["text"] == "Zhang Wei"
    img = Image.open(tmp_path / "sample_redacted.png").convert("RGB")
    for f in report["findings"]:
        x0, y0, x1, y1 = f["bbox"]
        region = img.crop((x0 + 6, y0 + 3, x1 - 6, y1 - 3))
        assert region.getbbox() is None, f["kind"]
